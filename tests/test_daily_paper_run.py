import os
import sys
from datetime import date, datetime, timezone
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
            if not str(r["payload"].get("msg", "")).startswith("safety_")]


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
    assert kinds[:2] == ["decision", "order"] and "note" in kinds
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
    assert "already logged today" in capsys.readouterr().err and t2.submitted == []


def test_already_holding_means_no_orders(env, capsys):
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


def test_virtual_equity_caps_sizing_at_2000(env, capsys):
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
    clock = SessionClock(ds[0], ds[-1], use_calendar=False)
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
