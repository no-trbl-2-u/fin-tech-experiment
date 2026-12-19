"""Plan 40 / spec 42 end to end, the options track (placeholder chunk 40.?records-e2e).

Every record the options spread trader's scripts promise, written by the real script `main()` in a temp folder with the
fakes the track's own tests use (a fake Alpaca client under the real adapter, an injected clock, quotes, open interest
and bars). The call log folder (and its guard folder) and every record folder are temp folders; nothing is sent to a
broker and nothing is written to the repo's results/ or data/.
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
from engine.spreadtrade import calllog  # noqa: E402
import spread_analytics as an_cli  # noqa: E402
import test_spread_guard as tsg  # noqa: E402
import test_spread_order as tso  # noqa: E402

UTC = timezone.utc

clock = tso.clock
guard_clock = tsg.clock


@pytest.fixture
def w(tmp_path, clock):
    return tso.World(tmp_path, clock)


@pytest.fixture
def gw(tmp_path, guard_clock):
    return tsg.World(tmp_path, guard_clock)


def call_lines(sub=""):
    out = []
    for f in sorted((Path(calllog.CALLS_DIR) / sub).glob("*.jsonl")):
        for raw in f.read_text(encoding="utf-8").splitlines():
            out.append(shapes.validate("call", json.loads(raw)))
    return out


def called(command, *names, sub=""):
    hits = [c for c in call_lines(sub) if c["command"] == command and all(n in c["args"] for n in names)]
    assert hits, (command, names, call_lines(sub))
    return hits[-1]


def test_an_open_writes_decision_then_order_and_logs_the_call(w):
    out, code = w.run("open", "--decision", w.decision())
    assert code == 0 and out["sent"] is True
    assert w.kinds()[:2] == ["decision", "order"]
    dp = w.payloads("decision")[0]
    assert dp["decision"]["reason"] and dp["decision"]["inputs"] and dp["unit"] == tso.SPY_KEY
    assert called("spread_order", "open", "--decision")["exit"] == 0


def test_a_refusal_carries_the_scripts_facts_and_the_order_size(w):
    out, code = w.run("open", "--decision", w.decision(limit_net=4.5, target_net=4.8, stop_net=4.0))
    assert code == 1 and out["outcome"] == "refused" and w.client.submitted == []
    ref = w.payloads("refusal")[-1]
    f = [f for f in ref["facts"] if f["code"] == "zero_qty" and f["limit_key"] == "spread_max_loss_pct"][0]
    assert f["limit"] == tso.CFG.spread_max_loss_pct and f["unit"] == "usd" and f["cap"] < f["measured"]
    assert ref["order_size"] == {"symbol": tso.SPY_KEY, "side": "open", "qty": 0, "est_price": 4.5, "notional_usd": 0.0}
    assert called("spread_order", "open")["outcome"] == "refused"


def test_a_governor_refusal_carries_the_governors_facts_and_the_order_size(w):
    tso._blocked(w)
    out, code = w.run("open", "--decision", w.decision())
    assert code == 1 and "governor" in out["codes"]
    ref = w.payloads("refusal")[-1]
    assert {f["code"] for f in ref["facts"]} == {"blocked_symbol"}
    assert ref["order_size"]["symbol"] == tso.SPY_KEY and ref["order_size"]["side"] == "open"


def test_a_close_writes_a_close_request_with_why_before_the_order(w):
    key = tso.open_filled(w)
    w.client.fills = [("1.50", "0.50")]
    out, code = w.run("close", "--unit", key, "--limit-net", "1.00", "--reason", "target reached")
    assert code == 0 and out["outcome"] == "filled"
    (n,) = w.notes("close_request")
    assert set(n["why"]) == {"kind", "rule", "at", "mark", "target_net", "stop_net", "exit_by", "source"}
    assert n["why"]["source"] == "session" and n["reason"] == "target reached"
    kinds = w.kinds()
    assert kinds.index("note") < len(kinds) - 1 and kinds.count("order") == 2
    assert called("spread_order", "close", "--unit")["exit"] == 0


def test_the_guards_close_says_why_from_the_guard_and_the_guard_logs_its_own_file(gw):
    gw.open_debit()
    gw.client.fills = [("2.00", "1.22")]
    out, code = gw.guard()
    assert code == 0, out
    (n,) = gw.notes("close_request")
    assert n["why"]["kind"] == "exit_by" and n["why"]["source"] == "guard"
    assert called("spread_guard", sub="guard")["exit"] == 0
    assert called("spread_order", "open")["exit"] == 0           # the open went through the order script's own file


def test_hold_add_writes_an_agent_hold_note_and_builds_no_broker(w):
    key = w.seed(qty=2)
    w.deps.make_broker = lambda *a, **k: (_ for _ in ()).throw(AssertionError("a hold builds no broker"))
    out, code = w.run(*tso.hold_args(w, key))
    assert code == 0 and out["outcome"] == "recorded", out
    (n,) = w.notes("agent_hold")
    assert (n["unit"], n["qty_held"], n["source"], n["broker"]) == (key, 2, "spread_order", tso.BROKER)
    assert n["reason"] and [i["kind"] for i in n["inputs"]] == ["bars", "quote"] and n["at"]
    assert w.client.submitted == [] and w.client.cancelled == []
    assert called("spread_order", "hold")["outcome"] == "recorded"


def test_departures_add_writes_a_four_field_line(w, tmp_path):
    w.deps.departures_dir = tmp_path / "dep"
    out, code = w.run("departures", "add", "--step", "Finding underlyings and strikes", "--did", "took a wider short",
                      "--why", "the 5-wide leg was crossed")
    assert code == 0, out
    (f,) = (tmp_path / "dep").glob("*.jsonl")
    rec = json.loads(f.read_text(encoding="utf-8").splitlines()[0])
    assert set(rec) == {"time", "step", "did", "why"} and rec["did"] == "took a wider short"
    assert called("spread_order", "departures")["outcome"] == "recorded"


def test_candidates_add_writes_a_candidate_line_with_no_broker(w, tmp_path):
    w.deps.candidates_dir = tmp_path / "cand"
    w.deps.make_broker = lambda *a, **k: (_ for _ in ()).throw(AssertionError("no broker"))
    out, code = w.run("candidates", "add", "--symbol", "QQQ", "--outcome", "skipped", "--reason", "no_setup")
    assert code == 0, out
    (f,) = (tmp_path / "cand").glob("*.jsonl")
    line = json.loads(f.read_text(encoding="utf-8").splitlines()[0])
    assert line["kind"] == "candidate" and line["record"]["symbol"] == "QQQ"
    assert line["record"]["outcome"] == "skipped" and line["record"]["reason"] == "no_setup"
    assert called("spread_order", "candidates")["outcome"] == "recorded"


def test_spread_analytics_writes_the_days_trades_and_departures(w, tmp_path):
    key = tso.open_filled(w)
    w.client.fills = [("1.50", "0.50")]
    assert w.run("close", "--unit", key, "--limit-net", "1.00", "--reason", "target reached")[1] == 0
    w.deps.departures_dir = tmp_path / "dep"
    assert w.run("departures", "add", "--step", "Exit", "--did", "closed by hand", "--why", "target")[1] == 0
    out_dir = tmp_path / "out"
    buf = io.StringIO()
    code = an_cli.main(["--date", "2026-12-17", "--ledger", str(w.ledger_path), "--out-dir", str(out_dir),
                        "--departures-dir", str(tmp_path / "dep"), "--candidates-dir", str(tmp_path / "cand")],
                       out=buf, deps=an_cli.Deps(now=lambda: datetime(2026, 12, 19, 15, 0, tzinfo=UTC)))
    res = json.loads(buf.getvalue())
    assert code == 0 and res["trades"] == 1 and res["departures"] == 1, res
    rec = json.loads((out_dir / "analytics" / "2026-12-17.json").read_text(encoding="utf-8"))
    assert len(rec["trades"]) == 1 and len(rec["departures"]) == 1
    assert called("spread_analytics")["exit"] == 0
