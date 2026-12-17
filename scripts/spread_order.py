"""The ONE way an options spread paper order is sent (spec 43, chunk 43.8, A8; ADR-0069).

  python3 scripts/spread_order.py [--ledger PATH] status [--mark]
  python3 scripts/spread_order.py [--ledger PATH] open --decision decision.json [--dry]

Plain code outside the AI. A spread is ONE unit (underlying, expiry, right, bought strike, sold strike); every order is
one two-leg limit order for the day at a net price a share, never a single leg. The script sizes the order from the
pot's three rooms, runs the pot's checks, the quote floor and the governor, writes the decision record, sends the order
to the Alpaca PAPER endpoint and follows it. It fails closed: anything it cannot read or check is a refusal. There is
no resting exit: `status` says which units are due and the session closes them (chunk 43.9; the guard,
chunk 43.10, enforces `exit_by`).

  status       the pot's state as JSON: cash, free cash, equity, the day's loss, the latches, the rooms, each open unit
               with its mark, target, stop, exit_by and what is due, the pending orders, the clock. Writes nothing
               unless --mark: then it reads both legs of every unit, writes a `marks` note and shows the new marks.
  open         refuses, sends nothing, writes a `refusal` record, prints the reasons and exits 1 when: the config or
               the ledger cannot be read; the decision is missing or invalid; it is outside the session window or the
               market is closed; a halt or the day stop is latched; the unit is already held or has an order open; a
               leg has no fresh quote, is crossed, too wide, or has too little open interest; the net mid is outside
               0 and the width or has moved past the decision's limit; a stock fails the volume or price floor;
               exit_by is later than the last market day before the expiry; sizing gives under one contract
               (`zero_qty`); the governor refuses. Otherwise the `decision` record goes into the ledger FIRST (client
               order id `osp-<NY date>-<n>-<uuid8>`), then the order is sent and followed (bounded polls); the adapter
               writes the `order` and `fill` records. --dry does all but the writes and sends, and writes a `dry_run`
               note (it counts as no order).

Exit codes: 0 an order was sent, a dry run completed, a nothing-to-do answer, or a read command worked; 1 a refusal or a
failure; 2 a usage error or an unexpected error. Output is one JSON object on stdout. A client exception is named by its
type only; keys are never read here, put in a record or printed. There is no option for an account, an endpoint or real
money: the broker is built with paper=True and the ledger path is the one argument. `cancel_stale` is never called.
"""
import argparse
import dataclasses
import json
import os
import sys
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import envkeys, governor  # noqa: E402
from engine.alpaca_adapter import DEFAULT_STOP_PATH, UNKNOWN, AlpacaPaperBroker, SpreadOrder  # noqa: E402
from engine.broker import Pending, Rejection  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.spreadtrade import config as sconfig  # noqa: E402
from engine.spreadtrade import decision as dec  # noqa: E402
from engine.spreadtrade import pot  # noqa: E402
from engine.spreadtrade import quotes as qmod  # noqa: E402

UTC = timezone.utc
NY = ZoneInfo("America/New_York")
DEFAULT_LEDGER = ROOT / "data" / "spreadtrade" / "ledger.jsonl"      # data/spreadtrade/ is git-ignored
LIMITS_PATH = ROOT / "config" / "limits.yaml"
SOURCE = "spread_order"
POLLS = 15                                 # follow an order up to POLLS reads, POLL_WAIT_S apart (about 30 s)
POLL_WAIT_S = 2.0
STALE_MINUTES = 30


class UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(f"usage: {message}")


def _parser():
    ap = _Parser(prog="spread_order.py", description=__doc__.split("\n")[0])
    ap.add_argument("--ledger", default=str(DEFAULT_LEDGER), help="the pot's ledger file")
    sub = ap.add_subparsers(dest="command", required=True, parser_class=_Parser)
    s = sub.add_parser("status")
    s.add_argument("--mark", action="store_true", help="read both legs of each unit and write a marks note")
    o = sub.add_parser("open")
    o.add_argument("--decision", required=True, help="the decision record: a JSON file")
    o.add_argument("--dry", action="store_true", help="do everything but send; write a dry_run note")
    return ap


# ---- what is injected in tests, and what is real ---------------------------------------------------------------------

def default_broker(ledger, limits, cfg, stop_path, env=None):
    """The paper broker for the pot: paper=True always, the config's broker name in every record. Keys come from the
    environment inside the adapter, which refuses without a pair and never stores or prints them."""
    return AlpacaPaperBroker(ledger, limits, cfg.pot_usd, paper=True, stop_path=stop_path, broker_name=cfg.broker,
                             env=env)


@dataclass
class Deps:
    now: object = None            # () -> aware datetime
    market: object = None         # (now) -> {"is_open", "market_day", "date"}
    sessions: object = None       # (start date, end date) -> the market days between, inclusive
    leg_quotes: object = None     # (symbols, now) -> {symbol: engine.spreadtrade.quotes.LegQuote}
    open_interest: object = None  # (symbol) -> (open interest, as of date)
    daily_bars: object = None     # (underlying, now) -> [{"close", "volume"}] oldest first
    make_broker: object = None    # (ledger, limits, cfg, stop_path) -> a broker
    sleep: object = None
    polls: int = POLLS
    poll_wait: float = POLL_WAIT_S
    config_path: object = sconfig.CONFIG_PATH
    limits_path: object = LIMITS_PATH
    stop_path: object = DEFAULT_STOP_PATH


def _fill_deps(d, env):
    def keys():  # pragma: no cover - needs keys
        key, secret = envkeys.resolve(env)
        if not key or not secret:
            raise RuntimeError("no keys")
        return key, secret

    def trading():  # pragma: no cover - needs alpaca-py and keys
        from alpaca.trading.client import TradingClient
        return TradingClient(*keys(), paper=True)

    def real_market(now):  # pragma: no cover - needs alpaca-py and keys
        from alpaca.trading.requests import GetCalendarRequest
        today = now.astimezone(NY).date()
        c = trading()
        ck = c.get_clock()
        cal = c.get_calendar(GetCalendarRequest(start=today, end=today))
        return {"is_open": bool(ck.is_open), "market_day": any(x.date == today for x in cal),
                "date": today.isoformat()}

    def real_sessions(start, end):  # pragma: no cover - needs alpaca-py and keys
        from alpaca.trading.requests import GetCalendarRequest
        return [x.date for x in trading().get_calendar(GetCalendarRequest(start=start, end=end))]

    def real_quotes(symbols, now):  # pragma: no cover - needs alpaca-py and keys
        return qmod.read_leg_quotes(qmod.default_data_client(*keys()), symbols, now)

    def real_oi(symbol):  # pragma: no cover - needs alpaca-py and keys
        return qmod.read_open_interest(trading(), symbol)

    def real_bars(underlying, now):  # pragma: no cover - needs alpaca-py and keys
        from alpaca.data.historical.stock import StockHistoricalDataClient
        return qmod.read_daily_bars(StockHistoricalDataClient(*keys()), underlying, now)

    return dataclasses.replace(
        d, now=d.now or (lambda: datetime.now(UTC)), market=d.market or real_market,
        sessions=d.sessions or real_sessions, leg_quotes=d.leg_quotes or real_quotes,
        open_interest=d.open_interest or real_oi, daily_bars=d.daily_bars or real_bars,
        make_broker=d.make_broker or (lambda ledger, limits, cfg, stop_path:
                                      default_broker(ledger, limits, cfg, stop_path, env)),
        sleep=d.sleep or time.sleep)


# ---- small helpers -----------------------------------------------------------------------------------------------------

def _stamp(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ensure_dir(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)


def _dec(x):
    return x if isinstance(x, Decimal) else Decimal(str(x))


def _plain(x):
    return format(_dec(x), "f")


def _ny_date(now):
    return now.astimezone(NY).date()


class Reasons:
    """The refusal's reasons, each a stable code and a sentence."""

    def __init__(self):
        self.items = []

    def add(self, code, message):
        self.items.append((code, message))

    def __bool__(self):
        return bool(self.items)

    @property
    def codes(self):
        out = []
        for c, _ in self.items:
            if c not in out:
                out.append(c)
        return out

    @property
    def messages(self):
        return [f"{c}: {m}" for c, m in self.items]


def _write(ledger, kind, payload, ledger_path):
    """Append one record. True when it is on disk. Never raises: a ledger that cannot be written is reported."""
    try:
        _ensure_dir(ledger_path)
        ledger.append(kind, payload)
        return True
    except Exception:
        return False


def _note(ledger, msg, payload, ledger_path):
    return _write(ledger, "note", {"msg": msg, **payload}, ledger_path)


def _refusal(a, ledger, broker, reasons, now, decision=None, err=None, **extra):
    """Write the refusal record (best effort) and return (result, 1). Sends nothing."""
    payload = {"source": SOURCE, "broker": broker, "command": a.command, "dry": bool(getattr(a, "dry", False)),
               "reasons": reasons.messages, "codes": reasons.codes,
               "decision": decision.record() if decision is not None else (getattr(err, "obj", None))}
    if decision is None and getattr(err, "text", None) is not None:
        payload["decision_text"] = err.text
    payload.update({k: v for k, v in extra.items() if k in ("unit", "qty", "limit_net", "client_order_id", "quotes", "reconcile")})
    written = _write(ledger, "refusal", payload, a.ledger) if ledger is not None else False
    res = {"command": a.command, "dry": payload["dry"], "outcome": "refused", "sent": False,
           "reasons": reasons.messages, "codes": reasons.codes, "record_written": written,
           "fetched_at": _stamp(now), **extra}
    return res, 1


def _load_config(d):
    """(cfg, limits, error). The pot's numbers are merged into the limits IN MEMORY, as the other pots do:
    config/limits.yaml is never edited, and without these keys the governor refuses every spread."""
    try:
        cfg = sconfig.load(d.config_path)
        limits = governor.load_limits(d.limits_path)
        limits = {**limits, "spread_max_loss_pct": cfg.spread_max_loss_pct,
                  "spread_open_risk_pct": cfg.spread_open_risk_pct, "daily_loss_stop_pct": cfg.daily_loss_stop_pct}
        limits.pop("daily_loss_stop_usd", None)           # exactly one daily-stop key
    except (sconfig.SpreadConfigError, governor.LimitsError, OSError) as e:
        return None, None, f"{type(e).__name__}: {e}"[:300]
    return cfg, limits, None


def _records(ledger, cfg):
    return [r for r in ledger if isinstance(r.get("payload"), dict) and r["payload"].get("broker") == cfg.broker]


def _factor(limits, state):
    return Decimal(str(governor.drawdown_limits(limits)["derisk_exposure_factor"])) if state.derisk else Decimal(1)


def _write_latch_notes(ledger, state, ledger_path):
    """Put a latch the pot has tripped into the ledger (engine.safety's own note shape)."""
    if state is None or not state.ok:
        return
    for kind, payload in state.latch_notes():
        _write(ledger, kind, payload, ledger_path)


def _due(u, today):
    """Which of exit_by, target and stop the unit has reached. exit_by is the guard's; target and stop are the
    session's call."""
    out = []
    if u.exit_by and u.exit_by <= today.isoformat():
        out.append("exit_by")
    m = u.last_mark
    if m is not None:
        debit = u.net_side == "debit"
        if u.target_net is not None and (m >= u.target_net if debit else m <= u.target_net):
            out.append("target")
        if u.stop_net is not None and (m <= u.stop_net if debit else m >= u.stop_net):
            out.append("stop")
    return out


def _unit_row(u, today):
    due = _due(u, today)
    return {"unit": u.key, "underlying": u.underlying, "kind": u.net_side, "right": u.right, "expiry": u.expiry,
            "long_symbol": u.long_symbol, "short_symbol": u.short_symbol, "long_strike": u.long_strike,
            "short_strike": u.short_strike, "width": u.width, "qty": u.qty, "entry_net": u.entry_net,
            "mark": u.last_mark, "mark_basis": u.mark_basis, "value_usd": u.value_usd, "max_loss_usd": u.max_loss_usd,
            "target_net": u.target_net, "stop_net": u.stop_net, "exit_by": u.exit_by, "due": due,
            "due_now": bool(due)}


def _pot_summary(s, cfg, limits, now):
    f = _factor(limits, s) if s.ok else Decimal(1)
    one = s.equity * Decimal(str(cfg.spread_max_loss_pct)) / 100 * f
    book = s.equity * Decimal(str(cfg.spread_open_risk_pct)) / 100 * f - s.open_spread_risk_usd
    today = _ny_date(now)
    return {"ok": s.ok, "reason": s.reason, "as_of": _stamp(s.as_of), "session_date": s.session_date,
            "broker": s.broker, "pot_usd": s.pot_usd, "cash": s.cash, "free_cash": s.free_cash, "equity": s.equity,
            "equity_basis": s.equity_basis, "day_start_equity": s.day_start_equity, "loss_today_usd": s.loss_today,
            "daily_loss_limit_usd": s.equity * Decimal(str(cfg.daily_loss_stop_pct)) / 100,
            "peak_equity": s.peak, "drawdown_pct": s.drawdown_pct, "latches": s.latches,
            "halt_reason": s.halt_reason, "open_spread_risk_usd": s.open_spread_risk_usd,
            "rooms": {"one_spread_usd": max(Decimal(0), one), "open_risk_left_usd": max(Decimal(0), book),
                      "free_cash_usd": s.free_cash, "derisk_factor": f},
            "orders_today": s.orders_today,
            "units": [_unit_row(u, today) for u in s.units],
            "pending": [{"client_order_id": p.client_order_id, "unit": p.unit, "qty": p.qty, "filled": p.filled,
                         "held_usd": p.max_loss_usd} for p in s.pending],
            "latch_note_pending": bool(s.latch_notes()), "warnings": list(s.warnings)}


def _clock_fields(cfg, now):
    t = now.astimezone(NY).time().replace(microsecond=0)
    return {"now_utc": _stamp(now), "now_ny": now.astimezone(NY).isoformat(timespec="seconds"),
            "in_session": cfg.in_session(t),
            "session": {"open": f"{cfg.session_open:%H:%M}", "close": f"{cfg.session_close:%H:%M}",
                        "guard_from": f"{cfg.guard_from:%H:%M}"}}


def _market(d, now):
    """(info or None, error type or None). Never raises."""
    try:
        info = d.market(now)
        if not isinstance(info, dict):
            raise TypeError("market")
        return info, None
    except Exception as e:
        return None, type(e).__name__


def _market_open(info, err, now, reasons):
    """The market is open now, on today's New York date."""
    if info is None:
        reasons.add("market_closed", f"the market clock could not be read ({err}); no order without it")
        return False
    if info.get("date") != _ny_date(now).isoformat():
        reasons.add("market_closed", "the market clock answered for another day")
        return False
    if not info.get("market_day") or not info.get("is_open"):
        reasons.add("market_closed", "the market is closed")
        return False
    return True


# ---- what the ledger says of orders ------------------------------------------------------------------------------------

def _order_book(records):
    """client_order_id -> {intent, unit, qty, filled, notional, final, status, refused} from the pot's records."""
    book = {}
    for r in records:
        p, kind = r["payload"], r["kind"]
        cid = p.get("client_order_id")
        if not cid:
            continue
        if kind == "order":
            book[cid] = {"intent": p.get("intent"), "unit": p.get("unit"), "qty": int(_dec(p.get("qty", 0))),
                         "filled": 0, "notional": Decimal(0), "final": False, "status": None, "refused": False}
        elif cid in book:
            e = book[cid]
            if kind == "fill":
                q = int(_dec(p["qty"]))
                e["filled"] += q
                e["notional"] += q * _dec(p["net_price"])
                if e["filled"] >= e["qty"]:
                    e["final"], e["status"] = True, "filled"
            elif kind == "note" and p.get("msg") == "order_final":
                e["final"], e["status"] = True, p.get("status")
            elif kind == "refusal":
                e["final"], e["refused"], e["status"] = True, True, "refused"
    return book


def _summary(ledger, cfg, coid):
    e = _order_book(_records(ledger, cfg)).get(coid)
    if e is None:
        return {"qty": 0, "price": None, "final": False, "status": None}
    return {"qty": e["filled"], "price": (e["notional"] / e["filled"]) if e["filled"] else None,
            "final": e["final"], "status": e["status"]}


def _follow(broker, ledger, cfg, coid, d):
    """Poll one order until it is final or the polls are used. Returns the ledger's summary of it."""
    s = _summary(ledger, cfg, coid)
    for _ in range(max(0, d.polls)):
        if s["final"]:
            break
        d.sleep(d.poll_wait)
        try:
            broker.refresh_pending(STALE_MINUTES, now=d.now())
        except Exception:
            pass
        s = _summary(ledger, cfg, coid)
    return s


# ---- marks -------------------------------------------------------------------------------------------------------------

def _previous_marks(records):
    """The last recorded entry of each unit across the `marks` notes."""
    out = {}
    for r in records:
        p = r["payload"]
        if r["kind"] == "note" and p.get("msg") == "marks" and isinstance(p.get("units"), dict):
            out.update({k: v for k, v in p["units"].items() if isinstance(v, dict)})
    return out


def _write_marks(d, cfg, ledger, ledger_path, state, now):
    """Read both legs of every held unit and write one `marks` note. A unit with no fresh pair of quotes keeps its last
    mark with basis `stale`; one with no mark ever is left out (nothing to book). Returns a summary dict."""
    if not state.units:
        return {"written": False, "reason": "no_units"}
    units = {u.key: (u.net_side, u.long_symbol, u.short_symbol, u.width) for u in state.units}
    symbols = sorted({s for v in units.values() for s in v[1:3]})
    got, err = {}, None
    try:
        got = d.leg_quotes(symbols, now)
    except Exception as e:
        err = type(e).__name__
    mu = qmod.marks_units(cfg, units, got, now, _previous_marks(_records(ledger, cfg)))
    booked = {k: v for k, v in mu.items() if v.get("value") is not None}
    unmarked = sorted(set(mu) - set(booked))
    out = {"written": False, "units": booked, "unmarked": unmarked, **({"quotes_error": err} if err else {})}
    if not booked:
        return {**out, "reason": "no_marks"}
    out["written"] = _note(ledger, "marks", {"broker": cfg.broker, "at": _stamp(now), "units": booked, "shadow": {}},
                           ledger_path)
    return out


# ---- status ----------------------------------------------------------------------------------------------------------------

def _status(a, d):
    now = d.now()
    cfg, limits, err = _load_config(d)
    if cfg is None:
        return {"command": "status", "ok": False, "entries_blocked": True, "error": "config_unreadable",
                "reason": err, "fetched_at": _stamp(now)}, 1
    state = pot.from_ledger(a.ledger, cfg, now, limits=limits)
    marks = None
    if a.mark and state.ok:
        ledger = Ledger(a.ledger)
        marks = _write_marks(d, cfg, ledger, a.ledger, state, now)
        state = pot.from_ledger(a.ledger, cfg, d.now(), limits=limits)
    out = _pot_summary(state, cfg, limits, now)
    info, merr = _market(d, now)
    out["market"] = {"error_type": merr} if info is None else {k: info.get(k) for k in ("is_open", "market_day", "date")}
    out.update(command="status", fetched_at=_stamp(now), entries_blocked=_entries_blocked(state), **_clock_fields(cfg, now))
    if marks is not None:
        out["marks"] = marks
    out["due_now"] = [u["unit"] for u in out["units"] if u["due_now"]]
    return out, 0 if state.ok else 1


def _entries_blocked(state):
    return (not state.ok) or state.halt_latched or state.stop_today


# ---- open ------------------------------------------------------------------------------------------------------------------

def _check_pot(state, cfg, reasons):
    if state.halt_latched:
        reasons.add("latch", "the drawdown halt (or an assignment halt) is latched: no new spread until the owner "
                             "clears it")
    if state.stop_today:
        reasons.add("latch", f"daily_loss_stop: today's loss of ${state.loss_today:.2f} is at the limit "
                             f"({cfg.daily_loss_stop_pct:g}% of equity); no new spread today")


def _check_legs(d, cfg, dd, now, reasons):
    """Quotes, open interest, the net quote and the stock floor. Returns the facts for the decision record."""
    facts = {}
    syms = {"long": dd.long_symbol, "short": dd.short_symbol}
    try:
        got = d.leg_quotes(list(syms.values()), now)
        if not isinstance(got, dict):
            raise TypeError("quotes")
    except Exception as e:
        reasons.add("quote_unavailable", f"no quotes for {dd.underlying} ({type(e).__name__}); no order without them")
        return facts
    legs = {}
    for which, sym in syms.items():
        q = got.get(sym)
        oi, oi_err = None, None
        try:
            oi, _as_of = d.open_interest(sym)
        except Exception as e:
            oi_err = type(e).__name__
            reasons.add("open_interest_unavailable", f"{which} leg {sym}: open interest unreadable ({oi_err})")
        codes = qmod.leg_reasons(cfg, q, oi, now)
        if oi_err:
            codes = [c for c in codes if c != qmod.OPEN_INTEREST_LOW]
        for c in codes:
            reasons.add(c, f"{which} leg {sym}")
        legs[which] = q
        facts[which] = {"symbol": sym, "open_interest": oi,
                        "quote": None if q is None else {"bid": _plain(q.bid), "ask": _plain(q.ask),
                                                         "mid": _plain(q.mid), "time": _stamp(q.at),
                                                         "age_s": q.age_s}}
    if legs["long"] is not None and legs["short"] is not None:
        nq = qmod.net_quote(legs["long"], legs["short"], dd.width, dd.kind)
        facts["net"] = {"net_mid": _plain(nq.net_mid), "natural": _plain(nq.natural), "mark": _plain(nq.mark),
                        "width": _plain(nq.width)}
        for c in qmod.net_reasons(cfg, dd.kind, dd.limit_net, legs["long"], legs["short"], dd.width):
            reasons.add(c, f"the net mid {_plain(nq.net_mid)} against the limit {dd.limit_net} and the width "
                           f"{dd.width}")
    if dd.underlying not in cfg.etfs:
        try:
            bars = d.daily_bars(dd.underlying, now)
        except Exception as e:
            reasons.add("bars_unavailable", f"no daily bars for {dd.underlying} ({type(e).__name__})")
        else:
            for c in qmod.stock_floor_reasons(cfg, dd.underlying, bars):
                reasons.add(c, f"{dd.underlying} fails the stock floor")
    return facts


def _check_exit_by(d, dd, now, reasons):
    """exit_by is no later than the last market day before the expiry (spec 43 item 10)."""
    try:
        days = [x for x in d.sessions(_ny_date(now), dd.expiry - timedelta(days=1)) if x < dd.expiry]
        if not days:
            raise ValueError("no market day")
    except Exception as e:
        reasons.add("calendar_unavailable", f"the market calendar could not be read ({type(e).__name__}); "
                                            "exit_by cannot be checked")
        return
    last = max(days)
    if dd.exit_by > last:
        reasons.add("exit_by_late", f"exit_by {dd.exit_by} is after the last market day before the expiry ({last})")


def _open(a, d):
    now = d.now()
    cfg, limits, cfg_err = _load_config(d)
    if cfg is None:
        r = Reasons()
        r.add("config_unreadable", cfg_err)
        ledger = Ledger(a.ledger) if Path(a.ledger).exists() else None
        return _refusal(a, ledger, "alpaca_paper_osp", r, now)
    ledger = Ledger(a.ledger)
    state = pot.from_ledger(a.ledger, cfg, now, limits=limits)
    if not state.ok:
        r = Reasons()
        r.add("ledger_unreadable", f"the pot's ledger cannot be read or verified ({state.reason}); no order")
        return _refusal(a, ledger, cfg.broker, r, now)
    try:
        return _open_checked(a, d, now, cfg, limits, ledger, state)
    finally:
        _write_latch_notes(ledger, state, a.ledger)


def _open_checked(a, d, now, cfg, limits, ledger, state):
    r = Reasons()
    dd, derr = None, None
    try:
        dd = dec.load(a.decision, now, cfg)
    except dec.DecisionMissing as e:
        derr = e
        r.add("decision_missing", "there is no decision record at that path: write it first")
    except dec.DecisionError as e:
        derr = e
        for p in e.problems:
            r.add("decision_invalid", p)
    info, merr = _market(d, now)
    if _market_open(info, merr, now, r) and not cfg.in_session(now.astimezone(NY).time()):
        r.add("outside_session", f"it is {now.astimezone(NY):%H:%M:%S} New York; orders run from "
                                 f"{cfg.session_open:%H:%M} until {cfg.session_close:%H:%M}")
    _check_pot(state, cfg, r)
    if dd is not None:
        if dd.key in state.units_by_key():
            r.add("already_held", f"{dd.key} is already held: a unit is never added to")
        elif any(p.unit == dd.key for p in state.pending):
            r.add("already_held", f"{dd.key} has an opening order that is not final")
    if r:
        return _refusal(a, ledger, cfg.broker, r, now, decision=dd, err=derr)

    _check_exit_by(d, dd, now, r)
    facts = _check_legs(d, cfg, dd, now, r)
    if r:
        return _refusal(a, ledger, cfg.broker, r, now, decision=dd, quotes=facts)

    f = _factor(limits, state)
    qty = dec.size_spread(dd, state.equity, state.open_spread_risk_usd, state.free_cash, cfg, float(f))
    if qty <= 0:
        r.add("zero_qty", f"not even one contract fits the three rooms: one contract can lose "
                          f"${dd.max_loss_per_contract}, equity ${state.equity:.2f}, open risk "
                          f"${state.open_spread_risk_usd:.2f}, free cash ${state.free_cash:.2f}"
                          + (" (rooms halved under de-risk)" if state.derisk else ""))
        return _refusal(a, ledger, cfg.broker, r, now, decision=dd, quotes=facts)

    gs = state.governor_state()
    verdict = governor.check_spread(dd.order(qty, "open"), gs, limits)
    if not verdict.allowed:
        for w in verdict.reasons:
            r.add("governor", w)
        return _refusal(a, ledger, cfg.broker, r, now, decision=dd, quotes=facts, qty=qty)

    coid = f"{cfg.prefix}{state.session_date}-{state.orders_today + 1}-{uuid.uuid4().hex[:8]}"
    max_loss = qty * dd.max_loss_per_contract
    so = SpreadOrder(
        unit=dd.key, underlying=dd.underlying, expiry=dd.expiry.isoformat(), right=dd.right,
        long_symbol=dd.long_symbol, short_symbol=dd.short_symbol, long_strike=float(dd.long_strike),
        short_strike=float(dd.short_strike), qty=qty, net_side=dd.kind, limit_net=float(dd.limit_net),
        intent="open", coid=coid, max_loss_usd=float(max_loss), target_net=float(dd.target_net),
        stop_net=float(dd.stop_net), exit_by=dd.exit_by.isoformat())
    shown = {"command": "open", "dry": bool(a.dry), "unit": dd.key, "client_order_id": coid, "kind": dd.kind,
             "qty": qty, "limit_net": dd.limit_net, "target_net": dd.target_net, "stop_net": dd.stop_net,
             "exit_by": dd.exit_by.isoformat(), "max_loss_usd": max_loss, "derisk": state.derisk,
             "fetched_at": _stamp(now)}
    body = {"broker": cfg.broker, "client_order_id": coid, "decision": dd.record(), "unit": dd.key, "qty": qty,
            "max_loss_usd": float(max_loss), "quotes": facts,
            "pot": {"session_date": state.session_date, "cash": _plain(state.cash), "equity": _plain(state.equity),
                    "free_cash": _plain(state.free_cash), "open_spread_risk_usd": _plain(state.open_spread_risk_usd),
                    "orders_today": state.orders_today, "derisk": state.derisk}}

    if a.dry:
        if not _note(ledger, "dry_run", body, a.ledger):
            r.add("ledger_write_failed", "the dry_run note could not be written")
            return _refusal(a, ledger, cfg.broker, r, now, decision=dd)
        return {**shown, "outcome": "dry_run", "sent": False, "record_written": True, "reasons": [], "codes": []}, 0

    try:
        broker = d.make_broker(ledger, limits, cfg, d.stop_path)
    except Exception as e:
        r.add("broker_unavailable", f"the paper broker could not be built ({type(e).__name__})")
        return _refusal(a, ledger, cfg.broker, r, now, decision=dd)
    if not _write(ledger, "decision", body, a.ledger):         # the decision first; no record, no order
        r.add("ledger_write_failed", "the decision record could not be written to the ledger; no order sent")
        return _refusal(a, ledger, cfg.broker, r, now, decision=dd)
    return _send(a, d, cfg, ledger, broker, so, gs, shown, r, now, dd)


def _send(a, d, cfg, ledger, broker, so, gs, shown, r, now, dd=None):
    """Send one spread order through the adapter and follow it. Shared by open and close."""
    coid = so.coid
    try:
        res = broker.submit_spread(so, cfg.prefix, gs)
    except Exception as e:
        # Something raised after the order may have been sent. Do not retry: look it up with `refresh`.
        r.add("send_failed", f"the send raised {type(e).__name__}; the order may have been sent: run refresh, "
                             "do not send again")
        _note(ledger, "send_failed", {"broker": cfg.broker, "client_order_id": coid, "error_type": type(e).__name__},
              a.ledger)
        return {**shown, "outcome": "unknown", "sent": None, "reasons": r.messages, "codes": r.codes}, 1
    if isinstance(res, Rejection):
        for w in res.reasons:
            r.add("adapter_refused", f"{res.source}: {w}")
        return {**shown, "outcome": "refused", "sent": False, "reasons": r.messages, "codes": r.codes,
                "record_written": True}, 1
    unknown = isinstance(res, Pending) and res.status == UNKNOWN
    s = _follow(broker, ledger, cfg, coid, d)
    out = {**shown, "sent": True, "order_id": getattr(res, "order_id", None), "record_written": True,
           "reasons": [], "codes": [], "filled_qty": s["qty"], "fill_net_price": s["price"],
           "order_status": s["status"]}
    if unknown and s["qty"] <= 0 and not s["final"]:
        return {**out, "outcome": "pending", "outcome_unknown": True,
                "note": "the send call raised: Alpaca may have the order. Run refresh; do not send it again."}, 1
    if s["qty"] <= 0:
        if s["final"]:
            return {**out, "outcome": "not_filled", "note": f"the order ended {s['status']} with nothing filled"}, 1
        return {**out, "outcome": "pending",
                "note": "the order is not filled yet and lapses at the close: run refresh to follow it, cancel "
                        "to withdraw it"}, 0
    if not s["final"]:
        return {**out, "outcome": "partial",
                "note": "part of the order filled and the rest is open: run refresh to follow it"}, 0
    return {**out, "outcome": "filled"}, 0


# ---- main ------------------------------------------------------------------------------------------------------------------

def main(argv=None, env=None, out=None, deps=None):
    out = sys.stdout if out is None else out
    try:
        a = _parser().parse_args(argv)
        env = os.environ if env is None else env
        d = _fill_deps(deps or Deps(), env)
        handler = {"open": _open, "status": _status}[a.command]
        result, code = handler(a, d)
    except UsageError as e:
        result, code = {"error": str(e)}, 2
    except Exception as e:     # a client's message may echo request details: the type only
        result, code = {"error": "unexpected error", "error_type": type(e).__name__}, 2
    print(json.dumps(result, allow_nan=False, default=str), file=out)
    return code


if __name__ == "__main__":
    sys.exit(main())
