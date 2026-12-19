import os
import sys
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace as NS

import pytest
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import daily_paper_run as cli  # noqa: E402

from engine.ledger import Ledger
from helpers import relaxed_limits
from synth import weekdays

UTC = timezone.utc
NOW = datetime(2026, 12, 3, 15, 0, tzinfo=UTC)          # Thursday, market open, today's bar unknown
ENV = {"APCA_API_KEY_ID": "dummy-id", "APCA_API_SECRET_KEY": "dummy-secret"}


class FakeData:
    def __init__(self, days=300, last=date(2026, 12, 2), price=500.0):
        ds = [d for d in weekdays(date(2025, 8, 1), 400) if d <= last][-days:]
        self.bars = [NS(timestamp=datetime(d.year, d.month, d.day, 5, tzinfo=UTC), open=price, high=price + 1,
                        low=price - 1, close=price + i * 0.1, volume=1000) for i, d in enumerate(ds)]
        # a partial bar for today must be ignored by the clock gate
        self.bars.append(NS(timestamp=datetime(2026, 12, 3, 5, tzinfo=UTC), open=1.0, high=2.0, low=0.5,
                            close=1.5, volume=5))

    def get_stock_bars(self, req):
        return NS(data={"SPY": self.bars})


class FakeTrading:
    def __init__(self, equity=10_000.0, positions=None):
        self.acct = NS(equity=str(equity), cash=str(equity), last_equity=str(equity))
        self.pos = positions or []
        self.submitted = []

    def get_account(self):
        return self.acct

    def get_all_positions(self):
        return self.pos

    def get_orders(self, filter=None):          # nothing open at the broker
        return []

    def submit_order(self, order_data):
        self.submitted.append(order_data)
        return NS(id=f"id-{len(self.submitted)}", status=NS(value="accepted"), filled_qty="0",
                  filled_avg_price=None)


@pytest.fixture
def env(tmp_path):
    (tmp_path / "limits.yaml").write_text(yaml.safe_dump(relaxed_limits()))
    (tmp_path / "exp").mkdir()
    (tmp_path / "exp" / "0001-x.md").write_text("- status: shakedown\n")
    return tmp_path


def _slice_holding_at_close(env, qty):
    """A ledger whose slice bought `qty` SPY at FakeData's last close, so its equity is exactly $2,000 (ADR-0058)."""
    (env / "p").mkdir(exist_ok=True)
    Ledger(env / "p" / "ledger.jsonl").append("fill", {"broker": "alpaca_paper", "symbol": "SPY", "side": "buy",
                                                        "qty": qty, "price": FakeData().bars[-2].close})


def go(env, *extra, trading=None, data=None, now=NOW):
    argv = ["--experiment", "0001", "--limits", str(env / "limits.yaml"),
            "--experiments-dir", str(env / "exp"), "--ledger", str(env / "p" / "ledger.jsonl"),
            "--stop-path", str(env / "STOP"), *extra]
    return cli.main(argv, data_client=data or FakeData(), trading_client=trading or FakeTrading(),
                    request_builder=lambda *a: a, order_builder=lambda o: ("REQ", o.symbol, o.side, o.qty),
                    env=ENV, now=now)


def records(env):
    """The run's ledger records, without the notes engine.safety keeps (peak and de-risk, ADR-0038)."""
    return [r for r in Ledger(env / "p" / "ledger.jsonl")
            if not str(r["payload"].get("msg", "")).startswith(("safety_", "slice_state"))]


def test_dry_run_is_default_and_sends_nothing(env, capsys):
    t = FakeTrading()
    assert go(env, trading=t) == 0
    out = capsys.readouterr().out
    assert "DRY RUN" in out and "buy" in out and "nothing sent" in out
    assert t.submitted == []
    recs = records(env)
    assert [r["kind"] for r in recs] == ["decision"] and recs[0]["payload"]["dry_run"] is True
    assert recs[0]["payload"]["intended_orders"][0]["qty"] > 0


def test_explicit_dry_run_flag_same(env):
    t = FakeTrading()
    assert go(env, "--dry-run", trading=t) == 0 and t.submitted == []


def test_submit_sends_through_adapter_and_ledger(env, capsys):
    t = FakeTrading()
    assert go(env, "--submit", trading=t) == 0
    assert len(t.submitted) == 1 and t.submitted[0][:3] == ("REQ", "SPY", "buy")
    kinds = [r["kind"] for r in records(env)]
    # 31.2: the first submit run writes the starting-cash note and one reconcile record before the day's orders
    assert kinds[:4] == ["note", "reconcile", "decision", "order"] and "note" in kinds
    assert "pending 1" in capsys.readouterr().out
    assert Ledger(env / "p" / "ledger.jsonl").verify()[0]


def test_second_submit_same_day_refused(env, capsys, monkeypatch):
    # The ledger stamps records with the wall clock; pin it to the run's NOW so "today" matches.
    import engine.ledger as ledger_mod

    class FrozenDT(datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW
    monkeypatch.setattr(ledger_mod, "datetime", FrozenDT)
    assert go(env, "--submit") == 0
    t2 = FakeTrading()
    assert go(env, "--submit", trading=t2) == 2
    assert "already logged" in capsys.readouterr().err and t2.submitted == []


def test_already_holding_means_no_orders(env, capsys):
    _slice_holding_at_close(env, round(18.777597 * 0.2, 6))
    t = FakeTrading(equity=2000.0, positions=[NS(symbol="SPY", qty=str(round(18.777597 * 0.2, 6)))])   # fractional target at the $2,000 virtual size (ADR-0023, ADR-0024)
    assert go(env, "--submit", trading=t) == 0
    assert t.submitted == [] and "0 intended" in capsys.readouterr().out


def test_governor_refusal_is_logged_and_not_sent(env):
    (env / "limits.yaml").write_text(yaml.safe_dump(relaxed_limits(max_order_usd=100)))
    t = FakeTrading()
    assert go(env, "--submit", trading=t) == 0
    assert t.submitted == [] and "refusal" in [r["kind"] for r in records(env)]


def test_requires_registered_experiment(env, capsys):
    (env / "exp" / "0001-x.md").write_text("- status: draft\n")
    t = FakeTrading()
    assert go(env, trading=t) == 2
    assert "REFUSED" in capsys.readouterr().err and not (env / "p").exists()
    with pytest.raises(SystemExit):
        cli.main(["--limits", str(env / "limits.yaml")])          # --experiment is required


def test_refuses_non_paper_limits(env, capsys):
    (env / "limits.yaml").write_text(yaml.safe_dump(relaxed_limits(mode="live", armed=True)))
    t = FakeTrading()
    assert go(env, "--submit", trading=t) == 2
    assert "paper" in capsys.readouterr().err and t.submitted == []


def test_mu_i_the_script_refuses_non_paper_limits_in_its_own_words_before_the_adapter_is_built(env, capsys, monkeypatch):
    (env / "limits.yaml").write_text(yaml.safe_dump(relaxed_limits(mode="live", armed=True)))
    built = []

    def not_built(*a, **k):
        built.append(1)
        raise cli.AdapterError("stub: the adapter was built")
    monkeypatch.setattr(cli, "AlpacaPaperBroker", not_built)
    assert go(env, "--submit") == 2
    assert "limits mode is not 'paper'; this script is paper only" in capsys.readouterr().err
    assert built == []


def test_refuses_stale_bars(env, capsys):
    assert go(env, data=FakeData(last=date(2026, 11, 10))) == 2
    assert "older than" in capsys.readouterr().err


def test_missing_keys_refused(env, capsys):
    argv = ["--experiment", "0001", "--limits", str(env / "limits.yaml"),
            "--experiments-dir", str(env / "exp"), "--ledger", str(env / "p" / "l.jsonl"),
            "--stop-path", str(env / "STOP")]
    rc = cli.main(argv, data_client=FakeData(), trading_client=FakeTrading(), request_builder=lambda *a: a,
                  env={}, now=NOW)
    assert rc == 2 and "must be set" in capsys.readouterr().err


def test_trend_strategy_runs_in_dry_run(env, capsys):
    assert go(env, "--strategy", "trend", trading=FakeTrading()) == 0
    assert "TrendSMA" in capsys.readouterr().out


def test_stop_flag_blocks_submit_but_not_dry_run(env, capsys):
    (env / "STOP").write_text("x")
    t = FakeTrading()
    assert go(env, "--submit", trading=t) == 2
    assert "STOP" in capsys.readouterr().err and t.submitted == []
    assert go(env, trading=t) == 0


def test_refresh_pending_called_and_cancel_only_when_asked(env, monkeypatch):
    from engine.alpaca_adapter import AlpacaPaperBroker
    calls = []
    monkeypatch.setattr(AlpacaPaperBroker, "refresh_pending", lambda self, m: calls.append(("r", m)))
    monkeypatch.setattr(AlpacaPaperBroker, "cancel_stale", lambda self, m: calls.append(("c", m)))
    assert go(env) == 0
    assert go(env, "--submit") == 0
    assert [c[0] for c in calls] == ["r", "r"]
    (env / "p" / "ledger.jsonl").unlink()
    (env / "p" / "ledger.jsonl.head").unlink()   # a head record left alone is a cut ledger
    assert go(env, "--submit", "--cancel-stale", "--stale-minutes", "30") == 0
    assert calls[-2:] == [("r", 30), ("c", 30)]


def test_first_run_sizes_the_two_thousand_starting_stake(env, capsys):   # ADR-0058: an empty ledger's slice is $2,000
    t = FakeTrading(equity=100_000.0)
    assert go(env, "--dry-run", trading=t) == 0
    out = capsys.readouterr().out
    assert "equity 2000.00" in out


class _Next:
    """A clock whose next session is given by a table (stands in for a calendar with a holiday)."""
    def __init__(self, table):
        self.table = table

    def next_session(self, d):
        return self.table[d]


def _flags(d, clock=None):
    from engine.data import SessionClock
    clock = clock or SessionClock(d, d, use_calendar=False)
    bars = [NS(date=d)]
    return cli.month_end_flag(bars, clock), cli.week_end_flag(bars, clock)


def test_friday_after_the_close_is_a_week_end():
    assert _flags(date(2026, 11, 27))[1]                       # Friday evening, same day


def test_last_session_of_a_month_is_a_month_end_on_that_day():
    assert _flags(date(2026, 11, 30))[0]                       # Monday, month's last weekday
    assert not _flags(date(2026, 11, 27))[0]


def test_wednesday_is_neither():
    assert _flags(date(2026, 12, 2)) == (False, False)


def test_thursday_holiday_does_not_make_wednesday_a_week_end():
    # Thanksgiving 2026-11-26 is a Thursday: Wednesday's next session is Friday, same ISO week.
    clock = _Next({date(2026, 11, 25): date(2026, 11, 27)})
    assert _flags(date(2026, 11, 25), clock) == (False, False)


def test_next_session_skips_weekend_and_holiday_with_the_calendar():
    pytest.importorskip("exchange_calendars")
    from engine.data import SessionClock
    c = SessionClock(date(2026, 11, 20), date(2026, 11, 30))
    assert c.next_session(date(2026, 11, 25)) == date(2026, 11, 27)
    assert c.next_session(date(2026, 11, 27)) == date(2026, 11, 30)


def test_paper_flags_equal_the_simulators_over_a_made_up_year():
    from engine.backtest import run as bt_run
    from engine.data import SessionClock, build_bar
    from engine.broker import SimBroker
    from engine.ledger import Ledger
    ds = weekdays(date(2025, 1, 2), 260)
    # The clock must know the same sessions the bars do: `weekdays` skips XNYS holidays when
    # exchange_calendars is installed, so the clock uses the calendar whenever it is there.
    clock = SessionClock(ds[0], ds[-1])
    bars = [build_bar("SPY", d, 100, 101, 99, 100 + i * 0.01, 1000, clock) for i, d in enumerate(ds)]
    seen = {}

    class Rec:
        def target_weights(self, visible, ctx):
            seen[visible[-1].date] = (ctx.is_month_end, ctx.is_week_end)
            return {"SPY": 1.0}

    import tempfile
    from helpers import costs
    led = Ledger(os.path.join(tempfile.mkdtemp(), "l.jsonl"))
    bt_run(Rec(), bars, SimBroker(10000.0, relaxed_limits(), costs(), led), led, ds[0], ds[-1])
    assert len(seen) >= 250
    for i, d in enumerate(ds):
        if d not in seen:
            continue
        got = (cli.month_end_flag(bars[:i + 1], clock), cli.week_end_flag(bars[:i + 1], clock))
        if d == ds[-1]:
            continue                                            # the simulator has no next bar to look at
        assert got == seen[d], d


# --- The head record beside the ledger (spec 03, complete; plan/bearings.md, chunk 03.2) ---

def test_ledger_loaded_without_a_head_record_runs_and_is_unchecked(env):
    # paper-run.yml loads ledger.jsonl from the paper-ledger branch with no head record.
    assert go(env) == 0
    (env / "p" / "ledger.jsonl.head").unlink()
    assert Ledger(env / "p" / "ledger.jsonl").tail_state() == "unchecked"
    assert go(env) == 0
    led = Ledger(env / "p" / "ledger.jsonl")
    assert led.verify() == (True, None) and led.tail_state() == "checked"
    assert [r["seq"] for r in led] == list(range(1, len(list(led)) + 1)) and len(list(led)) >= 2


def test_ledger_cut_short_beside_its_head_stops_the_run_before_any_order(env):
    from engine.ledger import LedgerError
    assert go(env) == 0
    assert go(env) == 0
    p = env / "p" / "ledger.jsonl"
    lines = p.read_bytes().splitlines(keepends=True)
    p.write_bytes(lines[0])
    t = FakeTrading()
    with pytest.raises(LedgerError):
        go(env, "--submit", trading=t)
    assert t.submitted == [] and p.read_bytes() == lines[0]


def test_ledger_deleted_beside_its_head_stops_the_run_before_any_order(env):
    from engine.ledger import LedgerError
    assert go(env) == 0
    (env / "p" / "ledger.jsonl").unlink()
    t = FakeTrading()
    with pytest.raises(LedgerError):
        go(env, "--submit", trading=t)
    assert t.submitted == [] and not (env / "p" / "ledger.jsonl").exists()


def test_without_a_calendar_a_holiday_on_the_last_weekday_is_missed():
    # The one case the weekday stand-in misses: Thursday is a holiday, so Wednesday is the
    # week's last session, but the stand-in says Thursday follows it (D22).
    from engine.data import SessionClock
    c = SessionClock(date(2026, 11, 25), date(2026, 11, 25), use_calendar=False)
    assert c.next_session(date(2026, 11, 25)) == date(2026, 11, 26)


# --- 24.2 (S5-C): the repeat guard is keyed on the signal bar; open orders count in positions ---

class BarsTo(FakeData):
    """Weekday bars up to `last`, with no partial bar after it."""
    def __init__(self, last, days=300):
        ds = [d for d in weekdays(date(2025, 8, 1), 420) if d <= last][-days:]
        self.bars = [NS(timestamp=datetime(d.year, d.month, d.day, 5, tzinfo=UTC), open=500.0, high=501.0,
                        low=499.0, close=500.0 + i * 0.1, volume=1000) for i, d in enumerate(ds)]


class QueuedTrading(FakeTrading):
    """Every order is accepted and stays open at the broker (an after-hours DAY order); `get_orders`
    reports it until `forget()` (the broker expired or cancelled it, say)."""
    def __init__(self, **kw):
        super().__init__(**kw)
        self.open = []

    def submit_order(self, order_data):
        res = super().submit_order(order_data)
        _, sym, side, qty = order_data
        self.open.append(NS(symbol=sym, side=NS(value=side), qty=str(qty), notional=None, filled_qty="0",
                            filled_avg_price=None, status=NS(value="accepted"),
                            asset_class=NS(value="us_equity"), client_order_id=None))
        return res

    def get_orders(self, filter=None):
        return list(self.open)

    def forget(self):
        self.open = []


def at(monkeypatch, when):
    """Pin the ledger's wall clock to `when`, as the run's `now` is."""
    import engine.ledger as ledger_mod

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return when
    monkeypatch.setattr(ledger_mod, "datetime", Frozen)
    return when


def run_at(env, monkeypatch, when, trading, data, *extra):
    return go(env, "--submit", *extra, trading=trading, data=data, now=at(monkeypatch, when))


MON = date(2026, 12, 7)


@pytest.mark.parametrize("second", [datetime(2026, 12, 7, 23, 55, tzinfo=UTC),     # before 00:00 UTC
                                    datetime(2026, 12, 8, 0, 30, tzinfo=UTC)])     # after 00:00 UTC
def test_a3_second_run_for_the_same_bar_sends_nothing_and_says_why(env, monkeypatch, capsys, second):
    # Port of s5-opus/s3_double_order.py: run 1's DAY order is queued, not filled.
    t = QueuedTrading(equity=100_000.0)
    assert run_at(env, monkeypatch, datetime(2026, 12, 7, 23, 43, tzinfo=UTC), t, BarsTo(MON)) == 0
    assert len(t.submitted) == 1
    capsys.readouterr()
    assert run_at(env, monkeypatch, second, t, BarsTo(MON)) == 0
    out = capsys.readouterr().out
    assert len(t.submitted) == 1, "the same order was sent twice"
    assert "open at the broker" in out and "0 intended" in out


@pytest.mark.parametrize("second", [datetime(2026, 12, 7, 23, 55, tzinfo=UTC),
                                    datetime(2026, 12, 8, 0, 30, tzinfo=UTC)])
def test_a3_guard_keyed_on_the_bar_refuses_when_the_broker_no_longer_shows_the_order(env, monkeypatch,
                                                                                    capsys, second):
    # Second layer gone (the order expired at the broker): the ledger guard alone refuses, either
    # side of midnight UTC, and names the bar.
    t = QueuedTrading(equity=100_000.0)
    assert run_at(env, monkeypatch, datetime(2026, 12, 7, 23, 43, tzinfo=UTC), t, BarsTo(MON)) == 0
    t.forget()
    capsys.readouterr()
    assert run_at(env, monkeypatch, second, t, BarsTo(MON)) == 2
    err = capsys.readouterr().err
    assert len(t.submitted) == 1
    assert "signal bar 2026-12-07" in err


@pytest.mark.parametrize("forget", [False, True])
def test_a4_holiday_evening_after_an_order_the_evening_before_sends_nothing(env, monkeypatch, capsys, forget):
    # 2026-12-25 is a Friday holiday: its evening run sees Thursday's bar again.
    eve = date(2026, 12, 24)
    t = QueuedTrading(equity=100_000.0)
    assert run_at(env, monkeypatch, datetime(2026, 12, 24, 23, 43, tzinfo=UTC), t, BarsTo(eve)) == 0
    assert len(t.submitted) == 1
    if forget:
        t.forget()
    rc = run_at(env, monkeypatch, datetime(2026, 12, 25, 23, 43, tzinfo=UTC), t, BarsTo(eve))
    assert len(t.submitted) == 1
    assert rc == (2 if forget else 0)


def test_a5_an_open_order_the_ledger_never_saw_makes_the_next_order_zero(env, monkeypatch, capsys):
    t = QueuedTrading(equity=100_000.0)
    # The dollar order run 1 would send ($1,990.04 at the close 529.90), placed by hand: the ledger has none.
    t.open = [NS(symbol="SPY", side=NS(value="buy"), qty=None, notional="1990.04", filled_qty="0",
                 filled_avg_price=None, status=NS(value="new"), asset_class=NS(value="us_equity"),
                 client_order_id="placed-by-hand")]
    assert run_at(env, monkeypatch, datetime(2026, 12, 7, 23, 43, tzinfo=UTC), t, BarsTo(MON)) == 0
    assert t.submitted == [] and "0 intended" in capsys.readouterr().out


def test_a56_late_run_for_the_next_bar_is_not_refused_and_a_repeat_still_is(env, monkeypatch, capsys):
    tue = date(2026, 12, 8)
    t = QueuedTrading(equity=100_000.0)
    # 00:05 UTC on D+1, signal bar D (a late start of Monday's run)
    assert run_at(env, monkeypatch, datetime(2026, 12, 8, 0, 5, tzinfo=UTC), t, BarsTo(MON)) == 0
    assert len(t.submitted) == 1
    t.forget()                                    # the DAY order expired unfilled: the next bar buys again
    # 23:43 UTC on D+1, signal bar D+1: the same UTC date, but a new bar
    assert run_at(env, monkeypatch, datetime(2026, 12, 8, 23, 43, tzinfo=UTC), t, BarsTo(tue)) == 0
    assert len(t.submitted) == 2 and "already logged" not in capsys.readouterr().err
    t.forget()
    # a second run for bar D+1 still sends nothing
    assert run_at(env, monkeypatch, datetime(2026, 12, 9, 0, 20, tzinfo=UTC), t, BarsTo(tue)) == 2
    assert len(t.submitted) == 2 and "signal bar 2026-12-08" in capsys.readouterr().err


def test_guard_counts_orders_by_signal_bar_not_by_utc_date(tmp_path, monkeypatch):
    # Port of s5-sonnet/t5_dup.py: an order for bar D logged at 23:43 UTC is found by a run on the
    # next UTC date for the same bar, and not by a run for bar D+1 on that date.
    from engine.broker import Order
    led = Ledger(tmp_path / "l.jsonl")
    at(monkeypatch, datetime(2026, 12, 7, 23, 43, tzinfo=UTC))
    led.append("order", {"order": Order("SPY", "buy", 1.5, 500.0, signal_date=MON).to_payload(),
                         "broker": "alpaca_paper", "client_order_id": "c1"})
    led.append("decision", {"signal_date": "2026-12-08"})            # a decision is not an order
    assert cli.orders_logged_for_bar(led, MON) == 1
    assert cli.orders_logged_for_bar(led, date(2026, 12, 8)) == 0
    led.append("order", {"order": {"symbol": "SPY"}, "broker": "alpaca_paper"})   # an old record, no date
    assert cli.orders_logged_for_bar(led, MON) == 1


class Falling(BarsTo):
    """Bars that fall: the trend strategy wants no position."""
    def __init__(self, last=MON):
        super().__init__(last)
        for i, b in enumerate(self.bars):
            b.close = 600.0 - i * 0.5


def _open(symbol, side, qty):
    return NS(symbol=symbol, side=NS(value=side), qty=str(qty), notional=None, filled_qty="0",
              filled_avg_price=None, status=NS(value="new"), asset_class=NS(value="us_equity"),
              client_order_id="by-hand")


class Openable(FakeTrading):
    def __init__(self, open_orders, **kw):
        super().__init__(**kw)
        self.open = open_orders

    def get_orders(self, filter=None):
        return list(self.open)


def test_exit_sells_what_is_held_while_an_earlier_buy_is_open(env, monkeypatch, capsys):
    # Held 10, an open buy of 5, the strategy wants 0: netted sizing says sell 15; the sell is capped
    # at held minus open sells (10), sent, and the cap is printed. No order is cancelled.
    _seed_fill(env, "SPY", "buy", 10.0)
    t = Openable([_open("SPY", "buy", 5)], equity=100_000.0,
                 positions=[NS(symbol="SPY", qty="10", current_price="500")])
    rc = run_at(env, monkeypatch, datetime(2026, 12, 7, 23, 43, tzinfo=UTC), t, Falling(), "--strategy", "trend")
    out = capsys.readouterr()
    assert rc == 0, out.err
    assert t.submitted == [("REQ", "SPY", "sell", 10.0)]
    assert "capped" in out.out and "rejected by" not in out.out


def test_a_sell_is_never_larger_than_held_minus_open_sells(env, monkeypatch, capsys):
    # Held 10, an open sell of 4, an open buy of 5: netted 11 -> sell 11; held minus open sells is 6.
    _seed_fill(env, "SPY", "buy", 10.0)
    t = Openable([_open("SPY", "sell", 4), _open("SPY", "buy", 5)], equity=100_000.0,
                 positions=[NS(symbol="SPY", qty="10", current_price="500")])
    rc = run_at(env, monkeypatch, datetime(2026, 12, 7, 23, 43, tzinfo=UTC), t, Falling(), "--strategy", "trend")
    assert rc == 0
    assert t.submitted == [("REQ", "SPY", "sell", 6.0)]


@pytest.mark.parametrize("held,open_sell,want", [("1.1", 1.0, 0.1), ("10.123456", 3.1, 7.023456)])
def test_a_netted_exit_sell_is_floored_to_six_decimals(env, monkeypatch, held, open_sell, want):
    # Netted float arithmetic (1.1 - 1.0 = 0.10000000000000009) must not reach the broker.
    _seed_fill(env, "SPY", "buy", float(held))
    t = Openable([_open("SPY", "sell", open_sell)], equity=100_000.0,
                 positions=[NS(symbol="SPY", qty=held, current_price="500")])
    rc = run_at(env, monkeypatch, datetime(2026, 12, 7, 23, 43, tzinfo=UTC), t, Falling(), "--strategy", "trend")
    assert rc == 0
    assert t.submitted == [("REQ", "SPY", "sell", want)]
    assert repr(t.submitted[0][3]) == repr(want)


def test_an_open_order_in_a_symbol_the_run_does_not_trade_is_noted_not_sized(env, monkeypatch, capsys):
    t = Openable([_open("AAPL", "buy", 1)], equity=100_000.0)
    rc = run_at(env, monkeypatch, datetime(2026, 12, 7, 23, 43, tzinfo=UTC), t, BarsTo(MON))
    out = capsys.readouterr()
    assert rc == 0, out.err
    assert "AAPL" in out.out and "not traded" in out.out
    assert [s[1] for s in t.submitted] == ["SPY"]


def test_a_fill_between_reads_stops_the_run_and_sends_nothing(env, monkeypatch, capsys):
    class Racy(Openable):
        calls = 0

        def get_orders(self, filter=None):
            out = list(self.open)
            if getattr(filter, "status", None) is not None:      # 35.3: the all-orders reads of engine.dt_filter
                return out                                       # are not the open listing this test counts
            self.calls += 1
            if self.calls == 2:          # the listing inside positions()
                self.open = []
                self.pos = []
            return out
    t = Racy([_open("SPY", "sell", 10)], equity=100_000.0,
             positions=[NS(symbol="SPY", qty="10", current_price="500")])
    rc = run_at(env, monkeypatch, datetime(2026, 12, 7, 23, 43, tzinfo=UTC), t, BarsTo(MON))
    assert rc == 2 and t.submitted == []


def test_20_5_a_crypto_symbol_is_refused_as_simulate_only(env, capsys):
    rules = env / "rules.yaml"
    rules.write_text("symbol: BTC/USD\nstrategy: buyhold\nset_on: 2026-12-04\nreason: x\n")
    assert go(env, "--rules", str(rules)) == 2
    assert "crypto is simulate only" in capsys.readouterr().err
    assert go(env, "--symbol", "BTC/USD", "--strategy", "buyhold") == 2
    assert "crypto is simulate only" in capsys.readouterr().err


@pytest.mark.parametrize("sym", ["BTC/USDT", "BTC/USDC", "ETH/BTC", "btc/usd", "BTC-USD"])
def test_20_5_other_pair_shapes_are_refused_by_the_paper_run(env, capsys, sym):
    assert go(env, "--symbol", sym, "--strategy", "buyhold") == 2
    assert capsys.readouterr().err


# -- 24.9: the summary line counts a rejection at once as rejected (S5-H) and a send that raised as
# outcome unknown (S5-B, D27); after an unknown send the run sends nothing more ---------------------
class EndsAtOnce(FakeTrading):
    def __init__(self, status, **kw):
        super().__init__(**kw)
        self.status = status

    def submit_order(self, order_data):
        self.submitted.append(order_data)
        return NS(id="r1", status=NS(value=self.status), filled_qty="0", filled_avg_price=None)


class SendRaises(FakeTrading):
    def submit_order(self, order_data):
        self.submitted.append(order_data)
        raise TimeoutError("read timed out")


def test_a18_rejected_at_once_is_counted_rejected_in_the_summary_and_the_ledger(env, capsys):
    t = EndsAtOnce("rejected")
    assert go(env, "--submit", trading=t) == 0
    out = capsys.readouterr().out
    assert len(t.submitted) == 1
    assert "pending 0" in out and "rejected 1" in out
    assert [r["payload"]["source"] for r in records(env) if r["kind"] == "refusal"] == ["alpaca"]


def test_a17_a_send_that_raised_is_counted_outcome_unknown_not_rejected(env, capsys):
    t = SendRaises()
    assert go(env, "--submit", trading=t) == 0
    out = capsys.readouterr().out
    assert len(t.submitted) == 1
    assert "rejected 0" in out and "pending 0" in out and "outcome unknown 1" in out
    assert not any(r["kind"] == "refusal" for r in records(env))


def test_after_a_send_with_an_unknown_outcome_the_run_sends_nothing_more(env, monkeypatch, capsys):
    from engine.broker import Order
    two = [Order("SPY", "buy", 1.0, 500.0, signal_date=date(2026, 12, 2)),
           Order("SPY", "buy", 1.0, 500.0, signal_date=date(2026, 12, 2))]
    monkeypatch.setattr(cli, "weights_to_orders", lambda *a, **k: list(two))
    t = SendRaises()
    assert go(env, "--submit", trading=t) == 0
    out = capsys.readouterr().out
    assert len(t.submitted) == 1, "a second order was sent after a send whose outcome is unknown"
    assert "not sent 1" in out


# --- 24.6 (S5-A, measurement): the run notes the $2,000 slice and changes nothing it sends ---

def slice_notes(env):
    return [r["payload"] for r in Ledger(env / "p" / "ledger.jsonl") if r["payload"].get("msg") == "slice_state"]


def _held(symbol, qty, price):
    return NS(symbol=symbol, qty=str(qty), current_price=str(price), asset_class=NS(value="us_equity"))


def test_a13_each_run_writes_one_slice_note_and_an_empty_ledger_reads_two_thousand(env):
    t = FakeTrading(equity=100_000.0)
    assert go(env, trading=t) == 0                                  # a dry run notes it too
    assert go(env, "--submit", trading=t) == 0
    notes = slice_notes(env)
    assert len(notes) == 2
    first = notes[0]
    assert first["slice"]["equity"] == 2000.0 and first["slice"]["cash"] == 2000.0
    assert first["slice"]["total_loss_usd"] == 0.0 and first["slice"]["ok"] is True
    assert first["account"] == {"equity": 100_000.0, "cash": 100_000.0}


def test_a57_after_a_thousand_dollar_slice_loss_the_note_says_so_and_the_orders_size_on_the_smaller_slice(env):
    # Port of s5-sonnet/t1_scale.py: a $100,000 account, the slice's 4 shares bought at 500 now at 250.
    (env / "p").mkdir()
    led = Ledger(env / "p" / "ledger.jsonl")
    led.append("fill", {"symbol": "SPY", "side": "buy", "qty": 4.0, "price": 500.0, "broker": "alpaca_paper"})
    t = FakeTrading(equity=100_000.0, positions=[_held("SPY", 4.0, 250.0)])
    assert go(env, "--submit", trading=t, data=FakeData(price=220.1)) == 0
    n = slice_notes(env)[0]["slice"]
    assert n["equity"] == pytest.approx(1000.0) and n["total_loss_usd"] == pytest.approx(1000.0)
    # ADR-0058: sizing is on the slice's own $1,000, hand-derived: target 1000 / (250 * 1.005) = 3.980099 shares,
    # 4 held, so the run sells 0.019901 (not topped up to $2,000 as before 25.11).
    assert len(t.submitted) == 1 and t.submitted[0][2:] == ("sell", pytest.approx(0.019901, abs=1e-6))
    assert [r["kind"] for r in records(env)].count("refusal") == 0


def test_a_slice_the_ledger_and_broker_disagree_on_refuses_to_size_and_sends_nothing(env, capsys):
    # ADR-0058, fail closed: an unreadable slice equity is never replaced by $2,000.
    t = FakeTrading(equity=100_000.0, positions=[_held("SPY", 3.0, 250.0)])
    led = (env / "p"); led.mkdir()
    Ledger(led / "ledger.jsonl").append("fill", {"symbol": "SPY", "side": "buy", "qty": 4.0, "price": 500.0,
                                                "broker": "alpaca_paper"})
    assert go(env, "--submit", trading=t, data=FakeData(price=220.1)) == 2
    cap = capsys.readouterr()
    assert "REFUSED" in cap.err and "slice" in cap.err and "refusing to size" in cap.err
    assert t.submitted == []
    n = slice_notes(env)[0]["slice"]                              # the note is still written, as evidence
    assert n["ok"] is False and n["equity"] is None
    assert not [r for r in records(env) if r["kind"] == "decision"]


def test_a_dry_run_refuses_the_same_way(env, capsys):
    t = FakeTrading(equity=100_000.0, positions=[_held("SPY", 3.0, 250.0)])
    (env / "p").mkdir()
    Ledger(env / "p" / "ledger.jsonl").append("fill", {"symbol": "SPY", "side": "buy", "qty": 4.0, "price": 500.0,
                                                      "broker": "alpaca_paper"})
    assert go(env, trading=t, data=FakeData(price=220.1)) == 2
    assert "refusing to size" in capsys.readouterr().err


# --- Sizing of the paper run (25.3 pinned the fixed $2,000, finding P4-A, D54; 25.11 flipped the pins to ADR-0058,
# owner's answer to question 6): the slice is a $2,000 starting stake that compounds, so every order is sized on
# the slice's own equity: $2,000 plus its realised and unrealised gains and losses (engine.slice), never above
# the account's own equity, and never $2,000 when the slice cannot be read.

class FlatData(FakeData):
    """Made-up SPY bars, every close at `close`, so the sized quantity is a plain sum."""

    def __init__(self, close, days=300, last=date(2026, 12, 2)):
        super().__init__(days=days, last=last, price=close)
        for b in self.bars[:-1]:
            b.close = close


def intended(env):
    return [r for r in records(env) if r["kind"] == "decision"][-1]["payload"]["intended_orders"]


def _slice_bought(env, qty, price):
    """A ledger whose slice bought `qty` shares of SPY at `price` (its cash is 2000 less the cost)."""
    (env / "p").mkdir(exist_ok=True)
    Ledger(env / "p" / "ledger.jsonl").append("fill", {"broker": "alpaca_paper", "symbol": "SPY", "side": "buy",
                                                        "qty": qty, "price": price})


def test_sizing_after_a_gain_targets_the_larger_slice_equity(env, capsys):
    # 10 shares bought at 100 (cash 1000) are worth 1200 at 120: the slice is $2,200 (a $200 gain), on a
    # $100,000 account. Target 2200 / (120 * 1.005) = 18.242 shares; 10 held, so buy 8.242 (not sized to $2,000).
    _slice_bought(env, 10.0, 100.0)
    t = FakeTrading(equity=100_000.0, positions=[NS(symbol="SPY", qty="10")])
    assert go(env, trading=t, data=FlatData(120.0)) == 0
    orders = intended(env)
    assert len(orders) == 1 and orders[0]["side"] == "buy" and orders[0]["symbol"] == "SPY"
    want = int(2200.0 / (120.0 * 1.005) * 1e6) / 1e6
    assert orders[0]["qty"] == pytest.approx(want - 10.0, abs=1e-6)
    assert "equity 2200.00" in capsys.readouterr().out


def test_sizing_after_a_loss_targets_the_smaller_slice_equity(env, capsys):
    # 20 shares bought at 100 (cash 0) fall to 50 and are worth 1000: a $1,000 loss. Target exposure is $1,000:
    # 1000 / (50 * 1.005) = 19.900497 shares, so 0.099503 is sold; nothing is topped up from the account.
    _slice_bought(env, 20.0, 100.0)
    t = FakeTrading(equity=100_000.0, positions=[NS(symbol="SPY", qty="20")])
    assert go(env, trading=t, data=FlatData(50.0)) == 0
    orders = intended(env)
    assert len(orders) == 1 and orders[0]["side"] == "sell"
    want = int(1000.0 / (50.0 * 1.005) * 1e6) / 1e6
    assert orders[0]["qty"] == pytest.approx(20.0 - want, abs=1e-6)
    assert "equity 1000.00" in capsys.readouterr().out


@pytest.mark.parametrize("account, sized", [(100_000.0, 2000.0), (2000.0, 2000.0), (2000.01, 2000.0),
                                            (1999.99, 1999.99), (1500.0, 1500.0), (500.0, 500.0)])
def test_first_run_sizing_is_two_thousand_and_never_above_the_account(env, capsys, account, sized):
    # A48, ADR-0058: with no fills the slice is exactly $2,000; the account's equity bounds it from above.
    t = FakeTrading(equity=account)
    assert go(env, trading=t, data=FlatData(100.0)) == 0
    assert f"equity {sized:.2f}," in capsys.readouterr().out
    orders = intended(env)
    assert len(orders) == 1 and orders[0]["side"] == "buy"
    want = int(sized / (100.0 * 1.005) * 1e6) / 1e6
    assert orders[0]["qty"] == pytest.approx(want, abs=1e-6)


def test_sizing_is_never_above_the_account_equity_after_a_gain(env, capsys):
    # The slice reads $2,200 but the account holds only $2,100: the account's equity bounds the sizing.
    _slice_bought(env, 10.0, 100.0)
    t = FakeTrading(equity=2100.0, positions=[NS(symbol="SPY", qty="10")])
    assert go(env, trading=t, data=FlatData(120.0)) == 0
    assert "equity 2100.00," in capsys.readouterr().out
    want = int(2100.0 / (120.0 * 1.005) * 1e6) / 1e6
    assert intended(env)[0]["qty"] == pytest.approx(want - 10.0, abs=1e-6)


def test_outside_shares_in_the_traded_symbol_do_not_change_or_stop_the_slice_sizing(env, capsys):
    # The ledger bought 10 (slice $2,200 at 120); 5 more shares came from outside. The slice is read on its own 10.
    _slice_bought(env, 10.0, 100.0)
    t = FakeTrading(equity=100_000.0, positions=[NS(symbol="SPY", qty="15")])
    assert go(env, trading=t, data=FlatData(120.0)) == 0
    assert "equity 2200.00," in capsys.readouterr().out


@pytest.mark.parametrize("price", [10.0, 5.0])
def test_a_slice_with_no_equity_left_refuses_to_size(env, capsys, price):
    # 20 shares bought at 110 (cash -200) are worth 200 at 10 (equity 0) and 100 at 5 (equity -100): a slice at or
    # below zero is not sized on; the owner decides (fail closed, no orders).
    _slice_bought(env, 20.0, 110.0)
    t = FakeTrading(equity=100_000.0, positions=[NS(symbol="SPY", qty="20")])
    assert go(env, "--submit", trading=t, data=FlatData(price)) == 2
    assert "refusing to size" in capsys.readouterr().err and t.submitted == []


# --- 25.17 (P4-B, D56): a holding the rule no longer names ---

class ManyData(FakeData):
    """Made-up bars per symbol; a symbol not in `prices` returns no bars (a fetch error)."""
    def __init__(self, prices, last=date(2026, 12, 2)):
        self.by = {s: BarsTo(last, days=300) for s in prices}
        for s, px in prices.items():
            for b in self.by[s].bars:
                b.close = px

    def get_stock_bars(self, req):
        return NS(data={req[0]: self.by[req[0]].bars} if req[0] in self.by else {})


def _seed_fill(env, symbol, side="buy", qty=19.9):
    (env / "p").mkdir(exist_ok=True)
    Ledger(env / "p" / "ledger.jsonl").append("fill", {"broker": "alpaca_paper", "symbol": symbol, "side": side,
                                                        "qty": qty, "price": 100.0})


def test_a28_a_held_symbol_the_ledger_bought_is_priced_and_sold_in_full(env, capsys):
    # Port of p4-opus t2_wrong_orders.py (C) and p4-sonnet t1.py: SPY held, the rule says QQQ.
    _seed_fill(env, "SPY")
    t = FakeTrading(equity=100_000.0, positions=[NS(symbol="SPY", qty="19.9")])
    rc = go(env, "--submit", "--symbol", "QQQ", trading=t, data=ManyData({"SPY": 110.0, "QQQ": 400.0}))
    assert rc == 0, capsys.readouterr().err
    sent = {(s[1], s[2]): s[3] for s in t.submitted}
    assert sent[("SPY", "sell")] == pytest.approx(19.9)
    assert ("QQQ", "buy") in sent
    decision = [r for r in records(env) if r["kind"] == "decision"][-1]["payload"]
    sell = [o for o in decision["intended_orders"] if o["symbol"] == "SPY"][0]
    assert sell["est_price"] == pytest.approx(110.0)


def test_a29_a_held_symbol_the_ledger_never_bought_is_left_alone_and_noted(env, capsys):
    t = FakeTrading(equity=100_000.0, positions=[NS(symbol="SPY", qty="3.5")])
    rc = go(env, "--submit", "--symbol", "QQQ", trading=t, data=ManyData({"QQQ": 400.0}))
    out = capsys.readouterr()
    assert rc == 0, out.err
    assert [(s[1], s[2]) for s in t.submitted] == [("QQQ", "buy")]
    assert "SPY" in out.out
    notes = [r["payload"] for r in Ledger(env / "p" / "ledger.jsonl")
             if r["kind"] == "note" and r["payload"].get("msg") == "held_not_bought_by_ledger"]
    assert [n["symbol"] for n in notes] == ["SPY"]


def test_a29_a_held_symbol_the_ledger_bought_with_no_price_stops_the_run_naming_it(env, capsys):
    _seed_fill(env, "SPY")
    t = FakeTrading(equity=100_000.0, positions=[NS(symbol="SPY", qty="19.9")])
    rc = go(env, "--submit", "--symbol", "QQQ", trading=t, data=ManyData({"QQQ": 400.0}))
    assert rc == 2 and t.submitted == []
    assert "SPY" in capsys.readouterr().err


def _sent(t):
    return {(s[1], s[2]): s[3] for s in t.submitted}


def _held_notes(env, msg="held_not_bought_by_ledger"):
    return [r["payload"] for r in Ledger(env / "p" / "ledger.jsonl")
            if r["kind"] == "note" and r["payload"].get("msg") == msg]


def test_a29_net_quantity_a_symbol_the_ledger_bought_and_sold_is_left_alone(env, capsys):
    # Ledger bought 2 and sold 2 (net 0); 50 came in from outside: none of it is the run's to sell.
    _seed_fill(env, "SPY", "buy", 2.0)
    _seed_fill(env, "SPY", "sell", 2.0)
    t = FakeTrading(equity=100_000.0, positions=[NS(symbol="SPY", qty="50")])
    assert go(env, "--submit", "--symbol", "QQQ", trading=t, data=ManyData({"SPY": 110.0, "QQQ": 400.0})) == 0
    assert ("SPY", "sell") not in _sent(t) and ("QQQ", "buy") in _sent(t)
    assert [n["symbol"] for n in _held_notes(env)] == ["SPY"]


def test_a29_net_quantity_the_run_sells_only_the_ledgers_share_of_a_larger_holding(env, capsys):
    _seed_fill(env, "SPY", "buy", 1.0)
    t = FakeTrading(equity=100_000.0, positions=[NS(symbol="SPY", qty="500")])
    assert go(env, "--submit", "--symbol", "QQQ", trading=t, data=ManyData({"SPY": 110.0, "QQQ": 400.0})) == 0
    assert _sent(t)[("SPY", "sell")] == pytest.approx(1.0)
    left = _held_notes(env, "held_beyond_ledger")
    assert [(n["symbol"], n["qty"]) for n in left] == [("SPY", pytest.approx(499.0))]



def test_a29_net_quantity_partial_sell_history_sells_the_net(env):
    _seed_fill(env, "SPY", "buy", 10.0)
    _seed_fill(env, "SPY", "sell", 4.0)
    t = FakeTrading(equity=100_000.0, positions=[NS(symbol="SPY", qty="6")])
    assert go(env, "--submit", "--symbol", "QQQ", trading=t, data=ManyData({"SPY": 110.0, "QQQ": 400.0})) == 0
    assert _sent(t)[("SPY", "sell")] == pytest.approx(6.0)
    assert not _held_notes(env, "held_beyond_ledger")


def test_a29_a_short_in_a_symbol_the_ledger_bought_is_left_alone(env, capsys):
    _seed_fill(env, "SPY", "buy", 5.0)
    t = FakeTrading(equity=100_000.0, positions=[NS(symbol="SPY", qty="-5")])
    assert go(env, "--submit", "--symbol", "QQQ", trading=t, data=ManyData({"SPY": 110.0, "QQQ": 400.0})) == 0
    assert ("SPY", "buy") not in _sent(t) and ("SPY", "sell") not in _sent(t)
    assert [n["symbol"] for n in _held_notes(env, "held_short_left_alone")] == ["SPY"]



def test_a29_a_held_symbol_with_a_stale_newest_bar_stops_the_run_naming_it(env, capsys):
    _seed_fill(env, "SPY", "buy", 19.9)
    t = FakeTrading(equity=100_000.0, positions=[NS(symbol="SPY", qty="19.9")])
    data = ManyData({"SPY": 110.0, "QQQ": 400.0})
    data.by["SPY"] = BarsTo(date(2026, 11, 20), days=300)       # 13 days before NOW
    assert go(env, "--submit", "--symbol", "QQQ", trading=t, data=data) == 2
    assert t.submitted == [] and "SPY" in capsys.readouterr().err


def test_a29_a_crypto_pair_the_ledger_bought_is_left_alone_and_noted(env, capsys):
    _seed_fill(env, "BTC/USD", "buy", 0.5)
    t = FakeTrading(equity=100_000.0, positions=[NS(symbol="BTCUSD", qty="0.5")])
    assert go(env, "--submit", "--symbol", "QQQ", trading=t, data=ManyData({"QQQ": 400.0})) == 0
    assert [(s[1], s[2]) for s in t.submitted] == [("QQQ", "buy")]
    assert [n["symbol"] for n in _held_notes(env, "held_not_ticker_left_alone")] == ["BTCUSD"]


def test_a29_a_non_ticker_equity_is_not_called_a_crypto_pair(env, capsys):
    _seed_fill(env, "BRK.B", "buy", 3.0)
    t = FakeTrading(equity=100_000.0, positions=[NS(symbol="BRK.B", qty="3")])
    assert go(env, "--submit", "--symbol", "QQQ", trading=t, data=ManyData({"QQQ": 400.0})) == 0
    assert [(s[1], s[2]) for s in t.submitted] == [("QQQ", "buy")]
    assert [n["symbol"] for n in _held_notes(env, "held_not_ticker_left_alone")] == ["BRK.B"]
    assert "crypto pair" not in capsys.readouterr().out


class _OldSellOpen(Openable):
    """An earlier bar's sell still open; its status lookup (by client order id) says so."""
    def __init__(self, open_orders, status="new", filled="0", **kw):
        super().__init__(open_orders, **kw)
        self._st, self._filled = status, filled

    def get_order_by_client_id(self, coid):
        return NS(id="old-1", status=NS(value=self._st), filled_qty=self._filled, filled_avg_price="110")


def _old_open_sell(env, qty=10.0):
    Ledger(env / "p" / "ledger.jsonl").append("order", {
        "broker": "alpaca_paper", "client_order_id": "c-old",
        "order": {"symbol": "SPY", "side": "sell", "qty": qty, "est_price": 110.0, "signal_date": "2026-12-01"}})
    o = _open("SPY", "sell", qty)
    o.client_order_id = "c-old"
    return o


def test_a29_a_dropped_symbols_open_sell_of_its_own_means_the_outside_shares_are_not_sold(env):
    # Ledger bought 10; its own sell of 10 is still open; 5 more came from outside (held 15).
    _seed_fill(env, "SPY", "buy", 10.0)
    o = _old_open_sell(env)
    t = _OldSellOpen([o], equity=100_000.0, positions=[NS(symbol="SPY", qty="15", current_price="110")])
    assert go(env, "--submit", "--symbol", "QQQ", trading=t, data=ManyData({"SPY": 110.0, "QQQ": 400.0})) == 0
    assert ("SPY", "sell") not in _sent(t)
    assert [n["qty"] for n in _held_notes(env, "held_beyond_ledger")] == [pytest.approx(15.0)]



def test_a29_a_partly_filled_open_sell_of_its_own_leaves_nothing_of_the_ledgers_to_sell(env):
    # Ledger bought 10, sold 4 (filled), 6 of the same sell still open (net 6); held 11.
    _seed_fill(env, "SPY", "buy", 10.0)
    _seed_fill(env, "SPY", "sell", 4.0)
    o = _old_open_sell(env)
    o.filled_qty = "4"
    t = _OldSellOpen([o], status="partially_filled", filled="4", equity=100_000.0,
                     positions=[NS(symbol="SPY", qty="11", current_price="110")])
    assert go(env, "--submit", "--symbol", "QQQ", trading=t, data=ManyData({"SPY": 110.0, "QQQ": 400.0})) == 0
    assert ("SPY", "sell") not in _sent(t)
    assert [n["qty"] for n in _held_notes(env, "held_beyond_ledger")] == [pytest.approx(11.0)]



def test_a29_an_open_sell_smaller_than_the_net_leaves_the_rest_of_the_net_to_sell(env):
    # Net 10, an open sell of 4, held 15: the run sells 6 (10 - 4), the send-time cap (11) is not reached.
    _seed_fill(env, "SPY", "buy", 10.0)
    o = _old_open_sell(env, 4.0)
    t = _OldSellOpen([o], equity=100_000.0, positions=[NS(symbol="SPY", qty="15", current_price="110")])
    assert go(env, "--submit", "--symbol", "QQQ", trading=t, data=ManyData({"SPY": 110.0, "QQQ": 400.0})) == 0
    assert _sent(t)[("SPY", "sell")] == pytest.approx(6.0)



# --- 25.24 (X-E, X-F, D61, D62): the decision comes after the guard; a dry run writes no safety notes ---

def _decisions(env):
    return [r["payload"] for r in Ledger(env / "p" / "ledger.jsonl") if r["kind"] == "decision"]


def test_a38_a_submit_run_the_repeat_guard_refuses_writes_no_decision(env, monkeypatch, capsys):
    # Port of x/c16_refused_decision.py. Run 1's DAY order stays open; run 2 sees the same bar.
    t1, t2 = QueuedTrading(equity=100_000.0), QueuedTrading(equity=100_000.0)
    when = datetime(2026, 12, 7, 23, 43, tzinfo=UTC)
    assert run_at(env, monkeypatch, when, t1, BarsTo(MON)) == 0
    t2.pos = t1.pos
    t2.open = []                          # the broker no longer shows the order; the ledger guard must hold
    assert run_at(env, monkeypatch, when, t2, BarsTo(MON)) == 2
    assert "already logged" in capsys.readouterr().err and t2.submitted == []
    assert len(_decisions(env)) == 1
    recs = list(Ledger(env / "p" / "ledger.jsonl"))
    assert sum(r["kind"] == "order" for r in recs) == len(t1.submitted) == 1


def test_a39_a_submit_run_with_no_order_to_send_writes_dry_run_false_and_no_intended_orders(env):
    _slice_holding_at_close(env, round(18.777597 * 0.2, 6))
    t = FakeTrading(equity=2000.0, positions=[NS(symbol="SPY", qty=str(round(18.777597 * 0.2, 6)))])
    assert go(env, "--submit", trading=t) == 0
    d = _decisions(env)
    assert len(d) == 1 and d[0]["dry_run"] is False and d[0]["intended_orders"] == []


def _note_msgs(env):
    return [r["payload"].get("msg") for r in Ledger(env / "p" / "ledger.jsonl") if r["kind"] == "note"]


def test_a40_a_dry_run_writes_no_safety_notes_and_no_latch_file_even_30_percent_below_the_peak(env):
    # Port of x/c18_dryrun_writes.py.
    assert go(env, trading=FakeTrading(equity=100_000.0)) == 0
    assert go(env, trading=FakeTrading(equity=70_000.0)) == 0
    kinds = [(r["kind"], r["payload"].get("msg")) for r in Ledger(env / "p" / "ledger.jsonl")]
    assert [k for k in kinds if k[0] != "decision"] == [("note", "slice_state")] * 2
    assert not [p for p in os.listdir(env / "p") if "latch" in p]


def test_a40_a_dry_run_22_percent_below_a_real_peak_derisks_and_writes_no_latch(env, capsys):
    assert go(env, "--submit", trading=FakeTrading(equity=100_000.0)) == 0
    capsys.readouterr()
    assert go(env, trading=FakeTrading(equity=70_000.0)) == 0
    assert "de-risk (ADR-0038)" in capsys.readouterr().out
    msgs = _note_msgs(env)
    assert "safety_derisk_on" not in msgs and msgs.count("slice_state") == 2
    assert not [p for p in os.listdir(env / "p") if "latch" in p]


def test_a40_a_submit_run_still_writes_the_safety_notes(env):
    assert go(env, "--submit", trading=FakeTrading(equity=100_000.0)) == 0
    assert "safety_peak" in _note_msgs(env)


def test_a40_the_dry_runs_derisk_answer_is_the_one_a_submit_run_gets(env, monkeypatch, capsys):
    # A peak of 100,000 is on the ledger; 84,000 is 16% below it: de-risk is on for both modes.
    assert go(env, "--submit", trading=FakeTrading(equity=100_000.0)) == 0
    before = len(list(Ledger(env / "p" / "ledger.jsonl")))
    capsys.readouterr()
    assert go(env, trading=FakeTrading(equity=84_000.0)) == 0
    dry = capsys.readouterr().out
    assert "de-risk (ADR-0038)" in dry
    assert "safety_derisk_on" not in _note_msgs(env)
    assert len(list(Ledger(env / "p" / "ledger.jsonl"))) == before + 3         # a slice note, a reconcile record (31.2) and a decision
    assert go(env, "--submit", trading=FakeTrading(equity=84_000.0), data=BarsTo(date(2026, 12, 3)),
              now=datetime(2026, 12, 4, 23, 43, tzinfo=UTC)) == 0
    assert "safety_derisk_on" in _note_msgs(env)


# --- 31.2 (S5-D, TW-4; A5, A6): the run compares its ledger with the broker and records it -----------------

class Strict(FakeTrading):
    """The reconcile caller may call only what refresh_pending, positions, cash and equity already use."""
    def __getattr__(self, name):
        raise AssertionError(f"the run called {name} on the trading client")


def _notes(env, msg):
    return [r["payload"] for r in Ledger(env / "p" / "ledger.jsonl")
            if r["kind"] == "note" and r["payload"].get("msg") == msg]


def _recs(env):
    return [r["payload"] for r in Ledger(env / "p" / "ledger.jsonl") if r["kind"] == "reconcile"]


def _seed(env, note=True, fills=2, price=100.0):
    (env / "p").mkdir(exist_ok=True)
    led = Ledger(env / "p" / "ledger.jsonl")
    if note:
        led.append("note", {"msg": "starting_cash", "usd": 2000.0, "broker": "alpaca_paper",
                            "account_usd": 100_000.0})
    for _ in range(fills):
        led.append("fill", {"symbol": "SPY", "side": "buy", "qty": 1.0, "price": price, "broker": "alpaca_paper",
                            "client_order_id": f"o{_}"})


def test_a5_a_clean_slice_ledger_against_a_100k_account_is_ok_and_prints_the_line(env, capsys):
    # The slice's cash: 2000 - 2 * 100 = 1800, so the account's is 100000 - 200 = 99800.
    _seed(env)
    t = Strict(equity=100_000.0, positions=[_held("SPY", 2.0, 100.0)])
    t.acct.cash = "99800.00"
    assert go(env, "--submit", trading=t, data=FlatData(100.0)) == 0
    (rec,) = _recs(env)
    assert rec["ok"] is True and rec["fills"] == 2
    assert "reconcile: ok, 2 paper fills" in capsys.readouterr().out


def test_a5_one_share_less_at_the_broker_is_a_mismatch_naming_the_position(env, capsys):
    _seed(env)
    t = Strict(equity=100_000.0, positions=[_held("SPY", 1.0, 100.0)])
    t.acct.cash = "99800.00"
    # 25.11 (ADR-0058): the reconcile report is written as before, then the unreadable slice refuses to size.
    assert go(env, trading=t, data=FlatData(100.0)) == 2
    (rec,) = _recs(env)
    assert rec["ok"] is False and [d["item"] for d in rec["differences"]] == ["position:SPY"]
    cap = capsys.readouterr()
    assert "reconcile: MISMATCH position:SPY" in cap.out and "refusing to size" in cap.err


def test_a5_a_mismatch_changes_no_order(env, monkeypatch):
    # The same run with the comparison switched off intends the same orders as the one that reports a mismatch.
    def intended(tag):
        e = env / tag
        (e / "p").mkdir(parents=True)
        _seed(e)
        t = Strict(equity=100_000.0, positions=[_held("SPY", 2.0, 100.0)])
        t.acct.cash = "99700.00"                  # a cash mismatch (the position agrees, so the slice is readable)
        (e / "exp").mkdir(); (e / "exp" / "0001-x.md").write_text("- status: shakedown\n")
        (e / "limits.yaml").write_text(yaml.safe_dump(relaxed_limits()))
        assert go(e, "--submit", trading=t, data=FlatData(100.0)) == 0
        return [r for r in records(e) if r["kind"] == "decision"][-1]["payload"]["intended_orders"], t.submitted
    with_it = intended("a")
    monkeypatch.setattr(cli, "reconcile_with_broker", lambda *a, **k: None)
    assert with_it == intended("b") and with_it[1]


@pytest.mark.parametrize("away, ok", [(0.5, True), (-0.5, True), (1.5, False), (-1.5, False)])
def test_a5_the_cash_tolerance_is_one_dollar(env, away, ok):
    _seed(env)
    t = Strict(equity=100_000.0, positions=[_held("SPY", 2.0, 100.0)])
    t.acct.cash = f"{99_800.0 + away:.2f}"
    assert go(env, trading=t, data=FlatData(100.0)) == 0
    (rec,) = _recs(env)
    assert rec["ok"] is ok
    if not ok:
        (d,) = rec["differences"]
        assert d["item"] == "cash" and abs(abs(d["diff"]) - 1.5) < 1e-6


def test_a6_the_first_submit_run_writes_one_starting_cash_note_and_a_later_run_none(env, capsys):
    t = Strict(equity=100_000.0)
    assert go(env, "--submit", trading=t, data=FlatData(100.0)) == 0
    (n,) = _notes(env, "starting_cash")
    assert n["usd"] == 2000.0 and n["broker"] == "alpaca_paper" and n["account_usd"] == 100_000.0
    kinds = [r["kind"] for r in Ledger(env / "p" / "ledger.jsonl")]
    assert kinds.index("note") < kinds.index("reconcile")
    assert "reconcile: ok, 0 paper fills" in capsys.readouterr().out
    go(env, "--submit", trading=t, data=FlatData(100.0))
    assert len(_notes(env, "starting_cash")) == 1


def test_a6_the_note_is_written_before_anything_is_sent(env):
    seen = []

    class Watch(Strict):
        def submit_order(self, order_data):
            seen.append(len(_notes(env, "starting_cash")))
            return super().submit_order(order_data)
    assert go(env, "--submit", trading=Watch(equity=100_000.0)) == 0
    assert seen == [1]


def test_a6_a_ledger_with_a_fill_and_no_note_is_a_mismatch_and_no_note_is_written(env, capsys):
    _seed(env, note=False, fills=1)
    t = Strict(equity=100_000.0, positions=[_held("SPY", 1.0, 100.0)])
    assert go(env, "--submit", trading=t, data=FlatData(100.0)) == 0
    assert _notes(env, "starting_cash") == []
    (rec,) = _recs(env)
    assert rec["ok"] is False and rec["differences"][0]["item"] == "starting_cash"
    assert "reconcile: MISMATCH starting_cash" in capsys.readouterr().out


def test_a6_a_dry_run_with_no_note_writes_no_note_and_no_record_and_says_so(env, capsys):
    assert go(env, trading=Strict(equity=100_000.0), data=FlatData(100.0)) == 0
    assert _notes(env, "starting_cash") == [] and _recs(env) == []
    assert "reconcile: not run, no starting cash yet" in capsys.readouterr().out


def test_a6_a_dry_run_with_a_note_writes_a_reconcile_record_but_no_second_note(env, capsys):
    _seed(env, fills=0)
    assert go(env, trading=Strict(equity=100_000.0), data=FlatData(100.0)) == 0
    assert len(_notes(env, "starting_cash")) == 1 and len(_recs(env)) == 1
    assert "reconcile: ok, 0 paper fills" in capsys.readouterr().out


def test_a5_the_record_comes_after_the_follow_up_of_earlier_orders(env):
    _seed(env, fills=0)
    t = Strict(equity=100_000.0)
    go(env, trading=t, data=FlatData(100.0))
    kinds = [r["kind"] for r in Ledger(env / "p" / "ledger.jsonl")]
    assert kinds.index("reconcile") < kinds.index("decision")


# --- 32.5 (severity 3 pins; green on today's code) ---

WED = date(2026, 12, 2)


def test_mu3_daily_paper_run_8_29_0_a_bar_five_days_old_runs_and_six_days_old_is_stale(env, capsys):
    # The bars end Wed 2 Dec. Mon 7 Dec is 5 days on (allowed; it is 6 days after the second-newest bar,
    # 1 Dec, so a staleness read on that bar would refuse). Tue 8 Dec is 6 days on (stale).
    five = datetime(2026, 12, 7, 15, 0, tzinfo=UTC)
    six = datetime(2026, 12, 8, 15, 0, tzinfo=UTC)
    assert go(env, data=BarsTo(WED), now=five) == 0
    assert "older than" not in capsys.readouterr().err
    assert go(env, data=BarsTo(WED), now=six) == 2
    assert "newest completed bar 2026-12-02 is older than 5 days" in capsys.readouterr().err


def test_mu3_daily_paper_run_52_strategy_flag_builds_the_weekly_or_the_monthly_trend(env, monkeypatch):
    built = []

    class Weekly(cli.TrendSMAWeekly):
        def __init__(self, symbol, weeks):
            built.append(("weekly", symbol, weeks))
            super().__init__(symbol, weeks)

    class Monthly(cli.TrendSMA):
        def __init__(self, symbol, months):
            built.append(("monthly", symbol, months))
            super().__init__(symbol, months)
    monkeypatch.setattr(cli, "TrendSMAWeekly", Weekly)
    monkeypatch.setattr(cli, "TrendSMA", Monthly)
    assert go(env, "--strategy", "trend_weekly", "--weeks", "7", data=BarsTo(WED)) == 0
    assert built == [("weekly", "SPY", 7)]
    del built[:]
    assert go(env, "--strategy", "trend", "--months", "4", data=BarsTo(WED)) == 0
    assert built == [("monthly", "SPY", 4)]


# --- 20.4 (plan/20, A6): the run follows the loop, so it may start after 00:00 UTC ---

@pytest.mark.parametrize("last,month_end,week_end", [
    (date(2026, 12, 4), False, True),      # Friday: week end
    (date(2026, 11, 30), True, False),     # Monday, last weekday of the month
    (date(2026, 12, 2), False, False),     # Wednesday
])
def test_a6_flags_are_the_same_at_2343_utc_and_at_0115_utc_the_next_day(last, month_end, week_end):
    from engine.data import SessionClock
    clock = SessionClock(last, last, use_calendar=False)
    bars = [NS(date=last)]
    # the flags read the bar and the calendar, not the run's clock: nothing to differ by time
    assert (cli.month_end_flag(bars, clock), cli.week_end_flag(bars, clock)) == (month_end, week_end)
    assert cli.et_date(datetime.combine(last, datetime.min.time(), tzinfo=UTC).replace(hour=23, minute=43)) == last
    assert cli.et_date(datetime.combine(last + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
                       .replace(hour=1, minute=15)) == last


def test_a6_orders_logged_for_the_bar_are_found_at_0115_utc_the_next_day(tmp_path, monkeypatch):
    from engine.broker import Order
    led = Ledger(tmp_path / "l.jsonl")
    at(monkeypatch, datetime(2026, 12, 7, 23, 43, tzinfo=UTC))
    led.append("order", {"order": Order("SPY", "buy", 1.5, 500.0, signal_date=MON).to_payload(),
                         "broker": "alpaca_paper", "client_order_id": "c1"})
    assert cli.orders_logged_for_bar(led, MON) == 1       # counted the same by a run at 01:15 UTC on the 8th
    assert cli.orders_logged_for_bar(led, date(2026, 12, 8)) == 0


def test_a6_a_run_at_0115_utc_decides_the_same_as_one_at_2343_utc(tmp_path, monkeypatch):
    sent = []
    for name, when in (("a", datetime(2026, 12, 7, 23, 43, tzinfo=UTC)), ("b", datetime(2026, 12, 8, 1, 15, tzinfo=UTC))):
        d = tmp_path / name
        d.mkdir()
        (d / "limits.yaml").write_text(yaml.safe_dump(relaxed_limits()))
        (d / "exp").mkdir()
        (d / "exp" / "0001-x.md").write_text("- status: shakedown\n")
        t = QueuedTrading(equity=100_000.0)
        assert run_at(d, monkeypatch, when, t, BarsTo(MON), "--strategy", "trend_weekly") == 0
        sent.append(len(t.submitted))
    assert sent[0] == sent[1]


def test_a6_staleness_counts_in_the_new_york_date_so_a_run_past_midnight_utc_is_not_a_day_older(env, capsys):
    # Bars end Wed 2 Dec. 01:15 UTC on Tue 8 Dec is still Mon 7 Dec in New York: 5 days, allowed.
    # (By the UTC date it would be 6 days and refuse.)
    assert go(env, data=BarsTo(WED), now=datetime(2026, 12, 8, 1, 15, tzinfo=UTC)) == 0
    assert "older than" not in capsys.readouterr().err
    assert go(env, data=BarsTo(WED), now=datetime(2026, 12, 8, 4, 59, tzinfo=UTC)) == 0   # 23:59 EST, still Mon
    assert go(env, data=BarsTo(WED), now=datetime(2026, 12, 8, 15, 0, tzinfo=UTC)) == 2
    assert "older than 5 days" in capsys.readouterr().err


# ---- 25.32: no order under the floor (A?paper-dust-order, D?paper-dust-floor) --------------------------------------

def _dust_env(env, rules_floor, delta_usd=2.80):
    """The 2026-12-09 shape: the slice holds a little more than its target, so the run wants a small sell (about
    `delta_usd`). Returns the rules path, the trading fake that holds those shares, and the sell's quantity."""
    px = FakeData().bars[-2].close
    target = 2000.0 / (px * 1.005)
    qty = round(target + delta_usd / px, 6)
    _slice_holding_at_close(env, qty)
    lines = "symbol: SPY\nstrategy: buyhold\nset_on: 2026-12-09\nset_by: claude\nreason: x\n"
    if rules_floor is not None:
        lines += f"min_order_usd: {rules_floor}\n"
    rules = env / "rules.yaml"
    rules.write_text(lines)
    return rules, FakeTrading(equity=2000.0, positions=[NS(symbol="SPY", qty=str(qty))])


def _decision(env):
    return [r for r in records(env) if r["kind"] == "decision"][0]["payload"]


def test_25_32_an_order_under_the_floor_is_not_sent_and_the_decision_says_so(env, capsys):
    rules, t = _dust_env(env, 5.0)
    assert go(env, "--rules", str(rules), "--submit", trading=t) == 0
    assert t.submitted == []
    d = _decision(env)
    assert d["intended_orders"] == [] and len(d["skipped_small"]) == 1
    s = d["skipped_small"][0]
    assert s["symbol"] == "SPY" and s["side"] == "sell" and s["qty"] > 0 and 2.5 < s["notional"] < 3.1
    assert "skipped_small" in capsys.readouterr().out


def test_25_32_the_same_order_at_the_shipped_floor_of_one_dollar_is_sent(env):
    rules, t = _dust_env(env, None)           # no key: the default floor, which is the shipped $1
    assert go(env, "--rules", str(rules), "--submit", trading=t) == 0
    assert len(t.submitted) == 1 and t.submitted[0][2] == "sell"
    assert _decision(env).get("skipped_small") == []


def test_25_32_an_order_under_one_dollar_is_skipped_at_the_default_floor(env):
    rules, t = _dust_env(env, None, delta_usd=0.60)
    assert go(env, "--rules", str(rules), "--submit", trading=t) == 0
    assert t.submitted == [] and len(_decision(env)["skipped_small"]) == 1


def test_25_32_a_dry_run_records_the_skip_too(env):
    rules, t = _dust_env(env, 5.0)
    assert go(env, "--rules", str(rules), trading=t) == 0
    assert len(_decision(env)["skipped_small"]) == 1


def test_25_32_the_shipped_paper_rules_file_carries_a_floor_of_one_dollar():
    import engine.paper_rules as pr
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    r = pr.load(os.path.join(root, "config", "paper_rules.yaml"))
    assert r["min_order_usd"] == 1.0


@pytest.mark.parametrize("bad", ["0", "-1", "'x'", "true", ".nan"])
def test_25_32_a_bad_floor_is_refused(env, bad):
    rules, t = _dust_env(env, bad)
    assert go(env, "--rules", str(rules), trading=t) == 2


# --- 31.9 (A?start-cash-repair): the one-time repair of a ledger with fills and no starting-cash note -----------

class RepairTrading(FakeTrading):
    """A broker with its own order list: coid -> (symbol, side, filled_qty, filled_avg_price). It may send nothing."""
    def __init__(self, orders, cash):
        super().__init__(equity=100_000.0)
        self.acct.cash = str(cash)
        self.by_coid = orders
        self.asked = []

    def get_order_by_client_id(self, coid):
        self.asked.append(coid)
        if coid not in self.by_coid:
            raise KeyError(coid)
        sym, side, q, px = self.by_coid[coid]
        return NS(id=f"id-{coid}", symbol=sym, side=NS(value=side), filled_qty=str(q),
                  filled_avg_price=None if px is None else str(px), status=NS(value="filled"))

    def submit_order(self, order_data):
        raise AssertionError("the repair sent an order")

    def cancel_order_by_id(self, *a, **k):
        raise AssertionError("the repair cancelled an order")


def _repair_ledger(env, note=False):
    (env / "p").mkdir(exist_ok=True)
    led = Ledger(env / "p" / "ledger.jsonl")
    if note:
        led.append("note", {"msg": "starting_cash", "usd": 2000.0, "broker": "alpaca_paper", "account_usd": 100_000.0})
    for coid in ("o0", "o1"):
        led.append("order", {"order": {"symbol": "SPY", "side": "buy", "qty": 1.0}, "broker": "alpaca_paper",
                             "client_order_id": coid})
        led.append("fill", {"symbol": "SPY", "side": "buy", "qty": 1.0, "price": 100.0, "broker": "alpaca_paper",
                            "client_order_id": coid})


def _good_repair_broker():
    return RepairTrading({"o0": ("SPY", "buy", 1.0, 100.0), "o1": ("SPY", "buy", 1.0, 100.0)}, cash="99800.00")


def test_a31_9_the_repair_flag_writes_the_note_sends_no_order_and_reads_no_bars(env, capsys):
    _repair_ledger(env)
    t = _good_repair_broker()

    class NoBars:
        def get_stock_bars(self, req):
            raise AssertionError("the repair fetched bars")
    assert go(env, "--repair-starting-cash", trading=t, data=NoBars()) == 0
    (n,) = _notes(env, "starting_cash")
    assert n["repair"] is True and n["fills_checked"] == 2 and n["account_usd"] == 100_000.0 and n["usd"] == 2000.0
    assert t.submitted == [] and "no order sent" in capsys.readouterr().out
    assert [r["kind"] for r in Ledger(env / "p" / "ledger.jsonl")].count("order") == 2     # none added


def test_a31_9_the_repair_with_an_explicit_dry_run_checks_everything_and_writes_nothing(env, capsys):
    """25.32: --dry-run means nothing is written; the repair says what it WOULD write and exits 0."""
    _repair_ledger(env)
    before = len(list(Ledger(env / "p" / "ledger.jsonl")))
    t = _good_repair_broker()
    assert go(env, "--repair-starting-cash", "--dry-run", trading=t) == 0
    text = capsys.readouterr().out
    assert "dry run" in text and "would write" in text and "starting-cash note written" not in text
    assert _notes(env, "starting_cash") == [] and len(list(Ledger(env / "p" / "ledger.jsonl"))) == before
    assert t.submitted == []
    assert go(env, "--repair-starting-cash", trading=_good_repair_broker()) == 0       # the workflow's call: it writes
    assert len(_notes(env, "starting_cash")) == 1


def test_a31_9_the_repair_with_an_explicit_dry_run_still_refuses_what_it_would_refuse(env, capsys):
    _repair_ledger(env)
    t = RepairTrading({"o0": ("SPY", "buy", 1.0, 101.0), "o1": ("SPY", "buy", 1.0, 100.0)}, "99800.00")
    assert go(env, "--repair-starting-cash", "--dry-run", trading=t) == 2
    assert "REFUSED" in capsys.readouterr().err and _notes(env, "starting_cash") == []


def test_a31_9_after_the_repair_the_next_run_reconciles_ok(env, capsys):
    _repair_ledger(env)
    assert go(env, "--repair-starting-cash", trading=_good_repair_broker()) == 0
    capsys.readouterr()
    t = Strict(equity=100_000.0, positions=[_held("SPY", 2.0, 100.0)])
    t.acct.cash = "99800.00"
    assert go(env, trading=t, data=FlatData(100.0)) == 0
    assert _recs(env)[-1]["ok"] is True and "reconcile: ok, 2 paper fills" in capsys.readouterr().out


@pytest.mark.parametrize("orders,cash", [
    ({"o0": ("SPY", "buy", 1.0, 101.0), "o1": ("SPY", "buy", 1.0, 100.0)}, "99800.00"),      # wrong price
    ({"o0": ("SPY", "buy", 2.0, 100.0), "o1": ("SPY", "buy", 1.0, 100.0)}, "99800.00"),      # wrong quantity
    ({"o0": ("SPY", "buy", 1.0, 100.0)}, "99800.00"),                                         # no answer for o1
])
def test_a31_9_an_unmatched_fill_refuses_exit_2_and_writes_nothing(env, capsys, orders, cash):
    _repair_ledger(env)
    before = len(list(Ledger(env / "p" / "ledger.jsonl")))
    t = RepairTrading(orders, cash)
    assert go(env, "--repair-starting-cash", trading=t) == 2
    assert "REFUSED" in capsys.readouterr().err and _notes(env, "starting_cash") == []
    assert len(list(Ledger(env / "p" / "ledger.jsonl"))) == before and t.submitted == []


def test_a31_9_the_repair_refuses_when_a_note_exists_or_there_is_no_fill(env, capsys):
    _repair_ledger(env, note=True)
    assert go(env, "--repair-starting-cash", trading=_good_repair_broker()) == 2
    assert len(_notes(env, "starting_cash")) == 1
    (env / "p" / "ledger.jsonl").unlink()
    assert go(env, "--repair-starting-cash", trading=_good_repair_broker()) == 2
    assert _notes(env, "starting_cash") == []


def test_a31_9_the_repair_cannot_be_combined_with_submit(env, capsys):
    _repair_ledger(env)
    t = _good_repair_broker()
    assert go(env, "--repair-starting-cash", "--submit", trading=t) == 2
    assert _notes(env, "starting_cash") == [] and t.submitted == []


def test_a31_9_a_normal_run_does_not_repair(env):
    _repair_ledger(env)
    assert go(env, trading=Strict(equity=100_000.0)) in (0, 2)
    assert _notes(env, "starting_cash") == []


# --- 42.5 (A5): the ETF decision line carries the inputs behind the weight ---
import json as _json  # noqa: E402
import sys as _sys  # noqa: E402

_sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ledger_fields import drop_added_fields  # noqa: E402


def _vol_rules(env):
    rules = env / "rules.yaml"
    rules.write_text("symbol: SPY\nstrategy: trend\nmonths: 3\nvol_target: 0.15\nset_on: 2026-12-09\nset_by: claude\nreason: x\n")
    return rules


def test_42_5_the_decision_carries_inputs_whose_weight_is_the_target(env):
    assert go(env) == 0
    d = _decision(env)
    assert isinstance(d["inputs"], list) and d["inputs"]
    assert d["inputs"][-1]["weight"] == d["targets"]["SPY"]
    assert set(d["inputs"][-1]) == {"rule", "as_of", "window", "measured", "steps", "weight"}
    _json.dumps(d)           # plain numbers and strings only


def test_42_5_a_submit_decision_carries_inputs_too(env):
    assert go(env, "--submit") == 0
    d = _decision(env)
    assert d["dry_run"] is False and d["inputs"][-1]["weight"] == d["targets"]["SPY"]


def test_42_5_the_vol_target_rule_writes_its_measure_and_cut(env):
    assert go(env, "--rules", str(_vol_rules(env))) == 0
    d = _decision(env)
    rules = [e["rule"] for e in d["inputs"]]
    assert rules[0].startswith("trend_sma_") and rules[-1].startswith("vol_target_")
    vt = d["inputs"][-1]
    assert vt["measured"]["realised_vol"] > 0 and [s["name"] for s in vt["steps"]][-2:] == ["scale_after_step",
                                                                                          "inner_weight"]
    assert vt["weight"] == d["targets"]["SPY"]


def test_42_5_without_the_field_the_run_is_the_same_orders_and_records(env, tmp_path, monkeypatch):
    # Run once as written now, once with the strategy's inputs taken away: the request sent, the order of the
    # records and every record apart from the added field are equal (the helper of 42.1 drops it).
    from engine.strategies import BuyAndHold, TrendSMA, VolTarget

    def run_once(sub, strip):
        e = tmp_path / sub
        e.mkdir()
        (e / "limits.yaml").write_text(yaml.safe_dump(relaxed_limits()))
        (e / "exp").mkdir()
        (e / "exp" / "0001-x.md").write_text("- status: shakedown\n")
        t = FakeTrading()
        with monkeypatch.context() as m:
            if strip:
                for cls in (BuyAndHold, TrendSMA, VolTarget):
                    m.setattr(cls, "inputs", lambda self, bars, ctx: [])
            assert go(e, "--submit", "--rules", str(_vol_rules(e)), trading=t) == 0
        recs = []
        for r in records(e):
            r = drop_added_fields(r)
            r["payload"].pop("inputs", None)
            for k in ("ts_utc", "hash", "prev_hash"):
                r.pop(k, None)
            r["payload"].pop("client_order_id", None)       # a fresh uuid on each run
            recs.append(r)
        return t.submitted, recs

    sent_a, recs_a = run_once("a", strip=False)
    sent_b, recs_b = run_once("b", strip=True)
    assert sent_a == sent_b and sent_a
    assert [r["kind"] for r in recs_a] == [r["kind"] for r in recs_b]
    assert recs_a == recs_b
