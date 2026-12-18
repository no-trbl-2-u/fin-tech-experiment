"""23.6 (A8, ADR-0043): sim-gap and reconcile give the right answers with two symbols, QQQ and BIL.

A made-up ledger in the shape `daily_paper_run.py --cash-symbol BIL` writes: a starting_cash note, then an `order` and
a `fill` record per leg, each with the broker name and a client_order_id. Made-up opens and bars only: no network, no
broker call, no date inside the holdout. Every expected number is worked by hand in the comment above it.

Costs: equity 0.5 + 1.0 bps = 1.5 bps, no commission. A buy is simulated at open x 1.00015, a sell at open x 0.99985.
"""
import json
import os
import sys
from datetime import date, timedelta

import pytest
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))

from engine import sim_gap  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.reconcile import reconcile, record_starting_cash, slice_order_ids  # noqa: E402

PAPER = "alpaca_paper"
COSTS = {"half_spread_bps": 0.5, "slippage_bps": 1.0, "commission_usd": 0.0, "short_term_tax_rate": 0.24}

# The day-1 session (2026-12-04) is the first session after the signal 2026-12-03; the day-2 sells signal on
# Friday 2026-12-04 and trade at the Monday 2026-12-07 open.
OPENS = {"QQQ": [["2026-12-03", 599.0], ["2026-12-04", 600.0], ["2026-12-07", 605.0]],
         "BIL": [["2026-12-03", 90.9], ["2026-12-04", 91.0], ["2026-12-07", 91.1]]}

# The four fills: QQQ buy 1 at 600.30, BIL buy 10 at 91.02, BIL sell 4 at 91.07 (the rule takes part of the
# idle share back, so a BIL sell is real), the QQQ leg unchanged.
ITEMS = [
    ("note", {"msg": "starting_cash", "usd": 2000.0, "account_usd": 100_000.0, "broker": PAPER}),
    ("order", {"order": {"symbol": "QQQ", "side": "buy", "qty": 1.0, "est_price": 600.0, "asset_class": "us_equity",
                         "order_type": "market", "signal_date": "2026-12-03"},
               "client_order_id": "q1", "sent_as": "qty", "broker": PAPER}),
    ("order", {"order": {"symbol": "BIL", "side": "buy", "qty": 10.0, "est_price": 91.0, "asset_class": "us_equity",
                         "order_type": "market", "signal_date": "2026-12-03"},
               "client_order_id": "b1", "sent_as": "qty", "broker": PAPER}),
    ("fill", {"symbol": "QQQ", "side": "buy", "qty": 1.0, "price": 600.30, "order_id": "o-q1", "status": "filled",
              "client_order_id": "q1", "broker": PAPER}),
    ("fill", {"symbol": "BIL", "side": "buy", "qty": 10.0, "price": 91.02, "order_id": "o-b1", "status": "filled",
              "client_order_id": "b1", "broker": PAPER}),
    ("order", {"order": {"symbol": "BIL", "side": "sell", "qty": 4.0, "est_price": 91.1, "asset_class": "us_equity",
                         "order_type": "market", "signal_date": "2026-12-04"},
               "client_order_id": "b2", "sent_as": "qty", "broker": PAPER}),
    ("fill", {"symbol": "BIL", "side": "sell", "qty": 4.0, "price": 91.07, "order_id": "o-b2", "status": "filled",
              "client_order_id": "b2", "broker": PAPER}),
]
# Ledger positions: QQQ 1, BIL 10 - 4 = 6.
# Ledger cash in the slice: 2000 - 600.30 - 10 x 91.02 + 4 x 91.07 = 2000 - 600.30 - 910.20 + 364.28 = 853.78.
# The account's cash: 100000 - 2000 + 853.78 = 98853.78.
POSITIONS = {"QQQ": 1.0, "BIL": 6.0}
ACCOUNT_CASH = 98_853.78


def records():
    return [{"seq": i, "ts_utc": "2026-12-08T00:00:00+00:00", "kind": k, "payload": p}
            for i, (k, p) in enumerate(ITEMS, 1)]


@pytest.fixture
def led(tmp_path):
    ledger = Ledger(tmp_path / "ledger.jsonl")
    for kind, payload in ITEMS:
        ledger.append(kind, payload)
    return ledger


# ---- sim-gap: the right gap for each leg --------------------------------------------------------

def check_rows(r):
    by = {x["client_order_id"]: x for x in r["rows"]}
    assert set(by) == {"q1", "b1", "b2"} and r["left_out"] == [] and (r["fills_compared"], r["fills_left_out"]) == (3, 0)
    # QQQ buy: session 2026-12-04, open 600, simulated 600 x 1.00015 = 600.09. Paper paid 600.30: 0.21 a share
    # more, x 1 = +0.21 USD.
    q = by["q1"]
    assert (q["symbol"], q["side"], q["session_date"], q["open"]) == ("QQQ", "buy", "2026-12-04", 600.0)
    assert q["sim_price"] == pytest.approx(600.09, abs=1e-9) and q["gap_usd"] == pytest.approx(0.21, abs=1e-6)
    assert q["gap_bps"] == pytest.approx(0.21 / 600.09 * 10_000, abs=1e-4)
    # BIL buy: same session, open 91.0, simulated 91 x 1.00015 = 91.01365. Paper paid 91.02: 0.00635 more a share,
    # x 10 = +0.0635 USD. It is priced from BIL's own opens, not QQQ's.
    b = by["b1"]
    assert (b["symbol"], b["side"], b["session_date"], b["open"]) == ("BIL", "buy", "2026-12-04", 91.0)
    assert b["sim_price"] == pytest.approx(91.01365, abs=1e-9) and b["gap_usd"] == pytest.approx(0.0635, abs=1e-6)
    assert b["gap_bps"] == pytest.approx(0.00635 / 91.01365 * 10_000, abs=1e-4)
    # BIL sell: signal Friday 2026-12-04, session Monday 2026-12-07, open 91.1, simulated 91.1 x 0.99985 = 91.086335.
    # Paper got 91.07: 0.016335 less a share, x 4 = +0.06534 USD (paper cost more).
    s = by["b2"]
    assert (s["symbol"], s["side"], s["session_date"], s["open"]) == ("BIL", "sell", "2026-12-07", 91.1)
    assert s["sim_price"] == pytest.approx(91.086335, abs=1e-9) and s["gap_usd"] == pytest.approx(0.06534, abs=1e-6)
    # the total is the sum of the two legs: 0.21 + 0.0635 + 0.06534 = 0.33884
    assert r["total_gap_usd"] == pytest.approx(0.33884, abs=1e-6)
    assert sum(x["gap_usd"] for x in r["rows"] if x["symbol"] == "BIL") == pytest.approx(0.12884, abs=1e-6)


def test_gap_prices_a_qqq_fill_and_a_bil_fill_each_from_its_own_opens():
    check_rows(sim_gap.gap(records(), OPENS, COSTS))


def test_gap_forward_gives_the_same_two_leg_answer_from_a_forward_file():
    fwd = {"forward_start": "2026-12-03", "last_date": "2026-12-07", "days": 3, "benchmark": "SPY", "results": [],
           "opens": OPENS, "costs_used": COSTS}
    r = sim_gap.gap_forward(records(), [("forward.json", fwd)], COSTS)
    check_rows(r)
    assert {x["forward_file"] for x in r["rows"]} == {"forward.json"}


def test_a_bil_fill_with_no_bil_open_is_left_out_and_the_qqq_leg_is_still_priced():
    r = sim_gap.gap(records(), {"QQQ": OPENS["QQQ"]}, COSTS)
    assert [x["symbol"] for x in r["rows"]] == ["QQQ"]
    assert {(x["symbol"], x["reason"]) for x in r["left_out"]} == {("BIL", "no open")} and r["fills_left_out"] == 2
    assert r["total_gap_usd"] == pytest.approx(0.21, abs=1e-6)          # the QQQ leg alone, BIL not counted as zero


def test_the_fills_of_each_order_are_grouped_per_order_for_both_symbols():
    assert sim_gap.paper_fills_by_order(records()) == {"q1": {"records": 1, "qty": 1.0},
                                                       "b1": {"records": 1, "qty": 10.0},
                                                       "b2": {"records": 1, "qty": 4.0}}


def test_check_opens_accepts_a_bil_entry_next_to_qqq():
    days = sim_gap.check_opens(OPENS)
    assert set(days) == {"QQQ", "BIL"} and days["BIL"][1][1] == 91.0


# ---- paper_watch: the decision's targets carry BIL ---------------------------------------------

def test_paper_watch_adds_up_the_gap_over_both_symbols():
    def dec(targets):
        return {"seq": 1, "kind": "decision", "payload": {"source": "daily_paper_run", "signal_date": "2026-12-03",
                                                          "rules": "R", "targets": targets, "dry_run": False,
                                                          "intended_orders": []}}
    fwd = {"results": [{"label": "R", "weights": [["2026-12-02", {"QQQ": 0.3, "BIL": 0.7}],
                                                  ["2026-12-03", {"QQQ": 0.3, "BIL": 0.7}]]}]}
    same = sim_gap.paper_watch([dec({"QQQ": 0.3, "BIL": 0.7})], fwd)
    assert same["rows"][0]["gap_usd"] == 0.0 and same["flagged"] == 0
    # paper holds QQQ 0.2 and BIL 0.8 where the simulator holds 0.3 and 0.7: |0.1| + |0.1| = 0.2, x 2000 = 400 USD
    off = sim_gap.paper_watch([dec({"QQQ": 0.2, "BIL": 0.8})], fwd)
    assert off["rows"][0]["gap_usd"] == pytest.approx(400.0) and off["rows"][0]["flags"] == ["gap_over_limit"]
    # only the BIL weight differs by 0.01: 0.01 x 2000 = 20 USD, under the 40 USD line
    small = sim_gap.paper_watch([dec({"QQQ": 0.3, "BIL": 0.71})], fwd)
    assert small["rows"][0]["gap_usd"] == pytest.approx(20.0) and small["rows"][0]["flags"] == []


# ---- reconcile: both positions and the cash, and a mismatch on the BIL leg alone ------------------

def test_reconcile_matches_both_positions_and_the_cash(led):
    rep = reconcile(led, POSITIONS, ACCOUNT_CASH, 0.01, broker=PAPER, record=False)
    assert rep.ok and rep.differences == []
    assert rep.ledger_positions == {"QQQ": 1.0, "BIL": 6.0}
    assert rep.ledger_cash == pytest.approx(853.78, abs=1e-9)               # the slice's own cash
    assert rep.fills == 3


def test_a_wrong_broker_bil_quantity_is_flagged_on_the_bil_leg_alone(led):
    rep = reconcile(led, {"QQQ": 1.0, "BIL": 5.0}, ACCOUNT_CASH, 0.01, broker=PAPER, record=False)
    assert not rep.ok
    (d,) = rep.differences                                                  # QQQ and the cash still match
    assert d["item"] == "position:BIL" and d["ledger"] == 6.0 and d["broker"] == 5.0 and d["diff"] == -1.0


def test_a_missing_broker_bil_position_is_flagged_and_a_wrong_qqq_one_is_not_confused_with_it(led):
    rep = reconcile(led, {"QQQ": 1.0}, ACCOUNT_CASH, 0.01, broker=PAPER, record=False)
    (d,) = rep.differences
    assert d["item"] == "position:BIL" and d["broker"] == 0.0 and d["diff"] == -6.0
    rep = reconcile(led, {"QQQ": 2.0, "BIL": 6.0}, ACCOUNT_CASH, 0.01, broker=PAPER, record=False)
    (d,) = rep.differences
    assert d["item"] == "position:QQQ" and d["diff"] == 1.0


def test_bil_cash_drift_alone_is_a_cash_difference_only(led):
    rep = reconcile(led, POSITIONS, ACCOUNT_CASH + 0.50, 0.01, broker=PAPER, record=False)
    (d,) = rep.differences
    assert d["item"] == "cash" and d["diff"] == pytest.approx(0.50, abs=1e-6)
    assert d["ledger"] == pytest.approx(853.78, abs=1e-9) and d["broker"] == pytest.approx(854.28, abs=1e-6)


def test_a_bil_position_the_ledger_never_bought_is_reported(tmp_path):
    other = Ledger(tmp_path / "o.jsonl")
    record_starting_cash(other, 2000.0, broker=PAPER, account_usd=100_000.0)
    rep = reconcile(other, {"BIL": 3.0}, 100_000.0, 0.01, broker=PAPER, record=False)
    assert [d["item"] for d in rep.differences] == ["position:BIL"]


def test_the_order_ids_to_repair_from_cover_both_legs(led):
    assert slice_order_ids(led, PAPER) == ["q1", "b1", "b2"]


# ---- forward_sim: `opens` carries BIL when BIL is loaded ---------------------------------------

def test_the_forward_file_opens_carry_bil_when_bil_is_loaded(tmp_path):
    """BIL is loaded as any symbol a rule, a candidate or a decision file names is: here a candidate holds it. No
    flag of forward_sim.py is needed. The forward file's opens then price a BIL paper fill through the runner."""
    import forward_sim as fs
    import sim_gap as runner
    from synth import weekdays, write_csv

    ds = weekdays(date(2025, 6, 2), 400)
    ds = [d for d in ds if d < fs.FORWARD_START][-300:] + [d for d in ds if d >= fs.FORWARD_START][:5]
    write_csv(tmp_path / "SPY.csv", ds, [100 + i * 0.1 for i in range(len(ds))])
    write_csv(tmp_path / "BIL.csv", ds, [90 + i * 0.01 for i in range(len(ds))])
    (tmp_path / "c.yaml").write_text(yaml.safe_dump([{"symbol": "BIL", "strategy": "buyhold"}]))
    from helpers import relaxed_limits
    (tmp_path / "lim.yaml").write_text(yaml.safe_dump(relaxed_limits()))
    out = tmp_path / "forward.json"
    (tmp_path / "costs.yaml").write_text(yaml.safe_dump(COSTS))
    assert fs.main(["--now", f"{ds[-1] + timedelta(days=1)}T00:10:00", "--bars-dir", str(tmp_path), "--out", str(out),
                    "--candidates", str(tmp_path / "c.yaml"), "--rules", "", "--limits", str(tmp_path / "lim.yaml"),
                    "--costs", str(tmp_path / "costs.yaml")]) == 0
    opens = json.loads(out.read_text())["opens"]
    assert {"SPY", "BIL"} <= set(opens)
    first = [d for d in ds if d >= fs.FORWARD_START][0]
    assert opens["BIL"][0][0] == first.isoformat() and len(opens["BIL"]) == len(opens["SPY"]) == 5
    # a BIL paper fill is priced from that file: signal ds[-3], session ds[-2], open 90 + (len-2) x 0.01
    led = Ledger(tmp_path / "ledger.jsonl")
    led.append("order", {"order": {"symbol": "BIL", "side": "buy", "qty": 1.0, "est_price": None,
                                   "asset_class": "us_equity", "order_type": "market",
                                   "signal_date": ds[-3].isoformat()},
                         "client_order_id": "b", "sent_as": "qty", "broker": PAPER})
    led.append("fill", {"symbol": "BIL", "side": "buy", "qty": 1.0, "price": 91.0, "order_id": "o-b",
                        "status": "filled", "client_order_id": "b", "broker": PAPER})
    gap_out = tmp_path / "gap.json"
    assert runner.main(["--ledger", str(tmp_path / "ledger.jsonl"), "--forward", str(out),
                        "--costs", str(tmp_path / "costs.yaml"), "--out", str(gap_out)]) == 0
    (row,) = json.loads(gap_out.read_text())["rows"]
    open_ = 90 + (len(ds) - 2) * 0.01
    assert row["symbol"] == "BIL" and row["open"] == pytest.approx(open_)
    assert row["sim_price"] == pytest.approx(open_ * 1.00015, abs=1e-6)
