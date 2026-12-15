"""Spec 41, chunk 41.2, A4: cockpit/public/core.js and the repo's own pots give the same money on one history.

The history is the fixtures' (cockpit/test/fixtures). The JS side is run through node on the broker's orders and fee rows;
the Python side replays each track's ledger through engine/slice.py (ETF), engine/daytrade/pot.py (stock) and
engine/cryptotrade/pot.py (crypto). Cash, positions, realized P&L and equity are compared to the cent (and, tighter, to
1e-6). Node missing fails on CI and skips elsewhere (tests/test_cockpit_node.py).
"""
import json
import subprocess
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from engine import slice as eslice
from engine.cryptotrade import config as cdc, pot as cdpot
from engine.daytrade import config as dtc, pot as dtpot
from tests.test_cockpit_node import _node_or_gate

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "cockpit" / "test" / "fixtures"
NOW = datetime(2026, 12, 12, 23, 30, tzinfo=timezone.utc)
MARKS = {"QQQ": 640.0, "ETH/USD": 1456.0}

JS = r"""
const fs = require("fs"), core = require(process.argv[1]);
const dir = process.argv[2], start = Number(process.argv[3]);
const read = (f) => JSON.parse(fs.readFileSync(dir + "/" + f, "utf8"));
const lines = (f) => fs.readFileSync(dir + "/" + f, "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
const orders = read("orders.json"), fees = read("fees.json"), prices = JSON.parse(process.argv[4]);
const by = core.attribute(orders), fe = core.attributeFees(orders, fees), out = {};
const ledgers = { etf: lines("ledger-etf.jsonl"), stock: lines("ledger-stock.jsonl"), crypto: lines("ledger-crypto.jsonl") };
for (const t of core.TRACKS) {
  const st = core.replay(by[t], fe, start, { ledger: ledgers[t] });
  const m = core.mark(st, prices);
  out[t] = { cash: m.cash, equity: m.equity, realized: m.realized, unrealized: m.unrealized, pnl: m.pnl,
    positions: Object.fromEntries(m.positions.map((p) => [p.symbol, p.qty])), problems: st.problems, unmatched: fe.unmatched.length };
}
process.stdout.write(JSON.stringify(out));
"""


def _load(name):
    text = (FIX / name).read_text(encoding="utf-8")
    return [json.loads(x) for x in text.splitlines() if x.strip()] if name.endswith(".jsonl") else json.loads(text)


@pytest.fixture(scope="module")
def js():
    node = _node_or_gate()
    r = subprocess.run([node, "-e", JS, str(ROOT / "cockpit" / "public" / "core.js"), str(FIX), str(eslice.VIRTUAL_USD),
                        json.dumps(MARKS)], capture_output=True, text=True, cwd=ROOT, timeout=120)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout)


@pytest.fixture(scope="module")
def py():
    sl = eslice.slice_state(_load("ledger-etf.jsonl"), {"QQQ": 1.28125}, {"QQQ": 640.0})
    st = dtpot.compute(_load("ledger-stock.jsonl"), dtc.load(), NOW, {})
    cr = cdpot.compute(_load("ledger-crypto.jsonl"), cdc.load(), NOW, {"ETH/USD": Decimal("1456")})
    return {
        "etf": {"cash": sl["cash"], "equity": sl["equity"], "pnl": sl["pnl_usd"], "positions": {"QQQ": sl["positions"]["QQQ"]}},
        "stock": {"cash": st.cash, "equity": st.equity, "realized": st.realized_total, "unrealized": st.unrealized,
                  "pnl": st.equity - float(st.pot_usd), "positions": {p.symbol: p.qty for p in st.positions}},
        "crypto": {"cash": float(cr.cash), "equity": float(cr.equity), "realized": float(cr.realized_total),
                   "unrealized": float(cr.unrealized), "pnl": float(cr.equity - cr.pot_usd),
                   "positions": {p.symbol: float(p.qty) for p in cr.positions}},
    }


def _same(a, b, what):
    assert round(float(a), 2) == round(float(b), 2), f"{what}: js {a} vs engine {b}"
    assert abs(float(a) - float(b)) < 1e-6, f"{what}: js {a} vs engine {b} (beyond 1e-6)"


@pytest.mark.parametrize("track", ["etf", "stock", "crypto"])
def test_cash_equity_and_pnl_match_the_engine_to_the_cent(js, py, track):
    for key in ("cash", "equity", "pnl", "realized", "unrealized"):
        if key in py[track]:
            _same(js[track][key], py[track][key], f"{track} {key}")


@pytest.mark.parametrize("track", ["etf", "stock", "crypto"])
def test_positions_match_the_engine(js, py, track):
    assert set(js[track]["positions"]) == set(py[track]["positions"])
    for sym, q in py[track]["positions"].items():
        assert abs(js[track]["positions"][sym] - q) < 1e-9, (track, sym)


def test_no_fee_row_is_left_over_and_no_replay_problem(js):
    for t, v in js.items():
        assert v["problems"] == [] and v["unmatched"] == 0, t


def test_the_numbers_are_the_readme_numbers(js):
    assert [round(js[t]["equity"], 2) for t in ("etf", "stock", "crypto")] == [1999.0, 2009.52, 1988.55]
    assert round(sum(js[t]["pnl"] for t in js), 2) == -2.93
