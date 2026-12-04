"""Keeps the daily-loop skill honest (plan/08, chunk 08.3, acceptance A4): the text the loop follows
must name the decision script, the scorecard and its rules, and still carry every hard limit.

Reads one tracked file. It checks words, not behaviour: the loop itself is run by an agent.
"""
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
SKILL = (ROOT / ".claude" / "skills" / "daily-loop" / "SKILL.md").read_text(encoding="utf-8")
FLAT = " ".join(SKILL.split())


def section(title):
    m = re.search(rf"^## {re.escape(title)}.*?$(.*?)(?=^## |\Z)", SKILL, re.M | re.S)
    assert m, f"no section {title!r}"
    return " ".join(m.group(1).split())


def step(word):
    """The numbered step whose bold title holds `word`, and its number."""
    for m in re.finditer(r"^(\d+)\. \*\*(.*?)\*\*(.*?)(?=^\d+\. \*\*|\Z)", SKILL, re.M | re.S):
        if word.lower() in m.group(2).lower():
            return int(m.group(1)), " ".join(m.group(3).split())
    raise AssertionError(f"no step titled {word!r}")


def test_front_matter_is_valid():
    assert SKILL.startswith("---\n")
    meta = yaml.safe_load(SKILL.split("---\n")[1])
    assert meta["name"] == "daily-loop" and "ADR-0030" in meta["description"]


def test_hard_limits_are_all_still_there():
    limits = section("Hard limits")
    for text in ("Paper only", "Never place, cancel or modify orders", "Never touch live trading or money",
                 "sealed holdout, 2024-12-03 to 2026-12-02", "Never edit `config/limits.yaml`",
                 "Never commit keys or account numbers", "Push only to the `paper-config` branch",
                 "Never to `main`", "Never touch ANT"):
        assert text in limits, text


def test_scorecard_is_read_before_deciding():
    n, text = step("scorecard")
    assert n < step("Decide")[0]
    assert "scripts/loop_scorecard.py" in text and "log/decisions.jsonl" in text
    assert "exit code" in text.lower() and "no scorecard today" in text
    assert re.search(r"never (read|reuse|use) an (old|older)", text.lower())


def test_scorecard_is_information_not_a_gate():
    assert "information, not a gate" in FLAT and "ADR-0030" in FLAT
    assert "too_few_days" in step("Decide")[1]


def test_replaced_rule_stays_a_candidate():
    text = step("Decide")[1]
    assert "candidates.yaml" in text and "replaced" in text and "not tracked" in text


def test_decision_line_is_written_by_the_script_never_by_hand():
    n, text = step("log")
    assert n > step("Decide")[0]
    assert "scripts/loop_decision.py" in text and "log/decisions.jsonl" in text
    assert "by hand" in text and "already logged" in text and "line number" in text
    for flag in ("--log", "--date", "--before", "--after", "--reason", "--new-rules-tried", "--first-count 154"):
        assert flag in text, flag
    assert re.search(r"commit[^.]*log/", text)


def test_skill_uses_only_flags_the_scripts_have():
    import loop_decision
    import loop_scorecard
    for mod, name in ((loop_decision, "loop_decision.py"), (loop_scorecard, "loop_scorecard.py")):
        src = Path(mod.__file__).read_text(encoding="utf-8")
        cmd = re.search(rf"`[^`]*scripts/{re.escape(name)}([^`]*)`", SKILL)
        assert cmd, name
        for flag in re.findall(r"--[a-z-]+", cmd.group(1)):
            assert f'"{flag}"' in src, f"{name} has no {flag}"


def test_dashboard_shows_the_scorecard():
    text = step("Dashboard")[1]
    for word in ("scorecard", "not tracked", "not scored yet", "too_few_days", "noise", "SPY"):
        assert word in text, word
