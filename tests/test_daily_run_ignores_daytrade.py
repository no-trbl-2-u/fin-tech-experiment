"""35.3 (A3): dt- orders and fills in the shared Alpaca paper account change nothing the daily paper run
reports, sizes, limits or sends. Fake clients only: no network, no keys.

The fake account below is built from two parts, the daily track's own holdings and a list of dt- orders
(bracket legs carry ids that do not start with "dt-", as Alpaca makes them). Cash, positions, equity and the
open and all-order lists are derived from both, so a run on the account with dt- activity is compared with
a run on the same account without it."""
import os
import sys
import uuid
from datetime import date, datetime, timezone
from types import SimpleNamespace as NS

import pytest
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import daily_paper_run as cli  # noqa: E402

from engine.ledger import Ledger  # noqa: E402
from helpers import relaxed_limits  # noqa: E402
from test_daily_paper_run import FakeData, FlatData  # noqa: E402

UTC = timezone.utc
NOW = datetime(2026, 12, 3, 15, 0, tzinfo=UTC)          # Thursday, market open, today's bar unknown
TODAY, YESTERDAY = datetime(2026, 12, 3, 15, 0, tzinfo=UTC), datetime(2026, 12, 2, 15, 0, tzinfo=UTC)
ENV = {"APCA_API_KEY_ID": "dummy-id", "APCA_API_SECRET_KEY": "dummy-secret"}
PX = {"SPY": 100.0, "QQQ": 50.0}
FINAL = ("filled", "canceled", "expired", "rejected")


def order(coid, symbol, side, qty, filled, avg, when=None, status=None, legs=()):
    status = status or ("filled" if filled == qty else "new")
    return NS(id=str(uuid.uuid4()), client_order_id=coid, symbol=symbol, side=NS(value=side), qty=str(qty),
              notional=None, filled_qty=str(filled), filled_avg_price=None if not filled else str(avg),
              status=NS(value=status), filled_at=when if filled else None, submitted_at=when or TODAY,
              asset_class=NS(value="us_equity"), legs=list(legs))


def leg(side, symbol, qty, filled, avg, when=None, status=None):
    """A bracket leg: Alpaca gives it its own generated client order id, with no dt- prefix."""
    return order(str(uuid.uuid4()), symbol, side, qty, filled, avg, when, status)


def round_trip(symbol="QQQ", qty=100, buy=50.0, sell=50.5, when=TODAY, n=1):
    """A filled dt- bracket: the buy, and its target leg filled."""
    return order(f"dt-2026-12-03-{n}-x", symbol, "buy", qty, qty, buy, when,
                 legs=[leg("sell", symbol, qty, qty, sell, when), leg("sell", symbol, qty, 0, None, status="canceled")])


def open_position(symbol="QQQ", qty=20, buy=50.0, n=2):
    """A filled dt- buy whose stop and target legs are still open."""
    return order(f"dt-2026-12-03-{n}-y", symbol, "buy", qty, qty, buy, TODAY,
                 legs=[leg("sell", symbol, qty, 0, None, status="new"), leg("sell", symbol, qty, 0, None, status="new")])


def open_entry(symbol="QQQ", qty=10, n=3):
    """A dt- buy not yet filled (its legs are held until it fills)."""
    return order(f"dt-2026-12-03-{n}-z", symbol, "buy", qty, 0, None, status="new")


def walk(o):
    yield o
    for g in (o.legs or []):
        yield from walk(g)


class Account:
    """A fake TradingClient. `daily` is [(symbol, qty)] the daily track holds; `dt` the dt- orders."""

    def __init__(self, daily=(("SPY", 2.0),), daily_cash=99_800.0, daily_equity=100_000.0, dt=(), daily_open=()):
        self.daily, self.dt, self.daily_open = dict(daily), list(dt), list(daily_open)
        flows = [(o, f) for p in self.dt for o in walk(p) for f in [float(o.filled_qty or 0)] if f > 0]
        sign = lambda o: 1 if o.side.value == "buy" else -1
        self.dt_net = {}
        dt_cash, before = 0.0, 0.0
        for o, f in flows:
            self.dt_net[o.symbol] = self.dt_net.get(o.symbol, 0.0) + sign(o) * f
            c = -sign(o) * f * float(o.filled_avg_price)
            dt_cash += c
            before += c if o.filled_at.date() < NOW.date() else 0.0
        mark = sum(q * PX[s] for s, q in self.dt_net.items())
        self.acct = NS(cash=str(daily_cash + dt_cash), equity=str(daily_equity + dt_cash + mark),
                       last_equity=str(daily_equity + before))
        self.submitted, self.cancelled, self.order_calls = [], [], []
        self.fail_all_orders = False

    def get_account(self):
        return self.acct

    def get_all_positions(self):
        net = dict(self.daily)
        for s, q in self.dt_net.items():
            net[s] = net.get(s, 0.0) + q
        return [NS(symbol=s, qty=str(q), current_price=str(PX[s]), asset_class=NS(value="us_equity"))
                for s, q in net.items() if abs(q) > 1e-9]

    def get_orders(self, filter=None):
        status = str(getattr(getattr(filter, "status", None), "value", getattr(filter, "status", None)) or "open")
        nested = bool(getattr(filter, "nested", False))
        self.order_calls.append(status)
        if status == "all" and self.fail_all_orders:
            raise RuntimeError("boom")
        parents = self.dt + self.daily_open
        rows = []
        for p in parents:
            rows.append(p)
            if not nested:                       # the flat view: a bracket's legs are rows of their own
                rows.extend(g for g in walk(p) if g is not p)
        if status != "all":
            rows = [o for o in rows if o.status.value not in FINAL]
        until = getattr(filter, "until", None)
        if until is not None:
            rows = [o for o in rows if o.submitted_at < until]
        rows.sort(key=lambda o: o.submitted_at, reverse=True)
        return rows[: (getattr(filter, "limit", None) or 50)]

    def submit_order(self, order_data):
        self.submitted.append(order_data)
        return NS(id=f"id-{len(self.submitted)}", status=NS(value="accepted"), filled_qty="0",
                  filled_avg_price=None)

    def get_order_by_client_id(self, coid):
        raise KeyError(coid)

    def cancel_order_by_id(self, oid):
        self.cancelled.append(oid)


@pytest.fixture
def env(tmp_path):
    (tmp_path / "limits.yaml").write_text(yaml.safe_dump(relaxed_limits()))
    (tmp_path / "exp").mkdir()
    (tmp_path / "exp" / "0001-x.md").write_text("- status: shakedown\n")
    return tmp_path


def go(env, *extra, trading, data=None):
    argv = ["--experiment", "0001", "--limits", str(env / "limits.yaml"),
            "--experiments-dir", str(env / "exp"), "--ledger", str(env / "p" / "ledger.jsonl"),
            "--stop-path", str(env / "STOP"), *extra]
    return cli.main(argv, data_client=data or FlatData(100.0), trading_client=trading,
                    request_builder=lambda *a: a, order_builder=lambda o: ("REQ", o.symbol, o.side, o.qty),
                    env=ENV, now=NOW)


def seed(env, fills=2, peak=None):
    """The slice's ledger: a starting-cash note and `fills` one-share SPY buys at 100 (cash 1800, 2 shares)."""
    (env / "p").mkdir(exist_ok=True)
    led = Ledger(env / "p" / "ledger.jsonl")
    led.append("note", {"msg": "starting_cash", "usd": 2000.0, "broker": "alpaca_paper", "account_usd": 100_000.0})
    for i in range(fills):
        led.append("fill", {"symbol": "SPY", "side": "buy", "qty": 1.0, "price": 100.0, "broker": "alpaca_paper",
                            "client_order_id": f"o{i}"})
    if peak:
        led.append("note", {"msg": "safety_peak", "peak_equity": peak})


def payloads(env, kind=None, msg=None):
    return [r["payload"] for r in Ledger(env / "p" / "ledger.jsonl")
            if (kind is None or r["kind"] == kind) and (msg is None or r["payload"].get("msg") == msg)]


SCENARIOS = {
    "flat round trip in a symbol the daily ledger never bought": [round_trip("QQQ")],
    "a losing round trip": [round_trip("QQQ", sell=48.5)],
    "an open position with its bracket legs open": [open_position("QQQ")],
    "extra quantity in the symbol both tracks hold": [open_position("SPY", qty=10, buy=100.0)],
    "an entry order still open, nothing filled": [open_entry("QQQ")],
    "an open position and a round trip": [open_position("QQQ"), round_trip("SPY", qty=5, buy=100.0, sell=101.0, n=4)],
    "a round trip filled yesterday": [round_trip("QQQ", when=YESTERDAY)],
}
IDS = list(SCENARIOS)


def accounts(name, **kw):
    return Account(dt=SCENARIOS[name], **kw), Account(**kw)


# --- reconcile -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", IDS)
def test_reconcile_gives_the_same_report_with_dt_orders_in_the_account(env, name):
    with_dt, without = accounts(name)
    seed(env)
    assert go(env, trading=with_dt) == 0
    (got,) = payloads(env, "reconcile")
    other = env / "base"
    other.mkdir()
    (other / "limits.yaml").write_text((env / "limits.yaml").read_text())
    (other / "exp").mkdir()
    (other / "exp" / "0001-x.md").write_text("- status: shakedown\n")
    seed(other)
    assert go(other, trading=without) == 0
    (want,) = payloads(other, "reconcile")
    assert want["ok"] is True
    assert got == want


# --- slice -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", IDS)
def test_the_slice_note_is_the_same_with_dt_orders_in_the_account(env, name, tmp_path_factory):
    with_dt, without = accounts(name)
    seed(env)
    assert go(env, trading=with_dt) == 0
    base = tmp_path_factory.mktemp("base")
    (base / "limits.yaml").write_text((env / "limits.yaml").read_text())
    (base / "exp").mkdir()
    (base / "exp" / "0001-x.md").write_text("- status: shakedown\n")
    seed(base)
    assert go(base, trading=without) == 0
    (got,), (want,) = payloads(env, msg="slice_state"), payloads(base, msg="slice_state")
    assert want["slice"]["ok"] is True and want["slice"]["equity"] == 2000.0
    assert got == want


# --- limits and sizing -----------------------------------------------------------------------------------

def run_pair(env, tmp_path_factory, name, *extra, seed_kw=None, limits=None, **acct_kw):
    """The same run on the account with and without dt- activity; returns (dir with, dir without, t with, t without)."""
    base = tmp_path_factory.mktemp("base")
    for d in (env, base):
        (d / "exp").mkdir(exist_ok=True)
        (d / "exp" / "0001-x.md").write_text("- status: shakedown\n")
        (d / "limits.yaml").write_text(yaml.safe_dump(limits or relaxed_limits()))
        seed(d, **(seed_kw or {}))
    with_dt, without = accounts(name, **acct_kw)
    assert go(env, *extra, trading=with_dt) == 0
    assert go(base, *extra, trading=without) == 0
    return base, with_dt, without


def decision(env):
    (d,) = payloads(env, "decision")
    return {k: d[k] for k in ("targets", "dry_run", "intended_orders")}


@pytest.mark.parametrize("name", IDS)
def test_sizing_and_the_orders_sent_are_the_same_with_dt_orders_in_the_account(env, tmp_path_factory, name):
    # An empty slice (no fills, a bigger target than it holds) so the run really sends a buy.
    base = tmp_path_factory.mktemp("base")
    for d in (env, base):
        (d / "exp").mkdir(exist_ok=True)
        (d / "exp" / "0001-x.md").write_text("- status: shakedown\n")
        (d / "limits.yaml").write_text(yaml.safe_dump(relaxed_limits()))
    with_dt, without = accounts(name, daily=())
    assert go(env, "--submit", trading=with_dt) == 0
    assert go(base, "--submit", trading=without) == 0
    assert without.submitted and decision(env) == decision(base)
    assert with_dt.submitted == without.submitted


def test_the_daily_loss_stop_does_not_read_a_dt_loss(env, tmp_path_factory):
    # The daily stop is $100. A dt round trip lost $150 today, which moves the account's equity against
    # last_equity; the daily track has lost nothing, so its buy goes through.
    lim = relaxed_limits(daily_loss_stop_usd=100)
    base, with_dt, without = run_pair(env, tmp_path_factory, "a losing round trip", "--submit", limits=lim,
                                      seed_kw={"fills": 0}, daily=(), daily_cash=100_000.0)   # 25.11: an empty slice, as the account
    assert without.submitted, "the baseline must send its buy"
    assert [r["kind"] for r in Ledger(env / "p" / "ledger.jsonl") if r["kind"] in ("order", "refusal")] \
        == [r["kind"] for r in Ledger(base / "p" / "ledger.jsonl") if r["kind"] in ("order", "refusal")]
    assert with_dt.submitted == without.submitted


def test_the_derisk_and_halt_limits_do_not_read_a_dt_loss(env, tmp_path_factory):
    # A $10,000 account whose peak was 10,000; a dt round trip lost $2,000 (20% of it). Without dt the account is
    # at its peak, so no de-risk note is written and the buy is full size.
    big_loss = [round_trip("QQQ", qty=1000, buy=50.0, sell=48.0)]
    with_dt = Account(dt=big_loss, daily=(), daily_cash=10_000.0, daily_equity=10_000.0)
    without = Account(daily=(), daily_cash=10_000.0, daily_equity=10_000.0)
    base = tmp_path_factory.mktemp("base")
    for d in (env, base):
        (d / "exp").mkdir(exist_ok=True)
        (d / "exp" / "0001-x.md").write_text("- status: shakedown\n")
        (d / "limits.yaml").write_text(yaml.safe_dump(relaxed_limits()))
        (d / "p").mkdir()
        Ledger(d / "p" / "ledger.jsonl").append("note", {"msg": "safety_peak", "peak_equity": 10_000.0})
    assert go(env, "--submit", trading=with_dt) == 0
    assert go(base, "--submit", trading=without) == 0
    msgs = [p.get("msg") for p in payloads(env, "note")]
    assert "safety_derisk_on" not in msgs and not [f for f in os.listdir(env / "p") if "latch" in f]
    assert without.submitted and with_dt.submitted == without.submitted
    assert decision(env) == decision(base)


def test_the_governor_sees_the_daily_positions_only(env, tmp_path_factory):
    # The daily slice holds 2 SPY and the rule wants to sell nothing. The account also holds 10 dt SPY. The max
    # order is $150: a sell of 1.4 SPY (about $140) fits, and one that is allowed only because the governor
    # counted the dt shares as held would be larger. The run's governor view of SPY is the daily 2 shares.
    seen = []
    import engine.governor as gov
    real = gov.check

    def spy_check(o, st, limits):
        seen.append((o["symbol"], o["side"], dict(st["positions"]), st["equity"], st["cash"], st["today_loss_usd"],
                     st["cumulative_loss_usd"]))
        return real(o, st, limits)
    import engine.alpaca_adapter as ad
    mp = pytest.MonkeyPatch()
    mp.setattr(ad, "check", spy_check)
    try:
        base, with_dt, without = run_pair(env, tmp_path_factory, "extra quantity in the symbol both tracks hold",
                                          "--submit", "--strategy", "trend", "--months", "100", seed_kw={})
        n = len(seen)
    finally:
        mp.undo()
    assert n % 2 == 0 and n >= 2
    half = n // 2
    assert seen[:half] == seen[half:]


# --- never touched ---------------------------------------------------------------------------------------

def test_the_daily_run_never_sells_cancels_or_counts_a_dt_position(env):
    # The daily ledger holds nothing and its rule is out of the market (target 0). The account holds 10 dt SPY
    # and an open dt stop leg: the run must send nothing and cancel nothing, even with --cancel-stale.
    seed(env, fills=0)
    t = Account(daily=(), daily_cash=100_000.0, dt=[open_position("SPY", qty=10, buy=100.0)])
    assert go(env, "--submit", "--cancel-stale", "--strategy", "trend", "--months", "100", trading=t) == 0
    assert t.submitted == [] and t.cancelled == []
    assert payloads(env, "decision")[0]["intended_orders"] == []
    assert not [n for n in payloads(env, "note") if str(n.get("msg", "")).startswith("held_")]


def test_a_symbol_only_dt_holds_is_not_noted_or_priced_by_the_daily_run(env):
    seed(env)
    t = Account(dt=[open_position("QQQ")])
    assert go(env, "--submit", trading=t) == 0
    assert not [n for n in payloads(env, "note") if n.get("symbol") == "QQQ"]
    assert all(s[1] != "QQQ" for s in t.submitted)


def test_a_dt_order_id_is_matched_by_its_prefix_only(env):
    # "dt-" anywhere but at the start, and an id with no hyphen, belong to nobody but the account: they are
    # not taken out of the account, so the reconcile sees them (here as a cash difference).
    seed(env)
    stranger = order("xdt-1", "QQQ", "buy", 100, 100, 50.0, TODAY)
    t = Account(dt=[stranger])
    assert go(env, trading=t) == 0
    (rec,) = payloads(env, "reconcile")
    assert rec["ok"] is False


# --- fail closed -----------------------------------------------------------------------------------------

def test_when_the_dt_orders_cannot_be_listed_nothing_is_sent(env, capsys):
    seed(env)
    t = Account(dt=[round_trip("QQQ")], daily=())
    t.fail_all_orders = True
    assert go(env, "--submit", trading=t) == 2
    assert t.submitted == [] and "REFUSED" in capsys.readouterr().err


def test_more_dt_shares_than_the_account_holds_is_refused(env, capsys):
    seed(env)
    t = Account(dt=[open_position("QQQ")])
    t.dt_net["QQQ"] = 50.0                      # the dt- orders say 50 QQQ, the account's positions say 20 + 0
    t.get_all_positions = lambda: [NS(symbol="SPY", qty="2.0", current_price="100", asset_class=NS(value="us_equity")),
                                   NS(symbol="QQQ", qty="1.0", current_price="50", asset_class=NS(value="us_equity"))]
    assert go(env, "--submit", trading=t) == 2
    assert t.submitted == [] and "REFUSED" in capsys.readouterr().err


def test_more_than_500_orders_are_read_in_pages(env):
    # 1,200 old orders from the daily track and one dt round trip older than all of them.
    old = datetime(2026, 1, 5, 15, 0, tzinfo=UTC)
    dt = round_trip("QQQ", when=old)
    noise = [order(str(uuid.uuid4()), "SPY", "buy", 1, 1, 100.0, datetime(2026, 2, 1, 15, 0, tzinfo=UTC).replace(
        minute=i % 60, hour=9 + (i // 60) % 8, day=1 + i // 480)) for i in range(1200)]
    t = Account(dt=[dt], daily_open=noise)
    seed(env)
    assert go(env, trading=t) == 0
    (rec,) = payloads(env, "reconcile")
    assert rec["ok"] is True


# --- no dt- order: nothing changes -----------------------------------------------------------------------

def test_with_no_dt_order_the_run_is_what_it_was(env, tmp_path_factory, monkeypatch, capsys):
    """Pin: the same run with the dt filter switched off gives the same ledger payloads, the same printed lines
    and the same requests. (Before the filter exists the two runs are the same code and this passes.)"""
    def one(d, off):
        for sub in ("exp",):
            (d / sub).mkdir(exist_ok=True)
        (d / "exp" / "0001-x.md").write_text("- status: shakedown\n")
        (d / "limits.yaml").write_text(yaml.safe_dump(relaxed_limits()))
        seed(d, fills=1)
        t = Account(daily=(("SPY", 1.0),), daily_cash=99_900.0)
        with monkeypatch.context() as m:
            if off:
                m.setattr(cli, "exclude_daytrade", lambda c, **k: c, raising=False)
            assert go(d, "--submit", trading=t) == 0
        out = capsys.readouterr().out.replace(str(d), "<dir>")
        recs = [(r["kind"], {k: v for k, v in r["payload"].items() if k != "client_order_id"})
                for r in Ledger(d / "p" / "ledger.jsonl")]
        return recs, out, t.submitted
    a = one(env, off=False)
    b = one(tmp_path_factory.mktemp("off"), off=True)
    assert a == b
    kinds = [k for k, _ in a[0]]
    assert "reconcile" in kinds and "order" in kinds and a[2]


def test_a_dt_free_account_is_not_adjusted_at_all(env):
    from engine.dt_filter import exclude_daytrade
    t = Account(daily=(("SPY", 2.0),))
    w = exclude_daytrade(t, today=NOW.date())
    assert w.get_account() is t.acct
    assert [p.qty for p in w.get_all_positions()] == [p.qty for p in t.get_all_positions()]
