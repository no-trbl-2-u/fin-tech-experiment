"""Guard for the footgun `pbo-note-slot-shared` (plan 99.4, A4).

`pbo_note` is one slot for three things (a null PBO's reason, "rules alike", the odd-count sentence). A reader
that tests it for non-null to mean "PBO missing" is wrong. The rule: test `pbo` for null, read `pbo_note` only
as text. This lint scans tracked code outside tests/ for a `pbo_note` that is tested rather than read, and a
fixture proves it catches the trap.
"""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE = (".py", ".mjs", ".js", ".ts", ".html")

# `pbo_note` used as a condition: truthiness, a None/null/undefined comparison, a negation, a boolean operand,
# a ternary or `in` test. (A plain read into text, or the producer's `"pbo_note":` key, is not matched.)
TESTED = [
    re.compile(r"\b(?:if|elif|while|assert)\b[^\n]*pbo_note"),
    re.compile(r"\bnot\b[^\n]*pbo_note"),
    re.compile(r"pbo_note[\"'\]\)]*\s*(?:is\s+(?:not\s+)?None|[!=]==?\s*(?:None|null|undefined)|\?\s|&&|\|\||\band\b|\bor\b)"),
    re.compile(r"(?:&&|\|\||\band\b|\bor\b|!)\s*[\w.\[\]\"']*pbo_note"),
    re.compile(r"\?\.?\s*[^\n]*pbo_note[^\n]*:"),
    re.compile(r"Boolean\([^\n]*pbo_note"),
]


def uses_that_test(text):
    return [(i + 1, line.strip()) for i, line in enumerate(text.splitlines())
            if "pbo_note" in line and any(p.search(line) for p in TESTED)]


def tracked_code():
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
    return [f for f in out if f.endswith(CODE) and not f.startswith(("tests/", "scripts/__tests__/", "docs/", "results/",
                                                                    "research/", "findings-dump/"))]


def test_no_reader_tests_pbo_note_for_non_null():
    found = {}
    for rel in tracked_code():
        hits = uses_that_test((ROOT / rel).read_text(encoding="utf-8", errors="replace"))
        if hits:
            found[rel] = hits
    assert not found, f"test `pbo` for null and read pbo_note only as text (footgun pbo-note-slot-shared): {found}"


def test_the_lint_catches_the_trap_in_each_common_spelling():
    bad = [
        'if card["pbo_note"]:',
        "if o['pbo_note'] is not None:",
        "missing = o.get('pbo_note') is not None",
        "assert not o['pbo_note']",
        "const missing = card.pbo_note != null;",
        "const m = card.pbo_note ? 'missing' : 'ok';",
        "if (!card.pbo_note) {",
        "x = a and o['pbo_note']",
        "ok = Boolean(card.pbo_note)",
    ]
    for line in bad:
        assert uses_that_test(line), line


def test_the_lint_lets_a_text_read_and_the_producer_through():
    fine = [
        '"pbo_note": (PBO_ODD_NOTE if pbo is not None else None),',
        'print(f"PBO: {o[\'pbo_note\']}")',
        "el.textContent = card.pbo_note;",
        "note = o['pbo_note']",
    ]
    for line in fine:
        assert not uses_that_test(line), line
