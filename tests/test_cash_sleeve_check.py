"""23.7 (A9, ADR-0043): scripts/cash_sleeve_check.py on made-up ledgers, forward files and activities.
Covers the three verdicts (too early, kill, not killed), dividends counted, a missing activities file, a ledger
with no cash-symbol sessions, refusals and failures per leg, cash_leg_dropped kept apart, the spread against the
forward file's opens, and the script never touching a broker."""
import json
import os
import sys
from datetime import date, timedelta

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import cash_sleeve_check as cs  # noqa: E402

from engine.alpaca_adapter import UNKNOWN  # noqa: E402
from engine.ledger import Ledger  # noqa: E402

PAPER = "alpaca_paper"
D0 = date(2026, 12, 3)


def day(i):
    d = D0
    while i > 0:
        d += timedelta(days=1)
        i -= d.weekday() < 5
    return d


def build(tmp_path, n_sessions, bil_px=91.0, rise=0.0, refusals=(), unknown=False, dropped=0, cash=True,
          fill_px_over_open=0.01):
    """A ledger: session i signals on day(i); the first buys BIL (fill a cent over the open), the rest hold.
    `rise` is the BIL price drift per session; the last session sells nothing (the mark is the last fill)."""
    led = Ledger(tmp_path / "ledger.jsonl")
    opens = []
    for i in range(n_sessions + 2):
        opens.append([day(i).isoformat(), round(bil_px + rise * i, 4)])
    led.append("note", {"msg": "starting_cash"})
    for i in range(n_sessions):
        sig = day(i)
        led.append("decision", {"source": "daily_paper_run", "dry_run": False, "signal_date": sig.isoformat(),
                                **({"cash_symbol": "BIL", "cash_leg_dropped": None} if cash else {})})
        if i == 0:
            led.append("order", {"order": {"symbol": "BIL", "side": "buy", "qty": 10.0, "signal_date": sig.isoformat()},
                                 "broker": PAPER, "client_order_id": "c0"})
            led.append("fill", {"symbol": "BIL", "side": "buy", "qty": 10.0, "price": bil_px + rise + fill_px_over_open,
                                "client_order_id": "c0", "broker": PAPER})
    for src, sym, reasons in refusals:
        led.append("refusal", {"source": src, "reasons": reasons, "broker": PAPER,
                               "order": {"symbol": sym, "side": "buy", "qty": 1.0, "signal_date": day(1).isoformat()}})
    if unknown:
        led.append("order", {"order": {"symbol": "BIL", "side": "sell", "qty": 1.0, "signal_date": day(2).isoformat()},
                             "broker": PAPER, "client_order_id": "c9"})
        led.append("note", {"msg": UNKNOWN, "client_order_id": "c9", "broker": PAPER})
    for _ in range(dropped):
        led.append("note", {"msg": "cash_leg_dropped", "symbol": "BIL", "reason": "no bar"})
    forward = {"cash_basis": "bil", "last_date": day(n_sessions).isoformat(), "opens": {"BIL": opens}}
    return str(tmp_path / "ledger.jsonl"), forward, opens


def write(tmp_path, forward=None, acts=None):
    paths = {}
    if forward is not None:
        (tmp_path / "fwd.json").write_text(json.dumps(forward))
        paths["fwd"] = str(tmp_path / "fwd.json")
    if acts is not None:
        (tmp_path / "acts.json").write_text(json.dumps(acts))
        paths["acts"] = str(tmp_path / "acts.json")
    return paths


def div(amount, d=None, sym="BIL", t="DIV"):
    return {"activity_type": t, "symbol": sym, "net_amount": str(amount), "date": (d or day(5)).isoformat()}


def run(capsys, ledger, fwd=None, acts=None, *extra):
    argv = ["--ledger", ledger]
    if fwd:
        argv += ["--forward", fwd]
    if acts:
        argv += ["--activities", acts]
    rc = cs.main(argv + list(extra))
    return rc, capsys.readouterr().out.strip().splitlines()


def test_too_early_prints_the_figures_so_far(tmp_path, capsys):
    ledger, fwd, _ = build(tmp_path, 10)
    p = write(tmp_path, fwd, [div(0.30)])
    rc, out = run(capsys, ledger, p["fwd"], p["acts"])
    assert rc == 0 and out[-1] == "verdict: too early (under 60 sessions)"
    assert any("10 session(s)" in x for x in out) and any("dividends 0.30" in x for x in out)


def test_kill_when_the_return_after_spread_is_under_zero(tmp_path, capsys):
    ledger, fwd, _ = build(tmp_path, 60, rise=-0.002)      # price falls, tiny dividend
    p = write(tmp_path, fwd, [div(0.01)])
    rc, out = run(capsys, ledger, p["fwd"], p["acts"])
    assert rc == 0 and out[-1] == "verdict: kill"
    assert any("under zero" in x for x in out)


def test_not_killed_when_the_return_is_positive_and_nothing_was_refused(tmp_path, capsys):
    ledger, fwd, _ = build(tmp_path, 60)
    p = write(tmp_path, fwd, [div(2.50)])
    rc, out = run(capsys, ledger, p["fwd"], p["acts"])
    assert rc == 0 and out[-1] == "verdict: not killed"


def test_dividends_are_counted_and_only_the_cash_symbols_div_since_the_first_session(tmp_path):
    ledger, fwd, _ = build(tmp_path, 60)
    acts = [div(1.00), div(0.50, sym="SPY"), div(9.0, t="FEE"), div(7.0, d=D0 - timedelta(days=30)),
            div(0.25, t="DIVNRA")]
    r = cs.check(cs.read_ledger(ledger), [("f", fwd)], acts, "")
    assert r["dividends"]["usd"] == pytest.approx(1.25) and r["dividends"]["count"] == 2
    # the same fills with the dividends add exactly them to the P&L
    r0 = cs.check(cs.read_ledger(ledger), [("f", fwd)], [], "")
    assert r["pnl_after_spread_usd"] - r0["pnl_after_spread_usd"] == pytest.approx(1.25, abs=0.011)
    assert r["dividends"]["pct_a_year_on_avg_holding"] > 0


def test_a_missing_activities_file_leaves_dividends_unread_and_gives_no_verdict(tmp_path, capsys):
    ledger, fwd, _ = build(tmp_path, 60, rise=-0.002)      # would be a kill on return if dividends were zero
    p = write(tmp_path, fwd)
    rc, out = run(capsys, ledger, p["fwd"], str(tmp_path / "nope.json"))
    assert rc == 2 and out[-1] == "verdict: " + cs.NO_VERDICT      # fail closed: never "not killed" unread
    assert any("unread" in x and "not found" in x for x in out) and any("skipped" in x for x in out)


def test_a_ledger_with_no_cash_symbol_sessions(tmp_path, capsys):
    ledger, fwd, _ = build(tmp_path, 70, cash=False)
    rc, out = run(capsys, ledger, write(tmp_path, fwd)["fwd"])
    assert rc == 0 and out[-1] == "verdict: too early (under 60 sessions)"
    assert "no session ran with the cash symbol" in out[0]


def test_dry_run_decisions_are_not_sessions(tmp_path):
    ledger, fwd, _ = build(tmp_path, 3)
    Ledger(ledger).append("decision", {"dry_run": True, "signal_date": day(9).isoformat(), "cash_symbol": "BIL"})
    assert cs.check(cs.read_ledger(ledger), [("f", fwd)], [], "")["sessions"] == 3


def test_a_bil_governor_refusal_kills_but_a_stop_refusal_and_a_dropped_leg_do_not(tmp_path):
    ledger, fwd, _ = build(tmp_path, 60, refusals=[("governor", "BIL", ["max_position_pct exceeded"])])
    r = cs.check(cs.read_ledger(ledger), [("f", fwd)], [div(2.5)], "")
    assert r["verdict"] == "kill" and r["legs"]["BIL"]["refused"] == 1 and r["legs"]["rule"]["refused"] == 0
    p2 = tmp_path / "b"
    p2.mkdir()
    ledger, fwd, _ = build(p2, 60, refusals=[("stop", "BIL", ["stop flag is set"])], dropped=2)
    r = cs.check(cs.read_ledger(ledger), [("f", fwd)], [div(2.5)], "")
    assert r["verdict"] == "not killed" and r["legs"]["BIL"]["refused"] == 1 and r["cash_leg_dropped"] == 2


def test_an_orders_per_day_refusal_on_the_rule_leg_kills_other_rule_refusals_do_not(tmp_path):
    ledger, fwd, _ = build(tmp_path, 60, refusals=[("governor", "QQQ", ["max_orders_per_day reached"])])
    assert cs.check(cs.read_ledger(ledger), [("f", fwd)], [div(2.5)], "")["verdict"] == "kill"
    p2 = tmp_path / "b"
    p2.mkdir()
    ledger, fwd, _ = build(p2, 60, refusals=[("governor", "QQQ", ["max_order_usd exceeded"])])
    r = cs.check(cs.read_ledger(ledger), [("f", fwd)], [div(2.5)], "")
    assert r["verdict"] == "not killed" and r["legs"]["rule"]["refused"] == 1


def test_failed_orders_are_counted_per_leg_and_are_not_refusals(tmp_path):
    ledger, fwd, _ = build(tmp_path, 5, unknown=True, refusals=[("alpaca", "QQQ", ["order rejected at once by alpaca"])])
    r = cs.check(cs.read_ledger(ledger), [("f", fwd)], [], "")
    assert r["legs"]["BIL"] == {"refused": 0, "failed": 1, "refused_by_extra_orders": 0}
    assert r["legs"]["rule"] == {"refused": 0, "failed": 1, "refused_by_extra_orders": 0}


def test_the_spread_is_the_fill_against_the_forward_opens(tmp_path):
    ledger, fwd, _ = build(tmp_path, 5, fill_px_over_open=0.02)
    r = cs.check(cs.read_ledger(ledger), [("f", fwd)], [], "")
    assert r["bil"]["spread_usd"] == pytest.approx(0.20)       # 10 units, 2 cents over the open
    assert r["return_before_spread_pct"] > r["return_after_spread_pct"]
    assert r["forward_cash_basis"] == "bil"
    fwd.pop("cash_basis")
    assert cs.check(cs.read_ledger(ledger), [("f", fwd)], [], "")["forward_cash_basis"] is None


def test_bad_input_exits_2_and_the_script_has_no_broker(tmp_path, capsys):
    assert cs.main(["--ledger", str(tmp_path / "none.jsonl")]) == 2
    src = open(cs.__file__).read()
    assert "alpaca.trading" not in src and "TradingClient" not in src and "urllib" not in src


def test_a_missing_activities_file_under_60_sessions_is_still_too_early(tmp_path, capsys):
    ledger, fwd, _ = build(tmp_path, 10)
    rc, out = run(capsys, ledger, write(tmp_path, fwd)["fwd"], str(tmp_path / "nope.json"))
    assert rc == 0 and out[-1] == "verdict: too early (under 60 sessions)"
