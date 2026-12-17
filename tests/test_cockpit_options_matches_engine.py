"""Spec 41, options chunk (A?options-pot): cockpit/public/core.js and engine/spreadtrade/pot.py give the same money on one history.

The history is the options fixtures' (cockpit/test/fixtures/make_options_fixtures.py): the broker's order list (three
two-leg parents that filled, one of them partly closed, one still open with a part filled, one cancelled) and the pot's
own ledger of the same orders. The JS side is run through node on the order list alone (the `osp-` prefix, two legs, 100
shares a contract, net prices, a credit's held-back cash); the Python side is engine.spreadtrade.pot on the ledger. Cash,
free cash, equity, the open risk, each unit's contracts and entry price and the cash an unfinished order holds back are
compared to the cent and, tighter, to 1e-6. A planted one-cent difference in a fill price is shown to fail the comparison.
Node missing fails on CI and skips elsewhere (tests/test_cockpit_node.py).
"""
import copy
import json
import subprocess
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from engine.spreadtrade import config as sconfig, pot as spot
from tests.test_cockpit_node import _node_or_gate

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "cockpit" / "test" / "fixtures"
NOW = datetime(2026, 12, 12, 23, 30, tzinfo=timezone.utc)

JS = r"""
const fs = require("fs"), core = require(process.argv[1]);
const orders = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const start = Number(process.argv[3]), marks = JSON.parse(process.argv[4]);
const mine = core.attribute(orders);
const st = core.replaySpreads(mine.options, start);
const m = core.markSpreads(st, marks);
process.stdout.write(JSON.stringify({
  cash: st.cash, freeCash: st.freeCash, equity: m.equity, openRisk: st.openRiskUsd, pnl: m.pnl, realized: st.realized, problems: st.problems,
  others: Object.keys(mine).filter((k) => k !== "options").reduce((n, k) => n + mine[k].length, 0),
  units: Object.fromEntries(st.units.map((u) => [u.key, { qty: u.qty, entry: u.entry, risk: u.riskUsd, netSide: u.netSide }])),
  pending: Object.fromEntries(st.pending.map((p) => [p.coid, p.holdUsd])),
}));
"""


def _records():
    return [json.loads(x) for x in (FIX / "ledger-options.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]


def _marks(records):
    last = {}
    for r in records:
        if r["kind"] == "note" and r["payload"].get("msg") == "marks":
            last = {k: v["value"] for k, v in r["payload"]["units"].items()}
    return last


def run_js(orders, tmp_path, marks):
    node = _node_or_gate()
    f = tmp_path / "orders.json"
    f.write_text(json.dumps(orders), encoding="utf-8")
    cfg = sconfig.load()
    r = subprocess.run([node, "-e", JS, str(ROOT / "cockpit" / "public" / "core.js"), str(f), str(cfg.pot_usd), json.dumps(marks)],
                       capture_output=True, text=True, cwd=ROOT, timeout=120)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout)


def run_py(records):
    return spot.compute(records, sconfig.load(), NOW)


def _same(a, b, what):
    assert round(float(a), 2) == round(float(b), 2), f"{what}: js {a} vs engine {b}"
    assert abs(float(a) - float(b)) < 1e-6, f"{what}: js {a} vs engine {b} (beyond 1e-6)"


def compare(js, st):
    """Every figure of the page against the pot's state; an AssertionError names the first that differs."""
    _same(js["cash"], st.cash, "cash")
    _same(js["freeCash"], st.free_cash, "free cash")
    _same(js["equity"], st.equity, "equity")
    _same(js["openRisk"], st.open_spread_risk_usd, "open spread risk")
    _same(js["pnl"], st.equity - st.pot_usd, "pnl")
    assert set(js["units"]) == {u.key for u in st.units}, "the held units differ"
    for u in st.units:
        j = js["units"][u.key]
        assert j["qty"] == u.qty and j["netSide"] == u.net_side, u.key
        _same(j["entry"], u.entry_net, f"{u.key} entry")
        _same(j["risk"], u.risk_usd, f"{u.key} risk")
    assert set(js["pending"]) == {p.client_order_id for p in st.pending}, "the held-back orders differ"
    for p in st.pending:
        _same(js["pending"][p.client_order_id], p.max_loss_usd, f"{p.client_order_id} held back")


@pytest.fixture(scope="module")
def orders():
    return json.loads((FIX / "orders-options.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def py():
    return run_py(_records())


def test_the_pot_on_the_ledger_is_the_readme_history(py):
    """The Python side's own numbers, so a changed fixture or engine is seen here and not only as a difference."""
    assert py.ok, py.reason
    assert (py.cash, py.free_cash, py.equity, py.open_spread_risk_usd) == (Decimal("1710.00"), Decimal("110.00"), Decimal("2200.00"), Decimal("1925.00"))
    assert {u.key: u.qty for u in py.units} == {"IWM|2027-01-15|call|240|245": 1, "QQQ|2027-01-15|put|595|600": 2, "SPY|2027-01-15|call|717|722": 2}


def test_the_page_and_the_pot_agree_to_the_cent(orders, py, tmp_path):
    js = run_js(orders, tmp_path, _marks(_records()))
    assert js["problems"] == [] and js["others"] == 0
    compare(js, py)


def test_no_mark_values_each_unit_at_its_entry_price_on_both_sides(orders, tmp_path):
    """Before a first mark a unit is worth its entry price: the pot's records without the marks note against no marks."""
    records = [r for r in _records() if not (r["kind"] == "note" and r["payload"].get("msg") == "marks")]
    compare(run_js(orders, tmp_path, {}), run_py(records))


def test_a_mark_outside_zero_to_the_width_is_kept_inside_on_both_sides(orders, tmp_path):
    records = _records()
    for r in records:
        if r["kind"] == "note" and r["payload"].get("msg") == "marks":
            r["payload"]["units"]["SPY|2027-01-15|call|717|722"]["value"] = 9.99     # above the width of 5
            r["payload"]["units"]["QQQ|2027-01-15|put|595|600"]["value"] = -3.0       # below 0
    compare(run_js(orders, tmp_path, _marks(records)), run_py(records))


def test_a_cent_of_difference_fails_the_comparison(orders, py, tmp_path):
    """The check bites: one cent a share on one leg of one fill moves the cash by a dollar a contract."""
    bent = copy.deepcopy(orders)
    parent = next(o for o in bent if o["status"] == "filled" and o["legs"][0]["position_intent"] == "buy_to_open")
    leg = parent["legs"][0]
    leg["filled_avg_price"] = str(Decimal(leg["filled_avg_price"]) + Decimal("0.01"))
    js = run_js(bent, tmp_path, _marks(_records()))
    with pytest.raises(AssertionError):
        compare(js, py)


def test_a_cent_in_the_ledger_fails_the_comparison_the_other_way(orders, tmp_path):
    records = _records()
    fill = next(r for r in records if r["kind"] == "fill")
    fill["payload"]["net_price"] = fill["payload"]["net_price"] + 0.01
    with pytest.raises(AssertionError):
        compare(run_js(orders, tmp_path, _marks(records)), run_py(records))


def test_the_pot_s_key_is_the_page_s_key(orders, tmp_path):
    """The unit key is spread_key's, strikes without trailing zeros: the page builds the same text from the OCC symbols."""
    js = run_js(orders, tmp_path, {})
    assert set(js["units"]) == {u.key for u in run_py(_records()).units}
