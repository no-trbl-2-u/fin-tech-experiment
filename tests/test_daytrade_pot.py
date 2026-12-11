"""Spec 35, chunk 35.2 (A2): the day-trading pot's state from its own ledger (ADR-0049, ADR-0038)."""
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from engine import governor, ledger as ledger_mod, safety, slice as slice_mod
from engine.daytrade import config as dt
from engine.daytrade import pot

ROOT = Path(__file__).resolve().parent.parent
LIMITS = governor.load_limits(ROOT / "config" / "limits.yaml")
import dataclasses as _dc
CFG = _dc.replace(dt.load(), max_trades_per_day=3)  # tests assume a cap of 3 (live config has none, ADR-0052)
B = CFG.broker


def utc(s):
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)


def write_ledger(path, recs, head=True):
    """recs: (ts_utc, kind, payload). A properly chained ledger with the given timestamps."""
    prev, lines = ledger_mod.GENESIS, []
    for i, (ts, kind, payload) in enumerate(recs, 1):
        r = {"seq": i, "ts_utc": ts, "kind": kind, "payload": payload, "prev_hash": prev}
        r["hash"] = ledger_mod._hash(r)
        prev = r["hash"]
        lines.append(ledger_mod._canonical(r))
    Path(path).write_text("".join(x + "\n" for x in lines), encoding="utf-8")
    if head and lines:
        ledger_mod._write_head(str(path), len(lines), prev)
    return str(path)


def order(ts, coid, sym, qty, px, stop, target, broker=B):
    """A bracket order record in the adapter's own shape (AlpacaPaperBroker.submit_bracket)."""
    return (ts, "order", {"broker": broker, "client_order_id": coid, "sent_as": "bracket",
                          "order": {"symbol": sym, "side": "buy", "qty": qty, "est_price": px,
                                    "order_type": "market", "asset_class": "us_equity", "signal_date": None},
                          "stop_price": stop, "target_price": target})


ADAPTER_LEG = {"entry": None, "stop": "stop_loss", "target": "take_profit", "flatten": None}


def fill(ts, coid, sym, side, qty, px, leg, broker=B, **extra):
    """A fill record in the adapter's own shape. `leg` is the pot's name for it: entry and flatten carry no leg,
    a stop exit is "stop_loss" and a target exit "take_profit"; any other word is written as given."""
    p = {"broker": broker, "client_order_id": coid, "symbol": sym, "side": side, "qty": qty, "price": px,
         "order_id": "o-" + str(coid), "status": "filled", **extra}
    wire = ADAPTER_LEG.get(leg, leg)
    if wire is not None:
        p["leg"] = wire
    return (ts, "fill", p)


DAY = "2026-12-10"           # a Thursday, New York winter time (UTC-5): 14:40Z is 09:40


def at(hhmm, day=DAY):
    return f"{day}T{hhmm}:00+00:00"


def three_round_trips():
    return [
        order(at("14:40"), "dt-1", "AAA", 20, 20.00, 19.50, 21.00),
        fill(at("14:40"), "dt-1", "AAA", "buy", 20, 20.00, "entry"),
        fill(at("15:30"), "dt-1", "AAA", "sell", 20, 21.00, "target"),            # +20.00 at the target
        order(at("16:00"), "dt-2", "BBB", 25, 19.80, 19.60, 20.40),
        fill(at("16:00"), "dt-2", "BBB", "buy", 25, 19.80, "entry"),
        fill(at("16:30"), "dt-2", "BBB", "sell", 25, 19.60, "stop"),              # -5.00 at the stop
        order(at("18:00"), "dt-3", "CCC", 10, 50.00, 49.00, 52.00),
        fill(at("18:00"), "dt-3", "CCC", "buy", 10, 50.00, "entry"),
        fill(at("20:40"), "dt-3", "CCC", "sell", 10, 50.30, "flatten"),           # +3.00 flattened
    ]


def state(tmp_path, recs, now=None, marks=None, head=True):
    p = write_ledger(tmp_path / "dt.jsonl", recs, head)
    return pot.from_ledger(p, CFG, now or utc(f"{DAY}T21:00:00"), marks)


# ---- A2 -------------------------------------------------------------------

def test_three_round_trips_give_exact_numbers(tmp_path):
    s = state(tmp_path, three_round_trips())
    assert s.ok and s.reason is None
    assert s.pot_usd == 2000
    assert s.cash == pytest.approx(2018.00)
    assert s.realized_total == pytest.approx(18.00)
    assert s.realized_today == pytest.approx(18.00)
    assert s.positions == ()
    assert s.equity == pytest.approx(2018.00)
    assert s.trades_today == 3 and s.trades_remaining == 0
    assert s.peak_equity == pytest.approx(2020.00)
    assert s.drawdown_pct == pytest.approx(2 / 2020 * 100)
    assert s.loss_today_usd == 0
    assert [c["leg"] for c in s.closed_trades] == ["target", "stop", "flatten"]
    assert [round(c["pnl"], 2) for c in s.closed_trades] == [20.00, -5.00, 3.00]
    assert not s.daily_loss_stop and not s.derisk and not s.halt_latched
    # three trades taken: the limit blocks a fourth entry, and says why
    assert s.entries_blocked and s.block_reasons == ["max_trades_per_day"]


def test_no_cap_never_blocks_on_trade_count(tmp_path):
    p = write_ledger(tmp_path / "dt.jsonl", three_round_trips(), True)
    s = pot.from_ledger(p, _dc.replace(CFG, max_trades_per_day=None), utc(f"{DAY}T21:00:00"), None)
    assert s.trades_today == 3 and s.trades_remaining is None
    assert not s.entries_blocked and "max_trades_per_day" not in s.block_reasons


def test_cash_agrees_with_the_daily_slice_arithmetic(tmp_path):
    recs = three_round_trips()
    cash, pos, _ = slice_mod.ledger_fills([{"kind": k, "payload": p} for _, k, p in recs], broker=B)
    s = state(tmp_path, recs)
    assert s.cash == pytest.approx(CFG.pot_usd + cash)
    assert not pos or all(abs(q) < 1e-9 for q in pos.values())


def test_only_the_pots_broker_counts(tmp_path):
    other = [
        order(at("14:41"), "x-1", "ZZZ", 100, 10.0, 9.0, 11.0, broker="alpaca_paper"),
        fill(at("14:41"), "x-1", "ZZZ", "buy", 100, 10.0, "entry", broker="alpaca_paper"),
        ("2026-12-10T14:42:00+00:00", "fill", {"symbol": "ZZZ", "side": "sell", "qty": 100, "price": 1.0}),
        ("2026-12-10T14:43:00+00:00", "note", {"msg": "safety_latch_set", "latch": "halt", "broker": "alpaca_paper"}),
        ("2026-12-10T14:44:00+00:00", "refusal", {"broker": "alpaca_paper", "client_order_id": "dt-1"}),
    ]
    base = three_round_trips()
    s = state(tmp_path, base[:3] + other + base[3:])
    assert s.cash == pytest.approx(2018.00) and s.trades_today == 3
    assert not s.halt_latched and s.positions == ()


# ---- trade count ------------------------------------------------------------

def test_an_unfilled_order_still_counts_as_a_trade_and_a_refused_one_does_not(tmp_path):
    recs = [
        order(at("14:40"), "dt-1", "AAA", 20, 20.0, 19.5, 21.0),                       # sent, never filled
        order(at("14:50"), "dt-2", "BBB", 20, 20.0, 19.5, 21.0),                       # sent, then refused by alpaca
        ("2026-12-10T14:50:01+00:00", "refusal", {"broker": B, "client_order_id": "dt-2", "source": "alpaca"}),
        ("2026-12-10T14:51:00+00:00", "refusal", {"broker": B, "source": "governor", "reasons": ["x"]}),
    ]
    s = state(tmp_path, recs)
    assert s.trades_today == 1 and s.trades_remaining == 2 and not s.entries_blocked
    assert s.positions == () and s.cash == 2000


def test_trade_count_resets_on_the_new_york_date_across_dst(tmp_path):
    # spring forward 2026-03-08: 03:59Z on the 9th is 23:59 EDT on the 8th; 04:00Z is midnight on the 9th
    recs = [order("2026-03-09T03:59:00+00:00", "dt-1", "AAA", 10, 20.0, 19.0, 22.0),
            order("2026-03-06T20:00:00+00:00", "dt-0", "AAA", 10, 20.0, 19.0, 22.0)]
    p = write_ledger(tmp_path / "a.jsonl", recs)
    assert pot.from_ledger(p, CFG, utc("2026-03-09T03:59:30")).trades_today == 1     # the 8th
    assert pot.from_ledger(p, CFG, utc("2026-03-09T04:00:00")).trades_today == 0     # the 9th: reset
    assert pot.from_ledger(p, CFG, utc("2026-03-06T21:00:00")).trades_today == 1     # the Friday before
    # fall back 2026-11-01: 04:59Z on the 2nd is 23:59 EST on the 1st; 05:00Z is midnight on the 2nd
    recs = [order("2026-11-02T04:59:00+00:00", "dt-1", "AAA", 10, 20.0, 19.0, 22.0)]
    p = write_ledger(tmp_path / "b.jsonl", recs)
    assert pot.from_ledger(p, CFG, utc("2026-11-02T04:59:30")).trades_today == 1
    assert pot.from_ledger(p, CFG, utc("2026-11-02T05:00:00")).trades_today == 0


def test_realized_today_and_loss_today_reset_with_the_day(tmp_path):
    recs = three_round_trips()
    p = write_ledger(tmp_path / "a.jsonl", recs)
    nxt = pot.from_ledger(p, CFG, utc("2026-12-11T15:00:00"))
    assert nxt.realized_today == 0 and nxt.realized_total == pytest.approx(18.0) and nxt.trades_today == 0


# ---- open positions and equity ---------------------------------------------

def open_book():
    return [
        order(at("14:40"), "dt-1", "AAA", 20, 20.00, 19.50, 21.00),
        fill(at("14:40"), "dt-1", "AAA", "buy", 12, 20.00, "entry"),
        fill(at("14:41"), "dt-1", "AAA", "buy", 8, 20.10, "entry"),
    ]


def test_open_position_average_entry_bracket_and_equity(tmp_path):
    s = state(tmp_path, open_book())
    (p,) = s.positions
    assert (p.symbol, p.qty) == ("AAA", 20)
    assert p.avg_entry == pytest.approx(20.04) and p.stop == 19.50 and p.target == 21.00
    assert s.cash == pytest.approx(2000 - 12 * 20 - 8 * 20.10)
    assert s.equity == pytest.approx(s.cash + 20 * 19.50)          # no mark: valued at its stop (conservative)
    assert s.equity_basis == "conservative"
    m = state(tmp_path, open_book(), marks={"AAA": 20.50})
    assert m.equity == pytest.approx(m.cash + 20 * 20.50) and m.equity_basis == "marked"
    assert m.unrealized == pytest.approx(20 * (20.50 - 20.04))


def test_partial_exit_keeps_average_cost(tmp_path):
    recs = open_book() + [fill(at("15:00"), "dt-1", "AAA", "sell", 5, 21.0, "target")]
    s = state(tmp_path, recs)
    (p,) = s.positions
    assert p.qty == 15 and p.avg_entry == pytest.approx(20.04)
    assert s.realized_total == pytest.approx(5 * (21.0 - 20.04))


# ---- latches at the limit --------------------------------------------------

def one_trade(day, hhmm, coid, buy, sell, leg="stop", qty=1, sym="AAA"):
    t = at(hhmm, day)
    return [order(t, coid, sym, qty, buy, buy - 1, buy + 1), fill(t, coid, sym, "buy", qty, buy, "entry"),
            fill(at("20:00", day), coid, sym, "sell", qty, sell, leg)]


def test_daily_loss_stop_trips_at_exactly_three_percent_of_equity(tmp_path):
    # day 1 wins 60.00 (equity 2060.00); day 2 loses L. At L=60.00 equity is 2000.00 and 3% of it is 60.00.
    win = one_trade("2026-12-09", "14:40", "dt-1", 1000.00, 1060.00, "target")
    day2 = lambda sell: one_trade(DAY, "14:40", "dt-2", 1000.00, sell)
    now = utc(f"{DAY}T21:00:00")
    p = lambda recs, n: write_ledger(tmp_path / n, recs)
    exact = pot.from_ledger(p(win + day2(940.00), "e"), CFG, now)
    assert exact.loss_today_usd == pytest.approx(60.00) and exact.daily_loss_stop
    below = pot.from_ledger(p(win + day2(940.01), "b"), CFG, now)           # loses 59.99
    assert below.loss_today_usd == pytest.approx(59.99) and not below.daily_loss_stop
    above = pot.from_ledger(p(win + day2(939.99), "a"), CFG, now)           # loses 60.01
    assert above.daily_loss_stop
    assert exact.entries_blocked and "daily_loss_stop" in exact.block_reasons
    assert not below.entries_blocked
    # the stop is for today only: tomorrow the entries are open again
    tomorrow = pot.from_ledger(p(win + day2(940.00), "t"), CFG, utc("2026-12-11T15:00:00"))
    assert not tomorrow.daily_loss_stop and tomorrow.loss_today_usd == 0


def loss_ledger(tmp_path, sell, name="l"):
    return write_ledger(tmp_path / name, one_trade("2026-12-09", "14:40", "dt-1", 1000.00, sell))


NOW = utc(f"{DAY}T15:00:00")


def test_derisk_on_at_fifteen_percent_below_peak(tmp_path):
    # peak 2000.00. Loss 300.00 -> equity 1700.00 = exactly 15% below.
    assert pot.from_ledger(loss_ledger(tmp_path, 700.00, "x"), CFG, NOW).derisk
    assert not pot.from_ledger(loss_ledger(tmp_path, 700.01, "y"), CFG, NOW).derisk      # 14.9995%
    assert pot.from_ledger(loss_ledger(tmp_path, 699.99, "z"), CFG, NOW).derisk


def test_derisk_off_at_ten_percent_below_peak_and_not_before(tmp_path):
    def run(recover_sell, name):
        recs = (one_trade("2026-12-08", "14:40", "dt-1", 1000.00, 699.99)                 # equity 1699.99: on
                + one_trade("2026-12-09", "14:40", "dt-2", 1000.00, recover_sell, "target"))
        return pot.from_ledger(write_ledger(tmp_path / name, recs), CFG, NOW)
    assert run(1100.01, "a").derisk is False         # equity 1800.00 = exactly 10% below: off
    assert run(1100.02, "b").derisk is False         # 9.9995%
    assert run(1100.00, "c").derisk is True          # 1799.99, 10.0005%: stays on
    s = run(1100.01, "d")
    # ADR-0051: the caps follow the pot. Equity 1800.00 of a 2000 pot: 0.9 of $1,000 (ADR-0053) and of $10.
    assert s.effective_max_position_usd == 900 and s.effective_risk_usd == 9


def test_derisk_halves_the_pots_caps(tmp_path):
    s = pot.from_ledger(loss_ledger(tmp_path, 700.00), CFG, NOW)
    f = CFG.derisk_exposure_factor
    grow = s.equity / CFG.pot_usd                    # 1700.00 / 2000 (ADR-0051)
    assert s.derisk and s.effective_max_position_usd == pytest.approx(CFG.max_position_usd * grow * f, abs=1e-6)
    assert s.effective_risk_usd == pytest.approx(CFG.risk_usd * grow * f, abs=1e-6)


def test_the_caps_grow_with_the_pot_and_have_no_dollar_ceiling(tmp_path):
    # ADR-0051 ("reinvesting any earnings"): a fresh pot has the config's caps; a pot that has earned has more.
    fresh = pot.from_ledger(tmp_path / "none.jsonl", CFG, NOW)
    assert fresh.effective_max_position_usd == CFG.max_position_usd and fresh.effective_risk_usd == CFG.risk_usd
    won = one_trade("2026-12-08", "14:40", "dt-1", 1000.00, 1200.00, "target")           # +200.00: equity 2200.00
    s = pot.from_ledger(write_ledger(tmp_path / "w", won), CFG, NOW)
    assert s.equity == 2200 and not s.derisk
    assert s.effective_max_position_usd == 1100 and s.effective_risk_usd == 11
    assert s.effective_max_position_usd > CFG.max_position_usd and s.effective_risk_usd > CFG.risk_usd
    big = one_trade("2026-12-08", "14:40", "dt-1", 1000.00, 3000.00, "target")           # equity 4000.00: twice the pot
    s = pot.from_ledger(write_ledger(tmp_path / "b", big), CFG, NOW)
    assert s.effective_max_position_usd == 2000 and s.effective_risk_usd == 20
    # the position cap is the pot's own share (ADR-0053: half); the risk line is still limits.yaml's
    lim = governor.load_limits(dt.LIMITS_PATH)
    assert s.effective_max_position_usd == s.equity * CFG.max_position_usd / CFG.pot_usd
    assert s.effective_risk_usd <= s.equity * lim["risk_per_trade_pct"] / 100


def test_halt_at_exactly_twenty_two_percent_below_peak(tmp_path):
    # peak 2000.00. Loss 440.00 -> equity 1560.00 = exactly 22% below.
    assert pot.from_ledger(loss_ledger(tmp_path, 560.00, "x"), CFG, NOW).halt_latched
    assert not pot.from_ledger(loss_ledger(tmp_path, 560.01, "y"), CFG, NOW).halt_latched      # 21.9995%
    assert pot.from_ledger(loss_ledger(tmp_path, 559.99, "z"), CFG, NOW).halt_latched
    s = pot.from_ledger(loss_ledger(tmp_path, 560.00, "w"), CFG, utc("2026-12-11T15:00:00"))
    assert s.halt_latched and s.entries_blocked and "halt" in s.block_reasons    # a later day does not lift it


def test_halt_stays_after_equity_recovers(tmp_path):
    recs = (one_trade("2026-12-08", "14:40", "dt-1", 1000.00, 559.99)
            + one_trade("2026-12-09", "14:40", "dt-2", 1000.00, 1300.00, "target"))   # back to 1860: 7% below
    s = pot.from_ledger(write_ledger(tmp_path / "h", recs), CFG, NOW)
    assert s.halt_latched and s.drawdown_pct < 10


def test_halt_trips_on_a_mark_too_and_asks_for_a_note(tmp_path):
    recs = [order(at("14:40"), "dt-1", "AAA", 1, 1000.0, 900.0, 1100.0),
            fill(at("14:40"), "dt-1", "AAA", "buy", 1, 1000.0, "entry")]
    s = state(tmp_path, recs, marks={"AAA": 559.99})
    assert s.halt_latched
    (kind, payload), = s.latch_notes()
    assert kind == "note" and payload["msg"] == safety.LATCH_SET_NOTE and payload["latch"] == safety.HALT
    ok = state(tmp_path, recs, marks={"AAA": 560.01})
    assert not ok.halt_latched and ok.latch_notes() == []


def test_halt_is_cleared_only_by_the_safety_clear_note(tmp_path):
    p = loss_ledger(tmp_path, 559.99)
    s = pot.from_ledger(p, CFG, NOW)
    assert s.halt_latched
    led = ledger_mod.Ledger(p)
    for kind, payload in s.latch_notes():
        led.append(kind, payload)
    # a second look: still latched, nothing more to write
    s2 = pot.from_ledger(p, CFG, datetime.now(timezone.utc))    # the note was stamped with the clock's now
    assert s2.halt_latched and s2.halt_note_standing and s2.latch_notes() == []
    # the owner's clear is engine.safety's own, on the pot's ledger
    assert safety.Safety(ledger_mod.Ledger(p), LIMITS).clear(safety.HALT, "owner reviewed the day")
    after = pot.from_ledger(p, CFG, datetime.now(timezone.utc))
    assert not after.halt_latched and "halt" not in after.block_reasons
    assert after.peak_equity == pytest.approx(after.equity) and after.drawdown_pct == 0   # the peak starts again
    assert not after.derisk


def test_a_clear_note_with_nothing_latched_does_nothing(tmp_path):
    recs = [(at("14:30"), "note", {"msg": safety.LATCH_CLEARED_NOTE, "latch": safety.HALT, "reason": "x"})]
    s = state(tmp_path, recs + one_trade(DAY, "15:00", "dt-1", 1000.0, 1010.0, "target"))
    assert not s.halt_latched and s.peak_equity == pytest.approx(2010.0)


# ---- fail closed ------------------------------------------------------------

def assert_halted(s):
    assert s.ok is False and s.reason
    assert s.halt_latched and s.entries_blocked and "ledger_unreadable" in s.block_reasons
    g = s.governor_state()
    d = governor.check({"symbol": "AAA", "side": "buy", "asset_class": "us_equity", "order_type": "market",
                        "qty": 1, "est_price": 20.0}, g, LIMITS)
    assert not d.allowed


def test_a_broken_hash_chain_counts_as_halted(tmp_path):
    p = write_ledger(tmp_path / "t", three_round_trips())
    lines = Path(p).read_text().splitlines()
    rec = json.loads(lines[2])
    rec["payload"]["price"] = 99.0                       # edited after the fact; hash no longer matches
    lines[2] = json.dumps(rec)
    Path(p).write_text("\n".join(lines) + "\n")
    assert_halted(pot.from_ledger(p, CFG, NOW))


def test_cut_tail_counts_as_halted(tmp_path):
    p = write_ledger(tmp_path / "t", three_round_trips())
    lines = Path(p).read_text().splitlines()
    Path(p).write_text("\n".join(lines[:-2]) + "\n")      # the head record still names the last seq
    assert_halted(pot.from_ledger(p, CFG, NOW))


@pytest.mark.parametrize("body", [b"not json\n", b"\xff\xfe\x00bad", b"\n"])
def test_an_unreadable_ledger_counts_as_halted(tmp_path, body):
    p = tmp_path / "t"
    p.write_bytes(body)
    assert_halted(pot.from_ledger(str(p), CFG, NOW))


def test_a_ledger_path_that_is_a_folder_counts_as_halted(tmp_path):
    assert_halted(pot.from_ledger(str(tmp_path), CFG, NOW))


def test_a_missing_ledger_is_a_fresh_pot(tmp_path):
    s = pot.from_ledger(str(tmp_path / "none.jsonl"), CFG, NOW)
    assert s.ok and s.cash == 2000 and s.equity == 2000 and s.trades_today == 0 and not s.entries_blocked


def test_an_inconsistent_fill_counts_as_halted(tmp_path):
    over = [fill(at("14:40"), "dt-1", "AAA", "sell", 5, 20.0, "flatten")]          # sells what it never held
    assert_halted(state(tmp_path, over))
    bad = [fill(at("14:40"), "dt-1", "AAA", "buy", -5, 20.0, "entry")]
    assert_halted(state(tmp_path, bad))
    nolegs = open_book() + [fill(at("15:00"), "dt-1", "AAA", "sell", 5, 21.0, "who-knows")]
    assert_halted(state(tmp_path, nolegs))
    nan = [fill(at("14:40"), "dt-1", "AAA", "buy", 5, "abc", "entry")]
    assert_halted(state(tmp_path, nan))


# ---- the governor's view ----------------------------------------------------

def test_governor_state_is_the_pots_not_the_accounts(tmp_path):
    s = state(tmp_path, open_book(), marks={"AAA": 20.0})
    g = s.governor_state()
    assert g["equity"] == pytest.approx(s.equity) and g["cash"] == pytest.approx(s.cash)
    assert g["positions"] == {"AAA": 20}
    assert g["today_loss_usd"] == pytest.approx(s.loss_today_usd)
    assert g["cumulative_loss_usd"] == pytest.approx(max(0.0, 2000 - s.equity))
    assert g["orders_today"] == 1 and g["derisk"] is False and g["halt_latched"] is False
    assert g["peak_equity"] == pytest.approx(2001.2)    # last fill price of the entry
    buy = {"symbol": "BBB", "side": "buy", "asset_class": "us_equity", "order_type": "market",
           "qty": 19, "est_price": 20.0, "stop_price": 19.5}
    assert governor.check(buy, g, LIMITS).allowed


def test_governor_refuses_opening_orders_when_the_pot_is_halted_or_stopped(tmp_path):
    buy = {"symbol": "BBB", "side": "buy", "asset_class": "us_equity", "order_type": "market",
           "qty": 1, "est_price": 20.0}
    halted = pot.from_ledger(loss_ledger(tmp_path, 559.99), CFG, NOW).governor_state()
    d = governor.check(buy, halted, LIMITS)
    assert not d.allowed and any("halt" in r for r in d.reasons)
    win = one_trade("2026-12-09", "14:40", "dt-1", 1000.00, 1060.00, "target")
    stopped = pot.from_ledger(write_ledger(tmp_path / "s", win + one_trade(DAY, "14:40", "dt-2", 1000.0, 940.0)),
                              CFG, utc(f"{DAY}T21:00:00")).governor_state()
    d = governor.check(buy, stopped, LIMITS)
    assert not d.allowed and any("daily loss stop" in r for r in d.reasons)


def test_pure_compute_takes_records_and_does_not_touch_a_file():
    recs = [{"seq": i, "ts_utc": ts, "kind": k, "payload": p} for i, (ts, k, p) in enumerate(three_round_trips(), 1)]
    s = pot.compute(recs, CFG, utc(f"{DAY}T21:00:00"))
    assert s.cash == pytest.approx(2018.0)


def test_records_after_the_instant_are_not_seen(tmp_path):
    s = state(tmp_path, three_round_trips(), now=utc(f"{DAY}T15:00:00"))
    assert s.trades_today == 1 and s.positions[0].symbol == "AAA"


# ---- the adapter's shapes are the contract (the round trip is tests/test_daytrade_ledger_contract.py) ----------

def test_a_stop_loss_leg_is_a_stop_exit_and_a_take_profit_leg_a_target_exit(tmp_path):
    s = state(tmp_path, three_round_trips())
    assert [c["leg"] for c in s.closed_trades][:2] == ["target", "stop"]
    raw = [r for r in three_round_trips() if r[1] == "fill"]
    assert [r[2].get("leg") for r in raw] == [None, "take_profit", None, "stop_loss", None, None]


def test_the_bracket_is_read_from_the_top_level_stop_and_target_of_a_bracket_order(tmp_path):
    s = state(tmp_path, [order(at("14:40"), "dt-1", "AAA", 20, 20.0, 19.5, 21.0),
                         fill(at("14:40"), "dt-1", "AAA", "buy", 20, 20.0, "entry")])
    assert [(p.stop, p.target) for p in s.positions] == [(19.5, 21.0)]
    plain = order(at("14:40"), "dt-1", "AAA", 20, 20.0, 19.5, 21.0)
    plain[2]["sent_as"] = "qty"            # a plain market order carries no bracket, whatever else it has
    s = state(tmp_path, [plain, fill(at("14:40"), "dt-1", "AAA", "buy", 20, 20.0, "entry")])
    assert [(p.stop, p.target) for p in s.positions] == [(None, None)]


def test_a_sell_with_no_leg_is_a_flatten_only_with_the_day_trading_order_id(tmp_path):
    held = [order(at("14:40"), "dt-1", "AAA", 20, 20.0, 19.5, 21.0), fill(at("14:40"), "dt-1", "AAA", "buy", 20, 20.0, "entry")]
    ok = state(tmp_path, held + [fill(at("15:00"), "dt-2026-12-10-f-1", "AAA", "sell", 20, 20.5, "flatten")])
    assert ok.ok and [c["leg"] for c in ok.closed_trades] == ["flatten"]
    for coid in ("daily-1", "", None):
        assert_halted(state(tmp_path, held + [fill(at("15:00"), coid, "AAA", "sell", 20, 20.5, "flatten")]))


@pytest.mark.parametrize("leg", ["stop", "target", "flatten", "entry", "exit"])
def test_the_pots_own_leg_names_are_not_accepted_on_the_wire(tmp_path, leg):
    held = [order(at("14:40"), "dt-1", "AAA", 20, 20.0, 19.5, 21.0), fill(at("14:40"), "dt-1", "AAA", "buy", 20, 20.0, "entry")]
    sell = fill(at("15:00"), "dt-1", "AAA", "sell", 20, 20.5, "x")
    sell[2]["leg"] = leg
    assert_halted(state(tmp_path, held + [sell]))
    buy = fill(at("14:41"), "dt-1", "AAA", "buy", 1, 20.0, "x")
    buy[2]["leg"] = leg
    assert_halted(state(tmp_path, held + [buy]))

