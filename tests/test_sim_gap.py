"""The gap report (plan 14, chunk 14.1): each paper fill priced as the simulator would have priced it.

Made-up ledgers and made-up opens only. No network, no broker call, no date inside the holdout
(2024-12-03 to 2026-12-02). Contract: docs/specs/sim-gap.md.
"""
import json
import os
import subprocess
import sys

import pytest
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import sim_gap as runner  # noqa: E402

from engine import alpaca_adapter, sim_gap  # noqa: E402
from engine.ledger import Ledger  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAPER = "alpaca_paper"
COSTS = {"half_spread_bps": 0.5, "slippage_bps": 1.0, "commission_usd": 0.0, "short_term_tax_rate": 0.24,
         "crypto": {"fee_taker_bps": 25, "fee_maker_bps": 15, "half_spread_bps": 5, "slippage_bps": 5}}
OPENS = {"SPY": [["2026-12-03", 100.0], ["2026-12-04", 200.0], ["2026-12-07", 210.0]],
         "BTC/USD": [["2026-12-05", 50000.0], ["2026-12-06", 60000.0]]}
ROW_KEYS = ["seq", "client_order_id", "symbol", "side", "qty", "asset_class", "session_date", "open", "sim_price",
            "paper_price", "gap_bps", "gap_usd", "order_qty", "filled_qty_total", "qty_gap", "causes", "forward_file",
            "costs_from"]
LEFT_KEYS = ["seq", "client_order_id", "symbol", "side", "qty", "paper_price", "reason"]
REPORT_KEYS = ["schema", "what", "broker", "rows", "left_out", "total_gap_usd", "fills_compared", "fills_left_out",
               "cause_counts"]


def order(coid, symbol, side, qty, signal_date, asset_class="us_equity", broker=PAPER):
    p = {"order": {"symbol": symbol, "side": side, "qty": qty, "est_price": None, "asset_class": asset_class,
                   "order_type": "market", "signal_date": signal_date},
         "client_order_id": coid, "sent_as": "qty"}
    if broker:
        p["broker"] = broker
    return ("order", p)


def fill(coid, symbol, side, qty, price, broker=PAPER):
    p = {"symbol": symbol, "side": side, "qty": qty, "price": price, "order_id": "o-" + str(coid),
         "status": "filled"}
    if coid:
        p["client_order_id"] = coid
    if broker:
        p["broker"] = broker
    return ("fill", p)


def records(*items):
    """Ledger records as engine.ledger yields them (the fields gap() reads), numbered from 1."""
    return [{"seq": i, "ts_utc": "2026-12-08T00:00:00+00:00", "kind": k, "payload": p}
            for i, (k, p) in enumerate(items, 1)]


BUY = (order("a", "SPY", "buy", 2.0, "2026-12-03"), fill("a", "SPY", "buy", 2.0, 200.13))
SELL = (order("b", "SPY", "sell", 2.0, "2026-12-04"), fill("b", "SPY", "sell", 2.0, 209.90))
CRYPTO = (order("c", "BTC/USD", "buy", 0.01, "2026-12-05", asset_class="crypto"),
          fill("c", "BTC/USD", "buy", 0.01, 60000.0))


# ---- the contract: rows, sign, total -----------------------------------------------------------

def test_a_buy_and_a_sell_with_a_hand_computed_gap():
    r = sim_gap.gap(records(*BUY, *SELL), OPENS, COSTS)
    assert list(r) == REPORT_KEYS and r["schema"] == 1 and r["broker"] == PAPER
    buy, sell = r["rows"]
    assert list(buy) == ROW_KEYS and list(sell) == ROW_KEYS
    # Buy: signal 2026-12-03, so the session is 2026-12-04, open 200. The simulator adds 0.5 + 1.0 bps:
    # 200 x 1.00015 = 200.03. Paper paid 200.13: 0.10 a share more, x 2 shares = +0.20.
    assert (buy["symbol"], buy["side"], buy["qty"], buy["asset_class"]) == ("SPY", "buy", 2.0, "us_equity")
    assert (buy["session_date"], buy["open"], buy["paper_price"]) == ("2026-12-04", 200.0, 200.13)
    assert buy["sim_price"] == pytest.approx(200.03, abs=1e-9)
    assert buy["gap_usd"] == pytest.approx(0.20, abs=1e-6)
    assert buy["gap_bps"] == pytest.approx(0.10 / 200.03 * 10_000, abs=1e-4)
    # Sell: signal 2026-12-04 (a Friday), session 2026-12-07, open 210. The simulator takes 1.5 bps off:
    # 210 x 0.99985 = 209.9685. Paper gave 209.90: 0.0685 a share less, x 2 = +0.137 (paper cost more).
    assert (sell["session_date"], sell["open"], sell["paper_price"]) == ("2026-12-07", 210.0, 209.90)
    assert sell["sim_price"] == pytest.approx(209.9685, abs=1e-9)
    assert sell["gap_usd"] == pytest.approx(0.137, abs=1e-6)
    assert sell["gap_bps"] == pytest.approx(0.0685 / 209.9685 * 10_000, abs=1e-4)
    assert r["total_gap_usd"] == pytest.approx(0.337, abs=1e-6)
    assert (r["fills_compared"], r["fills_left_out"], r["left_out"]) == (2, 0, [])
    assert (buy["seq"], buy["client_order_id"], sell["seq"], sell["client_order_id"]) == (2, "a", 4, "b")


def test_a_positive_gap_means_paper_cost_more_than_the_simulator_assumed():
    cheap_buy = sim_gap.gap(records(BUY[0], fill("a", "SPY", "buy", 2.0, 200.00)), OPENS, COSTS)["rows"][0]
    dear_sell = sim_gap.gap(records(SELL[0], fill("b", "SPY", "sell", 2.0, 210.00)), OPENS, COSTS)["rows"][0]
    assert cheap_buy["gap_usd"] == pytest.approx(-0.06, abs=1e-6) and cheap_buy["gap_bps"] < 0   # paid less
    assert dear_sell["gap_usd"] == pytest.approx(-0.063, abs=1e-6) and dear_sell["gap_bps"] < 0  # got more


def test_a_crypto_fill_uses_the_crypto_costs():
    r = sim_gap.gap(records(*CRYPTO), OPENS, COSTS)
    row = r["rows"][0]
    # Signal on Saturday 2026-12-05, session 2026-12-06, open 60000. Crypto: 5 + 5 bps, so 60060.
    # Paper paid 60000: 60 less a coin, x 0.01 = -0.60. The equity 1.5 bps would give 60009 and -0.09.
    assert (row["asset_class"], row["session_date"], row["open"]) == ("crypto", "2026-12-06", 60000.0)
    assert row["sim_price"] == pytest.approx(60060.0, abs=1e-6)
    assert row["gap_usd"] == pytest.approx(-0.60, abs=1e-6)
    assert row["gap_bps"] == pytest.approx(-60 / 60060 * 10_000, abs=1e-4)
    assert r["total_gap_usd"] == pytest.approx(-0.60, abs=1e-6)


def test_the_simulated_price_is_the_one_simbroker_fills_at():
    """SimBroker.submit's price rule is the definition: run the same order through it and compare."""
    from datetime import date

    from engine.broker import Order, SimBroker
    from helpers import relaxed_limits
    from synth import make_bars

    for side, coid, sig in (("buy", "a", date(2026, 12, 3)), ("sell", "b", date(2026, 12, 4))):
        row = sim_gap.gap(records(*(BUY if side == "buy" else SELL)), OPENS, COSTS)["rows"][0]
        day = date.fromisoformat(row["session_date"])
        (bar,) = make_bars([day], [row["open"]], symbol="SPY")
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            led = Ledger(os.path.join(tmp, "l.jsonl"))
            b = SimBroker(10_000.0, relaxed_limits(), COSTS, led)
            b.begin_session(bar)
            if side == "sell":
                b.submit(Order("SPY", "buy", 2.0, signal_date=sig))
            f = b.submit(Order("SPY", side, 2.0, signal_date=sig))
        assert row["sim_price"] == pytest.approx(f.price, abs=1e-9)


# ---- fills that cannot be compared: listed with the reason, never counted as zero ---------------

@pytest.mark.parametrize("items, reason", [
    ((fill("zz", "SPY", "buy", 1.0, 200.0),), "no order"),                                   # no such order
    ((fill(None, "SPY", "buy", 1.0, 200.0),), "no order"),                                   # no client_order_id
    ((order("q", "SPY", "buy", 1.0, "2026-12-03", broker=None), fill("q", "SPY", "buy", 1.0, 200.0)), "no order"),
    ((order("q", "SPY", "buy", 1.0, None), fill("q", "SPY", "buy", 1.0, 200.0)), "no signal_date"),
    ((order("q", "SPY", "buy", 1.0, "soon"), fill("q", "SPY", "buy", 1.0, 200.0)), "no signal_date"),
    ((order("q", "QQQ", "buy", 1.0, "2026-12-03"), fill("q", "QQQ", "buy", 1.0, 200.0)), "no open"),   # no symbol
    ((order("q", "SPY", "buy", 1.0, "2026-12-07"), fill("q", "SPY", "buy", 1.0, 200.0)), "no open"),   # none later
    ((order("q", "SPY", "buy", 1.0, "2026-12-02"), fill("q", "SPY", "buy", 1.0, 100.0)), "no open"),   # see below
], ids=["unknown-order", "no-order-id", "order-not-papers", "signal-null", "signal-not-a-date", "symbol-not-loaded",
        "no-later-session", "signal-before-the-first-open"])
def test_a_fill_that_cannot_be_priced_is_listed_with_its_reason_and_left_out_of_the_total(items, reason):
    r = sim_gap.gap(records(*BUY, *items), OPENS, COSTS)
    assert len(r["rows"]) == 1 and (r["fills_compared"], r["fills_left_out"]) == (1, 1)
    (left,) = r["left_out"]
    assert list(left) == LEFT_KEYS and left["reason"] == reason
    assert (left["symbol"], left["side"], left["qty"]) == (items[-1][1]["symbol"], "buy", 1.0)
    assert left["paper_price"] == items[-1][1]["price"]
    assert r["total_gap_usd"] == pytest.approx(0.20, abs=1e-6)        # the one compared fill, nothing else
    assert all(x["seq"] != left["seq"] for x in r["rows"])


def test_a_signal_before_the_first_open_listed_is_not_guessed():
    """The opens start on the first forward day. With no open on or before the signal's date, the list
    cannot show that its first later date is the session right after the signal, so nothing is priced."""
    opens = {"SPY": [["2026-12-08", 300.0]]}
    r = sim_gap.gap(records(*BUY), opens, COSTS)                 # signal 2026-12-03; 12-04 is not listed
    assert r["rows"] == [] and r["left_out"][0]["reason"] == "no open"


def test_only_left_out_fills_give_no_total_never_zero():
    r = sim_gap.gap(records(fill("zz", "SPY", "buy", 1.0, 200.0)), OPENS, COSTS)
    assert r["total_gap_usd"] is None and (r["fills_compared"], r["fills_left_out"]) == (0, 1)


def test_a_crypto_fill_with_no_crypto_costs_is_left_out_like_the_simulator_refuses_it():
    plain = {k: v for k, v in COSTS.items() if k != "crypto"}
    r = sim_gap.gap(records(*CRYPTO, *BUY), OPENS, plain)
    assert [x["symbol"] for x in r["rows"]] == ["SPY"]
    assert r["left_out"][0]["reason"] == "no costs" and r["total_gap_usd"] == pytest.approx(0.20, abs=1e-6)


@pytest.mark.parametrize("bad", [{"price": None}, {"price": "200"}, {"price": 0}, {"qty": -1.0}, {"qty": True},
                                 {"side": "short"}, {"symbol": ""}, {"price": float("nan")}])
def test_a_malformed_paper_fill_is_left_out_not_guessed(bad):
    kind, p = fill("a", "SPY", "buy", 2.0, 200.13)
    r = sim_gap.gap(records(BUY[0], (kind, {**p, **bad})), OPENS, COSTS)
    assert r["rows"] == [] and r["left_out"][0]["reason"] == "bad fill" and r["total_gap_usd"] is None


def test_a_fill_whose_side_or_symbol_is_not_its_orders_is_left_out():
    r = sim_gap.gap(records(BUY[0], fill("a", "SPY", "sell", 2.0, 200.13), fill("a", "QQQ", "buy", 2.0, 200.13)),
                    OPENS, COSTS)
    assert r["rows"] == [] and [x["reason"] for x in r["left_out"]] == ["no order", "no order"]


# ---- what is ignored ----------------------------------------------------------------------------

def test_simulated_fills_are_ignored():
    sim_fill = ("fill", {"symbol": "SPY", "side": "buy", "qty": 5.0, "price": 999.0, "fee": 0.0, "bar_open": 998.0,
                         "date": "2026-12-04", "realised_pnl": 0.0, "signal_date": "2026-12-03"})   # SimBroker's
    sim_order = ("order", {"order": order("x", "SPY", "buy", 5.0, "2026-12-03")[1]["order"], "sim_date": "2026-12-04"})
    other = fill("a", "SPY", "buy", 5.0, 999.0, broker="some_other_broker")
    noise = [("note", {"msg": "order_final", "client_order_id": "a", "broker": PAPER}),
             ("refusal", {"source": "governor", "reasons": ["x"], "broker": PAPER}),
             ("decision", {"why": "x"}), ("reconcile", {"ok": True})]
    r = sim_gap.gap(records(sim_order, sim_fill, other, *noise), OPENS, COSTS)
    assert (r["rows"], r["left_out"], r["fills_compared"], r["fills_left_out"]) == ([], [], 0, 0)
    both = sim_gap.gap(records(sim_order, sim_fill, other, *noise, *BUY), OPENS, COSTS)
    assert len(both["rows"]) == 1 and both["left_out"] == []


def test_each_partial_fill_of_one_order_is_its_own_row():
    r = sim_gap.gap(records(BUY[0], fill("a", "SPY", "buy", 0.5, 200.03), fill("a", "SPY", "buy", 1.5, 200.13)),
                    OPENS, COSTS)
    assert [x["qty"] for x in r["rows"]] == [0.5, 1.5]
    assert r["total_gap_usd"] == pytest.approx(0.15, abs=1e-6)


def test_an_empty_ledger_gives_an_empty_report():
    r = sim_gap.gap([], OPENS, COSTS)
    assert list(r) == REPORT_KEYS
    assert (r["rows"], r["left_out"], r["total_gap_usd"], r["fills_compared"], r["fills_left_out"]) == ([], [], None, 0, 0)


def test_the_report_says_in_words_what_it_is():
    what = sim_gap.gap([], OPENS, COSTS)["what"]
    assert what == sim_gap.WHAT and "paper against the simulator" in what and "not live costs" in what


def test_the_inputs_are_not_altered():
    recs, opens, costs = records(*BUY, *SELL), json.loads(json.dumps(OPENS)), json.loads(json.dumps(COSTS))
    before = json.dumps([recs, opens, costs], sort_keys=True)
    sim_gap.gap(recs, opens, costs)
    assert json.dumps([recs, opens, costs], sort_keys=True) == before


# ---- input gap() refuses ------------------------------------------------------------------------

@pytest.mark.parametrize("opens", [
    None, [], {"SPY": "x"}, {"SPY": [["2026-12-04"]]}, {"SPY": [["2026-12-04", "200"]]}, {"SPY": [["2026-12-04", 0]]},
    {"SPY": [["2026-12-04", True]]}, {"SPY": [["12/04/2026", 200.0]]}, {"SPY": [["2026-W49-5", 200.0]]}, {"SPY": [[20261204, 200.0]]},
    {"SPY": [["2026-12-04", 200.0], ["2026-12-04", 201.0]]}, {"SPY": [["2026-12-07", 200.0], ["2026-12-04", 201.0]]},
    {"SPY": [["2026-12-04", float("inf")]]}, {"": [["2026-12-04", 200.0]]},
])
def test_opens_of_another_shape_are_refused(opens):
    with pytest.raises(sim_gap.GapError, match="opens"):
        sim_gap.gap(records(*BUY), opens, COSTS)


@pytest.mark.parametrize("day", ["2024-12-03", "2025-06-16", "2026-12-02", "2024-12-02"])
def test_an_open_dated_before_the_first_forward_day_is_refused(day):
    with pytest.raises(sim_gap.GapError, match="first forward day"):
        sim_gap.gap([], {"SPY": [[day, 100.0], ["2026-12-03", 100.0]]}, COSTS)


def test_bad_costs_and_bad_records_are_refused():
    with pytest.raises(sim_gap.GapError, match="costs"):
        sim_gap.gap([], OPENS, {"half_spread_bps": 1})
    for recs in (None, "x", [1], [{"kind": "fill"}], [{"kind": "fill", "payload": 3}]):
        with pytest.raises(sim_gap.GapError, match="ledger"):
            sim_gap.gap(recs, OPENS, COSTS)


# ---- read only ----------------------------------------------------------------------------------

def test_the_broker_name_is_the_alpaca_adapters():
    assert sim_gap.PAPER_BROKER == alpaca_adapter.BROKER


def test_it_imports_no_broker_client_and_not_the_adapter():
    code = ("import sys; sys.path.insert(0, 'scripts'); import sim_gap, engine.sim_gap; "
            "bad = [m for m in sys.modules if m == 'alpaca' or m.startswith('alpaca.') "
            "or m in ('engine.alpaca_adapter', 'requests', 'urllib.request', 'http.client')]; "
            "print(bad); sys.exit(1 if bad else 0)")
    done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr


# ---- the runner: scripts/sim_gap.py -------------------------------------------------------------

def files(tmp_path, items, opens=OPENS, costs=COSTS):
    led = Ledger(tmp_path / "ledger.jsonl")
    for kind, payload in items:
        led.append(kind, payload)
    if not items:
        (tmp_path / "ledger.jsonl").write_text("")
    fwd = {"forward_start": "2026-12-03", "last_date": "2026-12-07", "days": 3, "benchmark": "SPY", "results": []}
    if opens is not None:
        fwd["opens"] = opens
    (tmp_path / "forward.json").write_text(json.dumps(fwd))
    (tmp_path / "costs.yaml").write_text(yaml.safe_dump(costs))


def go(tmp_path, **swap):
    a = {"ledger": tmp_path / "ledger.jsonl", "forward": tmp_path / "forward.json", "costs": tmp_path / "costs.yaml",
         "out": tmp_path / "gap.json", **swap}
    return runner.main([x for k, v in a.items() for x in (f"--{k}", str(v))])


def test_the_runner_writes_the_report_gap_gives(tmp_path, capsys):
    files(tmp_path, [*BUY, *SELL, fill("zz", "SPY", "buy", 1.0, 200.0)])
    assert go(tmp_path) == 0
    text = (tmp_path / "gap.json").read_text(encoding="utf-8")
    r = json.loads(text)
    want = sim_gap.gap_forward(list(Ledger(tmp_path / "ledger.jsonl")),
                               [("forward.json", json.loads((tmp_path / "forward.json").read_text()))], COSTS)
    assert r == want and list(r) == REPORT_KEYS and text.endswith("}\n")
    assert r["total_gap_usd"] == pytest.approx(0.337, abs=1e-6)
    said = capsys.readouterr().out
    assert "2 fills compared" in said and "1 left out" in said and "+0.34" in said
    assert "paper against the simulator" in said and "no order" in said
    assert go(tmp_path) == 0 and (tmp_path / "gap.json").read_text(encoding="utf-8") == text    # same bytes again


def test_the_runner_only_reads_its_inputs(tmp_path):
    files(tmp_path, [*BUY])
    names = ("ledger.jsonl", "ledger.jsonl.head", "forward.json", "costs.yaml")
    before = {n: (tmp_path / n).read_bytes() for n in names}
    assert go(tmp_path) == 0
    assert {n: (tmp_path / n).read_bytes() for n in names} == before
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted([*names, "gap.json"])


def test_an_empty_ledger_gives_an_empty_report_and_exit_0(tmp_path, capsys):
    files(tmp_path, [])
    assert go(tmp_path) == 0
    r = json.loads((tmp_path / "gap.json").read_text(encoding="utf-8"))
    assert (r["rows"], r["left_out"], r["total_gap_usd"], r["fills_compared"], r["fills_left_out"]) == ([], [], None, 0, 0)
    assert "0 fills compared" in capsys.readouterr().out


def test_a_ledger_of_simulated_fills_only_gives_an_empty_report(tmp_path):
    files(tmp_path, [("fill", {"symbol": "SPY", "side": "buy", "qty": 1.0, "price": 200.0, "signal_date": "2026-12-03"})])
    assert go(tmp_path) == 0
    assert json.loads((tmp_path / "gap.json").read_text(encoding="utf-8"))["fills_compared"] == 0


def test_the_runner_reads_the_repos_costs_file(tmp_path):
    files(tmp_path, [*CRYPTO, *BUY])
    assert go(tmp_path, costs=os.path.join(ROOT, "config", "costs.yaml")) == 0
    r = json.loads((tmp_path / "gap.json").read_text(encoding="utf-8"))
    assert {x["symbol"] for x in r["rows"]} == {"SPY", "BTC/USD"}


def break_ledger(p):
    p.write_text(p.read_text().replace('"price":200.13', '"price":100.13'))       # a changed record


@pytest.mark.parametrize("damage, word", [
    (lambda t: (t / "ledger.jsonl").unlink() or (t / "ledger.jsonl.head").unlink(), "ledger"),
    (lambda t: (t / "ledger.jsonl").unlink(), "ledger"),                    # the head record with no ledger
    (lambda t: (t / "ledger.jsonl").write_text("{not json\n"), "ledger"),
    (lambda t: break_ledger(t / "ledger.jsonl"), "ledger"),
    (lambda t: (t / "forward.json").unlink(), "forward"),
    (lambda t: (t / "forward.json").write_text("{not json"), "forward"),
    (lambda t: (t / "forward.json").write_text("[1]"), "forward"),
    (lambda t: (t / "forward.json").write_text(json.dumps({"days": 3})), "opens"),          # written before 14.1
    (lambda t: (t / "forward.json").write_text(json.dumps({"opens": {"SPY": [["x", 1.0]]}})), "opens"),
    (lambda t: (t / "forward.json").write_text(json.dumps({"opens": {"SPY": [["2026-12-02", 1.0]]}})), "opens"),
    (lambda t: (t / "costs.yaml").unlink(), "costs"),
    (lambda t: (t / "costs.yaml").write_text("half_spread_bps: -1\n"), "costs"),
], ids=["no-ledger", "ledger-gone-head-left", "ledger-not-json", "ledger-changed", "no-forward", "forward-not-json",
        "forward-not-object", "forward-without-opens", "opens-bad-date", "opens-in-holdout", "no-costs", "bad-costs"])
def test_input_it_cannot_read_is_exit_2_and_no_report(tmp_path, capsys, damage, word):
    files(tmp_path, [*BUY])
    (tmp_path / "gap.json").write_text("yesterday")
    damage(tmp_path)
    assert go(tmp_path) == 2
    err = capsys.readouterr().err
    assert err.startswith("sim_gap: bad input:") and word in err
    assert (tmp_path / "gap.json").read_text() == "yesterday"                 # the old report is not touched
    assert not [p for p in tmp_path.iterdir() if p.name.endswith(".tmp")]


def test_the_script_runs_as_a_command(tmp_path):
    files(tmp_path, [*BUY])
    done = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "sim_gap.py"), "--ledger",
                           str(tmp_path / "ledger.jsonl"), "--forward", str(tmp_path / "forward.json"), "--costs",
                           str(tmp_path / "costs.yaml"), "--out", str(tmp_path / "gap.json")],
                          capture_output=True, text=True, cwd=str(tmp_path))
    assert done.returncode == 0, done.stderr
    assert json.loads((tmp_path / "gap.json").read_text(encoding="utf-8"))["fills_compared"] == 1


def test_the_runner_prices_fills_from_a_forward_file_forward_sim_wrote(tmp_path):
    """The two runners meet: forward_sim.py writes `opens`, sim_gap.py reads it."""
    from datetime import date, timedelta

    import forward_sim as fs
    from helpers import relaxed_limits
    from synth import weekdays, write_csv

    ds = weekdays(date(2025, 6, 2), 400)
    ds = [d for d in ds if d < fs.FORWARD_START][-300:] + [d for d in ds if d >= fs.FORWARD_START][:5]
    write_csv(tmp_path / "SPY.csv", ds, [100 + i * 0.1 for i in range(len(ds))])
    (tmp_path / "c.yaml").write_text("[]\n")
    (tmp_path / "lim.yaml").write_text(yaml.safe_dump(relaxed_limits()))
    files(tmp_path, [order("a", "SPY", "buy", 1.0, ds[-3].isoformat()), fill("a", "SPY", "buy", 1.0, 150.0)])
    assert fs.main(["--now", f"{ds[-1] + timedelta(days=1)}T00:10:00", "--bars-dir", str(tmp_path), "--out", str(tmp_path / "forward.json"),
                    "--candidates", str(tmp_path / "c.yaml"), "--rules", "", "--limits", str(tmp_path / "lim.yaml"),
                    "--costs", str(tmp_path / "costs.yaml")]) == 0
    assert go(tmp_path) == 0
    (row,) = json.loads((tmp_path / "gap.json").read_text(encoding="utf-8"))["rows"]
    open_ = 100 + (len(ds) - 2) * 0.1                              # synth's open is that day's close
    assert row["session_date"] == ds[-2].isoformat() and row["open"] == pytest.approx(open_)
    assert row["sim_price"] == pytest.approx(open_ * 1.00015, abs=1e-6)


# ---- 26.7: the open and the costs of the day the session first appeared (A17, A18) ---------------

def fwd(last, opens, costs_used=None):
    """A forward file's fields the gap report reads."""
    f = {"last_date": last, "opens": opens}
    if costs_used is not None:
        f["costs_used"] = costs_used
    return f


# A paper buy of 3 QQQ, signal 2026-12-03, so the session is 2026-12-04. Paper paid the raw open plus 1.5 bps.
QBUY = (order("q", "QQQ", "buy", 3.0, "2026-12-03"), fill("q", "QQQ", "buy", 3.0, round(600.0 * 1.00015, 6)))
F = 1 - 0.0015            # an ex-dividend after the fill scales every earlier open by this in a later file


def test_a17_the_open_comes_from_the_earliest_file_that_holds_the_session_so_a_later_dividend_does_not_move_it():
    day = fwd("2026-12-04", {"QQQ": [["2026-12-03", 599.0], ["2026-12-04", 600.0]]}, COSTS)
    later = fwd("2026-12-22", {"QQQ": [["2026-12-03", 599.0 * F], ["2026-12-04", 600.0 * F], ["2026-12-22", 610.0]]}, COSTS)
    for order_ in ([("day.json", day), ("later.json", later)], [("later.json", later), ("day.json", day)]):
        r = sim_gap.gap_forward(records(*QBUY), order_, COSTS)
        (row,) = r["rows"]
        assert row["open"] == 600.0 and row["sim_price"] == pytest.approx(600.0 * 1.00015, abs=1e-6)
        assert row["gap_bps"] == pytest.approx(0.0, abs=1e-3) and r["total_gap_usd"] == pytest.approx(0.0, abs=1e-5)
        assert row["forward_file"] == "day.json"
    # the newest file alone is the old bug: a 15 bps bias that is not in the fill
    (bad,) = sim_gap.gap_forward(records(*QBUY), [("later.json", later)], COSTS)["rows"]
    assert bad["open"] == pytest.approx(600.0 * F) and bad["gap_bps"] == pytest.approx(15.0, abs=0.3)


def test_a17_a_file_that_ends_before_the_session_is_passed_over():
    short = fwd("2026-12-03", {"QQQ": [["2026-12-03", 599.0]]}, COSTS)
    full = fwd("2026-12-04", {"QQQ": [["2026-12-03", 599.0], ["2026-12-04", 600.0]]}, COSTS)
    (row,) = sim_gap.gap_forward(records(*QBUY), [("a.json", short), ("b.json", full)], COSTS)["rows"]
    assert row["forward_file"] == "b.json" and row["open"] == 600.0


def test_a17_each_fill_takes_its_own_files_open():
    one = fwd("2026-12-04", {"SPY": [["2026-12-03", 100.0], ["2026-12-04", 200.0]]}, COSTS)
    two = fwd("2026-12-07", {"SPY": [["2026-12-03", 100.0 * F], ["2026-12-04", 200.0 * F], ["2026-12-07", 210.0 * F]]}, COSTS)
    r = sim_gap.gap_forward(records(*BUY, *SELL), [("one.json", one), ("two.json", two)], COSTS)
    assert [(x["forward_file"], x["session_date"], x["open"]) for x in r["rows"]] == [
        ("one.json", "2026-12-04", 200.0), ("two.json", "2026-12-07", pytest.approx(210.0 * F))]


def test_a17_a_fill_no_file_holds_is_left_out_as_no_open():
    only = fwd("2026-12-03", {"QQQ": [["2026-12-03", 599.0]]}, COSTS)
    r = sim_gap.gap_forward(records(*QBUY), [("a.json", only)], COSTS)
    assert r["rows"] == [] and r["left_out"][0]["reason"] == "no open"


def test_a18_the_costs_come_from_costs_used_of_the_file_the_open_came_from():
    old = dict(COSTS, half_spread_bps=3.0, slippage_bps=2.0)               # the costs the day's run used
    day = fwd("2026-12-04", {"QQQ": [["2026-12-03", 599.0], ["2026-12-04", 600.0]]}, old)
    later = fwd("2026-12-22", {"QQQ": [["2026-12-03", 599.0], ["2026-12-04", 600.0], ["2026-12-22", 610.0]]}, COSTS)
    (row,) = sim_gap.gap_forward(records(*QBUY), [("day.json", day), ("later.json", later)], COSTS)["rows"]
    assert row["sim_price"] == pytest.approx(600.0 * 1.0005, abs=1e-6) and row["costs_from"] == "costs_used"
    # a later edit of config/costs.yaml (the `costs` argument) does not move the old row
    edited = dict(COSTS, half_spread_bps=50.0)
    (again,) = sim_gap.gap_forward(records(*QBUY), [("day.json", day)], edited)["rows"]
    assert again == row


def test_a18_a_crypto_fill_uses_the_crypto_costs_of_costs_used():
    used = dict(COSTS, crypto=dict(COSTS["crypto"], half_spread_bps=20, slippage_bps=20))
    f = fwd("2026-12-06", {"BTC/USD": [["2026-12-05", 50000.0], ["2026-12-06", 60000.0]]}, used)
    (row,) = sim_gap.gap_forward(records(*CRYPTO), [("f.json", f)], COSTS)["rows"]
    assert row["sim_price"] == pytest.approx(60000.0 * 1.004, abs=1e-6)


def test_a18_a_file_without_costs_used_falls_back_to_the_costs_file_and_says_so():
    f = fwd("2026-12-04", {"QQQ": [["2026-12-03", 599.0], ["2026-12-04", 600.0]]})
    (row,) = sim_gap.gap_forward(records(*QBUY), [("f.json", f)], COSTS)["rows"]
    assert row["sim_price"] == pytest.approx(600.0 * 1.00015, abs=1e-6)
    assert row["costs_from"] == "costs file" and row["forward_file"] == "f.json"


def test_a18_a_costs_used_that_fails_validation_is_refused_naming_the_file():
    f = fwd("2026-12-04", {"QQQ": [["2026-12-03", 599.0], ["2026-12-04", 600.0]]}, {"half_spread_bps": -1})
    with pytest.raises(sim_gap.GapError, match="f.json"):
        sim_gap.gap_forward(records(*QBUY), [("f.json", f)], COSTS)


def test_the_one_file_form_reports_where_its_costs_came_from():
    (row,) = sim_gap.gap(records(*BUY), OPENS, COSTS)["rows"]
    assert row["forward_file"] is None and row["costs_from"] == "costs file"


def runner_files(tmp_path, forwards, items=QBUY):
    files(tmp_path, [*items])
    folder = tmp_path / "fw"
    folder.mkdir()
    for name, f in forwards.items():
        (folder / name).write_text(json.dumps(f))
    return folder


def test_the_runner_takes_a_folder_and_picks_the_earliest_file_holding_the_session(tmp_path, capsys):
    day = fwd("2026-12-04", {"QQQ": [["2026-12-03", 599.0], ["2026-12-04", 600.0]]}, COSTS)
    later = fwd("2026-12-22", {"QQQ": [["2026-12-03", 599.0 * F], ["2026-12-04", 600.0 * F], ["2026-12-22", 610.0]]}, COSTS)
    rerun = fwd("2026-12-30", {"QQQ": [["2026-12-04", 1.0], ["2026-12-05", 1.0]]}, COSTS)
    folder = runner_files(tmp_path, {"2026-12-05.json": day, "2026-12-23.json": later, "2026-12-05.rerun-7.json": rerun})
    assert go(tmp_path, forward=folder) == 0
    (row,) = json.loads((tmp_path / "gap.json").read_text(encoding="utf-8"))["rows"]
    assert row["forward_file"] == "2026-12-05.json" and row["open"] == 600.0 and row["costs_from"] == "costs_used"
    assert "2026-12-05.json" in capsys.readouterr().out


def test_the_runner_takes_several_files(tmp_path):
    day = fwd("2026-12-04", {"QQQ": [["2026-12-03", 599.0], ["2026-12-04", 600.0]]}, COSTS)
    later = fwd("2026-12-22", {"QQQ": [["2026-12-03", 599.0 * F], ["2026-12-04", 600.0 * F], ["2026-12-22", 610.0]]}, COSTS)
    folder = runner_files(tmp_path, {"b.json": later, "a.json": day})
    argv = ["--ledger", str(tmp_path / "ledger.jsonl"), "--forward", str(folder / "b.json"), str(folder / "a.json"),
            "--costs", str(tmp_path / "costs.yaml"), "--out", str(tmp_path / "gap.json")]
    assert runner.main(argv) == 0
    (row,) = json.loads((tmp_path / "gap.json").read_text(encoding="utf-8"))["rows"]
    assert row["forward_file"] == "a.json" and row["open"] == 600.0


def test_the_runner_skips_a_folder_file_written_before_opens_but_refuses_a_named_one(tmp_path):
    day = fwd("2026-12-04", {"QQQ": [["2026-12-03", 599.0], ["2026-12-04", 600.0]]}, COSTS)
    folder = runner_files(tmp_path, {"2026-12-04.json": {"last_date": "2026-12-03", "days": 1}, "2026-12-05.json": day})
    assert go(tmp_path, forward=folder) == 0
    assert go(tmp_path, forward=folder / "2026-12-04.json") == 2


def test_the_runner_refuses_an_empty_folder_or_one_with_no_usable_file(tmp_path, capsys):
    folder = runner_files(tmp_path, {})
    assert go(tmp_path, forward=folder) == 2 and "forward" in capsys.readouterr().err
    (folder / "x.json").write_text("{not json")
    assert go(tmp_path, forward=folder) == 2


# ---- 26.13: the paper watch (A33, A34; finding TW-2; D90, D91) -----------------------------------
# Made-up files only. Contract: docs/specs/sim-gap.md, "The paper watch".

import sizing_drift as sd  # noqa: E402  (25.3's seeded bars and its $2,000 slice: the sizing case reuses them)

from engine.strategies import weights_to_orders  # noqa: E402

WEEK = ["2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11"]      # Monday to Friday
LABEL = "SPY weekly 4"


def fwd_weights(days_weights, label=LABEL):
    """A forward file with one rule row: `days_weights` is [(date, {symbol: weight})]."""
    return {"results": [{"rule": {"symbol": "SPY", "strategy": "trend_weekly", "weeks": 4}, "label": label,
                         "weights": [[d, w] for d, w in days_weights]}]}


def decision(day, targets, orders=(), label=LABEL, dry_run=False):
    return ("decision", {"source": "daily_paper_run", "experiment": "x", "strategy": "TrendSMAWeekly",
                         "symbol": "SPY", "targets": targets, "rules": label, "signal_date": day,
                         "dry_run": dry_run,
                         "intended_orders": [{"symbol": "SPY", "side": s, "qty": q, "signal_date": day}
                                             for s, q in orders]})


FLAT_THEN_LONG = [(d, {"SPY": 0.0}) for d in WEEK[:4]] + [(WEEK[4], {"SPY": 1.0})]    # the Friday is the week-end


def week_ledger(friday_target):
    """Paper's week: flat Monday to Thursday, the Friday decision's target as given (1.0 with the week-end flag,
    0.0 without it, the old behaviour), and its order only when it went long."""
    items = [decision(d, {"SPY": 0.0}) for d in WEEK[:4]]
    items.append(decision(WEEK[4], {"SPY": friday_target}, orders=[("buy", 10.0)] if friday_target else ()))
    return records(*items)


def watch(ledger, fwd):
    return sim_gap.paper_watch(ledger, fwd)


def flagged(report):
    return [(r["signal_date"], r["flags"]) for r in report["rows"] if r["flags"]]


def test_a34_a_decision_with_the_old_flags_is_flagged_on_that_friday_only():
    rep = watch(week_ledger(0.0), fwd_weights(FLAT_THEN_LONG))      # no week-end on the Friday: paper stays flat
    assert flagged(rep) == [("2026-12-11", ["gap_over_limit"])]
    friday = rep["rows"][-1]
    assert friday["gap_usd"] == 2000.0 and friday["sim_weights"] == {"SPY": 1.0} and friday["paper_targets"] == {"SPY": 0.0}


def test_a34_the_same_week_with_the_week_end_flag_is_clean():
    rep = watch(week_ledger(1.0), fwd_weights(FLAT_THEN_LONG))
    assert flagged(rep) == [] and rep["flagged"] == 0 and len(rep["rows"]) == 5
    assert all(r["gap_usd"] == 0.0 for r in rep["rows"])


def sizing_week():
    """25.3's seeded bars: a buy-and-hold slice bought on the first day, then the paper run's fixed $2,000 sizing on the
    day the stock stands highest (a gain). The simulator holds still; paper sells the gain back."""
    bars = sd.make_path(7, 0, 30, 0)
    best = max(range(1, len(bars)), key=lambda i: bars[i].close)
    first = weights_to_orders({"SPY": 1.0}, {}, sd.SLICE, {"SPY": bars[0].close}, bars[0].date)
    held = sum(o.qty for o in first)
    again = weights_to_orders({"SPY": 1.0}, {"SPY": held}, sd.SLICE, {"SPY": bars[best].close}, bars[best].date)
    assert again and again[0].side == "sell"                       # a gain is sold back to $2,000
    return bars[0].date.isoformat(), bars[best].date.isoformat(), first, again


def test_a34_a_fixed_2000_rebalance_after_a_gain_is_flagged_though_the_weights_did_not_change():
    day0, day1, first, again = sizing_week()
    hold = fwd_weights([(day0, {"SPY": 1.0}), (day1, {"SPY": 1.0})], label="SPY hold")
    led = records(decision(day0, {"SPY": 1.0}, [(o.side, o.qty) for o in first], label="SPY hold"),
                  decision(day1, {"SPY": 1.0}, [(o.side, o.qty) for o in again], label="SPY hold"))
    rep = watch(led, hold)
    assert flagged(rep) == [(day1, ["ordered_without_change"])]    # the first day's order is a change, not a flag
    assert rep["rows"][1]["gap_usd"] == 0.0 and rep["rows"][1]["ordered"] is True


def test_a33_a_dry_run_decision_is_compared_but_ordered_nothing():
    day0, day1, _, again = sizing_week()
    hold = fwd_weights([(day0, {"SPY": 1.0}), (day1, {"SPY": 1.0})], label="SPY hold")
    led = records(decision(day1, {"SPY": 1.0}, [(o.side, o.qty) for o in again], label="SPY hold", dry_run=True))
    rep = watch(led, hold)
    assert rep["rows"][0]["ordered"] is False and flagged(rep) == []


def test_a33_the_gap_is_dollars_of_the_sizing_equity_and_forty_is_not_over():
    fwd = fwd_weights([(WEEK[0], {"SPY": 1.0})])
    edge = watch(records(decision(WEEK[0], {"SPY": 0.98})), fwd)            # 2% of $2,000 is $40 exactly
    over = watch(records(decision(WEEK[0], {"SPY": 0.979})), fwd)
    assert edge["rows"][0]["gap_usd"] == 40.0 and edge["rows"][0]["flags"] == []
    assert over["rows"][0]["gap_usd"] == 42.0 and over["rows"][0]["flags"] == ["gap_over_limit"]
    assert edge["slice_usd"] == 2000.0 and edge["limit_usd"] == 40.0


def test_a33_a_symbol_on_one_side_only_counts_whole():
    fwd = fwd_weights([(WEEK[0], {"SPY": 0.5, "QQQ": 0.5})])
    rep = watch(records(decision(WEEK[0], {"SPY": 1.0})), fwd)
    assert rep["rows"][0]["gap_usd"] == 2000.0                              # 1000 on SPY and 1000 on QQQ


def test_a33_a_decision_that_cannot_be_compared_is_left_out_with_its_reason_never_zero():
    fwd = fwd_weights([(WEEK[0], {"SPY": 1.0})])
    led = records(decision(WEEK[0], {"SPY": 1.0}, label="QQQ hold"),         # no such rule in the forward file
                  decision(WEEK[1], {"SPY": 1.0}),                          # a date the rule has no weights for
                  decision(WEEK[0], {"SPY": 1.0}, label=None))              # a decision of no named rules file
    rep = watch(led, fwd)
    assert rep["rows"] == [] and [x["reason"] for x in rep["left_out"]] == ["no rule", "no session", "no rule"]
    old = {"results": [{"rule": {}, "label": LABEL}]}                       # a forward file before `weights`
    assert watch(records(decision(WEEK[0], {"SPY": 1.0})), old)["left_out"][0]["reason"] == "no weights"


def test_a33_only_paper_decisions_are_read():
    other = ("decision", {"source": "something_else", "targets": {"SPY": 0.0}, "rules": LABEL, "signal_date": WEEK[0]})
    rep = watch(records(other, ("note", {"msg": "x"})), fwd_weights([(WEEK[0], {"SPY": 1.0})]))
    assert rep["rows"] == [] and rep["left_out"] == []


def test_a33_the_watch_does_not_change_its_inputs():
    import copy
    led, fwd = week_ledger(0.0), fwd_weights(FLAT_THEN_LONG)
    before = copy.deepcopy((led, fwd))
    watch(led, fwd)
    assert (led, fwd) == before


@pytest.fixture
def paper_files(tmp_path):
    ledger = Ledger(str(tmp_path / "ledger.jsonl"))
    for day in WEEK:                                          # paper stays flat all week: the old flags
        ledger.append(*decision(day, {"SPY": 0.0}))
    fp = tmp_path / "forward.json"
    fp.write_text(json.dumps(fwd_weights(FLAT_THEN_LONG)))
    return tmp_path, fp


def test_a33_the_runner_writes_watch_json_only(paper_files):
    import paper_watch
    tmp, fp = paper_files
    before = sorted(os.listdir(tmp))
    assert paper_watch.main(["--ledger", str(tmp / "ledger.jsonl"), "--forward", str(fp),
                             "--out", str(tmp / "watch.json")]) == 0
    assert sorted(os.listdir(tmp)) == sorted(before + ["watch.json"])       # nothing else is written
    rep = json.loads((tmp / "watch.json").read_text())
    assert [r["signal_date"] for r in rep["rows"] if r["flags"]] == ["2026-12-11"]


def test_a33_the_runner_exit_2_on_bad_input_and_writes_nothing(paper_files):
    import paper_watch
    tmp, fp = paper_files
    assert paper_watch.main(["--ledger", str(tmp / "none.jsonl"), "--forward", str(fp),
                             "--out", str(tmp / "watch.json")]) == 2
    (tmp / "bad.json").write_text("[]")
    assert paper_watch.main(["--ledger", str(tmp / "ledger.jsonl"), "--forward", str(tmp / "bad.json"),
                             "--out", str(tmp / "watch.json")]) == 2
    assert not (tmp / "watch.json").exists()


def test_a33_the_watch_imports_no_broker_client_and_sends_nothing():
    for path in (os.path.join(ROOT, "scripts", "paper_watch.py"), os.path.join(ROOT, "engine", "sim_gap.py")):
        text = open(path, encoding="utf-8").read()
        for word in ("import alpaca", "from engine.alpaca_adapter", "TradingClient", "requests", "urllib", "submit_order"):
            assert word not in text


# ---- cause tags (plan 33, chunk 33.1, A1 to A3; D158, D159) -------------------------------------------------------
# These ledgers are written by the adapter with its fake client, so a change to what the adapter writes breaks them.
# Only the old-record case (no `sent_as`) is hand-written.
import copy  # noqa: E402
from datetime import date  # noqa: E402
from types import SimpleNamespace as NS  # noqa: E402

from engine.broker import Order  # noqa: E402
from test_alpaca_adapter import FakeClient, api_order  # noqa: E402
from test_notional_buys import build  # noqa: E402

TAG_OPENS = {"SPY": [["2026-12-03", 100.0], ["2026-12-04", 100.0], ["2026-12-07", 100.0]]}
SIGNAL = date(2026, 12, 3)


def _filled(qty, avg):
    return NS(id="o-1", status=NS(value="filled"), filled_qty=str(qty), filled_avg_price=str(avg))


def _adapter(tmp_path, result=None):
    c = FakeClient(result=result) if result else FakeClient()
    br, led = build(tmp_path, client=c)
    return br, led, c


def _coid(c):
    return c.submitted[-1]["client_order_id"]


def _report(led):
    return sim_gap.gap(list(led), TAG_OPENS, COSTS)


def _dollar_buy(tmp_path, fills_after=()):
    """A fractional buy sent as dollars (sized 1.5 at 100.37 = $150.55). `fills_after` are (cum_qty, cum_avg) steps
    Alpaca reports later, each followed by a refresh."""
    br, led, c = _adapter(tmp_path)
    br.submit(Order("SPY", "buy", 1.5, est_price=100.37, signal_date=SIGNAL))
    coid = _coid(c)
    for i, (cum, avg) in enumerate(fills_after):
        last = i == len(fills_after) - 1
        c.orders[coid] = api_order(coid, "filled" if last else "partially_filled", str(cum), str(avg))
        br.refresh_pending(30)
    return led


def test_a1_a_dollar_buy_filled_at_once_is_tagged_notional(tmp_path):
    br, led, c = _adapter(tmp_path, _filled(1.4937, 100.79))
    br.submit(Order("SPY", "buy", 1.5, est_price=100.37, signal_date=SIGNAL))
    (row,) = _report(led)["rows"]
    # Sized 1.5 shares, sent as $150.55; Alpaca says 1.4937 shares came back: 1.4937 - 1.5 = -0.0063.
    assert row["causes"] == ["notional"]
    assert (row["order_qty"], row["filled_qty_total"]) == (1.5, 1.4937)
    assert row["qty_gap"] == pytest.approx(-0.0063, abs=1e-9)


def test_a1_an_order_filled_in_two_steps_is_tagged_partial(tmp_path):
    br, led, c = _adapter(tmp_path, NS(id="o-1", status=NS(value="accepted"), filled_qty="0", filled_avg_price=None))
    br.submit(Order("SPY", "buy", 10.0, est_price=100.0, signal_date=SIGNAL))
    coid = _coid(c)
    for cum, status in ((4.0, "partially_filled"), (10.0, "filled")):
        c.orders[coid] = api_order(coid, status, str(cum), "100.0")
        br.refresh_pending(30)
    r = _report(led)
    assert [x["qty"] for x in r["rows"]] == [4.0, 6.0]
    for row in r["rows"]:                                  # each fill record carries its order's whole picture
        assert row["causes"] == ["partial"] and row["order_qty"] == 10.0
        assert row["filled_qty_total"] == 10.0 and row["qty_gap"] == 0.0


def test_a1_a_quantity_order_filled_for_less_than_sized_is_tagged_partial(tmp_path):
    br, led, c = _adapter(tmp_path, _filled(6.0, 100.0))
    br.submit(Order("SPY", "buy", 10.0, est_price=100.0, signal_date=SIGNAL))
    (row,) = _report(led)["rows"]
    assert _order_payload(led)["sent_as"] == "qty"
    assert row["causes"] == ["partial"] and row["qty_gap"] == -4.0 and row["filled_qty_total"] == 6.0


def test_a1_a_dollar_buy_filled_in_two_steps_has_both_tags(tmp_path):
    led = _dollar_buy(tmp_path, fills_after=[(0.5, 100.0), (1.4937, 100.79)])
    r = _report(led)
    assert len(r["rows"]) == 2
    for row in r["rows"]:
        assert row["causes"] == ["notional", "partial"]
        assert row["filled_qty_total"] == pytest.approx(1.4937, abs=1e-9) and row["order_qty"] == 1.5
    assert r["cause_counts"] == {"notional": 2, "partial": 2}


def test_a1_a_whole_share_buy_filled_in_full_has_no_causes(tmp_path):
    br, led, c = _adapter(tmp_path, _filled(10.0, 100.0))
    br.submit(Order("SPY", "buy", 10.0, est_price=100.0, signal_date=SIGNAL))
    (row,) = _report(led)["rows"]
    assert row["causes"] == [] and row["qty_gap"] == 0.0 and row["order_qty"] == row["filled_qty_total"] == 10.0


def test_a1_cause_counts_are_rows_per_tag_and_do_not_add_to_fills_compared(tmp_path):
    br, led, c = _adapter(tmp_path, _filled(1.4937, 100.79))
    br.submit(Order("SPY", "buy", 1.5, est_price=100.37, signal_date=SIGNAL))          # notional
    c.result = _filled(6.0, 100.0)
    br.submit(Order("SPY", "buy", 10.0, est_price=100.0, signal_date=SIGNAL))          # partial
    c.result = _filled(3.0, 100.0)
    br.submit(Order("SPY", "buy", 3.0, est_price=100.0, signal_date=SIGNAL))           # neither
    r = _report(led)
    assert r["fills_compared"] == 3 and r["cause_counts"] == {"notional": 1, "partial": 1}
    assert [x["causes"] for x in r["rows"]] == [["notional"], ["partial"], []]


def test_a1_no_fills_gives_zero_counts():
    assert sim_gap.gap([], TAG_OPENS, COSTS)["cause_counts"] == {"notional": 0, "partial": 0}


def test_a1_an_order_record_without_sent_as_gets_no_notional_tag(tmp_path):
    br, led, c = _adapter(tmp_path, _filled(1.4937, 100.79))
    br.submit(Order("SPY", "buy", 1.5, est_price=100.37, signal_date=SIGNAL))
    old = copy.deepcopy(list(led))
    for rec in old:                                        # a record written before the adapter wrote sent_as
        if rec["kind"] == "order":
            rec["payload"].pop("sent_as"), rec["payload"].pop("notional_usd")
    (row,) = sim_gap.gap(old, TAG_OPENS, COSTS)["rows"]
    assert "notional" not in row["causes"] and row["causes"] == []     # no cause is guessed
    assert row["order_qty"] == 1.5 and row["qty_gap"] == pytest.approx(-0.0063, abs=1e-9)


def test_a1_a_short_fill_of_an_order_with_no_sent_as_is_not_called_partial(tmp_path):
    """Without sent_as the order may have been a dollar order, so a lower quantity proves nothing; two fill
    records still do."""
    br, led, c = _adapter(tmp_path, _filled(6.0, 100.0))
    br.submit(Order("SPY", "buy", 10.0, est_price=100.0, signal_date=SIGNAL))
    old = copy.deepcopy(list(led))
    for rec in old:
        if rec["kind"] == "order":
            rec["payload"].pop("sent_as")
    (row,) = sim_gap.gap(old, TAG_OPENS, COSTS)["rows"]
    assert row["causes"] == [] and row["qty_gap"] == -4.0


def test_a1_the_quantity_tolerance_is_reconciles_default(tmp_path):
    import inspect

    from engine.reconcile import reconcile
    assert inspect.signature(reconcile).parameters["qty_tolerance"].default == sim_gap.QTY_TOLERANCE == 1e-6
    for short, tagged in ((5e-7, False), (2e-6, True)):
        folder = tmp_path / f"t{short}"
        folder.mkdir()
        br, led, c = _adapter(folder, _filled(10.0 - short, 100.0))
        br.submit(Order("SPY", "buy", 10.0, est_price=100.0, signal_date=SIGNAL))
        (row,) = _report(led)["rows"]
        assert ("partial" in row["causes"]) is tagged


def test_a1_a_fill_left_out_has_no_tags(tmp_path):
    br, led, c = _adapter(tmp_path, _filled(1.4937, 100.79))
    br.submit(Order("SPY", "buy", 1.5, est_price=100.37, signal_date=date(2026, 12, 2)))   # no open on or before
    r = _report(led)
    assert r["rows"] == [] and r["fills_left_out"] == 1 and list(r["left_out"][0]) == LEFT_KEYS
    assert r["cause_counts"] == {"notional": 0, "partial": 0}


def test_a1_the_helper_groups_paper_fills_by_client_order_id():
    recs = records(*BUY, fill("a", "SPY", "buy", 0.5, 200.0), fill("b", "SPY", "sell", 1.0, 200.0),
                   fill("c", "SPY", "buy", 1.0, 200.0, broker=None), fill(None, "SPY", "buy", 1.0, 200.0))
    g = sim_gap.paper_fills_by_order(recs)
    assert g == {"a": {"records": 2, "qty": 2.5}, "b": {"records": 1, "qty": 1.0}}


def test_a2_tags_change_no_price_total_or_left_out(tmp_path):
    led = _dollar_buy(tmp_path, fills_after=[(0.5, 100.0), (1.4937, 100.79)])
    r = _report(led)
    tag_keys = {"order_qty", "filled_qty_total", "qty_gap", "causes"}
    for row in r["rows"]:
        base = {k: v for k, v in row.items() if k not in tag_keys}
        assert list(base) == [k for k in ROW_KEYS if k not in tag_keys]
    # 0.5 shares at 100.0 and 0.9937 at the cumulative-average price: the simulator buys at 100 x 1.00015 = 100.015.
    assert r["rows"][0]["gap_usd"] == pytest.approx((100.0 - 100.015) * 0.5, abs=1e-6)
    assert r["total_gap_usd"] == pytest.approx(sum(x["gap_usd"] for x in r["rows"]), abs=1e-6)
    assert r["left_out"] == []


def test_a3_the_runner_prints_each_rows_tags_and_the_counts_at_the_end(tmp_path, capsys):
    led = _dollar_buy(tmp_path, fills_after=[(0.5, 100.0), (1.4937, 100.79)])
    fwd = tmp_path / "f.json"
    fwd.write_text(json.dumps({"opens": TAG_OPENS, "costs_used": COSTS}), encoding="utf-8")
    assert runner.main(["--ledger", str(led.path), "--forward", str(fwd), "--out", str(tmp_path / "g.json")]) == 0
    lines = capsys.readouterr().out.splitlines()
    rows = [x for x in lines if x.startswith("  2026-")]
    assert len(rows) == 2 and all("causes: notional, partial" in x for x in rows)
    counts = [x for x in lines if x.startswith("sim_gap: causes")]
    assert counts == ["sim_gap: causes (rows with each tag; a row can have two): notional 2, partial 2"]
    assert lines.index(counts[0]) > lines.index(rows[-1]) and lines[-1].startswith("sim_gap: This is paper")


def test_a3_a_row_with_no_causes_prints_price_only(tmp_path, capsys):
    br, led, c = _adapter(tmp_path, _filled(10.0, 100.0))
    br.submit(Order("SPY", "buy", 10.0, est_price=100.0, signal_date=SIGNAL))
    fwd = tmp_path / "f.json"
    fwd.write_text(json.dumps({"opens": TAG_OPENS, "costs_used": COSTS}), encoding="utf-8")
    assert runner.main(["--ledger", str(led.path), "--forward", str(fwd), "--out", str(tmp_path / "g.json")]) == 0
    out = capsys.readouterr().out
    assert "causes: price only" in out and "notional 0, partial 0" in out


def _order_payload(led):
    return next(r for r in led if r["kind"] == "order")["payload"]


def test_25_32_a_day_whose_only_order_was_skipped_small_is_not_flagged_ordered_without_change():
    day0, day1, _, again = sizing_week()
    hold = fwd_weights([(day0, {"SPY": 1.0}), (day1, {"SPY": 1.0})], label="SPY hold")
    kind, p = decision(day1, {"SPY": 1.0}, [], label="SPY hold")          # nothing left to send after the floor
    p["skipped_small"] = [{"symbol": "SPY", "side": "sell", "qty": again[0].qty, "notional": 2.8,
                           "reason": "notional under $5"}]
    rep = watch(records((kind, p)), hold)
    assert flagged(rep) == [] and rep["rows"][0]["ordered"] is False
