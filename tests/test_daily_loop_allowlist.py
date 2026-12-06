"""Plan/17, chunk 17.1, acceptance A1: every script the daily-loop skill runs is covered by the unattended
allow-list in `.claude/settings.json`, so a scheduled run with no person to approve a prompt is not stopped.

Reads two tracked files and never edits either. A gap is for the owner to close in `.claude/settings.json`.
"""
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SKILL = (ROOT / ".claude" / "skills" / "daily-loop" / "SKILL.md").read_text(encoding="utf-8")
ALLOW = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))["permissions"]["allow"]


def allowed(command, allow=None):
    """True when a `Bash(prefix:*)` or exact `Bash(command)` entry covers the command (prefix, on a word edge)."""
    for entry in ALLOW if allow is None else allow:
        m = re.fullmatch(r"Bash\((.*)\)", entry)
        if not m:
            continue
        rule = m.group(1)
        if rule.endswith(":*"):
            prefix = rule[:-2]
            if command == prefix or command.startswith(prefix + " ") or command.startswith(prefix) and prefix.endswith("/"):
                return True
        elif command == rule:
            return True
    return False


def skill_scripts():
    """The `scripts/*.py` files the skill runs through `PY`, in first-use order."""
    found = []
    for name in re.findall(r"PY (scripts/[\w./-]+\.py)", SKILL):
        if name not in found:
            found.append(name)
    return found


def py_forms():
    """The two meanings of `PY` the skill gives: `python`, and the owner's PC form."""
    m = re.search(r"`PY` below is `([^`]+)` where .*? it is `([^`]+)`", SKILL)
    assert m, "the skill no longer says what PY is"
    return {"python": m.group(1), "owner's PC": m.group(2)}


def uncovered(form):
    return [s for s in skill_scripts() if not allowed(f"{form} {s}")]


def test_the_skill_names_scripts_and_both_py_forms():
    assert {"scripts/loop_scorecard.py", "scripts/loop_decision.py", "scripts/sim_gap.py", "scripts/ai_decision.py",
            "scripts/loop_idea.py"} <= set(skill_scripts())
    assert set(py_forms()) == {"python", "owner's PC"}


def test_the_matcher_names_a_script_the_list_lacks():
    only_git = ["Bash(git fetch:*)", "Bash(python scripts/:*)"]
    assert allowed("python scripts/sim_gap.py --ledger x", only_git)
    assert not allowed("python3 scripts/sim_gap.py", only_git)
    assert not allowed("uv run --no-project python scripts/sim_gap.py", only_git)
    assert allowed("git fetch origin paper-config", only_git)


def test_scripts_run_with_plain_python_are_allowed():
    gaps = uncovered(py_forms()["python"])
    assert not gaps, f"the unattended allow-list does not cover: {', '.join(gaps)}"


@pytest.mark.xfail(
    strict=True,
    reason="[needs-user-call] on the owner's PC `PY` is the uv form, and `.claude/settings.json` allows only "
           "`python scripts/` and `python3 scripts/`: every script of the skill would stop for approval. "
           "The owner adds `Bash(uv run --no-project --with-requirements requirements.txt python scripts/:*)`. "
           "Remove this marker once it is added.",
)
def test_scripts_run_with_the_owners_pc_form_are_allowed():
    gaps = uncovered(py_forms()["owner's PC"])
    assert not gaps, f"the unattended allow-list does not cover: {', '.join(gaps)}"
