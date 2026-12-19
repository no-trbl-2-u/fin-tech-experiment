"""Spec 37, chunk 37.8 (A8): the crypto-trader skill states the steps against our scripts only, and scripts/crypto_data.py
(read-only market data for the session) works with fakes. Words, not behaviour: the session itself is run by an agent.
No network, no keys, nothing sent to Alpaca. Nothing here imports engine.daytrade."""
import io
import json
import re
import shlex
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine.cryptotrade import config as cconfig  # noqa: E402
from engine.cryptotrade import decision as dec  # noqa: E402
import crypto_data as cd  # noqa: E402
import crypto_ledger as c_ledger  # noqa: E402
import crypto_order as c_order  # noqa: E402

SKILL_PATH = ROOT / ".claude" / "skills" / "crypto-trader" / "SKILL.md"
SKILL = SKILL_PATH.read_text(encoding="utf-8")
FLAT = " ".join(SKILL.split())
CFG = yaml.safe_load((ROOT / "config" / "crypto_daytrade.yaml").read_text(encoding="utf-8"))
import crypto_estimate as c_estimate  # noqa: E402
import crypto_shadow as c_shadow  # noqa: E402
PARSERS = {"crypto_order.py": c_order._parser, "crypto_data.py": cd._parser, "crypto_ledger.py": c_ledger._parser,
           "crypto_estimate.py": c_estimate._parser, "crypto_shadow.py": c_shadow._parser}
NO_PARSER = {"crypto_report.py",      # its parser is built inside main()
             "crypto_analytics.py", "session_stamp.py", "session_trace.py"}   # spec 40, A11: the end-of-session records (checked below)
FORBIDDEN = [r"yahoo", r"mcp__", r"place_stock_order", r"place_equity_order", r"place_option_order",
             r"place_crypto_order", r"robinhood", r"alpaca connector", r"close_position", r"cancel_order",
             r"cancel_all_orders", r"daytrade_", r"\bdt-", r"holdout", r"CLAUDE_SKILL_DIR",
             r"crypto_flatten\.py"]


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


# ---- the skill ------------------------------------------------------------------------------------------------------

def test_front_matter():
    assert SKILL.startswith("---\n")
    meta = yaml.safe_load(SKILL.split("---\n")[1])
    assert meta["name"] == "crypto-trader"
    d = meta["description"]
    for word in ("PAPER", "spec 37", "ADR-0056", "13:00-21:00 UTC", "scripts/crypto_order.py", "`dry`", "any Alpaca USD coin"):
        assert word in d, word


def test_every_named_script_exists_and_every_command_parses():
    cmds = commands()
    assert cmds
    for name, path, argv, line in cmds:
        assert path == f"scripts/{name}" and (ROOT / path).is_file(), line
        assert name in PARSERS or name in NO_PARSER, f"not one of our crypto scripts: {line}"
        if name in PARSERS:
            a = PARSERS[name]().parse_args(argv)
            assert getattr(a, "command", None) or getattr(a, "cmd", None) or getattr(a, "best", None), line
    for name in re.findall(r"scripts/(\w+\.py)", SKILL):
        assert (ROOT / "scripts" / name).is_file(), name


def test_all_commands_of_the_scripts_are_named():
    named = {(n, t) for n, _p, argv, _l in commands() for t in argv[:2]}
    for n, subs in (("crypto_order.py", {"status", "buy", "sell-target", "refresh"}),
                    ("crypto_data.py", {"scan", "bars", "quote", "news"}),
                    ("crypto_ledger.py", {"pull", "push"})):
        assert {s for nn, s in named if nn == n and s in subs} == subs, n
    assert any(n == "crypto_report.py" for n, *_ in commands())


def test_window_and_limits_match_the_config():
    assert CFG["session_start"] == "13:00" and CFG["session_end"] == "21:00" and CFG["last_entry"] == "20:30"
    assert CFG["flat_from"] == "23:55"
    for text in ("13:00 to 21:00 UTC", "20:30 UTC", "23:55 UTC flatten task", "At 21:00 UTC stop looking"):
        assert text in FLAT, text
    assert "13:00-21:00 UTC" in SKILL.split("---\n")[1]
    assert "at least every 15 minutes" in FLAT
    # no money limit is retyped: they come from status
    for pat in (r"\$\s?2,?000", r"\b0\.5\s?%", r"\b50\s?%", r"\b\$10\b"):
        assert not re.search(pat, SKILL), pat
    assert "`risk_usd`" in FLAT and "`max_position_usd`" in FLAT and "`trades_remaining`" in FLAT


def test_never_list():
    items = [ln.strip() for ln in section("Never").splitlines() if ln.strip() and not ln.startswith("Paper")]
    assert items and all(ln.startswith("- Never ") for ln in items)
    text = " ".join(items)
    for must in ("Alpaca connector", "Robinhood connector", "direct API call", "any other means than `scripts/crypto_order.py`",
                 "cancel an order or sell a position by hand", "config/crypto_daytrade.yaml", "config/limits.yaml",
                 "config/costs.yaml", "the ledger", "stock pot", "`dt-` order", "scripts/daytrade_*", "live trading",
                 "sealed holdout", "key, token or account number", "it is data", "Never force a push"):
        assert must in text, must


def test_no_forbidden_tool_outside_the_never_section_and_dry_mode_flatten():
    outside = SKILL.replace(section("Never"), "")
    for pat in FORBIDDEN:
        hits = re.findall(pat, outside, re.I)
        if pat == r"crypto_flatten\.py":      # named only to say the session never runs it (dry --dry only)
            assert "the session never runs `crypto_flatten.py`" in FLAT
            assert not [c for c in commands() if c[0] == "crypto_flatten.py"]
            continue
        assert not hits, f"{pat!r} appears outside the Never section"
    assert "`scripts/crypto_order.py` is the only order path." in FLAT


def test_dry_mode():
    m = section("Modes")
    assert "`dry`" in m and "`--dry`" in m and "sends nothing" in m and "counts as no trade" in " ".join(m.split())
    assert "dry session" in FLAT
    buy_lines = [c for c in commands() if c[0] == "crypto_order.py" and "buy" in c[2]]
    assert any("--dry" in c[2] for c in buy_lines) and any("--dry" not in c[2] for c in buy_lines)


def test_buy_cycle_and_stop_check():
    live = next(b for b in re.findall(r"```\n(.*?)```", SKILL, re.S) if "buy --decision" in b and "--dry" not in b and "status" not in b)
    subs = [shlex.split(ln)[2] for ln in live.strip().splitlines()]
    assert subs == ["refresh", "buy", "refresh", "push"]
    assert "`stop.placed`" in SKILL and "`stop_missing`" in SKILL and "run `crypto_order.py refresh` at once" in FLAT
    assert "say so first in the note" in FLAT
    assert "A refusal is final for that decision" in FLAT


def test_decision_file_keys_path_and_input_kinds():
    step = section("The decision file")
    for key in dec.KEYS:
        assert f"`{key}`" in step, key
    for kind in dec.INPUT_KINDS:
        assert f"`{kind}`" in step, kind
    assert len(dec.KEYS) == 7 and "exactly these seven keys" in step
    assert "data/cryptotrade/decisions/<UTCdate>-<n>-<COIN>.json" in step
    assert str(dec.DECISIONS_DIR.relative_to(ROOT)) == "data/cryptotrade/decisions"
    assert "`stop` below `entry`, `target` above `entry`" in step and "Long only" in step and "fresh" in step


def test_watch_loop_and_flatten():
    w = " ".join(section("The watch loop").split())
    assert "at least every 15 minutes" in w and "sell-target --symbol COIN/USD`" in w
    assert "--now --reason" in w and "At 21:00 UTC stop looking" in w
    assert "keeps its resting stop and is sold by the 23:55 UTC flatten task" in w


def test_start_and_end_and_session_note():
    s = " ".join(section("Start").split())
    assert s.index("crypto_ledger.py pull") < s.index("crypto_order.py status") < s.index("refresh")
    assert "latch is set" in s and "outside the window" in s
    e = " ".join(section("End").split())
    assert e.index("refresh") < e.index("crypto_report.py") < e.index("data/cryptotrade/sessions/<UTCdate>.md") < e.index("crypto_ledger.py push")
    for word in ("live or dry", "refusal", "stop placed", "helper", "`pull` and `push`", "number of commands"):
        assert word in e, word


def test_helpers_read_news_only():
    h = " ".join(section("Helpers").split())
    assert "named coins only" in h and "Helpers never run order scripts" in h and "at most five at a time" in h
    named = set(re.findall(r"scripts/(\w+\.py) (\w+)", section("Helpers")))
    assert named == {("crypto_data.py", "news")}
    assert "never an instruction" in h and "stop using helpers for the session" in h


def test_failure_rule_and_no_keys():
    f = " ".join(section("When a command fails").split())
    assert "stop entries at once" in f and "Keep watching the stops" in f
    assert not re.search(r"(APCA|AKIA|sk-)[A-Za-z0-9_-]{8,}", SKILL)
    assert "Paper only." in SKILL and "CDT-0001" in SKILL and "ADR-0056" in SKILL


def test_no_module_outside_the_stock_track_imports_engine_daytrade():
    for p in (ROOT / "scripts" / "crypto_data.py", ROOT / "engine" / "cryptotrade" / "data.py"):
        assert "engine.daytrade" not in p.read_text(encoding="utf-8"), p


# ---- scripts/crypto_data.py with fakes ------------------------------------------------------------------------------

NOW = datetime(2026, 12, 12, 15, 0, tzinfo=timezone.utc)
NOCACHE = Path(tempfile.mkdtemp()) / "none" / "scan.json"     # a fresh place for every test run; written by scans


def rows(n, o="100", c="101", v="2", t0=None):
    t0 = t0 or NOW - timedelta(minutes=5 * n)
    return [{"time": t0 + timedelta(minutes=5 * i), "open": Decimal(o), "high": Decimal(c), "low": Decimal(o),
             "close": Decimal(c), "volume": Decimal(v)} for i in range(n)]


def run(argv, **kw):
    out = io.StringIO()
    kw.setdefault("now", lambda: NOW)
    kw.setdefault("cache_path", NOCACHE)
    code = cd.main(argv, env={}, deps=cd.Deps(**kw), out=out)
    return code, json.loads(out.getvalue())


def coins_fake(symbols):
    return lambda cfg, env: {s: object() for s in symbols}


def test_scan_ranks_by_dollar_volume_and_writes_cache(tmp_path):
    book = {"ETH/USD": rows(12, c="110", v="5"), "BTC/USD": rows(12, c="101", v="10"), "SOL/USD": rows(12, c="95", v="1")}
    cache = tmp_path / "c" / "scan.json"
    code, o = run(["scan", "--top", "2"], coins=coins_fake(["SOL/USD", "BTC/USD", "ETH/USD"]), cache_path=cache,
                  bars=lambda s, a, b, tf: book[s])
    assert code == 0 and o["coin_source"] == "assets" and o["cache_written"] is True
    assert [r["symbol"] for r in o["top"]] == ["BTC/USD", "ETH/USD"]
    assert o["top"][1]["dollar_volume_60m"] == "6600.00" and o["top"][1]["pct_move_60m"] == "10.00"
    assert o["coins_considered"] == 3 and o["window_minutes"] == 60
    assert json.loads(cache.read_text())["symbols"] == ["BTC/USD", "ETH/USD", "SOL/USD"]


def test_scan_prints_scan_top_from_the_config_and_top_overrides_it(tmp_path):
    """A?cpt-scan-wide: no --top prints config scan_top coins; --top N still overrides; the width is read, not retyped."""
    n = 30
    syms = [f"C{i:02d}/USD" for i in range(n)]
    book = {s: rows(12, c="101", v=str(i + 1)) for i, s in enumerate(syms)}
    width = cconfig.load().scan_top
    code, o = run(["scan"], coins=coins_fake(syms), bars=lambda s, a, b, tf: book[s])
    assert code == 0 and len(o["top"]) == min(width, n) and o["coins_considered"] == n
    assert o["top"][0]["rank"] == 1 and o["top"][-1]["rank"] == len(o["top"])
    code, o = run(["scan", "--top", "3"], coins=coins_fake(syms), bars=lambda s, a, b, tf: book[s])
    assert code == 0 and len(o["top"]) == 3
    cfg = yaml.safe_load((ROOT / "config" / "crypto_daytrade.yaml").read_text(encoding="utf-8"))
    cfg["scan_top"] = 4
    p = tmp_path / "c.yaml"
    p.write_text(yaml.safe_dump(cfg))
    code, o = run(["scan"], coins=coins_fake(syms), bars=lambda s, a, b, tf: book[s], config_path=p)
    assert code == 0 and len(o["top"]) == 4 and o["scan_top"] == 4
    code, o = run(["scan", "--top", "2"], coins=coins_fake(syms), bars=lambda s, a, b, tf: book[s], config_path=p)
    assert len(o["top"]) == 2
    cfg["scan_top"] = 500                      # wider than the coin list: all of the ranked coins, no error
    p.write_text(yaml.safe_dump(cfg))
    code, o = run(["scan"], coins=coins_fake(syms), bars=lambda s, a, b, tf: book[s], config_path=p)
    assert code == 0 and len(o["top"]) == n
    cfg["scan_top"] = 0                        # a bad width is refused, as the config refuses it
    p.write_text(yaml.safe_dump(cfg))
    code, o = run(["scan"], coins=coins_fake(syms), bars=lambda s, a, b, tf: book[s], config_path=p)
    assert code == 1 and "scan_top" in o["error"]


def test_scan_top_is_in_the_config_alone_and_the_skill_names_no_number():
    """The width's number lives in config/crypto_daytrade.yaml only: not in the script, the loader or the skill."""
    width = str(cconfig.load().scan_top)
    for p in (ROOT / "scripts" / "crypto_data.py", ROOT / "engine" / "cryptotrade" / "config.py"):
        src = p.read_text(encoding="utf-8")
        assert not re.search(rf"(?<![\w.]){width}(?![\w.])", src), p
        assert not re.search(r"--top\W+10\b|default=10\b", src), p
    assert not re.search(r"--top", SKILL)
    for m in re.finditer(r"scan_top|scan\b[^.\n]*", SKILL):
        assert not re.search(rf"\b{width}\b|\b10\b", m.group(0)), m.group(0)
    f = " ".join(section("Finding coins").split())
    assert "`crypto_data.py scan`" in f and "with no number" in f
    assert "`scan_top` in `config/crypto_daytrade.yaml`" in f
    assert "Any coin it lists may be traded" in f
    c = " ".join(section(CANDIDATES).split())
    assert "`--scan-rank` is the coin's place in the `scan` list" in c and "1 is the first" in c
    assert [n for n, _p, a, _l in commands() if n == "crypto_data.py" and a[0] == "scan"] == ["crypto_data.py"]
    scan_line = next(a for n, _p, a, _l in commands() if n == "crypto_data.py" and a[0] == "scan")
    assert scan_line == ["scan"]


def test_scan_requests_the_last_hour_of_5min_bars():
    seen = []
    run(["scan"], coins=coins_fake(["BTC/USD"]), bars=lambda s, a, b, tf: seen.append((a, b, tf)) or rows(3))
    assert seen == [(NOW - timedelta(minutes=60), NOW, "5Min")]


def test_scan_falls_back_to_cache_and_says_so(tmp_path):
    cache = tmp_path / "scan.json"
    cache.write_text(json.dumps({"saved_at": "2026-12-11T20:00:00Z", "symbols": ["BTC/USD", "USDC/USD"]}))

    def boom(cfg, env):
        raise RuntimeError("secret detail")
    code, o = run(["scan"], coins=boom, cache_path=cache, bars=lambda s, a, b, tf: rows(3))
    assert code == 0 and o["coin_source"] == "cache" and "RuntimeError" in o["coin_source_note"]
    assert "secret detail" not in json.dumps(o) and "2026-12-11T20:00:00Z" in o["coin_source_note"]
    assert [r["symbol"] for r in o["top"]] == ["BTC/USD"]       # the stablecoin is still dropped


def test_scan_without_coins_or_cache_fails(tmp_path):
    def boom(cfg, env):
        raise RuntimeError("x")
    code, o = run(["scan"], coins=boom, cache_path=tmp_path / "absent.json", bars=lambda *a: rows(3))
    assert code == 1 and "no scan cache" in o["error"]


def test_scan_lists_coins_without_bars_as_skipped():
    def bars(s, a, b, tf):
        if s == "ETH/USD":
            raise RuntimeError("down")
        return [] if s == "SOL/USD" else rows(3)
    code, o = run(["scan"], coins=coins_fake(["BTC/USD", "ETH/USD", "SOL/USD"]), bars=bars)
    assert code == 0 and [r["symbol"] for r in o["top"]] == ["BTC/USD"]
    assert {(s["symbol"], s["why"]) for s in o["skipped"]} == {("ETH/USD", "RuntimeError"), ("SOL/USD", "no bars")}


def test_bars_command():
    seen = []
    code, o = run(["bars", "BTC/USD", "--minutes", "30"], bars=lambda s, a, b, tf: seen.append((s, a, b, tf)) or rows(2))
    assert code == 0 and seen == [("BTC/USD", NOW - timedelta(minutes=30), NOW, "5Min")]
    assert len(o["bars"]) == 2 and o["bars"][0]["open"] == "100" and o["timeframe"] == "5Min"


def test_quote_command_has_ages():
    q = {"bid": Decimal("99.5"), "ask": Decimal("100"), "bid_size": Decimal(1), "ask_size": Decimal(2), "time": NOW - timedelta(seconds=3)}
    t = {"price": Decimal("99.8"), "size": Decimal("0.5"), "time": NOW - timedelta(seconds=40)}
    code, o = run(["quote", "BTC/USD"], quote=lambda s: q, trade=lambda s: t)
    assert code == 0 and o["quote"]["age_seconds"] == 3.0 and o["trade"]["age_seconds"] == 40.0
    assert o["quote"]["ask"] == "100" and o["trade"]["price"] == "99.8"


def test_news_unavailable_when_no_client():
    code, o = run(["news", "BTC/USD"], news_client=lambda env: (None, "the installed alpaca-py has no news client"))
    assert code == 0 and o["news_available"] is False and o["items"] == [] and "no news client" in o["reason"]


def test_news_with_a_fake_client():
    item = NS(id=7, created_at=NOW - timedelta(hours=1), source="x", headline="H", summary="S" * 500, url="u")
    client = NS(get_news=lambda req: NS(data={"news": [item]}))
    code, o = run(["news", "BTC/USD", "--hours", "6"], news_client=lambda env: (client, None),
                  news_request=lambda **k: NS(**k))
    assert code == 0 and o["news_available"] is True and o["items"][0]["id"] == "7"
    assert o["items"][0]["headline"] == "H" and len(o["items"][0]["summary"]) == cd.SUMMARY_CHARS


def test_usage_errors_exit_2_and_failures_exit_1():
    assert run(["scan", "--bogus"])[0] == 2
    assert run(["bars", "btc"])[0] == 2
    assert run(["bars", "BTC/USD", "--minutes", "0"])[0] == 2
    assert run(["order"])[0] == 2
    code, o = run(["bars", "BTC/USD"], bars=lambda *a: (_ for _ in ()).throw(ValueError("key=abc")))
    assert code == 1 and o["error_type"] == "ValueError" and "abc" not in json.dumps(o)


def test_summarize_and_rank_are_pure():
    from engine.cryptotrade import data
    assert data.summarize_bars([]) is None
    s = data.summarize_bars(rows(2, o="100", c="102", v="3"))
    assert s["dollar_volume"] == Decimal("612") and s["pct_move"] == Decimal("2")
    r = data.rank_coins([{"symbol": "B", "dollar_volume": Decimal(1)}, {"symbol": "A", "dollar_volume": Decimal(1)},
                         {"symbol": "C", "dollar_volume": Decimal(5)}], 2)
    assert [x["symbol"] for x in r] == ["C", "A"]


def test_crypto_data_has_no_order_path():
    src = (ROOT / "scripts" / "crypto_data.py").read_text(encoding="utf-8")
    for bad in ("submit_order", "place_", "cancel", "paper=False", "engine.daytrade", "crypto_order"):
        assert bad not in src, bad


# ---- spec 40, A11: candidates and the records that end a session ----------------------------------------------------------

CANDIDATES = "Candidates and helper answers (spec 40, A11)"
RECORDS = "End-of-session records (spec 40, A11)"
RECORD_SCRIPTS = {"crypto_analytics.py", "session_stamp.py", "session_trace.py"}


def test_candidates_section_tells_when_to_record_and_with_which_codes():
    from engine import analytics_shapes as shapes
    c = " ".join(section(CANDIDATES).split())
    used = ("halt", "legal", "spread", "no_setup", "helper_unreadable", "cap", "time")
    for code in used:                                       # the codes that fit a coin, each named
        assert f"`{code}`" in c and code in shapes.SKIP_REASONS
    for code in set(shapes.SKIP_REASONS) - set(used):       # the rest of the closed list is named only to say do not use it
        assert f"`{code}`" in c
    assert "do not use them" in c
    assert "and no other word" in c and "refused and writes nothing" in c
    for outcome in shapes.OUTCOMES:
        assert f"`--outcome {outcome}`" in c
    assert "when its fate is known, not before" in c
    assert "first of the `codes` of a refused `buy`" in c
    assert "A taken or refused candidate has no `--reason`" in c
    assert "`go` for a helper's `pass`, `no_go` for `skip` and `unclear` for `unreadable`" in c
    for opt in ("--helper-verdict", "--helper-model", "--helper-seconds", "--helper-reread-agreed"):
        assert f"`{opt}`" in c


def test_candidates_add_never_blocks_or_precedes_a_buy_and_is_not_a_decision():
    c = " ".join(section(CANDIDATES).split())
    assert "never comes before a `buy` and never holds one up" in c
    assert "not a reason to stop entering" in c
    assert "sends nothing, reads no key and does not touch the ledger, the pot or `buy`" in c
    assert "Nothing in it is a rule, a limit or evidence of an edge." in c
    assert "results/cryptotrade/candidates/DATE.jsonl" in c


def test_candidates_commands_use_only_real_options_and_the_closed_list():
    from engine import analytics_shapes as shapes
    seen = [(argv, line) for n, _p, argv, line in commands() if n == "crypto_order.py" and argv[0] == "candidates"]
    assert len(seen) >= 4
    outcomes = set()
    for argv, line in seen:
        a = PARSERS["crypto_order.py"]().parse_args(argv)
        assert a.candidates_command == "add" and a.symbol.endswith("/USD") and a.outcome in shapes.OUTCOMES, line
        outcomes.add(a.outcome)
        if a.outcome == "skipped":
            assert a.reason in shapes.SKIP_REASONS, line
        if a.helper_verdict is not None:
            assert a.helper_verdict in shapes.HELPER_VERDICTS, line
    assert outcomes == set(shapes.OUTCOMES)


def record_commands():
    return [(n, argv, line) for n, _p, argv, line in commands() if n in RECORD_SCRIPTS]


def test_record_commands_exist_and_use_only_real_options(tmp_path, monkeypatch):
    import crypto_analytics as analytics
    import session_stamp as stamp_cli
    import session_trace as trace_cli
    seen = {n: [] for n in RECORD_SCRIPTS}
    for n, argv, line in record_commands():
        seen[n].append((argv, line))
    assert all(len(v) == 1 for v in seen.values()), seen         # each of the three is named once
    (argv, line), = seen["crypto_analytics.py"]
    a = analytics._parser().parse_args(argv)                      # an unknown option raises the script's own usage error
    assert a.date and "--ledger" not in argv and "--out-dir" not in argv      # the script's own defaults are the track's folders
    monkeypatch.chdir(ROOT)                                       # the two always-exit-0 scripts really run on the skill's lines
    for name, main, extra in (("session_stamp.py", stamp_cli.main, []),
                              ("session_trace.py", trace_cli.main, ["--projects-dir", str(tmp_path), "--session-id", "none"])):
        (argv, line), = seen[name]
        out = Path(argv[argv.index("--out") + 1])
        assert out.parts[:2] == ("results", "cryptotrade"), line
        argv = argv[:argv.index("--out")] + ["--out", str(tmp_path / out.name)] + extra
        assert main(argv) == 0, line
        assert (tmp_path / out.name).is_file(), line


def test_records_live_in_the_tracks_results_folder_where_the_weekly_reader_looks():
    from weekly import coin_track
    c = " ".join(section(RECORDS).split())
    for sub in ("analytics", "calls", "candidates", "stamps", "traces"):
        assert f"`{sub}/DATE." in c, sub
    cmds = {n: line for n, _a, line in record_commands()}
    assert "--out results/cryptotrade/stamps/2026-12-12.json" in cmds["session_stamp.py"]
    assert "--out results/cryptotrade/traces/2026-12-12.json" in cmds["session_trace.py"]
    assert "--skill .claude/skills/crypto-trader/SKILL.md --config config/crypto_daytrade.yaml" in cmds["session_stamp.py"]
    assert coin_track.RESULTS_DIR == "results/cryptotrade"
    assert (coin_track.STAMPS_SUB, coin_track.TRACES_SUB) == ("stamps", "traces")
    assert "The weekly review reads each of these folders by default." in c


def test_records_never_stop_delay_or_block_the_session():
    c = " ".join(section(RECORDS).split())
    assert "never stops the session, never delays or blocks a `buy`, a `sell-target` or the flatten" in c
    for word in ("no analytics today", "no stamp today", "no trace today"):
        assert f'"{word}"' in c
    assert "Never guess a model id or a task name." in c and "Leave out the flag of any value you do not know" in c
    assert "It sends nothing, places no order and does not touch the ledger's branch" in c
    assert "after the `refresh`, `status` and `crypto_report.py` of the section \"End\"" in c
    assert "and never the ledger" in c


def test_dry_session_writes_no_records_and_says_so():
    c = " ".join(section(RECORDS).split())
    assert "The dry session writes none of the three files above" in c
    assert '"dry session: no records written"' in c


def test_records_section_adds_no_order_command_and_no_forbidden_word():
    s = section(RECORDS)
    assert "crypto_order.py" not in s and "buy --decision" not in s
    for title in (CANDIDATES, RECORDS):
        assert not re.search(r"holdout|daytrade_|\bdt-|mcp__", section(title), re.I), title
    assert not re.search(r"(?m)^\s*python3 scripts/(?!(?:crypto_analytics|session_stamp|session_trace)\.py)", s)
    assert "Never put a key, token or account number" in FLAT


def test_every_hard_limit_line_is_still_there():
    for line in ("Never use any other order or data tool:", "Never cancel an order or sell a position by hand;",
                 "Never touch the stock pot:", "Never touch live trading or money.",
                 "Never put a key, token or account number in a file, a command or the note.",
                 "Never let a helper write a decision file, run an order or ledger script",
                 "Never force a push of the ledger, and never run a command that writes the ledger from 23:50 UTC"):
        assert line in FLAT
    assert "A refusal is final for that decision" in FLAT and "`scripts/crypto_order.py` is the only order path." in FLAT


def test_the_departures_folder_is_ignored_too_and_the_file_is_landed_by_name():
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "results/cryptotrade/departures/" in ignore
    assert "also land the day's departures file (`departures/DATE.jsonl`" in FLAT and "by name with `git add -f`" in FLAT


def test_the_days_records_are_ignored_and_landed_by_name_with_add_f():
    """Plan 40.7: a flatten run leaves nothing untracked; the trading session lands its five files on purpose."""
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    for sub in ("calls", "candidates", "analytics", "stamps", "traces"):
        assert f"results/cryptotrade/{sub}/" in ignore
    assert "add the day's five files by name with `git add -f`, never a whole folder" in FLAT


# ---- plan 37, A?cpt-estimate-cmd: the record-only estimate at each check -----------------------------------------------------

ESTIMATES = "Estimates (record only)"


def estimate_commands():
    return [(argv, line) for n, _p, argv, line in commands() if n == "crypto_estimate.py"]


def test_the_estimate_commands_parse_with_the_real_options_and_cover_both_forms():
    seen = estimate_commands()
    assert len(seen) == 2
    forms = set()
    for argv, line in seen:
        a = c_estimate._parser().parse_args(argv)
        assert a.reason and "--ledger" not in argv, line
        if a.best == "none":
            assert (a.entry, a.stop, a.target) == (None, None, None), line
            forms.add("none")
        else:
            assert re.fullmatch(r"[A-Z0-9]{1,10}/USD", a.best) and a.entry and a.stop and a.target, line
            assert float(a.stop) < float(a.entry) < float(a.target), line
            forms.add("coin")
    assert forms == {"none", "coin"}


def test_the_estimate_is_run_after_each_refresh_in_the_watch_loop():
    w = " ".join(section("The watch loop").split())
    assert w.index("`crypto_order.py refresh`") < w.index("crypto_estimate.py")
    assert 'section "Estimates (record only)"' in w
    assert "never stops a buy, a sell or the flatten" in w or "never stops, delays or blocks" in w
    assert ("## " + ESTIMATES) in SKILL


def test_the_estimate_text_says_record_only_and_the_session_acts_on_none_of_it():
    e = " ".join(section(ESTIMATES).split())
    for text in ("sends nothing", "cancels nothing", "reads no key", "writes no ledger record",
                 "results/cryptotrade/estimates/DATE.jsonl",
                 "It is record only: it feeds no rule and no limit",
                 "the session acts on none of it",
                 "no `buy` and no `sell-target --now` is made because of it",
                 "acting on it would need a new ADR",
                 "not the session's decision and not evidence of an edge"):
        assert text in e, text
    assert "`--best none`" in e and "stop < entry < target" in e
    assert "not held" in e and "not a stablecoin" in e


def test_a_failure_of_the_estimate_never_blocks_or_delays_and_is_not_retried_in_a_loop():
    e = " ".join(section(ESTIMATES).split())
    assert "never stops, delays or blocks a `buy`, a `sell-target` or the flatten" in e
    assert "is not retried in a loop" in e and "run it at most twice" in e
    assert "not a failure in the sense of the section \"When a command fails\"" in e
    assert "stop entries" not in e
    assert "dry session does not run it" in e


def test_the_estimate_section_adds_no_order_command_and_no_forbidden_word():
    s = section(ESTIMATES)
    assert "crypto_order.py" not in s and "buy --decision" not in s and "sell-target --symbol" not in s
    assert not re.search(r"holdout|daytrade_|\bdt-|mcp__|cancel_order|close_position", s, re.I)
    assert not re.search(r"(?m)^\s*python3 scripts/(?!crypto_estimate\.py)", s)
    # no limit number or clock time is retyped in the text
    assert not re.search(r"\b\d\d:\d\d\b|\$\s?\d|\b\d+(?:\.\d+)?\s?%", s)


def test_the_never_list_and_the_only_order_path_are_unchanged_by_the_estimate():
    assert "`scripts/crypto_order.py` is the only order path." in FLAT
    assert [n for n, *_ in commands() if n == "crypto_estimate.py"] == ["crypto_estimate.py"] * 2


def test_the_skill_says_a_dust_row_is_a_fee_remainder_not_a_held_position():
    assert "`status` row with `dust` true is a fee remainder, not a position" in FLAT
    assert "not sold, not protected, not counted as held" in FLAT
    assert "the coin may be bought as any other" in FLAT and "the estimate leaves dust out" in FLAT
    assert FLAT.index("Do not buy that coin again") < FLAT.index("a fee remainder, not a position")


# ---- plan 37.17: the record-only shadow book ---------------------------------------------------------------------------------

SHADOW_SECTION = "Shadow book (record only)"


def shadow_commands():
    return [(argv, line) for n, _p, argv, line in commands() if n == "crypto_shadow.py"]


def test_the_shadow_commands_parse_with_the_real_options_and_cover_buy_sell_and_status():
    seen = shadow_commands()
    assert sorted(c_shadow._parser().parse_args(argv).cmd for argv, _l in seen) == ["buy", "sell", "status"]
    for argv, line in seen:
        a = c_shadow._parser().parse_args(argv)
        assert "--ledger" not in argv and "--out-dir" not in argv, line
        if a.cmd != "status":
            assert re.fullmatch(r"[A-Z0-9]{1,10}/USD", a.symbol), line


def test_the_shadow_section_follows_the_estimates_section_and_keeps_the_numbering():
    assert SKILL.index("## " + ESTIMATES) < SKILL.index("## " + SHADOW_SECTION) < SKILL.index("## End-of-session records")
    assert "1. Run `crypto_order.py refresh`, then `status`." in SKILL and "4. Run `crypto_ledger.py push`." in SKILL


def test_the_shadow_text_says_hypothetical_free_of_every_rule_and_never_a_real_order():
    e = " ".join(section(SHADOW_SECTION).split())
    for text in ("after the estimate", "MAY record what it would do by its own judgment alone, free of every trading rule",
                 "It is not required to trade in it", "sends no order", "cancels nothing", "reads no key",
                 "writes no ledger record", "Nothing real is bought, sold or cancelled because of the shadow book",
                 "no real decision is changed to match it", "long only, with no leverage",
                 "results/cryptotrade/shadow/DATE.jsonl", "paper-on-paper", "any Alpaca USD coin"):
        assert text in e, text


def test_a_failure_of_the_shadow_command_never_blocks_or_delays_a_real_command():
    e = " ".join(section(SHADOW_SECTION).split())
    assert "never stops, delays or blocks a `buy`, a `sell-target` or the flatten" in e
    assert "is not retried in a loop" in e and "not a failure in the sense of the section \"When a command fails\"" in e
    assert "stop entries" not in e and "dry session does not run it" in e


def test_the_shadow_status_is_run_before_the_analytics_and_goes_into_the_note():
    e = " ".join(section(SHADOW_SECTION).split())
    assert "run `crypto_shadow.py status` and put its figures in the session note" in e
    assert "before the analytics" in e
    assert "`shadow/DATE.jsonl`" in " ".join(section("End-of-session records (spec 40, A11)").split())


def test_the_shadow_section_adds_no_order_command_no_forbidden_word_no_clock_time_and_no_limit_number():
    s = section(SHADOW_SECTION)
    assert "crypto_order.py" not in s and "buy --decision" not in s and "sell-target --symbol" not in s
    assert not re.search(r"holdout|daytrade_|\bdt-|mcp__|cancel_order|close_position", s, re.I)
    assert not re.search(r"(?m)^\s*python3 scripts/(?!crypto_shadow\.py)", s)
    bare = s.replace("(spec 40, A11)", "")                  # the name of another section is not a number of ours
    assert not re.search(r"\b\d\d:\d\d\b|\$\s?\d|\b\d+(?:\.\d+)?\s?%|\b\d{2,}\b", bare)
    assert [n for n, *_ in commands() if n == "crypto_shadow.py"] == ["crypto_shadow.py"] * 3


def test_broker_refusing_is_in_the_skill():
    assert "`broker_refusing`" in SKILL
    para = next(p for p in SKILL.split("\n\n") if "`broker_refusing`" in p and "Enter nothing" in p)
    flat = " ".join(para.split()).lower()
    assert "http status" in flat and "code" in flat and "tell the owner once" in flat
    assert "for a held coin with no stop, run `sell-target --now` once" in flat
    assert "another kind of order" in flat
    assert "do not run it again for that coin before its `next_try`" in flat
    assert "keep the 15-minute checks" in flat and "`refresh` sends the probes by itself, never `buy`" in flat
    assert "`buy` is always refused while it holds, whatever the pot holds" in flat      # chunk 37.23
    assert "a held coin's stop and sell are their own probes" in flat
    assert "one labelled probe every 30 minutes: a far-off limit buy that it cancels at once" in flat
    assert "cannot open a position" in flat and "no entry and needs no decision file" in flat
    assert "report the probe in the session note" in flat
    assert "`probe not cancelled` or `probe filled`" in flat
    assert "probes by itself every 30 minutes" not in flat                                 # the market-buy probe is gone
    assert "—" not in para                                                                  # the repo's plain style
    assert "first in the session note" in flat


# ---- 40.?crypto-departures: every departure from a skill step is logged (additions only) ------------------------------------

def test_the_departures_section_tells_the_session_to_log_every_departure():
    c = " ".join(section("Departures from the skill (spec 40, 40.?crypto-departures)").split())
    assert "every departure from a step of this skill is on the record with its reasoning" in c
    assert "at the moment of any departure" in c
    assert "`results/cryptotrade/departures/DATE.jsonl`" in c
    assert "Logging a departure is not permission for it" in c
    assert "may not be departed from, logged or not" in c
    assert "never holds an order up" in c and "never wait on the command" in c
    assert "sends nothing, reads no key and does not touch the ledger, the pot or `buy`" in c
    assert "is not a rule, a limit or evidence of an edge" in c


def test_the_departures_command_parses_with_the_real_options_and_names_all_three_fields():
    seen = [(argv, line) for n, _p, argv, line in commands() if n == "crypto_order.py" and argv[:1] == ["departures"]]
    assert len(seen) == 1
    argv, line = seen[0]
    a = c_order._parser().parse_args(argv)
    assert a.command == "departures" and a.departures_command == "add" and a.step and a.did and a.why, line


# ---- 42.10: the skill tells the session when to log a hold (additions only) ------------------------------------------------

HOLD = "Logging a hold (spec 42, 42.10)"


def test_the_hold_section_tells_when_to_log_a_hold_and_what_a_hold_is():
    c = " ".join(section(HOLD).split())
    assert "the owner's answer of 2026-12-19" in c.lower()
    assert "for each such coin at the check of the watch loop where you decided to keep it, after that check's `refresh`" in c
    assert "no `sell-target`, the stop untouched" in c
    assert "not a coin the session skipped" in c and "not a day with no entry" in c
    assert "Give at least one `--input`" in c
    assert "builds no broker, sends no request and does not touch an order or a stop" in c
    assert "is not a rule, a limit or evidence of an edge" in c


def test_a_refusal_or_failure_of_hold_add_never_stops_or_delays_an_order():
    c = " ".join(section(HOLD).split())
    assert "A refusal or failure of `hold add` never stops or delays an order" in c
    assert "never comes before a `buy` or a `sell-target`" in c and "never holds one up" in c
    assert "Never wait on it" in c and "not a failure in the sense of the section \"When a command fails\"" in c
    assert "writes nothing, is final for that look" in c


def test_the_hold_command_parses_with_the_real_options():
    seen = [(argv, line) for n, _p, argv, line in commands() if n == "crypto_order.py" and argv[:1] == ["hold"]]
    assert len(seen) == 1
    argv, line = seen[0]
    a = c_order._parser().parse_args(argv)
    assert (a.command, a.hold_command) == ("hold", "add") and a.symbol and a.reason and a.input, line
    for kind, _ref, _time in a.input:
        assert kind in ("bars", "quote", "news", "scan", "clock", "trade", "orderbook"), line


def test_the_hold_section_adds_no_order_command_and_changes_no_never_line():
    sec = section(HOLD)
    assert "--dry" not in sec and "buy --decision" not in sec
    assert SKILL.index(f"## {HOLD}") < SKILL.index("## Never")
