"""Plan 38, chunk 38.7 (A10, A11): the weekly-review skill names every command it may run, says what it never does,
caps the suggestions and gives each one its fields. Words, not behaviour: the session itself is run by an agent."""
import re
import shlex
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_weekly_dashboard as builder  # noqa: E402
import weekly_review as weekly  # noqa: E402

SKILL = (ROOT / ".claude" / "skills" / "weekly-review" / "SKILL.md").read_text(encoding="utf-8")
FLAT = " ".join(SKILL.split())
ALLOWED = {"weekly_review.py", "build_weekly_dashboard.py"}
FORBIDDEN = [r"mcp__", r"place_\w+_order", r"close_position", r"cancel_order", r"cancel_all_orders", r"robinhood",
             r"_order\.py", r"_flatten\.py", r"limits\.yaml", r"update_trigger", r"create_trigger", r"--no-verify",
             r"auto_merge", r"CLAUDE_SKILL_DIR"]


def section(title):
    m = re.search(rf"^## {re.escape(title)}\s*$(.*?)(?=^## |\Z)", SKILL, re.M | re.S)
    assert m, f"no section {title!r}"
    return m.group(1)


def commands():
    return [shlex.split(s.strip()) for s in SKILL.splitlines() if s.strip().startswith("python3 ")]


def test_front_matter():
    assert SKILL.startswith("---\n")
    meta = yaml.safe_load(SKILL.split("---\n")[1])
    assert meta["name"] == "weekly-review"
    assert "38" in meta["description"] and "ADR-0059" in meta["description"]


def test_every_script_it_names_is_one_of_the_two_and_exists():
    named = set(re.findall(r"scripts/([\w/]+\.py)", SKILL))
    assert named == ALLOWED
    for n in named:
        assert (ROOT / "scripts" / n).is_file()
    assert {Path(c[1]).name for c in commands()} == ALLOWED
    assert "These are the only commands the session runs" in FLAT


def test_each_command_uses_only_options_its_script_has():
    seen = 0
    for c in commands():
        mod = weekly if Path(c[1]).name == "weekly_review.py" else builder
        text = Path(mod.__file__).read_text(encoding="utf-8")
        for opt in [t for t in c[2:] if t.startswith("--")]:
            assert f'"{opt}"' in text, f"{c[1]} has no option {opt}"
            seen += 1
    assert seen >= 6


@pytest.mark.parametrize("line", [
    "This session sends no order, cancels none and moves no money.",
    "It changes no rule, limit, config, skill or scheduled task.",
    "A suggestion is text.",
    "It opens no plot and edits nothing under `plan/`.",
    "It never reads or scores the sealed holdout, 2024-12-03 to 2026-12-02.",
    "Never a ledger, never a record branch.",
    "Never `main`. It never merges.",
    "No keys or account numbers in a file, a log or the chat.",
    "A week of paper results is not evidence of an edge (ADR-0037).",
])
def test_the_hard_limits_are_pinned(line):
    assert line in section("Hard limits (never change)")


@pytest.mark.parametrize("pat", FORBIDDEN)
def test_it_names_no_order_path_no_task_tool_and_no_limit_file(pat):
    assert not re.search(pat, SKILL, re.I), pat


def test_the_suggestions_are_capped_and_each_has_its_fields():
    assert "**Suggestions: at most 5.**" in SKILL
    assert builder.MAX_SUGGESTIONS == 5
    step = re.search(r"\*\*Suggestions: at most 5\.\*\*(.*)", SKILL).group(1)
    for field in ("`kind`", "`what`", "`source`", "`confidence`", "`needs`"):
        assert field in step
    for kind in builder.KINDS:
        assert f"`{kind}`" in step
    assert "0 to 100" in step
    assert "always `needs` an owner's decision" in step


def test_the_note_lists_the_fields_and_last_weeks_suggestions():
    note = re.search(r"\*\*The note\.\*\*(.*)", SKILL).group(1)
    assert "kind, what, source, confidence, needs" in note
    assert "last week's suggestions with what became of each" in note
    assert "not evidence of an edge (ADR-0037)" in note
    assert "Only what the repository shows" in FLAT


def test_a_missing_record_is_never_filled_in():
    assert "never fill it in" in FLAT and "never guess the figure" in FLAT
    assert "fix the retro's text, never the weekly file" in FLAT


def test_it_lands_by_one_pull_request_from_its_own_branch():
    assert "weekly/YYYY-Www" in SKILL and "open one pull request" in FLAT and "Do not merge it." in FLAT
    assert not re.search(r"git push[^\n]*\bmain\b", SKILL)


def test_the_skill_says_four_tracks_and_names_each_one_and_the_absent_ones():
    """Plan 38, the options chunk: the options pot is the fourth track; nothing in the skill says three."""
    meta = yaml.safe_load(SKILL.split("---\n")[1])
    assert "four tracks" in meta["description"] and "three" not in meta["description"].lower()
    assert "three tracks" not in FLAT.lower() and "3 tracks" not in FLAT.lower()
    assert weekly.TRACKS == ("buy_hold", "stock_daytrader", "crypto_trader", "options_trader")
    for name in weekly.TRACKS:
        assert f"`{name}`" in SKILL
    assert "`combined.tracks_absent`" in SKILL and "which of the four are absent" in FLAT
    assert "one line for each of the four tracks" in FLAT
    assert "never writes to that pot's ledger, branch or results" in FLAT
