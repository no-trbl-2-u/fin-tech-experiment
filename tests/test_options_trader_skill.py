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
NO_PARSER = {"spread_report.py"}          # its parser is built inside main()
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


def test_every_named_script_exists_and_every_command_parses():
    cmds = commands()
    assert cmds
    for name, path, argv, line in cmds:
        assert path == f"scripts/{name}" and (ROOT / path).is_file(), line
        assert name in PARSERS or name in NO_PARSER, f"not one of the spread scripts: {line}"
        if name in PARSERS:
            a = PARSERS[name]().parse_args(argv)
            if name != "spread_guard.py":
                assert getattr(a, "command", None) or getattr(a, "cmd", None), line
    for name in re.findall(r"scripts/(\w+\.py)", SKILL):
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
