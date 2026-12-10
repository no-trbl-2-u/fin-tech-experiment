"""Guard for the footgun `helped-note-scored-only` (plan 99.5, A5).

`helped_note` exists only on a `scored` change. A reader that indexes `c["helped_note"]` on every change raises
KeyError on the unscored ones. The rule: use `c.get("helped_note")`. This lint scans tracked code outside tests/
for a subscript read of the key (the producer's one assignment is allowed), and a fixture proves it fails.
"""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE = (".py", ".mjs", ".js", ".ts", ".html")

# `x["helped_note"]` / `x['helped_note']` read: not followed by a plain `=` (an assignment is the producer).
SUBSCRIPT_READ = re.compile(r"""\[\s*["']helped_note["']\s*\](?!\s*=(?!=))""")


def subscript_reads(text):
    return [(i + 1, line.strip()) for i, line in enumerate(text.splitlines()) if SUBSCRIPT_READ.search(line)]


def tracked_code():
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
    return [f for f in out if f.endswith(CODE) and not f.startswith(("tests/", "scripts/__tests__/", "docs/", "results/",
                                                                    "research/", "findings-dump/"))]


def test_no_reader_indexes_helped_note_directly():
    found = {}
    for rel in tracked_code():
        hits = subscript_reads((ROOT / rel).read_text(encoding="utf-8", errors="replace"))
        if hits:
            found[rel] = hits
    assert not found, f'use c.get("helped_note"): it exists only on a scored change (footgun helped-note-scored-only): {found}'


def test_the_lint_catches_a_direct_index_and_lets_the_producer_and_get_through():
    assert subscript_reads('note = c["helped_note"]')
    assert subscript_reads("if c['helped_note'] == X:")
    assert subscript_reads('row = [c["helped_note"] for c in changes]')
    assert not subscript_reads('c["helped_note"] = HELPED_NOTE')
    assert not subscript_reads('note = c.get("helped_note")')
    assert not subscript_reads('"helped_note" not in c')


def test_a_direct_index_really_raises_on_an_unscored_change():
    unscored = {"status": "not_scored_yet", "helped": None}
    try:
        unscored["helped_note"]
    except KeyError:
        pass
    else:
        raise AssertionError("an unscored change must have no helped_note key")
    assert unscored.get("helped_note") is None
