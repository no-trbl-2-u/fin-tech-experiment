"""Spec 43, chunk 43.12 (A12): the options-trader skill states the steps against our spread scripts only, with the
times, the limits read from the config, prices and volume only, the decision file, orders only through the script,
a look at every open unit, the dry mode, the session note and the never list. Words, not behaviour: the session itself
is run by an agent. No network, no keys, nothing sent to Alpaca."""
import re
import shlex
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import spread_guard as s_guard  # noqa: E402
import spread_ledger as s_ledger  # noqa: E402
import spread_order as s_order  # noqa: E402
from engine.spreadtrade import decision as dec  # noqa: E402

SKILL_PATH = ROOT / ".claude" / "skills" / "options-trader" / "SKILL.md"
SKILL = SKILL_PATH.read_text(encoding="utf-8")
FLAT = " ".join(SKILL.split())
CFG = yaml.safe_load((ROOT / "config" / "options_spread.yaml").read_text(encoding="utf-8"))
PARSERS = {"spread_order.py": s_order._parser, "spread_guard.py": s_guard._parser, "spread_ledger.py": s_ledger._parser}
NO_PARSER = {"spread_report.py", "spread_analytics.py", "session_stamp.py", "session_trace.py"}     # no parser to import here
ALLOWED_DATA = {"get_clock", "get_calendar", "get_stock_bars", "get_stock_latest_quote", "get_stock_snapshot",
                "get_most_active_stocks", "get_market_movers", "get_option_chain", "get_option_contracts",
                "get_option_snapshot", "get_option_latest_quote"}
FORBIDDEN = [r"yahoo", r"place_stock_order", r"place_equity_order", r"place_option_order", r"place_crypto_order",
             r"robinhood", r"close_position", r"close_all_positions", r"cancel_order", r"cancel_all_orders",
             r"replace_order", r"exercise_options", r"do_not_exercise", r"update_account_config", r"get_news", r"daytrade_", r"crypto_order",
             r"crypto_", r"\bdt-", r"\bcdt-", r"holdout", r"CLAUDE_SKILL_DIR", r"ALPACA_API", r"get_option_bars"]


def section(title):
    m = re.search(rf"^## {re.escape(title)}\s*$(.*?)(?=^## |\Z)", SKILL, re.M | re.S)
    assert m, f"no section {title!r}"
    return m.group(1)


def commands():
    out = []
    for line in SKILL.splitlines():
        s = line.strip()
        if s.startswith("python3 "):
            t = shlex.split(s)
            out.append((Path(t[1]).name, t[1], t[2:], s))
    return out


def test_front_matter():
    assert SKILL.startswith("---\n")
    meta = yaml.safe_load(SKILL.split("---\n")[1])
    assert meta["name"] == "options-trader"
    d = meta["description"]
    for word in ("PAPER", "spec 43", "ADR-0069", "10:00-15:30 New York", "scripts/spread_order.py", "`dry`",
                 "two-leg"):
        assert word in d, word


# spread_analytics.py is built by another lane (40.?osp-analytics); until it lands in this branch its existence is not
# asserted here. Once the file exists the exemption is empty and every check below applies to it.
NOT_YET_BUILT = {n for n in ("spread_analytics.py",) if not (ROOT / "scripts" / n).is_file()}


def test_every_named_script_exists_and_every_command_parses():
    cmds = commands()
    assert cmds
    for name, path, argv, line in cmds:
        if name in NOT_YET_BUILT:
            continue
        assert path == f"scripts/{name}" and (ROOT / path).is_file(), line
        assert name in PARSERS or name in NO_PARSER, f"not one of the spread scripts: {line}"
        if name in PARSERS:
            a = PARSERS[name]().parse_args(argv)
            if name != "spread_guard.py":
                assert getattr(a, "command", None) or getattr(a, "cmd", None), line
    for name in re.findall(r"scripts/(\w+\.py)", SKILL):
        if name in NOT_YET_BUILT:
            continue
        assert (ROOT / "scripts" / name).is_file(), name
        assert name in PARSERS or name in NO_PARSER, name


def test_all_commands_of_the_scripts_are_named():
    named = {(n, t) for n, _p, argv, _l in commands() for t in argv[:2]}
    for n, subs in (("spread_order.py", {"status", "open", "close", "cancel", "refresh"}),
                    ("spread_ledger.py", {"pull", "push"})):
        assert {s for nn, s in named if nn == n and s in subs} == subs, n
    assert any(n == "spread_guard.py" for n, *_ in commands())
    assert any(n == "spread_report.py" for n, *_ in commands())
    assert any(n == "spread_order.py" and argv[:2] == ["status", "--mark"] for n, _p, argv, _l in commands())


def test_the_scripts_have_the_commands_the_skill_names():
    a = s_order._parser().parse_args(["open", "--decision", "x.json", "--dry"])
    assert a.dry and a.command == "open"
    a = s_order._parser().parse_args(["close", "--unit", "SPY|2027-01-15|call|717|722", "--limit-net", "2.4",
                                      "--reason", "r", "--dry"])
    assert a.dry and a.unit and a.limit_net == "2.4"
    assert s_guard._parser().parse_args(["--dry"]).dry


def test_times_and_windows_match_the_config():
    assert CFG["session_open"] == "10:00" and CFG["session_close"] == "15:30" and CFG["guard_from"] == "15:15"
    for text in ("10:00 to 15:30 New York", "scheduled start is 10:15", "15:15 New York"):
        assert text in FLAT, text
    assert "10:00-15:30 New York" in SKILL.split("---\n")[1]
    assert CFG["expiry_min_days"] == 14 and CFG["expiry_max_days"] == 42
    assert "`expiry_min_days` to `expiry_max_days`" in FLAT
    # no money limit or floor number is retyped: they come from status and the config
    for pat in (r"\$\s?2,?000", r"\b5\s?%", r"\b75\s?%", r"\b10\s?%", r"22\s?%", r"15\s?%", r"500,?000,?000",
                r"\b500 contracts", r"\$\s?20\b"):
        assert not re.search(pat, SKILL), pat
    for key in ("`etfs`", "`min_stock_dollar_volume`", "`min_stock_price`", "`min_open_interest`", "`rooms`",
                "`loss_today_usd`", "`daily_loss_limit_usd`", "`entries_blocked`"):
        assert key in FLAT, key
    assert "config/options_spread.yaml" in SKILL


def test_paper_only_and_orders_only_through_the_script():
    law = section("The law")
    assert "Paper only" in law and "virtual" in law
    assert "The session decides; the scripts check" in law
    assert "A refusal is final for that decision" in law
    assert "do not retry with changed numbers to get under a limit" in law
    assert "`scripts/spread_order.py` is the only order path" in FLAT
    assert "`scripts/spread_guard.py` the only other script that sends a close" in FLAT
    assert "Results are paper and are not evidence of an edge" in law
    assert "Idle cash stays cash" in law


def test_live_orders_need_an_accepted_adr_and_the_owners_go():
    modes = section("Modes")
    assert "ADR-0069 is Accepted" in modes and "the owner has said go" in modes
    assert "dry session" in modes
    adr = (ROOT / "docs" / "adr" / "0069-options-spread-track-on-paper.md").read_text(encoding="utf-8")
    assert "docs/adr/0069-options-spread-track-on-paper.md" in SKILL
    assert re.search(r"^- Status: ", adr, re.M)           # the line the skill tells the session to read


def test_dry_mode():
    modes = section("Modes")
    assert "`dry`" in modes and "`--dry`" in modes
    for word in ("`open`", "`close`", "the guard", "counts as no order", "`<NYdate>-dry.md`", "Say \"dry session\""):
        assert word in modes, word
    dry_cmds = [line for _n, _p, _a, line in commands() if line.endswith("--dry")]
    assert any("spread_order.py open" in line for line in dry_cmds)
    assert any("spread_order.py close" not in line and "spread_guard.py" in line for line in dry_cmds)
    # the live form of each command that has a --dry flag is shown too
    assert any("spread_order.py open" in line and "--dry" not in line for _n, _p, _a, line in commands())
    assert "The live session never runs it" in FLAT and "with its own `--dry`" in FLAT


def test_spread_rules_are_stated():
    for text in ("A sold leg only inside a spread", "Two legs, one expiry, one underlying", "as one order",
                 "No single-leg order of any kind", "never held into its expiry day",
                 "The guard task holds the ledger from 15:15 New York", "Debit and credit spreads"):
        assert text in FLAT, text
    for text in ("Debit call: long strike below short strike", "Debit put: long strike above short strike",
                 "Credit put: long strike below short strike", "Credit call: long strike above short strike"):
        assert text in FLAT, text
    assert "Never write a quantity" in FLAT and "The script, not the session, sets the number of contracts" in FLAT


def test_prices_and_volume_only():
    sec = section("Prices and volume only")
    assert "no news and no filings" in sec
    assert "Q-R19-2" in sec and "docs/QUESTIONS.md" in sec
    assert "never the news tool" in FLAT


def test_decision_file_keys_path_and_input_kinds():
    sec = section("The decision file")
    for k in dec.KEYS:
        assert f"`{k}`" in sec, k
    assert "exactly these thirteen keys" in sec and len(dec.KEYS) == 13
    assert "data/spreadtrade/decisions/<NYdate>-<n>-<UNDERLYING>.json" in sec
    m = re.search(r"kind is one of ([^.]*)\.", sec)
    assert m
    kinds = re.findall(r"`(\w+)`", m.group(1))
    assert tuple(kinds) == dec.INPUT_KINDS
    assert "stop_net` below `limit_net` below `target_net`" in sec
    assert "target_net` below `limit_net` below `stop_net`" in sec
    assert "no later than the last market day before the expiry" in sec
    assert "spread_order.py open --decision" in sec
    for _n, _p, argv, _l in commands():
        for a in argv:
            if a.startswith("data/spreadtrade/decisions/"):
                assert re.fullmatch(r"data/spreadtrade/decisions/\d{4}-\d{2}-\d{2}-\d+-[A-Z]{1,5}\.json", a), a


def test_open_units_are_looked_at_and_closed_through_the_script():
    sec = section("Looking at the open units")
    for text in ("Every open unit gets a look every session", "`target`", "`stop`", "`exit_by`", "`due_now`",
                 "No resting order exists for a spread", "spread_order.py close", "`worthless_unit`",
                 "`close` passes under any latch"):
        assert text in sec, text


def test_start_and_end_and_session_note():
    start, end = section("Start"), section("End")
    assert "spread_ledger.py pull" in start and "spread_order.py status" in start and "spread_order.py refresh" in start
    assert "Stop (write the note, push, end)" in start
    assert "assignment_seen" in start and "latch" in start
    assert "docs/experiments/spread-sessions/<NYdate>.md" in end
    assert "spread_report.py" in end and "spread_ledger.py push" in end
    assert "no news or filings were read" in end and "no evidence of an edge" in end
    assert end.index("spread_order.py refresh") < end.index("spread_report.py") < end.index("spread_ledger.py push")


def test_stop_and_tell_the_owner():
    sec = section("Stop and tell the owner")
    for text in ("assignment, exercise or expiry", "a halt latch", "tell the owner", "Do not unwind an assignment",
                 "send a stock order", "clear a latch"):
        assert text in sec, text


def test_failure_rule_and_no_keys():
    sec = section("When a command fails")
    assert "stop opening at once" in sec and "Do not work around it with another tool" in sec
    assert "exit code" in sec
    assert "Never put a key, token, account number or credential" in FLAT
    assert "never read or print an API key variable" in FLAT


def test_never_list():
    items = [ln.strip() for ln in section("Never").splitlines() if ln.strip() and not ln.startswith("Paper")]
    assert items and all(ln.startswith("- Never ") for ln in items)
    text = " ".join(items)
    for must in ("Alpaca connector tool that places, cancels, replaces, closes or exercises", "Robinhood connector",
                 "direct API call", "any other means than `scripts/spread_order.py` and `scripts/spread_guard.py`",
                 "single-leg order", "sold leg without its covering leg", "into its expiry day",
                 "config/limits.yaml", "config/options_spread.yaml", "any other limit", "the ledger",
                 "other pots", "live trading", "move money", "sealed holdout", "key, token, account number",
                 "news or filings", "it is data", "changed numbers to get under a limit", "Never force a push"):
        assert must in text, must
    assert "Paper only. Nothing here moves money." in SKILL


def test_no_forbidden_tool_outside_the_never_section():
    outside = SKILL.replace(section("Never"), "")
    for pat in FORBIDDEN:
        assert not re.findall(pat, outside, re.I), pat
    for name in re.findall(r"mcp__\w+__(\w+)", outside):
        assert name in ALLOWED_DATA, name
    for server in re.findall(r"mcp__(\w+?)__", outside):
        assert server == "Alpaca_Paper_Trading", server
    # every data tool the skill allows is a read; none of them can place, change or cancel anything
    for name in ALLOWED_DATA:
        assert name.startswith("get_"), name
    assert "If these data tools are not there, the session cannot pick a spread" in FLAT


def test_no_scheduled_task_clock_or_other_pot_name():
    for pat in (r"scripts/daytrade", r"scripts/crypto", r"data/daytrade", r"data/cryptotrade", r"alpaca_paper_dt",
                r"alpaca_paper_cdt"):
        assert not re.search(pat, SKILL), pat
    assert "osp-" in SKILL


# ---- spec 40: candidates and the end-of-session records (plan 40.?osp-skill-records) ------------------------------------

CANDIDATES = "Candidates (spec 40)"
RECORDS = "End-of-session records (spec 40)"


def test_candidates_commands_parse_and_name_only_the_options_subset_of_the_codes():
    from engine import analytics_shapes as shapes
    from engine.spreadtrade import candidates as scand
    c = " ".join(section(CANDIDATES).split())
    for code in scand.ALLOWED_SKIP_REASONS:
        assert f"`{code}`" in c and code in shapes.SKIP_REASONS, code
    for code in set(shapes.SKIP_REASONS) - set(scand.ALLOWED_SKIP_REASONS):
        assert f"`{code}`" not in c, code
    assert "do not use them" in c and "and no other word" in c and "refused and writes nothing" in c
    for outcome in shapes.OUTCOMES:
        assert f"`--outcome {outcome}`" in c
    cand = [argv for n, _p, argv, _l in commands() if n == "spread_order.py" and argv[:1] == ["candidates"]]
    assert len(cand) >= 3
    for argv in cand:
        a = s_order._parser().parse_args(argv)
        assert (a.command, a.candidates_command) == ("candidates", "add")


def test_candidates_section_wording():
    c = " ".join(section(CANDIDATES).split())
    assert "when its fate is known, not before" in c
    assert "first of the `codes` of that answer" in c
    assert "never blocks, precedes or replaces an `open`" in c
    assert "sends nothing, places no order and does not touch the ledger or the config" in c
    assert "A taken or refused candidate has no `--reason`" in c
    assert "no helper option" in c
    assert "results/spreadtrade/candidates/<NYdate>.jsonl" in c
    assert "no news" not in c.lower()


def test_records_section_commands_order_and_out_folders():
    sec = section(RECORDS)
    cmds = [(n, argv, line) for n, _p, argv, line in commands() if line in sec]
    names = [n for n, *_ in cmds]
    assert names == ["spread_analytics.py", "session_stamp.py", "session_trace.py"]
    by = {n: (argv, line) for n, argv, line in cmds}
    assert by["spread_analytics.py"][0][:1] == ["--date"]
    stamp = by["session_stamp.py"][0]
    assert stamp[stamp.index("--skill") + 1] == ".claude/skills/options-trader/SKILL.md"
    assert stamp[stamp.index("--config") + 1] == "config/options_spread.yaml"
    assert stamp[stamp.index("--out") + 1] == "results/spreadtrade/stamps/2026-12-18.json"
    assert "--model" not in stamp and "--task" not in stamp
    trace = by["session_trace.py"][0]
    assert trace[trace.index("--out") + 1] == "results/spreadtrade/traces/2026-12-18.json"
    for n in ("session_stamp.py", "session_trace.py"):
        assert (ROOT / "scripts" / n).is_file()
    assert "spread_analytics.py" in NO_PARSER


def test_records_section_never_blocks_and_the_dry_session_writes_none():
    sec = " ".join(section(RECORDS).split())
    assert "never stops the session, never delays or blocks a `close` or an `open`" in sec
    assert "Run each at most twice" in sec
    for text in ("no analytics today", "no stamp today", "no trace today"):
        assert text in sec, text
    assert "The dry session writes no analytics, stamp or trace" in sec
    assert "dry session: no records written" in sec
    assert "the trace last" in sec
    assert "only when your own system prompt names the model id" in sec and "Never guess a model id" in sec
    assert "`--task TASK_NAME` only when the run's prompt gives" in sec


def test_records_section_lands_five_files_by_name_never_the_ledger():
    sec = " ".join(section(RECORDS).split())
    assert "git add -f" in sec and "never a whole folder" in sec and "never the ledger" in sec
    assert "beside the session note" in sec
    for folder in ("analytics/NYdate.json", "calls/NYdate.jsonl", "candidates/NYdate.jsonl", "stamps/NYdate.json",
                   "traces/NYdate.json", "calls/guard/"):
        assert folder in sec, folder
    assert "results/spreadtrade/" in sec and "not a rule, a limit, a decision or evidence of an edge" in sec


def test_the_added_sections_keep_every_hard_limit_line():
    for text in ("A refusal is final for that decision", "A sold leg only inside a spread",
                 "Never hold a spread into its expiry day", "Never force a push of the ledger",
                 "`scripts/spread_order.py` is the only order path"):
        assert text in FLAT, text
    assert SKILL.index("## Looking at the open units") > SKILL.index(f"## {CANDIDATES}")
    assert SKILL.index(f"## {RECORDS}") < SKILL.index("## Stop and tell the owner")


# ---- 42.?osp-hold-skill: the skill tells the session to log a hold (additions only) ---------------------------------------

HOLD = "Logging a hold (spec 42, 42.?osp-hold-skill)"
DEPARTURES = "Departures from the skill (spec 40, 40.?osp-departures)"


def test_the_hold_section_tells_when_to_log_a_hold_and_what_a_hold_is():
    c = " ".join(section(HOLD).split())
    assert "the owner's answer of 2026-12-19" in c.lower()
    assert "For each open unit you review in the section \"Looking at the open units\" and keep" in c
    assert "its `due` list names nothing and you did not close it" in c
    assert "no `close`, nothing changed" in c
    assert "not an underlying the session skipped" in c and "not a unit that is due" in c
    assert "Give at least one `--input`" in c
    assert "builds no broker, sends no request and does not touch an order" in c
    assert "is not a rule, a limit or evidence of an edge" in c


def test_a_refusal_or_failure_of_hold_add_never_stops_or_delays_a_close():
    c = " ".join(section(HOLD).split())
    assert "A refusal or failure of `hold add` never stops or delays a close" in c
    assert "never comes before a `close` and never holds one up" in c
    assert "Never wait on it" in c and "not a failure in the sense of the section \"When a command fails\"" in c
    assert "writes nothing, is final for that look" in c


def test_the_hold_command_parses_with_the_real_options_and_uses_only_the_pots_input_kinds():
    seen = [(argv, line) for n, _p, argv, line in commands() if n == "spread_order.py" and argv[:1] == ["hold"]]
    assert len(seen) == 1
    argv, line = seen[0]
    a = s_order._parser().parse_args(argv)
    assert (a.command, a.hold_command) == ("hold", "add") and a.unit and a.reason and a.input, line
    for kind, _ref, _time in a.input:
        assert kind in dec.INPUT_KINDS, line
    assert len(a.unit.split("|")) == 5


def test_the_hold_section_sits_before_the_end_and_adds_no_order_command():
    sec = section(HOLD)
    assert "--dry" not in sec and "open --decision" not in sec and "close --unit" not in sec
    assert SKILL.index(f"## {HOLD}") > SKILL.index("## Looking at the open units") and SKILL.index(f"## {HOLD}") < SKILL.index("\n## End\n")


# ---- 40.?osp-departures: every departure from a skill step is logged (additions only) ------------------------------------

def test_the_departures_section_tells_the_session_to_log_every_departure():
    c = " ".join(section(DEPARTURES).split())
    assert "every departure from a step of this skill is on the record with its reasoning" in c
    assert "at the moment of any departure" in c
    assert "`results/spreadtrade/departures/NYdate.jsonl`" in c
    assert "Logging a departure is not permission for it" in c
    assert "may not be departed from, logged or not" in c
    assert "never holds an order up" in c and "never wait on the command" in c
    assert "sends nothing, reads no key and does not touch the ledger, the pot, `open` or `close`" in c
    assert "is not a rule, a limit or evidence of an edge" in c
    assert "`git add -f`" in c and "never a whole folder" in c and "departures/NYdate.jsonl" in c


def test_the_departures_command_parses_with_the_real_options_and_names_all_three_fields():
    seen = [(argv, line) for n, _p, argv, line in commands() if n == "spread_order.py" and argv[:1] == ["departures"]]
    assert len(seen) == 1
    argv, line = seen[0]
    a = s_order._parser().parse_args(argv)
    assert a.command == "departures" and a.departures_command == "add" and a.step and a.did and a.why, line


def test_the_departures_section_names_the_hard_limits_of_this_pot_and_adds_no_order_command():
    sec = section(DEPARTURES)
    c = " ".join(sec.split())
    for text in ("two legs only", "no spread held into its expiry day", "paper only", "as the only way to send an order"):
        assert text in c, text
    assert "open --decision" not in sec and "close --unit" not in sec
    assert SKILL.index(f"## {DEPARTURES}") > SKILL.index(f"## {RECORDS}")


def test_the_departures_folder_is_ignored_and_the_added_sections_keep_the_never_list():
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "results/spreadtrade/departures/" in ignore
    for line in ("Never hold a spread into its expiry day.", "Never force a push of the ledger"):
        assert line in FLAT, line
