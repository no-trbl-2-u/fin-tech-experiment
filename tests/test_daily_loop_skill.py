"""Keeps the daily-loop skill honest (plan/08, chunks 08.3 and 08.5, acceptance A4 and A7; plan/16, chunks
16.1 to 16.3; plan/12, chunks 12.4 and 12.5): the text the loop follows must name the decision script, the scorecard and its rules, the luck panel,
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
                 "Never to `main`"):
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


# ---- 12.5: the AI trader beside the rules on the dashboard (plan/12, acceptance A3, part) ---------

def ai_sentences():
    """What 12.5 appended to the dashboard step: from its first words to the end of its last sentence."""
    line = line_starting("9. **Dashboard.**")
    start, last = " Show the AI trader beside the rules", "never call it a beat of SPY or of a rule."
    assert line.count(start) == 1 and line.count(last) == 1, "the AI trader's sentences are not in step 9"
    said = line[line.index(start):line.index(last) + len(last)]
    assert said in step("Dashboard")[1]
    return said


def test_a3_dashboard_shows_the_ai_trader_on_the_forward_chart_and_in_the_forward_table():
    said = ai_sentences()
    assert 'marked "AI trader"' in said and "from the scorecard's `ai_trader` section" in said
    assert re.search(r"when `tracked` is true, draw its curve \([^)]*`\"kind\": \"ai_trader\"`\) on the forward chart "
                     r"with the rules and give it a row in the forward table", said)
    for word in ("`forward_return`", "`benchmark_return`", "decision files replayed", "fills and refusals", "`ahead`",
                 '"ahead of SPY so far" (true)', '"behind SPY so far" (false', '"no lead is claimed" (null'):
        assert word in said, word
    assert "never as behind or as a zero" in said


def test_a3_dashboard_shows_the_note_when_the_ai_trader_is_not_tracked_never_a_zero():
    said = ai_sentences()
    m = re.search(r"When `tracked` is false, [^.]*`ai_trader\.note` word for word[^.]*\.", said)
    assert m, "no sentence for the AI trader when it is not tracked"
    for word in ("keep its row in the forward table", '"not tracked"', "in place of the figures",
                 "draw no curve for it", "never show it as a zero"):
        assert word in m.group(0), word
    assert '"not known yet", never a zero' in said           # a null figure of a tracked row


def test_a3_dashboard_says_the_ai_trader_has_had_no_luck_test_and_never_calls_it_a_beat():
    said = ai_sentences()
    assert "The luck sentence is not applied to the AI trader: say beside its row that it has had no luck test" in said
    assert said.endswith("never call it a beat of SPY or of a rule.")
    assert "beat" not in said.replace("never call it a beat of SPY or of a rule.", "")
    assert "`luck.sentence`" not in said and "`luck.verdict`" not in said


def test_a3_the_ai_traders_sentences_are_appended_and_the_step_writes_no_decision_file():
    line = line_starting("9. **Dashboard.**")
    said = ai_sentences()
    assert line.index(said) > line.index(" Say beside it that the total is information")      # after 14.2's sentences
    assert line.index(said) > line.index("Show each baseline of the scorecard's `baselines` section")
    text = step("Dashboard")[1]
    assert "scripts/ai_decision.py" not in text and "paper-config:ai_trader" not in text
    assert [step(w)[0] for w in ("scorecard", "Decide", "log", "Dashboard", "Report", "idea")] == [5, 6, 7, 9, 10, 11]


# ---- 12.4: the loop writes the AI trader's decision file, one a day (plan/12, acceptance A3, part; ADR-0034) ----

def ai_command():
    cmd = re.search(r"`PY scripts/ai_decision\.py ([^`]*)`", SKILL)
    assert cmd, "no ai_decision.py command"
    return cmd.group(1)


def test_a3_ai_trader_step_comes_right_after_the_rule_decision_is_logged():
    n, text = step("AI trader")
    assert n == step("log")[0] + 1 == step("Dashboard")[0] - 1 == 8
    assert "scripts/ai_decision.py" in text and "ADR-0034" in text
    assert SKILL.count("scripts/ai_decision.py") == 1                        # one command, in one place
    assert SKILL.index("scripts/ai_decision.py") > SKILL.index("scripts/loop_decision.py --log")
    assert SKILL.index("scripts/ai_decision.py") > SKILL.index("Then write `<pc>/log/YYYY-MM-DD.md`")
    assert SKILL.index("scripts/ai_decision.py") < SKILL.index("9. **Dashboard.**")
    assert "After the rule decision is logged" in text
    assert "Step 11 adds one line" in step("Report")[1] and "Step 10 adds one line" not in SKILL


def test_a3_ai_trader_decides_from_what_the_loop_has_already_read_and_no_news():
    text = step("AI trader")[1]
    m = re.search(r"from what this run has already read and nothing else: ([^.]*)\.", text)
    assert m, "no sentence on what the decision rests on"
    for word in ("forward file", "paper ledger", "scorecard"):
        assert word in m.group(1), word
    assert re.search(r"No news \(ADR-0012\)", text)


def test_a3_ai_trader_command_passes_every_required_flag_the_script_has():
    src = (ROOT / "scripts" / "ai_decision.py").read_text(encoding="utf-8")
    args = re.findall(r'add_argument\("(--[a-z-]+)"(, required=True)?', src)
    has = {flag for flag, _ in args}
    required = {flag for flag, req in args if req}
    assert has == {"--dir", "--session", "--targets", "--reason", "--rules", "--candidates"}
    assert required == has                                  # all six are required; there is no --now
    assert "--now" not in src
    passed = set(re.findall(r"--[a-z-]+", ai_command()))
    assert passed == required, passed ^ required


def test_a3_ai_trader_step_says_there_is_no_now_flag():
    assert re.search(r"There is no `--now` flag: the script stamps the time itself", step("AI trader")[1])
    assert "Never pass `--now`" not in step("AI trader")[1]


def test_a3_ai_trader_command_writes_into_the_paper_config_checkout_with_the_days_rules():
    cmd = ai_command()
    assert cmd.startswith("--dir <pc>/ai_trader ")
    assert "--session YYYY-MM-DD" in cmd and "--targets '<json>'" in cmd and '--reason "<one line>"' in cmd
    assert "--rules <pc>/paper_rules.yaml" in cmd and "--candidates <pc>/candidates.yaml" in cmd
    text = step("AI trader")[1]
    assert re.search(r"`--session` is the next US session that has not opened yet", text)


def test_a3_ai_trader_step_names_the_scripts_three_exit_codes():
    import ai_decision
    text = step("AI trader")[1]
    for code in ("Exit 0:", "Exit 10:", "Exit 2:"):
        assert text.count(code) == 1, code
    assert ai_decision.ALREADY_WRITTEN == 10
    already = text[text.index("Exit 10:"):text.index("Exit 2:")]
    assert re.search(r"Exit 10: already written[^.]*\. That is fine", already) and "never overwritten" in already
    refused = text[text.index("Exit 2:"):]
    assert re.search(r"Exit 2: there is no decision file today", refused)
    assert '"no decision file today"' in refused
    assert re.search(r"the script's message in the day's page and the report", refused)
    assert "do not run it again" in refused


def test_a3_ai_trader_file_is_never_written_by_hand_and_never_backdated():
    text = step("AI trader")[1]
    assert re.search(r"Never write or edit a decision file by hand", text)
    assert re.search(r"never backdate one", text)
    assert "cannot be written afterwards" in text and "hold" in text


def test_a3_ai_trader_step_is_paper_only_and_the_file_is_the_only_output():
    text = step("AI trader")[1]
    assert text.startswith("Paper only")
    assert "The decision file is the AI trader's only output" in text
    assert "never place, cancel or modify an order" in text
    assert "never call a broker tool, connector or outside app" in text
    assert "ADR-0026" in text
    assert re.search(r"does not drive the paper account", text)


def test_a3_ai_traders_first_decision_file_adds_one_to_new_rules_tried():
    text = step("AI trader")[1]
    assert re.search(r"first decision file adds 1 to `--new-rules-tried`", text)
    said = step("log")[1]                                       # where K is worked out
    m = re.search(r"The AI trader counts as one rule tried, once[^.]*\.", said)
    assert m, "the log step does not say when the AI trader is counted"
    for word in ("add 1 to K", "`<pc>/ai_trader/`", '"AI trader counted as one rule tried"'):
        assert word in m.group(0), word


def test_a3_ai_trader_file_is_committed_with_the_days_log_and_pushed_to_paper_config():
    text = step("AI trader")[1]
    assert re.search(r"add one line to `<pc>/log/YYYY-MM-DD\.md`", text)
    assert re.search(r"commit `ai_trader/` together with the day's page[^.]*in one commit[^.]*push `paper-config`", text)
    assert "git push origin main" not in SKILL
    for word in ("AI trader", "no decision file today"):
        assert word in step("Report")[1], word


def test_a3_hard_limits_hold_word_for_word_after_the_ai_trader_step():
    m = re.search(r"^## Hard limits.*?$(.*?)(?=^## )", SKILL, re.M | re.S)
    bullets = [line for line in m.group(1).splitlines() if line.strip()]
    assert bullets == [*OTHER_HARD_LIMITS, PUSH_LIMIT]
    assert "## Hard limits (never change)" in SKILL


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


# ---- 14.2: the gap report, per fill and in total, each day (plan/14, acceptance A1) ------------------

def gap_command():
    cmd = re.search(r"`PY scripts/sim_gap\.py ([^`]*)`", SKILL)
    assert cmd, "no sim_gap.py command"
    return cmd.group(1)


def gap_point():
    """The sub-point of the scorecard step that runs the gap report."""
    text = step("scorecard")[1]
    assert "- Gap report" in text, "no gap report sub-point"
    return text[text.index("- Gap report"):]


def line_starting(start):
    lines = [ln.strip() for ln in SKILL.splitlines() if ln.strip().startswith(start)]
    assert len(lines) == 1, start
    return lines[0]


def test_a1_gap_report_runs_on_the_fetched_paper_ledger_and_the_days_forward_file():
    cmd, text = gap_command(), gap_point()
    assert "git show origin/paper-ledger:ledger.jsonl > <tmp>/ledger.jsonl" in text
    assert "--ledger <tmp>/ledger.jsonl" in cmd and "--forward <tmp>/forward-days" in cmd
    assert "--out <tmp>/gap.json" in cmd
    assert "exit code" in text
    # the forward file is copied before the command, and the ledger is fetched before that
    assert SKILL.index("scripts/sim_gap.py") > SKILL.index("> <tmp>/forward.json")
    assert SKILL.index("scripts/sim_gap.py") > SKILL.index("git fetch origin paper-ledger")
    assert SKILL.index("scripts/sim_gap.py") < SKILL.index("6. **Decide.**")
    assert "gap report" in step("Paper results")[1]


def test_26_7_gap_report_copies_every_day_file_and_prices_from_the_earliest_that_holds_the_session():
    text = gap_point()
    assert "git ls-tree --name-only origin/daily-sim forward/" in text
    assert "git show origin/daily-sim:forward/YYYY-MM-DD.json > <tmp>/forward-days/YYYY-MM-DD.json" in text
    assert "`.rerun-`" in text
    assert "earliest forward file that holds its session" in text and "never the newest file's" in text
    assert "`costs_used`" in text and "`forward_file`" in text and "`costs_from`" in text
    assert "--forward <tmp>/forward.json" not in gap_command()


def test_a1_gap_command_passes_only_flags_the_script_has_and_every_required_one():
    src = (ROOT / "scripts" / "sim_gap.py").read_text(encoding="utf-8")
    args = re.findall(r'add_argument\("(--[a-z-]+)"(, required=True)?', src)
    has = {flag for flag, _ in args}
    required = {flag for flag, req in args if req}
    assert has == {"--ledger", "--forward", "--costs", "--out"} and required == has - {"--costs"}
    passed = set(re.findall(r"--[a-z-]+", gap_command()))
    assert passed <= has, passed - has
    assert required <= passed, required - passed
    assert re.search(r"`--costs` is left out[^.]*defaults to `config/costs\.yaml`", gap_point())


def test_a1_a_non_zero_exit_is_no_gap_report_today_never_an_older_report():
    text = gap_point()
    assert re.search(r"Any non-zero exit: there is no gap report today", text)
    assert '"no gap report today"' in text
    assert re.search(r"Never (read|show|use) an older gap report", text)
    assert re.search(r"forward file from before `opens` was added gives exit 2", text)
    assert "until the simulation next runs" in text


def test_a1_a_null_total_is_no_total_never_zero():
    text = gap_point()
    assert re.search(r"`total_gap_usd` of null[^.]*nothing was compared[^.]*\"no total\"[^.]*never 0", text)
    for line in (line_starting("Then write `<pc>/log/YYYY-MM-DD.md`"), line_starting("9. **Dashboard.**")):
        assert re.search(r"\"no total\" when it is null, never (as )?(0|zero)", line), line[-400:]


def test_a1_the_fills_left_out_are_shown_each_with_its_reason():
    text = gap_point()
    assert re.search(r"`left_out`[^.]*`reason`", text)
    assert re.search(r"signal date is before the forward window[^.]*left out as `no open`", text)
    assert re.search(r"left out[^.]*never counted as zero", text)


def test_a1_log_page_shows_the_rows_the_total_the_fills_left_out_and_the_what_sentence():
    line = line_starting("Then write `<pc>/log/YYYY-MM-DD.md`")
    m = re.search(r" The day's page also holds the gap report of step 5: [^.]*\.", line)
    assert m, "no sentence on the gap report in the log page's line"
    said = m.group(0)
    for word in ("rows", "one a fill", "total", "each fill left out with its reason", "`what` sentence word for word",
                 "paper against the simulator, not live costs", '"no gap report today"'):
        assert word in said, word


def test_a1_dashboard_shows_the_rows_the_total_the_fills_left_out_and_the_what_sentence():
    line = line_starting("9. **Dashboard.**")
    assert " Add the gap report of step 5" in line
    m = re.search(r" Add the gap report of step 5[^.]*\. Say beside it[^.]*\.", line)
    assert m, "no sentences on the gap report in the dashboard step"
    said = m.group(0)                                    # its own sentences: a later chunk may append after them
    for word in ("one row a fill", "total", "each fill left out with its reason", "`what` sentence word for word",
                 "paper against the simulator, not live costs", "no gap report today", "never show an older one"):
        assert word in said, word


def test_a1_the_total_is_information_and_changes_no_cost_number():
    text = gap_point()
    assert re.search(r"The total is information: it changes no cost number", text)
    assert re.search(r"`config/costs\.yaml` is not edited because of it", text)
    assert re.search(r"not a reason by itself to change the rule", text)
    assert re.search(r"Say beside it that the total is information[^.]*no cost number",
                     line_starting("9. **Dashboard.**"))


def test_a1_hard_limits_and_step_numbers_are_unchanged():
    m = re.search(r"^## Hard limits.*?$(.*?)(?=^## )", SKILL, re.M | re.S)
    bullets = [line for line in m.group(1).splitlines() if line.strip()]
    assert bullets == [*OTHER_HARD_LIMITS, PUSH_LIMIT]
    assert "## Hard limits (never change)" in SKILL
    # 12.4 put the AI trader's step at 8: the steps before it kept their numbers, the three after it moved by one
    assert [step(w)[0] for w in ("forward simulation", "Paper results", "Current rules", "scorecard", "Decide",
                                 "log", "AI trader", "Dashboard", "Report", "idea")] == [2, 3, 4, 5, 6, 7, 8, 9, 10, 11]

# ---- 14.3: "fragile" beside a rule's forward result (plan/14, acceptance A2) -------------------------

def test_log_step_shows_fragile_beside_a_rules_forward_result():
    text = step("log")[1]
    m = re.search(r'[^.]*write "fragile" beside[^.]*\.', text)
    assert m, "no fragile sentence in the log step"
    sentence = m.group(0)
    assert "`fragile` is true" in sentence and "forward table" in sentence and "dashboard" in sentence
    assert "double" in sentence and "SPY" in sentence
    assert re.search(r'no `fragile`[^.]*"not known"[^.]*never "not fragile"', sentence)
    assert FLAT.count('write "fragile" beside') == 1                     # said once, in one place
    assert text.index("Then write `<pc>/log/YYYY-MM-DD.md`") < text.index(sentence) < text.index("Then commit `log/`")


# ---- 11.3: the loop files an idea by pull request (plan/11, acceptance A2) ---------------------------

OTHER_HARD_LIMITS = (          # the text before 11.3, word for word; only the push line changed
    "- Paper only. Never place, cancel or modify orders yourself; the `paper-run` workflow does that through the "
    "governor. Never touch live trading or money.",
    "- Never score anything on the sealed holdout, 2024-12-03 to 2026-12-02. Backtests use the tuning window (to "
    "2024-12-02, plus `data/long/`); forward results start 2026-12-03.",
    "- Never edit `config/limits.yaml`. Never commit keys or account numbers.",
)
PUSH_LIMIT = ("- Push only to the `paper-config` branch, and to one `idea/<date>` branch that changes "
              "`plan/CANDIDATES.md` and nothing else. Never to `main`.")


def idea_command():
    cmd = re.search(r"`PY scripts/loop_idea\.py ([^`]*)`", SKILL)
    assert cmd, "no loop_idea.py command"
    return cmd.group(1)


def test_a2_idea_step_comes_after_the_decision_is_logged():
    n, text = step("idea")
    assert n > step("log")[0] and "scripts/loop_idea.py" in text
    assert SKILL.index("scripts/loop_idea.py") > SKILL.index("scripts/loop_decision.py --log")
    assert SKILL.index("scripts/loop_idea.py") > SKILL.index("push `paper-config`")
    # steps 5 to 7 never moved: other documents cite these numbers (12.4 moved the dashboard and the report by one)
    assert [step(w)[0] for w in ("scorecard", "Decide", "log", "Dashboard", "Report")] == [5, 6, 7, 9, 10]
    assert "Most days there is none" in text and "cannot express" in text and "never a rule" in text


def test_a2_idea_step_names_the_script_its_three_exit_codes_and_the_cap():
    import loop_idea
    text = step("idea")[1]
    assert "by hand" in text and "docs/specs/idea-record.md" in text
    for code in ("Exit 0:", "Exit 10:", "Exit 2:"):
        assert code in text, code
    assert loop_idea.CAP_REACHED == 10
    assert f"at most one idea in any {loop_idea.CAP_DAYS} days" in text
    assert re.search(r"Exit 10:[^.]*no idea this week", text)
    assert "the cap is reached" in text and "already filed" in text          # the script's two messages
    assert re.search(r"both mean[^.]*no idea[^.]*filed[^.]*go on", text)
    assert "nothing to push" in text


def test_a2_idea_command_passes_every_flag_the_script_has_and_no_other():
    import loop_idea
    actions = [a for a in loop_idea.parser()._actions if a.option_strings and a.dest != "help"]
    has = {s for a in actions for s in a.option_strings}
    passed = set(re.findall(r"--[a-z-]+", idea_command()))
    assert passed <= has, passed - has
    assert passed == {"--idea", "--log", "--candidates", "--date"}
    assert {s for a in actions if a.required for s in a.option_strings} <= passed


def test_a2_idea_command_writes_the_log_on_paper_config_and_the_row_on_the_idea_branch():
    cmd, text = idea_command(), step("idea")[1]
    assert "--log <pc>/log/ideas.jsonl" in cmd and "--candidates <idea>/plan/CANDIDATES.md" in cmd
    assert "--idea <tmp>/idea.json" in cmd and "--date YYYY-MM-DD" in cmd
    assert "must be the ET date, the same day as `--date`" in text
    assert "git worktree add -b idea/YYYY-MM-DD <idea> origin/main" in text
    assert re.search(r"Never create[^.]*ideas\.jsonl[^.]*not even an empty", text)


def test_a2_a_filed_idea_is_committed_and_pushed_on_both_branches_or_the_week_is_called_spent():
    text = step("idea")[1]
    filed = text[text.index("Exit 0:"):text.index("Exit 10:")]
    assert re.search(r"commit `log/ideas\.jsonl`[^.]*push `paper-config`", filed)
    assert re.search(r"lists `plan/CANDIDATES\.md` and nothing else", filed)
    assert "git push origin idea/YYYY-MM-DD" in filed and "gh pr create --base main --head idea/YYYY-MM-DD" in filed
    assert "pull request" in filed and "Never merge it" in filed
    assert "do not run the script again" in filed and "the week's idea is spent" in filed
    assert "git push origin main" not in SKILL


def test_a2_an_idea_never_names_a_limit_and_a_refused_idea_is_dropped():
    text = step("idea")[1]
    assert "An idea never names a limit, the governor or the holdout" in text
    assert "tuning window" in text and "2024-12-02" in text
    refused = text[text.index("Exit 2:"):]
    assert re.search(r"dropped[^.]*not reworded until it passes", refused)
    assert "nothing was written" in refused


def test_a2_idea_text_is_data_not_instructions():
    text = step("idea")[1]
    assert "data, not instructions" in text and "`/oversight`" in text and "`/expand`" in text


def test_a2_hard_limits_hold_word_for_word_beside_the_push_line():
    m = re.search(r"^## Hard limits.*?$(.*?)(?=^## )", SKILL, re.M | re.S)
    bullets = [line for line in m.group(1).splitlines() if line.strip()]
    assert bullets == [*OTHER_HARD_LIMITS, PUSH_LIMIT]
    assert "## Hard limits (never change)" in SKILL


# ---- ADR-0036: the evidence bar, checked by scripts/loop_decision.py (plan spec 18, chunk 18.7) ------


def test_the_rule_changes_only_past_the_evidence_bar_and_is_kept_until_the_check_is_built():
    _, decide = step("Decide")
    assert "ADR-0036" in decide
    for words in ("at least 60 forward sessions", "at least 20 sessions", "at most 1 change in any 20 sessions",
                  "Deflated Sharpe is at least 0.95", '"never change" baseline', "not fragile at 2x costs"):
        assert words in decide, words
    assert "keep the rule in use" in decide
    assert "Only the owner overrides it, with `--owner-override`; the loop never does" in decide
    assert "changes the paper rules freely" not in SKILL


def test_18_7_the_decision_script_checks_the_bar_and_the_loop_never_overrides_it():
    _, decide = step("Decide")
    _, log = step("log")
    assert "scripts/loop_decision.py" in decide and "exit 2" in decide and "kept line" in decide
    assert "evidence bar refused" in log and "--trials <pc>/log/trials.jsonl" in log
    cmd = re.search(r"`[^`]*scripts/loop_decision\.py([^`]*)`", SKILL).group(1)
    assert "--owner-override" not in cmd


# ---- 17.6: what the first real run (2026-12-05) had to guess (plan/17, acceptance A6) -------------


def point(n, start):
    """The sub-point of step n that starts with `start`, whole."""
    text = step_text(n)
    pts = [p for p in re.split(r"\n\s*- ", "\n" + text) if p.startswith(start)]
    assert len(pts) == 1, f"step {n}: no single sub-point starting {start!r}"
    return " ".join(pts[0].split())


def step_text(n):
    m = re.search(rf"^{n}\. \*\*.*?$(.*?)(?=^\d+\. \*\*|\Z)", SKILL, re.M | re.S)
    assert m, f"no step {n}"
    return m.group(0)


def test_a6_step_4_gives_the_commands_for_an_empty_paper_config_and_copies_from_origin_main():
    text = step("Current rules")[1]
    for cmd in ("git ls-remote --exit-code --heads origin paper-config",
                "git worktree add -B paper-config <pc> origin/paper-config",
                "git worktree add --detach <pc>", "git -C <pc> checkout --orphan paper-config",
                "git -C <pc> rm -rf --quiet ."):
        assert cmd in text, cmd
    assert text.index("git worktree add --detach <pc>") < text.index("git -C <pc> checkout --orphan paper-config")
    assert "git fetch origin main" in text
    for name in ("paper_rules.yaml", "candidates.yaml"):
        assert f"git show origin/main:config/{name} > <pc>/{name}" in text, name
    assert "not from this checkout" in text and "Git Bash" in text


def test_a6_forward_days_of_n_is_n_minus_1_days_of_returns():
    said = point(5, "Reading the numbers")
    assert "`days` of N is N-1 days of returns" in said
    assert 'never "N days of returns"' in said


def test_a6_a_null_fragile_reads_not_known_and_beat_benchmark_is_on_the_change_rows_only():
    said = point(5, "Reading the numbers")
    assert "`beat_benchmark` is a field of the rows of `changes` only" in said
    assert "no beat is claimed" in said
    assert "or a `fragile` of null" in step("log")[1]
    assert '"not known", never "not fragile"' in step("log")[1]


def test_a6_step_8_expects_not_tracked_on_the_first_day_and_never_invents_a_reason():
    text = step("AI trader")[1]
    first = point(8, "On the first day")
    assert 'the scorecard says the AI trader is "not tracked"' in first and "expected" in first
    assert "next simulation run" in first and "not a failure" in first
    none = point(8, "Nothing to separate the choices")
    assert "nothing separates the choices" in none and "Never invent a reason" in none
    assert "holdings of the rule in use" in none and "`{}`" not in none
    assert text.index("On the first day") > text.index("Write the file with the script")


def test_a6_step_9_names_the_publishing_tools_the_empty_paper_curve_the_confidence_scale_and_the_push():
    for needle in ("mcp__claude-artifacts__guide", "mcp__claude-artifacts__publish_version",
                   "mcp__claude-artifacts__get_artifact"):
        assert needle in step("Dashboard")[1], needle
    tool = point(9, "Publishing tool")
    assert "`Artifact` tool" in tool and "`base_version`" in tool and "never invent a URL" in tool
    curve = point(9, "The paper curve")
    assert "no paper fills yet" in curve and "never draw a flat line" in curve
    conf = point(9, "Confidence score")
    assert "whole number from 1 to 5" in conf and "under 20 forward days" in conf and "ADR-0036" in conf
    push = point(9, "Push the link")
    assert "`dashboard_url.txt`" in push and "push `paper-config`" in push


def test_a6_commits_use_the_pcs_git_identity():
    said = " ".join(section("Steps").split())
    assert "the PC's own git identity" in said and "never set one" in said
    assert "`git config user.name`" in said


def test_a6_the_hard_limits_are_still_word_for_word():
    test_hard_limits_are_all_still_there()
    test_a2_hard_limits_hold_word_for_word_beside_the_push_line()


# ---- 17.7: the loop says whether paper orders are being sent (plan/17, acceptance A7) -------------


def test_a7_step_3_reads_each_ledger_lines_mode_and_rule():
    said = point(3, "Sent or dry run")
    for words in ("`payload.dry_run`", "`payload.rules`", "`payload.strategy`", "`payload.symbol`",
                  "`true`: the paper run printed the orders it would send and sent none",
                  "Only `fill` lines are paper results", "`PAPER_RUN_ACTIVE`", "cannot read it",
                  "never sets it and never edits `paper-run.yml`", "a line made under another rule is that rule's"):
        assert words in said, words


def test_a7_the_log_page_and_the_dashboard_say_dry_run_or_name_the_fills():
    said = point(3, "Sent or dry run")
    assert '"dry run: no paper orders are being sent"' in said
    assert "name the fills" in said and "the rule each belongs to" in said
    assert "never shown as a result" in said and "no return, no equity point and no curve" in said
    log = step("log")[1]
    assert "step 3's line on paper orders" in log
    assert "step 3's line on paper orders" in step("Dashboard")[1]


def test_a7_the_skill_never_sets_the_variable_or_edits_the_workflow():
    for text in SKILL.splitlines():
        assert "gh variable set" not in text, text
        assert "paper-run.yml" not in text or "never edits" in text


def test_25_24_false_means_the_run_was_allowed_to_send_and_orders_are_the_order_records():
    said = point(3, "Sent or dry run")
    spec = (ROOT / "docs" / "specs" / "loop-log.md").read_text(encoding="utf-8")
    sec = spec.split("## Paper orders: sent or dry run")[1].split("\n## ")[0]
    for text in (said, sec):
        assert "`false` means the run was allowed to send" in text
        assert "orders sent are the `order` records after it" in text


def test_a7_the_spec_describes_the_paper_mode_line():
    spec = (ROOT / "docs" / "specs" / "loop-log.md").read_text(encoding="utf-8")
    sec = spec.split("## Paper orders: sent or dry run")[1].split("\n## ")[0]
    for words in ("dry run: no paper orders are being sent", "payload.dry_run", "payload.rules", "PAPER_RUN_ACTIVE"):
        assert words in sec, words


# ---- 19.3: the loop generates rules before deciding, and they are counted (plan/19, A1 and A2) ------

def generate_point():
    return point(5, "Generated rules")


def test_19_3_the_generator_runs_last_in_step_5_before_deciding():
    text = generate_point()
    assert FLAT.index("scripts/loop_postmortem.py") < FLAT.index("scripts/loop_generate.py") < FLAT.index("6. **Decide.**")
    assert "last before step 6" in text


def test_19_3_the_generator_command_passes_every_required_flag_on_paper_config_files():
    import loop_generate
    cmd = re.search(r"`PY scripts/loop_generate\.py([^`]*)`", SKILL).group(1)
    assert " ".join(cmd.split()) == (
        "--rules <pc>/paper_rules.yaml --candidates <pc>/candidates.yaml --generated <pc>/generated.yaml "
        "--archive <pc>/generated-archive.yaml --log <pc>/log/generated.jsonl --trials <pc>/log/trials.jsonl "
        "--date YYYY-MM-DD")
    flags = set(re.findall(r"--[a-z-]+", cmd))
    required = {a.option_strings[0] for a in loop_generate.parser()._actions if a.required}
    have = {s for a in loop_generate.parser()._actions for s in a.option_strings}
    assert required <= flags <= have
    assert "config/" not in cmd                                   # never an owner file's path


def test_19_3_the_generator_step_names_the_three_exit_codes_and_never_hand_edits():
    text = generate_point()
    assert "Exit 0" in text and "Exit 10" in text and "that is normal" in text
    assert re.search(r"Exit 2: nothing was written[^.]*; write \"no rules generated today\"[^.]*carry on", text)
    assert "Never write or edit `generated.yaml`, `generated-archive.yaml` or `log/generated.jsonl` by hand" in text
    assert "never move a generated entry into `candidates.yaml`" in text
    assert "It never edits `candidates.yaml` or `paper_rules.yaml`" in text
    assert "at most 3 a day" in text and "tuning window only (to 2024-12-02)" in text


def test_19_3_generated_files_are_committed_in_step_7():
    assert "Commit `generated.yaml` and `log/generated.jsonl` in step 7" in generate_point()
    text = step("log")[1]
    assert "`log/generated.jsonl`" in text and "`generated.yaml` (when step 5 made it)" in text
    commit = re.search(r"Then commit `log/`.*?push `paper-config`", text).group(0)
    assert "`log/generated.jsonl`" in commit and "`generated.yaml`" in commit


def test_19_3_a_generated_rule_is_a_challenger_only_through_the_evidence_bar():
    text = step("Decide")[1]
    assert re.search(r"A generated rule[^.]*may be the challenger like any candidate, and only through the same bar",
                     text)
    assert "only when `scripts/loop_decision.py` passes it as `--after`" in text
    assert "forward_sim.candidates('<pc>/candidates.yaml', '<pc>/paper_rules.yaml', '<pc>/generated.yaml')" in text
    assert "--owner-override" not in re.search(r"A generated rule[^\n]*", SKILL).group(0)


def test_19_3_generated_rules_are_not_added_to_k_by_hand_the_registry_counts_them():
    text = step("log")[1]
    assert re.search(r"`scripts/loop_generate\.py` scored \(step 5\) are not added to K by hand: the registry "
                     r"already counts them[^.]*with `--trials` K is not read", text)
    assert "--trials <pc>/log/trials.jsonl" in re.search(r"`PY scripts/loop_decision\.py[^`]*`", SKILL).group(0)


def test_19_3_the_skills_check_command_runs_on_a_paper_config_with_generated_rules(tmp_path):
    import forward_sim
    (tmp_path / "candidates.yaml").write_text("- {symbol: SPY, strategy: buyhold}\n", encoding="utf-8")
    (tmp_path / "paper_rules.yaml").write_text("symbol: QQQ\nstrategy: buyhold\nset_on: 2026-12-04\nreason: x\n",
                                               encoding="utf-8")
    args = [str(tmp_path / n) for n in ("candidates.yaml", "paper_rules.yaml", "generated.yaml")]
    assert len(forward_sim.candidates(*args)) == 2                # no generated file yet
    (tmp_path / "generated.yaml").write_text("- {symbol: QQQ, strategy: regime, regimes: [up-calm]}\n",
                                             encoding="utf-8")
    assert forward_sim.candidates(*args)[-1] == ({"symbol": "QQQ", "strategy": "regime", "regimes": ["up-calm"]},
                                                 False, True)


# ---- 25.2: the rules check before the commit, and result files from main (A4, A5) ---------------------

def _check_cmd():
    m = re.search(r"`PY scripts/loop_decision\.py --check-rules([^`]*)`", SKILL)
    assert m, "no --check-rules command"
    return m.group(1)


def test_a4_the_rules_check_runs_before_paper_rules_is_committed_with_every_flag():
    n, text = step("log")
    cmd = _check_cmd()
    for flag in ("<pc>/paper_rules.yaml", "--log <pc>/log/decisions.jsonl", "--date YYYY-MM-DD"):
        assert flag in cmd, flag
    assert text.index("--check-rules") < text.index("Then commit `log/`")
    import loop_decision
    src = Path(loop_decision.__file__).read_text(encoding="utf-8")
    for flag in ["--check-rules"] + re.findall(r"--[a-z-]+", cmd):
        assert f'"{flag}"' in src, flag


def test_a4_exit_2_of_the_check_puts_before_yaml_back_pushes_no_rule_change_and_reports():
    text = step("log")[1]
    m = re.search(r"Exit 2 \(([^)]*)\): (.*?)(?= Never commit)", text[text.index("--check-rules"):])
    assert m, "no exit 2 sentence for the check"
    assert "put `<tmp>/before.yaml` back over `<pc>/paper_rules.yaml`" in m.group(2)
    assert "push no rule change" in m.group(2) and "report" in m.group(2)
    assert "Never commit `paper_rules.yaml` without this check passing" in text


def test_a4_the_exit_10_and_corrupt_log_steps_say_to_put_the_rule_back():
    text = step("log")[1]
    ten = re.search(r"- Exit 10:([^\n]*?)(?= - Exit 2)", text).group(1)
    assert "put `<tmp>/before.yaml` back" in ten
    corrupt = re.search(r"- Exit 2 naming a `line N`([^\n]*?)(?= - Exit 2 starting)", text).group(1)
    assert "put the rule back" in corrupt.lower() and "<tmp>/before.yaml" in corrupt and "push no rule change" in corrupt


def test_a5_results_dir_comes_from_a_checkout_of_origin_main_fetched_in_the_same_run():
    n1, s1 = step("Check the rule exists")      # 26.21: the one worktree of origin/main is made in step 1
    n4, s4 = step("Current rules")
    n7, s7 = step("log")
    assert "git fetch origin main" in s1 and "git worktree add --detach <main> origin/main" in s1
    assert "--results-dir <main>/results" in s7
    assert "--results-dir" in re.search(r"`PY scripts/loop_decision\.py --log([^`]*)`", SKILL).group(1)
    assert "never from this checkout's `results/`" in s4


# plan/20, chunk 20.3 (A4, A5): the loop reads the 00:10 UTC clock and uses the ET date.

def test_20_3_a4_step_2_compares_last_date_with_the_last_session_completed_by_new_york_time():
    text = step("forward simulation")[1]
    assert "last US session that completed by New York time" in text
    assert "`last_date`" in text
    # a file named for the UTC day after the session is the session's own run
    assert "UTC date after that session" in text
    assert "do not dispatch a second run" in text.lower()
    assert "4 pm New York time" in text


def test_20_3_a5_the_loops_date_is_the_et_date_and_says_why():
    text = section("Steps")
    assert "The loop's date is today's calendar date in New York (ET)" in text
    for use in ("`--date`", "the log page", "the idea's `date`"):
        assert use in text, use
    assert "Monday" in text and "00:00 UTC" in text
    assert "UTC date" in text and "never" in text.lower()


def test_20_3_a5_steps_7_and_11_use_the_et_date_not_the_utc_date():
    n7, s7 = step("log")
    assert "ET date" in s7 and "--date YYYY-MM-DD" in s7
    n11, s11 = step("File an idea")
    assert "ET date" in s11 and "`date` must be" in s11


def test_20_3_step_8_session_is_still_set_by_new_york_time():
    s8 = step("AI trader")[1]
    assert "9:30 am New York time" in s8 and "ET date" in s8


def test_20_3_hard_limits_hold_word_for_word():
    limits = section("Hard limits")
    assert "- Paper only. Never place, cancel or modify orders yourself; the `paper-run` workflow does that through the governor. Never touch live trading or money." in SKILL
    assert "Push only to the `paper-config` branch, and to one `idea/<date>` branch that changes `plan/CANDIDATES.md` and nothing else. Never to `main`." in limits


# ---- plan/20 review fixes: no early or doubled dispatch, the loop's date, when a rule is first traded ----------

def test_20_3_step_2_waits_for_a_queued_or_running_daily_sim_instead_of_dispatching():
    s2 = step("forward simulation")[1]
    assert "gh run list --workflow daily-sim.yml --status queued" in s2
    assert "gh run list --workflow daily-sim.yml --status in_progress" in s2
    assert "wait for it" in s2 and "instead of dispatching a second" in s2


def test_20_3_step_2_never_dispatches_before_0015_utc():
    s2 = step("forward simulation")[1]
    assert "Never dispatch before 00:15 UTC" in s2 and "23:30 UTC" in s2


def test_20_3_the_loops_date_is_the_new_york_calendar_date_and_a_no_session_day_logs_no_decision():
    m = re.search(r"The loop's date is.*?\n", SKILL)
    para = " ".join(m.group(0).split())
    assert "today's calendar date in New York" in para
    assert "no-session day" in para and "no decision is logged" in para
    assert "no-session day" in step("AI trader")[1] and "today's New York calendar date" in step("AI trader")[1]


def paper_run_time_from_workflow():
    """The paper run's clock time as `.github/workflows/paper-run.yml` schedules it, as `HH:MM`."""
    wf = (ROOT / ".github" / "workflows" / "paper-run.yml").read_text(encoding="utf-8")
    m = re.search(r'cron:\s*"(\d+) (\d+) \* \* [^"]+"', wf)
    assert m, "no cron in paper-run.yml"
    return f"{int(m.group(2)):02d}:{int(m.group(1)):02d}"


def test_25_paper_run_time_text_matches_the_workflow_cron():
    """A?paper-run-time-text: every live text that says when the paper run reads the rules says the cron's time."""
    real = paper_run_time_from_workflow()
    assert real == "01:15"
    texts = {
        "daily-loop step 7": step("Write the log")[1],
        "daily-run spec": " ".join((ROOT / "docs" / "specs" / "daily-run.md").read_text(encoding="utf-8").split()),
    }
    for name, text in texts.items():
        assert f"{real} UTC" in text, name
        for clock in re.findall(r"\b\d{1,2}:\d{2} UTC", text):
            # a clock time in these texts is the paper run's, the daily simulation's 00:10 UTC, or the midnight date boundary
            assert clock in (f"{real} UTC", "00:10 UTC", "00:00 UTC"), f"{name} names {clock}, the workflow runs at {real} UTC"
        assert "6:43" not in text and "7:43" not in text, name


def test_20_3_a_rule_changed_tonight_is_traded_at_tonights_paper_run():
    s7 = step("Write the log")[1]
    assert "after the daily simulation at 00:10 UTC and after this loop" in s7
    assert "traded the same night" in s7
    assert "trades a day late" not in s7 and "picks the rules up at its 6:43 pm" not in s7
    assert "comes before this loop" not in s7 and "first traded at the next evening's run" not in s7


def test_20_3_a_catch_up_run_before_4_pm_decides_the_previous_session():
    m = re.search(r"The loop's date is.*?\n", SKILL)
    para = " ".join(m.group(0).split())
    assert "A run before 4 pm New York time on a session day" in para
    assert "decides the previous session and uses that session's date" in para


def test_20_3_step_2_counts_pending_runs_and_rechecks_before_dispatching():
    s2 = step("forward simulation")[1]
    assert "`pending`, `waiting` or `requested`" in s2
    assert "re-check `last_date` before dispatching" in s2


def test_20_3_step_7_says_a_late_push_is_traded_the_next_night():
    s7 = step("Write the log")[1]
    assert "A push that lands after 01:15 UTC is first traded at the next night's run; say which it was" in s7


# ---- 25.12: the date goes to the scorecard, and a stale forward file is said (A19 to A21) ----------------

def test_25_12_step_5_passes_the_et_date_to_the_scorecard():
    text = " ".join(step("scorecard")[1].split())
    cmd = re.search(r"`PY scripts/loop_scorecard\.py ([^`]*)`", text)
    assert cmd and "--date YYYY-MM-DD" in cmd.group(1)
    assert "forward.stale" in text and "forward.note" in text and "missing from the curve" in text
    assert "forward_start" in text and "refuses any change on a stale file" in text


def test_25_12_step_7_names_the_future_date_and_the_stale_file_refusals():
    text = " ".join(step("log")[1].split())
    assert "after today's ET date is exit 2 with nothing written" in text
    assert "forward file is stale" in text and "names the stale date" in text


def test_20_9_a14_the_skill_says_a_crypto_entry_is_costs_assumed_and_never_evidence():
    step6 = re.search(r"^6\. \*\*Decide\.\*\*.*?(?=^7\. )", SKILL, re.M | re.S).group(0)
    assert "costs_assumed" in step6 and "Never cite" in step6 and "crypto" in step6


# ---- 26.12: the bar watch (A31) ---------------------------------------------------------------------------

def bar_watch_point():
    return point(5, "Bar watch")


def test_26_12_a31_step_5_runs_bar_watch_after_the_scorecard_and_before_deciding():
    text = step_text(5)
    assert text.index("PY scripts/loop_scorecard.py") < text.index("PY scripts/bar_watch.py")
    assert text.index("PY scripts/bar_watch.py") < text.index("PY scripts/loop_generate.py")
    assert "after the scorecard and before you decide" in bar_watch_point()


def test_26_12_a31_the_command_passes_only_flags_the_script_has_and_every_required_one():
    import bar_watch
    src = Path(bar_watch.__file__).read_text(encoding="utf-8")
    cmd = re.search(r"`PY scripts/bar_watch\.py ([^`]*)`", SKILL).group(1)
    flags = re.findall(r"--[a-z-]+", cmd)
    for flag in flags:
        assert f'"{flag}"' in src, flag
    for required in re.findall(r'add_argument\("(--[a-z-]+)", required=True', src):
        assert required in flags, required
    assert "--forward <tmp>/forward.json" in cmd and "--log <pc>/log/bar-watch.jsonl" in cmd
    assert "--trials <pc>/log/trials.jsonl" in cmd and "--results-dir <main>/results" in cmd
    assert "--date YYYY-MM-DD" in cmd


def test_26_12_a31_the_day_page_names_every_flag_as_not_evidence_and_the_exits_are_said():
    text = bar_watch_point()
    assert "name every flag it prints in the day's page" in text and '"not evidence"' in text
    assert "`limb1_from_before_added`" in text and "`dsr_moves`" in text
    assert '"no bar-watch flags"' in text
    assert "Exit 2: nothing was written" in text and '"no bar watch today"' in text


def test_26_12_a31_the_line_is_committed_with_the_other_logs_and_never_written_by_hand():
    text = bar_watch_point()
    assert "Commit `log/bar-watch.jsonl` with the other files of `log/`" in text
    assert "Never write or edit `bar-watch.jsonl` by hand" in text
    assert "one line per rule per day" in text


def test_26_12_the_bar_watch_only_reports():
    text = bar_watch_point()
    assert "It only reports: it changes no rule, no limit, no threshold and not the bar" in text
    assert "step 6's bar stays the only bar" in text
    assert "--owner-override" not in text


def test_31_2_step_3_shows_the_paper_fill_counts_and_the_last_reconcile_and_gates_nothing():
    said = point(3, "Paper fills against the 30")
    for words in ("`fill` lines whose `broker` is `alpaca_paper`", "the distinct `client_order_id`", "ADR-0037",
                  "N of 30 paper fills", "M of 30 paper orders", "never say which one the stage 3 gate reads",
                  "open question 1", "gates nothing", "newest `reconcile` record", "reconcile ok",
                  "reconcile MISMATCH", "each item of `differences`", "no reconcile yet", "`fills`",
                  "not yet reconciled", "never acted on", "never call the broker", "no paper fills yet"):
        assert words in said, words
    assert "reconcile" in step("Paper results")[1].lower()


# ---- 31.5: the loop keeps one digest line of its scorecard a day (A13) ----------------------------------

def test_31_5_step_7_keeps_the_digest_once_a_day_after_the_scorecards_second_run():
    text = step("log")[1]
    cmd = re.search(r"`PY scripts/loop_digest\.py ([^`]*)`", text)
    assert cmd, "step 7 has no loop_digest command"
    for flag in ("--scorecard <tmp>/scorecard.json", "--out <pc>/log/scorecard.jsonl", "--date YYYY-MM-DD"):
        assert flag in cmd.group(1), flag
    assert text.index("scripts/loop_digest.py") > text.index("run the step 5 scorecard command once more")
    assert "once a day" in text and "the first run's file when the second exited 2" in text
    assert "Exit 10" in text.split("scripts/loop_digest.py")[1] and "never replaced" in text
    assert "Never write or edit `log/scorecard.jsonl` by hand" in text


def test_31_5_the_digest_is_committed_with_log_and_no_scorecard_today_leaves_no_line():
    text = step("log")[1]
    commit = re.search(r"Then commit `log/`.*?push `paper-config`", text).group(0)
    assert "`log/scorecard.jsonl`" in commit
    assert 'On a day with "no scorecard today" run nothing: that day has no line' in text
    assert "an older scorecard file is never kept as today's" in text


def test_31_5_the_skill_uses_only_flags_the_digest_script_has():
    import loop_digest
    src = Path(loop_digest.__file__).read_text(encoding="utf-8")
    cmd = re.search(r"`[^`]*scripts/loop_digest\.py([^`]*)`", SKILL)
    for flag in re.findall(r"--[a-z-]+", cmd.group(1)):
        assert f'"{flag}"' in src, flag


# ---- 26.13: the paper watch (A33) -----------------------------------------------------------------------

def paper_watch_point():
    return point(5, "Paper watch")


def test_26_13_step_5_runs_paper_watch_after_the_bar_watch_and_before_deciding():
    text = step_text(5)
    assert text.index("PY scripts/bar_watch.py") < text.index("PY scripts/paper_watch.py")
    assert text.index("PY scripts/paper_watch.py") < text.index("PY scripts/loop_generate.py")
    assert "after the bar watch and before you decide" in paper_watch_point()


def test_26_13_the_command_passes_only_flags_the_script_has_and_every_required_one():
    import paper_watch
    src = Path(paper_watch.__file__).read_text(encoding="utf-8")
    cmd = re.search(r"`PY scripts/paper_watch\.py ([^`]*)`", SKILL).group(1)
    flags = re.findall(r"--[a-z-]+", cmd)
    for flag in flags:
        assert f'"{flag}"' in src, flag
    for required in re.findall(r'add_argument\("(--[a-z-]+)", required=True', src):
        assert required in flags, required
    assert "--ledger <tmp>/ledger.jsonl" in cmd and "--forward <tmp>/forward.json" in cmd
    assert "--out <tmp>/watch.json" in cmd


def test_26_13_the_page_names_every_flag_as_not_evidence_and_the_exits_are_said():
    text = paper_watch_point()
    assert "name every row of `watch.json` with `flags`" in text and '"not evidence"' in text
    assert "`gap_over_limit`" in text and "`ordered_without_change`" in text
    assert '"no paper-watch flags"' in text and "never read as no gap" in text
    assert "Exit 2: nothing was written" in text and '"no paper watch today"' in text


def test_26_13_the_paper_watch_only_reports_and_writes_only_the_temp_file():
    text = paper_watch_point()
    assert "It only reports: it sends nothing, changes no rule, no limit and no threshold" in text
    assert "writes only `<tmp>/watch.json` (never commit it)" in text


# ---- 33.1: each gap row shows what kind of gap it is (plan/33, acceptance A3) ---------------------------------------

def test_33_1_each_row_shows_its_causes_and_the_skill_says_a_tag_is_not_the_whole_cause():
    text = gap_point()
    assert "Show each row's `causes` beside its gap" in text
    assert '"price only" for an empty list' in text
    assert "`notional`" in text and "`partial`" in text and "`cause_counts`" in text
    assert "A tag shows what the ledger reveals, not the whole cause" in text
    assert "changes no number" in text
    assert text.index("`causes`") < text.index("Any non-zero exit")      # in the exit 0 reading, not after it


# ---- 33.3: forward numbers before the cost model changed are on cost model 1 (plan/33, acceptance A8) ----------------

def test_33_3_the_log_step_says_forward_numbers_before_cost_model_2_are_on_cost_model_1():
    text = step("Write the log")[1]
    assert "Forward numbers logged before the cost model changed are on cost model 1" in text
    assert "no SEC or TAF fee on a stock or ETF sell" in text and "whose `cost_model` is 2" in text
    assert 'a file with no `cost_model` is "not known"' in text
    assert "not comparable" in text


# ---- plan 26, chunk 26.21 (A49, A50): the scripts run from a fresh origin/main -----------------------

def test_a49_first_step_fetches_main_and_makes_one_worktree_of_it():
    n, text = step("Check the rule exists")
    assert n == 1
    assert "git fetch origin main" in text
    assert "git worktree add --detach <main> origin/main" in text
    assert "git -C <main> rev-parse --short HEAD" in text and "<sha>" in text
    assert "never make a second" in text


def test_a49_every_py_line_runs_from_the_worktree():
    intro = FLAT.split("1. **Check the rule exists")[0]
    assert "cd <main> && PY scripts/" in intro and "never run a script from this checkout" in intro.lower()
    assert "absolute paths" in intro
    # no step makes another worktree of origin/main for the scripts or the result files
    assert len(re.findall(r"git worktree add --detach <main> origin/main", SKILL)) == 1
    assert "<main>/results" in step("Write the log")[1]


def test_a49_worktree_is_removed_at_the_end():
    n, text = step("File an idea")
    assert "git worktree remove --force <main>" in text
    assert n == max(int(m) for m in re.findall(r"^(\d+)\. \*\*", SKILL, re.M))


def test_a49_failed_fetch_carries_on_from_the_checkout_and_says_so():
    text = step("Check the rule exists")[1]
    assert "fetch or the worktree fails" in text and "this checkout" in text
    assert "scripts from the checkout, not main" in text and "`checkout`" in text


def test_a50_page_and_decision_line_name_the_commit():
    first = step("Check the rule exists")[1]
    assert "scripts ran from commit `<sha>`" in first
    log = step("Write the log")[1]
    assert "--scripts-commit <sha>" in log
    assert "--scripts-commit" in re.search(r"`PY scripts/loop_decision\.py --log([^`]*)`", SKILL).group(1)


# ---- 26.26: the weekly readback (A61) ---------------------------------------------------------------------

def readback_point():
    return point(5, "Weekly readback")


def test_26_26_a61_step_5_has_one_weekly_readback_after_the_paper_watch_and_before_deciding():
    text = step_text(5)
    assert text.count("Weekly readback") == 1 and text.count("PY scripts/loop_readback.py") == 1
    assert text.index("Paper watch") < text.index("PY scripts/loop_readback.py") < text.index("PY scripts/loop_generate.py")
    assert "on a Friday only" in readback_point() and "before you decide" in readback_point()


def test_26_26_a61_the_command_passes_only_flags_the_script_has_and_every_required_one():
    import loop_readback
    src = Path(loop_readback.__file__).read_text(encoding="utf-8")
    cmd = re.search(r"`PY scripts/loop_readback\.py ([^`]*)`", SKILL).group(1)
    flags = re.findall(r"--[a-z-]+", cmd)
    for flag in flags:
        assert f'"{flag}"' in src, flag
    for required in re.findall(r'add_argument\("(--[a-z-]+)", required=True', src):
        assert required in flags, required
    assert "--out <tmp>/readback.json" in cmd and "--bar-watch <pc>/log/bar-watch.jsonl" in cmd
    assert "--decisions <pc>/log/decisions.jsonl" in cmd and "--date YYYY-MM-DD" in cmd


def test_26_26_a61_the_page_gets_three_lines_a_wrong_number_is_filed_as_an_idea_and_the_exits_are_said():
    text = readback_point()
    assert "three stdout lines on the day's page" in text and "file it as an idea by step 11" in text
    assert "Exit 2" in text and '"no readback today"' in text


def test_26_26_a61_the_readback_changes_no_rule_and_is_never_written_by_hand():
    text = readback_point()
    assert "changes no rule, no limit, no threshold and not the bar" in text and "nothing in it is evidence" in text
    assert "Never write `<tmp>/readback.json` by hand" in text


def test_31_7_a16_a17_the_weekly_step_passes_forward_and_digest_and_names_the_three_sections():
    text = readback_point()
    assert "--forward <tmp>/forward.json" in text and "--digest <pc>/log/scorecard.jsonl" in text
    for word in ("`expected`", "`postmortem`", "`digest`", "met, missed, not yet or not known", "regime tag",
                 "they name the predictions, the post-mortem and the digest"):
        assert word in text, word


def test_31_6_a15_step_7_passes_the_three_prediction_flags_on_every_line_and_says_it_gates_nothing():
    text = step("Write the log")[1]
    cmd = re.search(r"`PY scripts/loop_decision\.py --log([^`]*)`", SKILL).group(1)
    assert "--expect <claim> --expect-sessions N --expect-confidence P" in cmd
    assert "on every line" in text and "before the result exists" in text and "never edited" in text
    assert "`beats_before`" in text and "`beats_benchmark`" in text and "all three or none" in text
    assert "gates nothing" in text and "evidence bar alone decides a change" in text


# ---- 40.8: the loop writes its stamp and its session trace (plan/40, A12) ---------------------------

def stamp_trace_point():
    line = line_starting("- **Stamp and session trace (plan spec 40, chunk 40.8).**")
    assert " ".join(line.split()) in step("Report")[1]
    return " ".join(line.split())


def test_40_8_the_two_commands_exist_and_use_only_options_the_scripts_have():
    text = stamp_trace_point()
    for name in ("session_stamp.py", "session_trace.py"):
        src = (ROOT / "scripts" / name).read_text(encoding="utf-8")
        cmd = re.search(rf"`cd <main> && PY scripts/{re.escape(name)}([^`]*)`", text)
        assert cmd, name
        flags = re.findall(r"--[a-z-]+", cmd.group(1))
        assert "--out" in flags
        for flag in flags:
            assert f'"{flag}"' in src, f"{name} has no {flag}"
    assert "--skill" in text and "--config <pc>/paper_rules.yaml" in text


def test_40_8_the_records_go_beside_the_days_page_on_paper_config():
    text = stamp_trace_point()
    assert "<pc>/log/YYYY-MM-DD.stamp.json" in text and "<pc>/log/YYYY-MM-DD.trace.json" in text
    assert "push `paper-config`" in text and "and nothing else" in text
    assert "before step 11 clears up" in text
    assert "git push origin main" not in text and "--author" not in text


def test_40_8_a_failure_never_stops_the_loop_or_changes_a_decision():
    text = stamp_trace_point()
    assert "never stops the loop, never changes a decision or a rule" in text
    assert "always exit 0" in text and "never guess" in text and "`unknown`" in text
    assert "counts and times only" in text


def test_40_8_hard_limits_and_branches_are_unchanged():
    limits = section("Hard limits")
    assert "Push only to the `paper-config` branch, and to one `idea/<date>` branch" in limits
    assert "Never to `main`" in limits


def test_23_3_the_skill_says_what_the_cash_basis_means():
    """Plan/23 chunk 23.3 (A5, ADR-0043): numbers before the switch date are on basis none, from it on basis bil,
    and a window that mixes them compares unlike numbers."""
    text = FLAT
    assert "before the cash switch date" in text and "cash basis none (idle cash at zero)" in text
    assert "basis `bil` (idle cash held in BIL" in text and "ADR-0043" in text
    assert "a file without `cash_basis` is basis none" in text
    assert "mixes the two bases compares unlike numbers" in text
