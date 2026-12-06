"""Plan/17, chunk 17.5, acceptance A5: no file names a retired spec as a live one, and no runner prints a placeholder.

The two retired specs were absorbed into `plan/bearings.md` and `.github/CLOUD_LOOP.md` (cloud build loop) and into
`docs/specs/ai-trader.md` (the AI paper trader). Accepted ADRs and the archive keep the old names: they are history.
"""
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEAD = ("plan/" + "09-cloud-build-loop.md", "plan/" + "12-agent-paper-trader.md")
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".pytest_cache", "data"}
# docs/adr/ and plan/ARCHIVE.md are history; this file and the spec that sets the rule have to name them
EXEMPT = {"plan/ARCHIVE.md", "plan/17-after-the-first-real-runs.md", "tests/test_stale_names.py"}
TEXT = {".md", ".py", ".mjs", ".js", ".yml", ".yaml", ".json", ".txt", ".toml", ".cfg", ""}


def repo_files():
    for here, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            p = Path(here, name)
            rel = p.relative_to(ROOT).as_posix()
            if rel.startswith("docs/adr/") or rel in EXEMPT or p.suffix.lower() not in TEXT:
                continue
            yield rel, p


def test_no_file_names_a_retired_spec_as_a_live_one():
    hits = []
    for rel, p in repo_files():
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        hits += [f"{rel}: {d}" for d in DEAD if d in text]
    assert not hits, "\n".join(hits)


def test_the_three_loop_workflows_point_at_the_notes_that_replaced_the_spec():
    for name in ("march.yml", "pr-flow.yml", "pr-resolve.yml"):
        text = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
        assert "plan/bearings.md" in text and ".github/CLOUD_LOOP.md" in text, name


def test_run_backtest_no_longer_prints_a_tbd_owner_placeholder():
    text = (ROOT / "scripts" / "run_backtest.py").read_text(encoding="utf-8")
    assert "TBD-owner" not in text
    assert re.search(r"config/tax\.yaml", text) and "14.6" in text
