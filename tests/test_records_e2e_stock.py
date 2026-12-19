"""Plan 40 / spec 42 end to end, the stock track (placeholder chunk 40.?records-e2e).

Every record the stock day-trader's scripts promise, written by the real script `main()` in a temp folder with the
fakes the track's own tests use (a fake Alpaca client under the real adapter, an injected clock, quote and bars). The
call log folder is the conftest fixture's temp folder; the record folders are temp folders; nothing is sent to a
broker and nothing is written to the repo's results/ or data/. Each test asserts the record exists with the fields the
spec names, and that the script's call is in the call log.
"""
import io
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine import analytics_shapes as shapes  # noqa: E402
from engine import governor  # noqa: E402
from engine.daytrade import calllog  # noqa: E402
import daytrade_analytics as an_cli  # noqa: E402
import daytrade_order as cli  # noqa: E402
import test_daytrade_flatten as tfl  # noqa: E402
import test_daytrade_order as tor  # noqa: E402

UTC = timezone.utc

# the fixtures of the existing tests, by name
clock = tor.clock
flat_clock = tfl.clock


@pytest.fixture
def world(tmp_path, clock):
    return tor.World(tmp_path, clock)


@pytest.fixture
def sw(tmp_path, clock, monkeypatch):
    return tor.SellWorld(tmp_path, clock, monkeypatch)


def call_lines():
    """Every line of the (temp) call log, each checked against the call shape."""
    out = []
    for f in sorted(Path(calllog.CALLS_DIR).glob("*.jsonl")):
        for raw in f.read_text(encoding="utf-8").splitlines():
            out.append(shapes.validate("call", json.loads(raw)))
    return out


def called(command, *names):
    """The call log holds a line for `command` whose argument names include every one of `names`."""
    hits = [c for c in call_lines() if c["command"] == command and all(n in c["args"] for n in names)]
    assert hits, (command, names, call_lines())
    return hits[-1]


def notes(w, msg):
    return [r["payload"] for r in w.records() if r["kind"] == "note" and r["payload"].get("msg") == msg]


# ---- a buy, and the refusals with their facts and order_size ---------------------------------------------------------

def test_a_buy_writes_its_decision_order_and_a_call_log_line(world):
    code, out = world.buy()
    assert code == 0 and out["outcome"] == "pending"
    kinds = world.kinds()
    assert "decision" in kinds and kinds.count("order") == 1
    dec = [r for r in world.records() if r["kind"] == "decision"][0]["payload"]
    assert dec["decision"]["reason"] and dec["decision"]["inputs"]
    assert called("daytrade_order", "buy")["exit"] == 0
    assert called("daytrade_order", "buy")["outcome"] == "pending"


def test_a_governor_refusal_carries_the_governors_facts_and_the_order_size(world, monkeypatch):
    monkeypatch.setattr(governor, "ALWAYS_BLOCKED", frozenset({"ZZZT"}))
    code, out = world.buy(symbol="ZZZT")
    last = tor.refused(code, out, world, "governor")
    assert {f["code"] for f in last["facts"]} >= {"blocked_symbol"}
    size = last["order_size"]
    assert (size["symbol"], size["side"]) == ("ZZZT", "buy") and size["qty"] >= 1
    assert size["notional_usd"] == size["qty"] * size["est_price"]
    assert called("daytrade_order", "buy")["outcome"] == "refused"


def test_the_scripts_own_number_refusal_carries_facts_and_the_order_size(world):
    world.quote_answer = tor.good_quote(bid=9.5, ask=20.0)
    code, out = world.buy(stop=9.00, target=30.0)             # $11 a share at risk, $10 allowed
    last = tor.refused(code, out, world, "zero_qty")
    f = {f["code"]: f for f in last["facts"]}["zero_qty"]
    assert (f["cap"], f["measured"]) == (10.0, 11.0) and f["limit_key"] == "risk_per_trade_pct"
    assert last["order_size"] == {"symbol": "AAA", "side": "buy", "qty": 0, "est_price": 20.0, "notional_usd": 0.0}


# ---- a sell, the flatten's order why --------------------------------------------------------------------------------

def test_a_sell_writes_the_decision_with_its_words_and_the_orders_fill(sw):
    sw.hold()
    code, out = sw.sell("AAA", tor.SELL_REASON, "--cash-for", "ABC")
    assert code == 0 and out["outcome"] == "sold"
    d = [r for r in sw.records() if r["kind"] == "decision"][0]["payload"]
    assert d["action"] == "sell" and d["decision"]["reason"] == tor.SELL_REASON
    assert [i["kind"] for i in d["decision"]["inputs"]] == ["bars", "quote"]
    assert "fill" in sw.kinds()
    assert called("daytrade_order", "sell", "--symbol", "--reason")["exit"] == 0


def test_the_flatten_writes_why_on_each_order(tmp_path, flat_clock):
    w = tfl.World(tmp_path, flat_clock)
    w.seed_ledger(w.acct.bracket("AAA", 20, n=1))
    code, out = w.run()
    assert code == 0
    orders = [r["payload"] for r in w.records() if r["kind"] == "order" and "-f-" in r["payload"]["client_order_id"]]
    assert len(orders) == 1
    why = orders[0]["why"]
    assert why["kind"] == "flatten" and why["source"] == "daytrade_flatten" and "flat_by 15:50" in why["rule"]
    assert called("daytrade_flatten")["exit"] == 0


# ---- candidates, departures, hold --------------------------------------------------------------------------------------

def test_candidates_add_writes_a_candidate_line_with_no_broker(world, tmp_path):
    world.deps.candidates_dir = tmp_path / "cand"
    code, out = world.run("candidates", "add", "--symbol", "AAA", "--outcome", "skipped",
                          "--reason", "no_setup")
    assert code == 0, out
    files = list((tmp_path / "cand").glob("*.jsonl"))
    assert len(files) == 1
    line = json.loads(files[0].read_text(encoding="utf-8").splitlines()[0])
    assert line["kind"] == "candidate" and line["record"]["symbol"] == "AAA"
    assert line["record"]["outcome"] == "skipped" and line["record"]["reason"] == "no_setup"
    assert world.built == 0
    assert called("daytrade_order", "candidates")["outcome"] == "recorded"


def test_departures_add_writes_a_four_field_line_with_no_broker(world, tmp_path):
    world.deps.departures_dir = tmp_path / "dep"
    code, out = world.run("departures", "add", "--step", "5 Entry", "--did", "entered on the 09:40 bar",
                          "--why", "gap held above the level")
    assert code == 0, out
    files = list((tmp_path / "dep").glob("*.jsonl"))
    rec = json.loads(files[0].read_text(encoding="utf-8").splitlines()[0])
    assert set(rec) == {"time", "step", "did", "why"} and rec["step"] == "5 Entry"
    assert world.built == 0
    assert called("daytrade_order", "departures")["outcome"] == "recorded"


def test_hold_add_writes_an_agent_hold_note_and_builds_no_broker(sw):
    sw.hold()
    code, out = sw.run("hold", "add", "--symbol", "AAA", "--reason", "still above the stop, volume steady", *sw.inputs())
    assert code == 0 and out["outcome"] == "recorded", out
    n = notes(sw, "agent_hold")
    assert len(n) == 1
    assert n[0]["symbol"] == "AAA" and n[0]["qty_held"] == 20 and n[0]["source"] == "daytrade_order"
    assert n[0]["reason"] and [i["kind"] for i in n[0]["inputs"]] == ["bars", "quote"] and n[0]["at"]
    assert sw.built == 0 and sw.acct.submitted == [] and sw.acct.cancelled == []
    assert called("daytrade_order", "hold")["outcome"] == "recorded"


# ---- the analytics ----------------------------------------------------------------------------------------------------------

def test_daytrade_analytics_writes_the_days_trades_from_the_ledger(sw, tmp_path):
    sw.hold()
    assert sw.sell("AAA", tor.SELL_REASON)[0] == 0
    sw.deps.departures_dir = tmp_path / "dep"
    sw.run("departures", "add", "--step", "6 Watch", "--did", "sold early", "--why", "swap")
    bars = lambda sym, start, end: []                       # noqa: E731  no bars: the missing rows say so
    out_dir = tmp_path / "out"
    buf = io.StringIO()
    code = an_cli.main(["--ledger", str(sw.ledger_path), "--out-dir", str(out_dir), "--date", "2026-12-10",
                        "--departures-dir", str(tmp_path / "dep"), "--candidates-dir", str(tmp_path / "cand")],
                       env={}, out=buf, deps=an_cli.Deps(now=lambda: datetime(2026, 12, 10, 21, 30, tzinfo=UTC),
                                                         bars=bars))
    res = json.loads(buf.getvalue())
    assert code == 0 and res["outcome"] == "written" and res["trades"] == 1 and res["departures"] == 1, res
    rec = json.loads((out_dir / "analytics" / "2026-12-10.json").read_text(encoding="utf-8"))
    assert len(rec["trades"]) == 1 and len(rec["departures"]) == 1
    assert called("daytrade_analytics")["outcome"] == "written"
