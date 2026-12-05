"""Keeps the daily-loop skill honest (plan/08, chunks 08.3 and 08.5, acceptance A4 and A7; plan/16, chunks
16.1 to 16.3): the text the loop follows must name the decision script, the scorecard and its rules, the luck panel,
what its months figure means and the "not evidence" label, and still carry every hard limit.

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


# ---- 15.4: the baselines, beside the candidates (plan/15, acceptance A3) ------------------------

def test_scorecard_step_says_what_the_baselines_section_holds():
    text = step("scorecard")[1]
    assert re.search(r"`baselines` section[^.]*each baseline[^.]*`ahead`[^.]*true, false or null", text)
    assert "`note`" in text and "never a beat" in text


def test_log_page_marks_each_baseline_and_says_ahead_behind_or_not_known():
    text = step("log")[1]
    assert re.search(r"forward table \([^)]*each baseline of the scorecard's `baselines` section beside them, "
                     r"marked \"baseline\"[^)]*ahead, behind or not known", text)


def test_dashboard_marks_each_baseline_beside_the_candidates_and_says_ahead_behind_or_not_known():
    text = step("Dashboard")[1]
    m = re.search(r"each baseline[^.]*marked \"baseline\"[^.]*beside the candidates[^.]*"
                  r"ahead so far[^.]*behind so far[^.]*not known[^.]*\.", text)
    assert m, "no sentence on the baselines"
    assert "`ahead`" in m.group(0) and "never as behind" in m.group(0)
    assert re.search(r"Never call a rule a beat of a baseline", text)


# ---- 08.5: the luck panel (acceptance A7; see also tests/test_luck_panel.py) -------------------

def test_scorecard_command_passes_the_backtest_file_and_says_where_it_comes_from():
    text = step("scorecard")[1]
    assert "--backtest" in text and "results/grid-" in text and "scripts/run_grid.py" in text
    assert "2024-12-02" in text and "never hand-write" in text.lower()
    assert "luck.sentence" in text and "not evidence" in text


def test_luck_panel_counts_todays_line_and_goes_in_the_log():
    text = step("log")[1]
    assert "luck.rules_tried" in text and "once more" in text
    assert re.search(r"log/YYYY-MM-DD\.md[^.]*luck sentence", text)
    assert "luck sentence" in step("Report")[1]


def test_dashboard_shows_the_luck_panel_beside_every_result():
    text = step("Dashboard")[1]
    assert "luck panel beside every result" in text
    for word in ("`luck.sentence`", "forward days", "rules tried", "gap_per_year", "never as zero"):
        assert word in text, word


# ---- 11.4: a rule of a new strategy type is counted (plan/11, acceptance A3) -------------------

def test_a_rule_of_a_type_never_used_before_counts_as_a_new_rule_tried():
    text = step("log")[1]
    assert re.search(r"rule of a strategy type never used before counts in `--new-rules-tried`", text)
    assert "engine/paper_rules.py" in text and "never left out of the count" in text


# ---- 16.1: the months figure is for a 9 in 10 chance, and the floor is never shown as the wait ----

def test_scorecard_step_says_the_months_are_for_a_9_in_10_chance():
    text = step("scorecard")[1]
    assert re.search(r"how many more months[^.]*for a 9 in 10 chance[^.]*luck is[^.]*unlikely explanation", text)
    assert "`luck.months_needed`" in text and "`luck.months_needed_floor`" in text
    assert "before luck is an unlikely explanation" not in text          # the wording from before 16.1 is gone


def test_dashboard_never_shows_the_floor_as_the_wait():
    text = step("Dashboard")[1]
    assert "for a 9 in 10 chance" in text
    assert "`luck.months_needed`" in text and "`luck.months_needed_floor`" in text
    assert re.search(r"`luck\.months_needed_floor`[^.]*at the very least[^.]*never[^.]*as the wait", text)


def test_dashboard_labels_every_backtest_number_not_evidence():
    text = step("Dashboard")[1]
    assert re.search(r"every backtest number.{0,80}not evidence: only forward days count", text)


def test_dashboard_shows_the_benchmark_note_and_never_claims_a_beat_it_cannot():
    text = step("Dashboard")[1]
    assert "`forward.benchmark_note`" in text
    assert re.search(r"Never call a rule a beat of SPY while `beat_benchmark` is null", text)
    assert "no beat is claimed" in text


# ---- 16.2: under 60 forward days a passed luck test is not a verdict --------------------------------

def test_scorecard_step_says_a_passed_test_under_sixty_days_gives_no_verdict():
    text = step("scorecard")[1]
    assert re.search(r"Under 60 forward days[^.]*passes the test[^.]*`luck\.verdict` is null[^.]*not trusted yet",
                     text)


def test_dashboard_claims_no_beat_on_a_null_verdict():
    text = step("Dashboard")[1]
    assert re.search(r"`luck\.verdict` is not `luck is an unlikely explanation`[^.]*null[^.]*under 60 forward days",
                     text)


# ---- 16.3: on a day the rule changes, the panel is about the new rule ------------------------------

def test_log_step_says_the_panel_is_about_the_new_rule_on_a_change_day():
    text = step("log")[1]
    assert re.search(r"on a day you changed the rule[^.]*about the new rule[^.]*`luck\.rule_note`", text)
    assert "no curve" in text
    assert "that is the replaced rule, so say so" not in FLAT            # the wording from before 16.3 is gone


def test_log_step_says_the_second_run_takes_the_new_rules_backtest_file():
    text = step("log")[1]
    assert re.search(r"`--backtest` file is the new rule's when one exists", text)
