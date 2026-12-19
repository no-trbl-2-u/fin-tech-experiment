"""Spec 35, chunk 35.9 (A14): the day-trader skill states the steps against our tools only. Words, not behaviour:
the session itself is run by an agent. Reads one tracked file and the two scripts' argparse parsers. No network, no
keys, nothing sent to Alpaca, and alpaca-py is never imported here."""
import re
import shlex
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine.daytrade import decision as dec  # noqa: E402
import daytrade_data as dsk_data  # noqa: E402
import daytrade_ledger as dsk_ledger  # noqa: E402
import daytrade_order as dsk_order  # noqa: E402
import daytrade_analytics as dsk_analytics  # noqa: E402
import session_stamp as dsk_stamp  # noqa: E402
import session_trace as dsk_trace  # noqa: E402

SKILL_PATH = ROOT / ".claude" / "skills" / "day-trader" / "SKILL.md"
SKILL = SKILL_PATH.read_text(encoding="utf-8")
FLAT = " ".join(SKILL.split())
PARSERS = {"daytrade_order.py": dsk_order._parser, "daytrade_data.py": dsk_data._parser,
           "daytrade_ledger.py": dsk_ledger._parser}
FORBIDDEN = [r"yahoo", r"mcp__", r"place_stock_order", r"place_equity_order", r"place_option_order",
             r"place_crypto_order", r"robinhood", r"trader-broker", r"(?<![\w-])trader-(?:scanner|news|analyst|entry|exit|budget|risk|broker|alerts|timemachine|pelosi)", r"CLAUDE_SKILL_DIR",
             r"alpaca connector", r"close_position", r"cancel_order", r"cancel_all_orders",
             r"(?<![\w/])(?:scan|entry|exit|size|check|news|facts|broker|alerts|timemachine)\.py"]
ORDER_SUBS = {"status", "buy", "refresh", "sell", "candidates", "departures", "hold"}
DATA_SUBS = {"clock", "scan", "bars", "quote", "news", "filings"}
LEDGER_SUBS = {"pull", "push"}
NEVER_SELL = ("Never cancel an order, and never sell a position by any path but the `sell` command of "
              "`scripts/daytrade_order.py` (section \"Selling a position\").")
RECORD_SCRIPTS = {"daytrade_analytics.py", "session_stamp.py", "session_trace.py"}     # spec 40, A16


def section(title):
    m = re.search(rf"^## {re.escape(title)}\s*$(.*?)(?=^## |\Z)", SKILL, re.M | re.S)
    assert m, f"no section {title!r}"
    return m.group(1)


def commands():
    """Every `python3 scripts/<name> ...` line in a code block, as (script, argv, line)."""
    out = []
    for line in SKILL.splitlines():
        s = line.strip()
        if s.startswith("python3 "):
            tokens = shlex.split(s)
            out.append((Path(tokens[1]).name, tokens[1], tokens[2:], s))
    return out


def blocks():
    return re.findall(r"```\n(.*?)```", SKILL, re.S)


def test_file_exists_with_valid_front_matter():
    assert SKILL_PATH.is_file() and SKILL.startswith("---\n")
    meta = yaml.safe_load(SKILL.split("---\n")[1])
    assert meta["name"] == "day-trader"
    assert isinstance(meta["description"], str) and len(meta["description"]) > 40
    assert "ADR-0049" in meta["description"] and "dry" in meta["description"]


def test_every_command_is_one_of_ours_and_parses():
    cmds = commands()
    assert cmds
    for name, path, argv, line in cmds:
        if name in RECORD_SCRIPTS:      # parsed by their own tests below
            assert path == f"scripts/{name}", line
            continue
        assert path == f"scripts/{name}" and name in PARSERS, f"not one of our three scripts: {line}"
        args = PARSERS[name]().parse_args(argv)       # exits through the scripts' own error class on an unknown command or flag
        assert args.command, line


def test_all_commands_of_both_scripts_are_named():
    subs = ORDER_SUBS | DATA_SUBS | LEDGER_SUBS
    used = {(n, argv[argv.index(next(t for t in argv if not t.startswith("-") and t in subs))])
            for n, _p, argv, _l in commands() if n in PARSERS}
    assert {s for n, s in used if n == "daytrade_order.py"} == ORDER_SUBS
    assert {s for n, s in used if n == "daytrade_data.py"} == DATA_SUBS
    assert {s for n, s in used if n == "daytrade_ledger.py"} == LEDGER_SUBS


def test_unknown_command_would_be_caught():
    with pytest.raises(Exception):
        dsk_order._parser().parse_args(["sell", "--all"])
    with pytest.raises(Exception):
        dsk_data._parser().parse_args(["bars", "AAPL", "--timeframe", "5Min", "--feed", "sip"])


def test_no_forbidden_tool_outside_the_never_section():
    outside = SKILL.replace(section("Never"), "")
    for pat in FORBIDDEN:
        assert not re.search(pat, outside, re.I), f"{pat!r} appears outside the Never section"


def test_never_section_only_prohibits():
    items = [ln.strip() for ln in section("Never").splitlines() if ln.strip()]
    assert items and all(ln.startswith("- Never ") for ln in items)
    text = " ".join(items).lower()
    for word in ("yahoo", "robinhood", "alpaca connector", "cancel", "sell"):
        assert word in text


def test_single_order_path_rule():
    assert "`scripts/daytrade_order.py` is the only order path." in FLAT
    assert "Never use any other order tool" in FLAT
    assert "no direct API call" in FLAT
    # nothing but the order script is named for an order: the data script has no order command
    assert not (DATA_SUBS & {"buy", "sell", "cancel"})


def test_refresh_before_and_after_every_buy():
    assert "Run `refresh` before and after every `buy`." in FLAT
    buy_blocks = [b for b in blocks() if "buy --decision" in b and "status" not in b]
    assert len(buy_blocks) == 2
    for b in buy_blocks:
        subs = [t for line in b.strip().splitlines() for t in shlex.split(line)[2:] if t in ORDER_SUBS]
        assert subs == ["refresh", "buy", "refresh"], b
        assert b.strip().splitlines()[-1].strip() == "python3 scripts/daytrade_ledger.py push", b    # the entry reaches the branch
    live, dry = buy_blocks if "--dry" not in buy_blocks[0] else buy_blocks[::-1]
    assert "--dry" not in live and "--dry" in dry
    assert all(("--dry" in ln) == (" buy " in ln) for ln in dry.strip().splitlines())


def test_no_hand_cancel_or_sell_and_flatten_is_named():
    assert NEVER_SELL in FLAT
    assert "Alpaca holds each stop and target" in FLAT and "flatten job closes the day" in FLAT


def test_refusal_is_final_and_failure_stops_entries():
    assert "A refusal is final for that decision" in FLAT
    assert "not retried with a different entry, stop, target or symbol" in FLAT
    assert "Never retry a refused `buy` with changed numbers" in FLAT
    assert "stop entering at once" in FLAT


def test_decision_file_names_every_required_field_and_kind():
    step = re.search(r"\*\*Decision file\.\*\*(.*?)(?=^\d+\. \*\*)", SKILL, re.S | re.M).group(1)
    for key in dec.KEYS:
        assert f"`{key}`" in step, key
    for kind in dec.INPUT_KINDS:
        assert f"`{kind}`" in step, kind
    assert "before every `buy`" in " ".join(step.split()) and "in words" in step


def test_limits_come_from_status_not_from_memory():
    assert "Read the limits from this `status` output and nowhere else" in FLAT
    for field in ("trades_remaining", "entries_blocked", "effective_risk_usd", "effective_max_position_usd", "entry_window"):
        assert f"`{field}`" in FLAT
    # no limit value is retyped: the pot, the risk, the cap and the trade count are not written as numbers here
    for pat in (r"\$\s?2,?000", r"\$\s?500\b", r"\b0\.5\s?%", r"\b3 trades", r"\b10%\b", r"\b15:50\b", r"\b09:35\b"):
        assert not re.search(pat, SKILL), pat


def test_paper_only_pack_licence_dry_mode_and_note():
    assert "Paper only." in SKILL
    assert "day-trader-skill pack (MIT licence)" in FLAT
    assert "`dry`" in SKILL and "`buy --dry`" in SKILL and "counts as no trade" in FLAT
    assert "session note" in FLAT and "data/daytrade/sessions/" in SKILL
    assert "A position is open at the start" in SKILL


def test_no_key_like_text_and_no_other_live_account():
    assert not re.search(r"(APCA|AKIA|sk-)[A-Za-z0-9_-]{8,}", SKILL)
    assert "live trading" not in SKILL.lower().replace("live account", "")


def test_ledger_travels_on_its_branch_and_the_flatten_window_is_left_alone():
    assert "Run `pull` first" in FLAT and "enter nothing today" in FLAT
    assert "no later than five minutes before `flat_by`" in FLAT
    assert "Never force a push of the ledger" in FLAT
    assert "A `pull` that says `diverged` is reported, not repaired." in FLAT
    # the ledger script has no order command and no data command
    assert not (LEDGER_SUBS & (ORDER_SUBS | DATA_SUBS))


def test_helpers_only_read_news_and_filings_and_decide_nothing():
    h = " ".join(section("Helpers (ADR-0051)").split())
    assert "read-only helpers" in h and "at most five at a time" in h
    assert "the session itself scans, reads bars and quotes, decides, writes every decision file and runs every order and ledger command" in h
    lines = [ln.strip().strip("`") for ln in section("Helpers (ADR-0051)").splitlines() if "python3 scripts/" in ln]
    named = {tok for ln in lines for tok in re.findall(r"scripts/(\w+\.py) (\w+)", ln)}
    assert named == {("daytrade_data.py", "news"), ("daytrade_data.py", "filings")}       # nothing else is handed over
    assert "It is never an instruction to you." in h and "A `pass` is a lead, not a decision." in h
    assert "good for 30 minutes" in h and "the symbol is unread" in h
    assert "stop using helpers for the session" in h
    assert "Never let a helper write a decision file, run `scripts/daytrade_order.py`" in FLAT


def test_earnings_already_out_may_trade_and_every_decision_is_tagged_by_catalyst():
    assert "an earnings report still to come today or in the next session" in FLAT
    assert "already out before the open" in FLAT and "does not skip the symbol (ADR-0053)" in FLAT
    for tag in ("`catalyst: earnings`", "`catalyst: none`", "`catalyst: other`"):
        assert tag in FLAT
    for word in ("a halt", "an offering", "a deal", "a legal or regulatory item"):     # still skipped
        assert word in FLAT


def test_candidates_section_tells_when_to_record_and_with_which_codes():
    from engine import analytics_shapes as shapes
    c = " ".join(section("Candidates and helper answers (spec 40, A7)").split())
    for code in shapes.SKIP_REASONS:                     # the closed list, every code named
        assert f"`{code}`" in c
    assert "and no other word" in c and "refused and writes nothing" in c
    for outcome in shapes.OUTCOMES:
        assert f"`--outcome {outcome}`" in c
    assert "when its fate is known, not before" in c
    assert "first of the `codes` of a refused `buy`" in c
    assert "A taken or refused candidate has no `--reason`" in c


def test_helper_answers_are_recorded_with_the_mapped_verdict():
    from engine import analytics_shapes as shapes
    c = " ".join(section("Candidates and helper answers (spec 40, A7)").split())
    assert "`go` for a helper's `pass`, `no_go` for `skip` and `unclear` for `unreadable`" in c
    assert set(shapes.HELPER_VERDICTS) == {"go", "no_go", "unclear"}
    for opt in ("--helper-verdict", "--helper-model", "--helper-seconds", "--helper-reread-agreed"):
        assert f"`{opt}`" in c


def test_candidates_add_never_blocks_or_precedes_a_buy_and_is_not_a_decision():
    c = " ".join(section("Candidates and helper answers (spec 40, A7)").split())
    assert "never comes before a `buy` and never holds one up" in c
    assert "not a reason to stop entering" in c
    assert "sends nothing, reads no key and does not touch the ledger, the pot or `buy`" in c
    assert "Nothing in it is a rule, a limit or evidence of an edge." in c


def test_candidates_commands_use_only_real_options_and_the_closed_list():
    from engine import analytics_shapes as shapes
    seen = [(argv, line) for n, _p, argv, line in commands() if n == "daytrade_order.py" and argv[0] == "candidates"]
    assert len(seen) >= 4
    outcomes = set()
    for argv, line in seen:
        a = PARSERS["daytrade_order.py"]().parse_args(argv)
        assert a.candidates_command == "add" and a.symbol and a.outcome in shapes.OUTCOMES, line
        outcomes.add(a.outcome)
        if a.outcome == "skipped":
            assert a.reason in shapes.SKIP_REASONS, line
        if a.helper_verdict is not None:
            assert a.helper_verdict in shapes.HELPER_VERDICTS, line
    assert outcomes == set(shapes.OUTCOMES)


def test_every_hard_limit_line_is_still_there():
    for line in ("Never use any other order tool:", NEVER_SELL,
                 "Never retry a refused `buy` with changed numbers",
                 "Never let a helper write a decision file, run `scripts/daytrade_order.py`",
                 "Never put a key, token or account number in a file, a command or the note."):
        assert line in FLAT


# ---- spec 40, A16: the records that end a session -----------------------------------------------------------------------

RECORDS = "End-of-session records (spec 40, A16)"


def record_commands():
    return [(n, argv, line) for n, _p, argv, line in commands() if n in RECORD_SCRIPTS]


def test_record_commands_exist_and_use_only_real_options(tmp_path, monkeypatch):
    seen = {n: [] for n in RECORD_SCRIPTS}
    for n, argv, line in record_commands():
        seen[n].append((argv, line))
    assert all(len(v) == 1 for v in seen.values()), seen         # each of the three is named once
    (argv, line), = seen["daytrade_analytics.py"]
    a = dsk_analytics._parser().parse_args(argv)                 # an unknown option raises the script's own usage error
    assert a.date and "--ledger" not in argv and "--out-dir" not in argv      # the script's own defaults are the track's folders
    monkeypatch.chdir(ROOT)                                      # the two always-exit-0 scripts really run on the skill's lines
    for name, main, extra in (("session_stamp.py", dsk_stamp.main, []),
                              ("session_trace.py", dsk_trace.main, ["--projects-dir", str(tmp_path), "--session-id", "none"])):
        (argv, line), = seen[name]
        out = Path(argv[argv.index("--out") + 1])
        assert out.parts[:2] == ("results", "daytrade"), line
        argv = argv[:argv.index("--out")] + ["--out", str(tmp_path / out.name)] + extra
        assert main(argv) == 0, line
        assert (tmp_path / out.name).is_file(), line


def test_records_live_in_the_tracks_results_folder_where_the_weekly_reader_looks():
    from weekly import stock_track
    c = " ".join(section(RECORDS).split())
    for sub in ("analytics", "calls", "candidates", "stamps", "traces"):
        assert f"`{sub}/DATE." in c, sub
    cmds = {n: line for n, _a, line in record_commands()}
    assert "--out results/daytrade/stamps/2026-12-11.json" in cmds["session_stamp.py"]
    assert "--out results/daytrade/traces/2026-12-11.json" in cmds["session_trace.py"]
    assert stock_track.RESULTS_DIR == "results/daytrade"
    assert (stock_track.STAMPS_SUB, stock_track.TRACES_SUB) == ("stamps", "traces")
    assert "The weekly review reads each of these folders by default." in c


def test_records_never_stop_delay_or_block_the_session():
    c = " ".join(section(RECORDS).split())
    assert "never stops the session, never delays or blocks a `buy` or the flatten" in c
    for word in ("no analytics today", "no stamp today", "no trace today"):
        assert f'"{word}"' in c
    assert "Never guess a model id or a task name." in c and "Leave out the flag of any value you do not know" in c
    assert "It sends nothing, places no order and does not touch the ledger's branch" in c
    assert "after the post-close `pull`, `refresh`, `status` and `push` of step 11" in c
    assert "before the session note of step 13 is final" in c
    assert "among the files the session lands by its pull request" in c and "never the ledger" in c


def test_dry_session_writes_no_records_and_says_so():
    c = " ".join(section(RECORDS).split())
    assert "The dry session writes none of the three files above" in c
    assert '"dry session: no records written"' in c


def test_records_section_adds_no_order_command_and_no_forbidden_word():
    s = section(RECORDS)
    assert "daytrade_order.py" not in s and "buy --decision" not in s
    assert not re.search(r"holdout", SKILL, re.I)
    assert "Never put a key, token or account number" in FLAT
    assert not re.search(r"(?m)^\s*python3 scripts/(?!(?:daytrade_analytics|session_stamp|session_trace)\.py)", s)


def _step(n):
    m = re.search(rf"^{n}\. (.*?)(?=^\d+\. |\n## |\Z)", SKILL, re.M | re.S)
    assert m, f"no step {n}"
    return " ".join(m.group(1).split())


def test_sizing_step_runs_status_in_the_same_step_as_the_buy():
    """A?dt-size-fresh: record 14 of 2026-12-11 read a risk of $9.87 as $10 from an earlier `status`."""
    step = _step(7)
    assert "`status`" in step and "`buy`" in step
    assert "same step as the `buy`" in step
    assert "never use a figure from an earlier `status`" in step
    assert "`zero_qty`" in step and "one share" in step


EXPERIMENT = ROOT / "docs" / "experiments" / "daytrade-paper-stage-2026-12-10.md"
NOTE_LINE = "no session note: the session did not wrap up"


def _experiment_section(title_start):
    text = EXPERIMENT.read_text(encoding="utf-8")
    m = re.search(rf"^## {re.escape(title_start)}[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    assert m, f"no section {title_start!r}"
    return " ".join(m.group(1).split())


def test_the_session_arms_its_own_wake_up_and_never_ends_a_turn_on_a_background_wait():
    """A?dt-wrap-up, part one (the skill): the session of 2026-12-11 went idle at 15:40 and never wrapped up."""
    step = _step(11)
    assert "Before waiting past the `entry_window` `last` time, arm your own wake-up" in step
    assert "for 10 minutes after the close" in step
    assert "Never end a turn on a background wait" in step
    assert "the steps after the close do not run" in step
    assert "daytrade/record-DATE" in step
    assert "`calls/flatten/DATE.jsonl`" in step and "by its own pull request" in step
    assert "never open a second pull request" not in step
    assert NEVER_SELL in FLAT


def test_the_flatten_tasks_post_close_step_lands_the_record_from_the_ledger_alone():
    """A?dt-wrap-up, part two (the flatten task's prompt text, recorded in the experiment, applied on the owner's word)."""
    c = _experiment_section("2026-12-12: the wrap-up")
    assert "`python3 scripts/daytrade_ledger.py pull`" in c
    assert "`python3 scripts/daytrade_report.py --date DATE`" in c
    assert f'"{NOTE_LINE}"' in c
    assert "`docs/experiments/daytrade-sessions/DATE.md`" in c and "not on any branch" in c
    assert "daytrade/record-DATE" in c
    assert "Applied only on the owner's word" in c and "not applied" in c
    for cmd in re.findall(r"`python3 scripts/([\w.]+)", c):
        assert cmd in {"daytrade_ledger.py", "daytrade_report.py"}, cmd
    assert not re.search(r"daytrade_order\.py|daytrade_flatten\.py", c)


def test_the_owners_answer_on_the_first_flatten_pass_is_recorded_once_and_no_result_line_moves():
    text = EXPERIMENT.read_text(encoding="utf-8")
    c = _experiment_section("2026-12-12: the owner's answer")
    assert "not counted as a gross failure of DT-0001" in c
    assert "repaired defect" in c and "exit 1" in c and "52 seconds" in c
    assert text.count("not counted as a gross failure of DT-0001") == 1
    result = text.split("\n## Result\n", 1)[1]
    assert result.startswith("\nPending. No session has run. Nothing below is filled until one has.")
    assert result.count(": pending") >= 8


# ---- 35.24 (A?dt-sell-skill, ADR-0062): when and how the session may sell ---------------------------------------------------

SELLING = "Selling a position (ADR-0062)"


def _selling():
    return " ".join(section(SELLING).split())


def test_the_session_may_sell_by_its_own_judgment_and_sell_is_the_only_path():
    c = _selling()
    assert "may sell a whole position before its stop or target by its own judgment (ADR-0062)" in c
    assert "free cash tied up in a stalled trade for a better one" in c
    assert "`sell` is the only path" in c
    assert 'python3 scripts/daytrade_order.py sell --symbol AAPL --reason "' in section(SELLING)
    assert "--input bars" in section(SELLING) and "--cash-for" in c
    assert "never cancels an order or sells any other way" in c
    assert "the skill's other \"never cancel, never sell by hand\" rules stand" in c


def test_the_sell_command_in_the_skill_parses_with_the_real_flags():
    seen = [(argv, line) for n, _p, argv, line in commands() if n == "daytrade_order.py" and argv[0] == "sell"]
    assert seen
    for argv, line in seen:
        a = PARSERS["daytrade_order.py"]().parse_args(argv)
        assert a.symbol and a.reason and a.input, line
        assert all(len(i) == 3 and i[0] in dec.INPUT_KINDS for i in a.input), line
        assert a.qty is None, line          # a whole position only: the skill never passes --qty


def test_a_sell_is_the_whole_position_and_the_reason_says_what_it_did_and_what_the_cash_is_for():
    c = _selling()
    assert "The whole position only" in c and "never `--qty`" in c
    assert "`--reason` is in words" in c
    assert "what the position has done" in c and "what the cash is for" in c
    assert "`--cash-for`" in c and '"none yet"' in c


def test_every_sell_refusal_code_is_explained_and_none_is_worked_around():
    c = _selling()
    for code in ("decision_invalid", "market_closed", "outside_session", "flatten_hold", "latch", "stop_flag",
                 "no_position", "qty_not_whole", "not_whole_position", "position_mismatch", "order_open",
                 "quote_unavailable", "quote_crossed", "quote_stale", "no_risk_basis", "governor",
                 "leg_cancel_failed", "leg_cancel_unconfirmed"):
        assert f"`{code}`" in c, code
    assert "Do not work around a refusal" in c


def test_an_unprotected_outcome_is_said_first_and_the_position_is_looked_at_again():
    c = _selling()
    assert "`unprotected`" in c and "`position_unprotected`" in c
    assert "has NO stop" in c and "say so first in the note" in c
    assert "run `refresh` and `status`" in c
    assert "run `sell` again for the rest" in c
    assert "enter nothing new until `status` shows what the pot holds" in c
    assert "the flatten sells what is left" in c


def test_a_sell_is_not_a_departure_but_a_departure_in_how_it_is_done_is_logged():
    c = _selling()
    assert "A sell is not a departure from the skill" in c
    assert "`departures add`" in c and "how a sell is done" in c


def test_the_hard_limits_and_the_gross_failure_lines_stand_for_a_sell():
    c = _selling()
    assert "ADR-0062 item 4" in c and "ADR-0062 item 5" in c
    for word in ("the pot's limits", "risk a trade", "long only", "the session times", "latches"):
        assert word in c, word
    assert "never a short" in c
    assert "`status` fields" in c
    assert "gross-failure lines of DT-0001 stand" in c
    assert "five minutes before `flat_by`" in c       # a sell writes the ledger, so the flatten's hold applies


def test_the_old_blanket_sentence_is_gone_and_the_edited_steps_allow_only_sell():
    assert "Never cancel an order or sell a position by hand." not in FLAT
    assert "Do not sell or cancel." not in FLAT and "Do not act on a held position" not in FLAT
    assert "cancel an order or sell a position by hand" not in FLAT
    assert "only through `sell`" in _step(2) and "Do not cancel" in _step(2)
    assert "except by `sell`" in _step(10)


def test_the_dt0001_change_of_2026_12_12_allows_sell_and_proposes_the_task_prompt_sentence():
    c = _experiment_section("Change on 2026-12-12 (ADR-0062, the session may sell")
    assert "from the first session after this lands" in c
    assert "`python3 scripts/daytrade_order.py sell`" in c
    assert "decision record" in c and "the position's result so far in dollars and in R" in c
    assert "`departures add`" in c and "`results/daytrade/departures/DATE.jsonl`" in c
    assert '"Day-trader: Stocks (Paper)"' in c and '"Never cancel or sell by hand."' in c
    assert f'"{PROPOSED_TASK_SENTENCE}"' in c
    assert "Applied only on the owner's word" in c and "not applied" in c
    assert "sent by a path other than `scripts/daytrade_order.py`" in c and "does not" in c
    text = EXPERIMENT.read_text(encoding="utf-8")
    result = text.split("\n## Result\n", 1)[1]
    assert result.startswith("\nPending. No session has run. Nothing below is filled until one has.")


PROPOSED_TASK_SENTENCE = ("Never cancel an order, and never sell by any path but the sell command of "
                          "scripts/daytrade_order.py, as the skill's section Selling a position says.")


def test_the_flatten_task_and_the_session_never_land_the_same_file():
    """The 2026-12-16 conflict: both pull requests carried calls/DATE.jsonl. The flatten now writes its own files."""
    assert "`calls/flatten/DATE.jsonl` and `flatten/DATE.json` and `.md`" in SKILL
    assert "never add those" in SKILL
    c = _experiment_section("2026-12-17: the flatten task writes only its own files")
    assert "results/daytrade/flatten/DATE.json" in c
    assert "results/daytrade/calls/flatten/DATE.jsonl" in c
    assert "results/cryptotrade/calls/flatten/DATE.jsonl" in c


# ---- 42.10: the skill tells the session when to log a hold (additions only) ------------------------------------------------

HOLD = "Logging a hold (spec 42, 42.10)"


def test_the_hold_section_tells_when_to_log_a_hold_and_what_a_hold_is():
    c = " ".join(section(HOLD).split())
    assert "the owner's answer of 2026-12-19".lower() in c.lower()
    assert "for each such position at the check where you decided to keep it" in c
    assert "no `sell`, the stop and target untouched" in c
    assert "not a candidate the session skipped" in c and "not a day with no entry" in c
    assert "Give at least one `--input`" in c
    assert "builds no broker, sends no request and does not touch an order, a stop or a target" in c
    assert "is not a rule, a limit or evidence of an edge" in c


def test_a_refusal_or_failure_of_hold_add_never_stops_or_delays_an_order():
    c = " ".join(section(HOLD).split())
    assert "A refusal or failure of `hold add` never stops or delays an order" in c
    assert "never comes before a `buy` or a `sell`" in c and "never holds one up" in c
    assert "Never wait on it" in c and "not a failure in the sense of the step \"When a command fails\"" in c
    assert "writes nothing, is final for that look" in c


def test_the_hold_command_parses_with_the_real_options():
    seen = [(argv, line) for n, _p, argv, line in commands() if n == "daytrade_order.py" and argv[:1] == ["hold"]]
    assert len(seen) == 1
    argv, line = seen[0]
    a = dsk_order._parser().parse_args(argv)
    assert (a.command, a.hold_command) == ("hold", "add") and a.symbol and a.reason and a.input, line
    for kind, _ref, _time in a.input:
        assert kind in ("bars", "quote", "news", "filing", "scan", "clock"), line


def test_the_hold_section_adds_no_order_command_and_changes_no_never_line():
    sec = section(HOLD)
    assert "--dry" not in sec and "buy --decision" not in sec
    assert SKILL.index(f"## {HOLD}") < SKILL.index("## Never")
    assert "## End-of-session records (spec 40, A16)" in SKILL
