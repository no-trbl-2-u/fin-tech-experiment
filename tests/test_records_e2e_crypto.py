"""Plan 40 / spec 42 end to end, the crypto track (placeholder chunk 40.?records-e2e).

Every record the crypto day-trader's scripts promise, written by the real script `main()` in a temp folder with the
fakes the track's own tests use (a fake Alpaca client under the real adapter, an injected clock, quote, coin list and
bars). Call log and record folders are temp folders; nothing is sent to a broker, nothing is written to the repo's
results/ or data/.
"""
import io
import json
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine import analytics_shapes as shapes  # noqa: E402
from engine.cryptotrade import calllog  # noqa: E402
from engine.cryptotrade import coins as coinlist  # noqa: E402
import crypto_analytics as an_cli  # noqa: E402
import test_crypto_flatten as tfl  # noqa: E402
import test_crypto_order as tor  # noqa: E402

UTC = timezone.utc

clock = tor.clock


@pytest.fixture
def world(tmp_path, clock):
    return tor.World(tmp_path, clock)


@pytest.fixture
def flat_world(tmp_path):
    return tfl.World(tmp_path)


def call_lines():
    out = []
    for f in sorted(Path(calllog.CALLS_DIR).glob("*.jsonl")):
        for raw in f.read_text(encoding="utf-8").splitlines():
            out.append(shapes.validate("call", json.loads(raw)))
    return out


def called(command, *names):
    hits = [c for c in call_lines() if c["command"] == command and all(n in c["args"] for n in names)]
    assert hits, (command, names, call_lines())
    return hits[-1]


def test_a_buy_places_its_stop_with_a_stop_why_and_logs_the_call(world):
    code, out = world.buy()
    assert code == 0 and out["outcome"] == "filled"
    dec = [r for r in world.records() if r["kind"] == "decision"][0]["payload"]
    assert dec["decision"]["reason"] and dec["decision"]["inputs"]
    (stop,) = [r["payload"] for r in world.records()
               if r["kind"] == "order" and r["payload"].get("sent_as") == "stop_limit"]
    assert stop["why"] == {"kind": "stop", "rule": "the decision's stop, resting as a stop-limit sell",
                           "at": tor.cli._stamp(world.clock.t), "stop_price": 49000.37,
                           "parent_client_order_id": out["client_order_id"], "source": "crypto_order"}
    assert called("crypto_order", "buy")["outcome"] == "filled"


def test_a_governor_refusal_carries_facts_and_the_order_size(world, tmp_path):
    lim = yaml.safe_load((ROOT / "config" / "limits.yaml").read_text(encoding="utf-8"))
    lim["blocked_symbols"] = ["BTC"]
    p = tmp_path / "limits.yaml"
    p.write_text(yaml.safe_dump(lim), encoding="utf-8")
    world.deps.limits_path = p
    code, out = world.buy()
    assert code == 1 and out["outcome"] == "refused" and world.client.submitted == []
    rec = [r for r in world.records() if r["kind"] == "refusal"][-1]["payload"]
    assert "blocked_symbol" in [f["code"] for f in rec["facts"]]
    size = rec["order_size"]
    assert (size["symbol"], size["side"]) == ("BTC/USD", "buy") and size["qty"] > 0
    assert size["notional_usd"] == pytest.approx(size["qty"] * size["est_price"])
    assert called("crypto_order", "buy")["outcome"] == "refused"


def test_the_scripts_own_sizing_refusal_carries_its_fact_and_the_order_size(world):
    world.coins_answer = {"BTC/USD": coinlist.CoinSpec(Decimal("0.02"), Decimal("0.000001"), Decimal("0.1"))}
    code, out = world.buy()
    assert code == 1 and "below_min_order_size" in out["codes"]
    rec = [r for r in world.records() if r["kind"] == "refusal"][-1]["payload"]
    (f,) = rec["facts"]
    assert f["code"] == "below_min_order_size" and f["unit"] == "usd" and f["cap"] < f["measured"]
    assert rec["order_size"]["side"] == "buy" and rec["order_size"]["symbol"] == "BTC/USD"


def test_the_flatten_writes_why_on_its_sell_and_logs_the_call(flat_world):
    flat_world.seed_stop()
    code, out = flat_world.run()
    assert code == 0 and out["outcome"] == "flattened"
    (rec,) = [r["payload"] for r in flat_world.records()
              if r["kind"] == "order" and r["payload"]["client_order_id"].startswith("cdt-2026-12-11-f-")]
    assert rec["why"]["kind"] == "flatten" and rec["why"]["source"] == "crypto_flatten"
    assert rec["why"]["rule"] == f"flat_from {tfl.CFG.flat_from:%H:%M} UTC: sell every cdt- coin"
    assert called("crypto_flatten")["outcome"] == "flattened"


def test_candidates_add_writes_a_candidate_line_with_no_broker(world, tmp_path):
    world.deps.candidates_dir = tmp_path / "cand"
    code, out, _ = world.run("candidates", "add", "--symbol", "ETH/USD", "--outcome", "skipped", "--reason", "no_setup")
    assert code == 0, out
    (f,) = (tmp_path / "cand").glob("*.jsonl")
    line = json.loads(f.read_text(encoding="utf-8").splitlines()[0])
    assert line["kind"] == "candidate" and line["record"]["symbol"] == "ETH/USD"
    assert line["record"]["outcome"] == "skipped" and line["record"]["reason"] == "no_setup"
    assert world.built == 0
    assert called("crypto_order", "candidates")["outcome"] == "recorded"


def test_departures_add_writes_a_four_field_line_with_no_broker(world, tmp_path):
    world.deps.departures_dir = tmp_path / "dep"
    code, out, _ = world.run("departures", "add", "--step", "5 Entry", "--did", "entered on the 14:05 bar",
                             "--why", "range break held")
    assert code == 0, out
    (f,) = (tmp_path / "dep").glob("*.jsonl")
    rec = json.loads(f.read_text(encoding="utf-8").splitlines()[0])
    assert set(rec) == {"time", "step", "did", "why"} and rec["did"] == "entered on the 14:05 bar"
    assert world.built == 0
    assert called("crypto_order", "departures")["outcome"] == "recorded"


def test_hold_add_writes_an_agent_hold_note_and_builds_no_broker(world):
    tor._hold(world, "BTC/USD", "0.01")
    code, out, _ = world.run(*tor._hold_args(world))
    assert code == 0 and out["outcome"] == "recorded", out
    (n,) = world.notes("agent_hold")
    assert n["symbol"] == "BTC/USD" and n["source"] == "crypto_order" and float(n["qty_held"]) > 0
    assert n["reason"] and [i["kind"] for i in n["inputs"]] == ["bars", "quote"] and n["at"]
    assert world.built == 0 and world.client.submitted == [] and world.client.cancelled == []
    assert called("crypto_order", "hold")["outcome"] == "recorded"


def test_crypto_analytics_writes_the_days_trades_and_departures(world, tmp_path):
    assert world.buy()[0] == 0
    assert world.run("sell-target", "--symbol", "BTC/USD", "--now", "--reason", "momentum faded")[0] == 0
    world.deps.departures_dir = tmp_path / "dep"
    assert world.run("departures", "add", "--step", "6 Watch", "--did", "sold early", "--why", "faded")[0] == 0
    out_dir = tmp_path / "out"
    buf = io.StringIO()
    code = an_cli.main(["--ledger", str(world.ledger_path), "--out-dir", str(out_dir), "--date", "2026-12-11",
                        "--departures-dir", str(tmp_path / "dep"), "--candidates-dir", str(tmp_path / "cand")],
                       env={}, out=buf, deps=an_cli.Deps(now=lambda: datetime(2026, 12, 12, 1, 0, tzinfo=UTC),
                                                         bars=lambda s, a, b: []))
    res = json.loads(buf.getvalue())
    assert code == 0 and res["outcome"] == "written" and res["trades"] == 1 and res["departures"] == 1, res
    rec = json.loads((out_dir / "analytics" / "2026-12-11.json").read_text(encoding="utf-8"))
    assert len(rec["trades"]) == 1 and len(rec["departures"]) == 1
    assert called("crypto_analytics")["outcome"] == "written"
