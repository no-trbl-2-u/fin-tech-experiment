"""The ONE way an options spread paper order is sent (spec 43, chunks 43.8 and 43.9, A8 and A9; ADR-0069).

  python3 scripts/spread_order.py [--ledger PATH] status [--mark]
  python3 scripts/spread_order.py [--ledger PATH] open --decision decision.json [--dry]
  python3 scripts/spread_order.py [--ledger PATH] close --unit KEY --limit-net PRICE [--qty N] [--reason TEXT] [--dry]
  python3 scripts/spread_order.py [--ledger PATH] cancel (--client-order-id ID | --order-id ID)
  python3 scripts/spread_order.py [--ledger PATH] refresh
  python3 scripts/spread_order.py [--ledger PATH] hold add --unit KEY --reason TEXT
        --input KIND REF TIME [--input KIND REF TIME ...]
  python3 scripts/spread_order.py candidates add --symbol UNDERLYING --outcome taken|skipped|refused [--reason CODE]
                                  [--refusal-code C] [--scan-rank N] [--seen-utc T]
  python3 scripts/spread_order.py departures add --step STEP --did WHAT --why REASON
  python3 scripts/spread_order.py departures add --step STEP --did WHAT --why REASON

Plain code outside the AI. A spread is ONE unit (underlying, expiry, right, bought strike, sold strike); every order is
one two-leg limit order for the day at a net price a share, never a single leg. The script sizes the order from the
pot's three rooms, runs the pot's checks, the quote floor and the governor, writes the decision record, sends the order
to the Alpaca PAPER endpoint and follows it. It fails closed: anything it cannot read or check is a refusal. There is
no resting exit: the session closes a unit with `close` (the guard, chunk 43.10, enforces `exit_by`).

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
  close        sends the REVERSE two-leg order for a held unit at the session's --limit-net, and nothing else. It
               passes under any latch, any time the market is open. Refuses when the unit is not held, the quantity is
               more than is held (less what an open close order already covers), the ledger's held units differ from
               the account's `osp-` fills (run refresh), the price is not above 0 and below the width, or the governor
               refuses. A debit unit worth nothing cannot be closed: the governor needs a net price above 0, so the
               script refuses with `worthless_unit` and the unit is left to expire.
  cancel       cancels ONE open `osp-` order that has filled nothing, by client order id or Alpaca order id, and
               confirms it. A partly filled order, another pot's order and a leg are refused.
  refresh      writes what Alpaca did to the open orders (fills, finals), then reads both legs of every held unit and
               writes the `marks` note, then compares the ledger's held units with the account's `osp-` fills.
  hold add     (spec 42) writes ONE ledger `note` with msg `agent_hold` (source, unit, qty_held, reason, inputs, at): the
               session reviewed a unit the pot holds and chose to keep it. Nothing else: no broker is built, no request
               is sent, no order is changed. It refuses (exit 1, outcome refused, and NOTHING is written, not even a
               refusal record) when the config or the pot's ledger cannot be read, the market is closed, from
               `guard_from` on (the guard holds the ledger), when the pot does not hold the unit, the reason or an
               input is not valid, the last hold for the unit is younger than `hold_gap_minutes`, or the New York
               day has `hold_notes_per_session` holds already (both keys of the pot's config file). A refusal or
               failure of it never stops or delays a close.
  candidates add  appends one checked candidate record to results/spreadtrade/candidates/<NY date>.jsonl (spec 40). A pure
               local file append: no broker is built, no key read, the ledger and the config are never opened. A skipped
               underlying's reason is one of no_setup, spread, cap, time, earnings_to_come, halt; a refused one carries
               the open's refusal code. A bad record writes nothing and exits 1.
  departures add  appends one line (time, step, what was done instead, why) to results/spreadtrade/departures/<NY date>.jsonl,
               the crypto track's departures log for the options pot (spec 40). A pure local file append like `candidates
               add`: no broker, no key, no ledger, no config. An empty field or an overlong one is refused with a
               JSON error, exit 1, and nothing is written. Logging a departure is not permission for it.

Shadow units (chunk 43.14, A14, ADR-0069 item 12). A decision `open` refuses ONLY for a limit (the day stop or a latch,
a per-spread or open-risk room that fits no contract, or a governor refusal whose every reason is one of those) is also
kept as a `shadow_open` note, after the `refusal` record: the decision, the price it would have been sent at (its
limit_net, `price_basis` "limit"), the contracts the real rooms would have given (0 when none fits) and a snapshot of
the pot. Anything else (the floor, the quotes, the window, a bad file, an unreadable ledger, an already held unit) is
refused and kept as nothing. A shadow unit has no order, no fill and no client order id and is never sent: the pot's
`compute` reads none of it. `refresh` and `status --mark` mark each open shadow unit in the marks note's `shadow` part
from the same quotes; it ends on the first marks note at or after `guard_from` on its `exit_by` day (the time the
guard closes a real unit then) or on any later day, and that note's entry carries `ended` true and `ended_reason`
`exit_by`: its value is the closing mark. `--dry` keeps no shadow unit. scripts/spread_whatif.py replays them.

Spec 42. A refusal over a number also carries `facts` (code, rule, limit_key, limit, cap, measured, unit: the check's
own figures against the limit read from config/options_spread.yaml, and the governor's facts) and `order_size` (the unit
key, open or close, contracts, net price, most possible loss); a refusal for any other cause carries neither. A close
and the dry run of a close carry `why` (target, stop, exit_by or early, worked out from the unit's due list). Added
fields only: reasons, codes, the checks and what is sent are as before.

Exit codes: 0 an order was sent, a dry run completed, a nothing-to-do answer, or a read command worked; 1 a refusal or a
failure; 2 a usage error or an unexpected error. Output is one JSON object on stdout. A client exception is named by its
type only; keys are never read here, put in a record or printed. There is no option for an account, an endpoint or real
money: the broker is built with paper=True and the ledger path is the one argument. `cancel_stale` is never called.
"""
import argparse
import dataclasses
import json
import os
import statistics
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

from engine import analytics_shapes, envkeys, governor  # noqa: E402
from engine.alpaca_adapter import DEFAULT_STOP_PATH, UNKNOWN, AlpacaPaperBroker, SpreadOrder  # noqa: E402
from engine.broker import Pending, Rejection  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.spreadtrade import calllog  # noqa: E402
from engine.spreadtrade import candidates as scandidates  # noqa: E402
from engine.spreadtrade import config as sconfig  # noqa: E402
from engine.spreadtrade import decision as dec  # noqa: E402
from engine.spreadtrade import departures as sdepartures  # noqa: E402
from engine.spreadtrade import pot  # noqa: E402
from engine.spreadtrade import quotes as qmod  # noqa: E402

UTC = timezone.utc
NY = ZoneInfo("America/New_York")
DEFAULT_LEDGER = ROOT / "data" / "spreadtrade" / "ledger.jsonl"      # data/spreadtrade/ is git-ignored (.gitignore, pinned by tests/test_spread_gitignore.py)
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
    c = sub.add_parser("close")
    c.add_argument("--unit", required=True, help="the held unit's key, like SPY|2027-01-15|call|717|722")
    c.add_argument("--limit-net", required=True, help="the net price a share, above 0 and below the width")
    c.add_argument("--qty", type=int, default=None, help="contracts to close; default all that are held")
    c.add_argument("--reason", default=None, help="why the session closes now")
    c.add_argument("--source", default="session", choices=("session", "guard"),
                   help="who closes: the session (default) or the guard, which passes guard")
    c.add_argument("--dry", action="store_true", help="do everything but send; write a dry_run note")
    x = sub.add_parser("cancel")
    g = x.add_mutually_exclusive_group(required=True)
    g.add_argument("--client-order-id", default=None)
    g.add_argument("--order-id", default=None)
    sub.add_parser("refresh")
    h = sub.add_parser("hold")
    hsub = h.add_subparsers(dest="hold_command", required=True, parser_class=_Parser)
    ha = hsub.add_parser("add")
    ha.add_argument("--unit", required=True, help="the held unit's key, like SPY|2027-01-15|call|717|722")
    ha.add_argument("--reason", required=True, help="why, in the session's own words")
    ha.add_argument("--input", action="append", nargs=3, metavar=("KIND", "REF", "TIME"), default=[],
                    help="what the session read: kind (bars, quote, chain, scan, clock), ref, ISO time; repeat")
    cd = sub.add_parser("candidates")
    csub = cd.add_subparsers(dest="candidates_command", required=True, parser_class=_Parser)
    ca = csub.add_parser("add")
    ca.add_argument("--symbol", required=True, help="the underlying looked at, like SPY")
    ca.add_argument("--outcome", required=True, help="taken, skipped or refused")
    ca.add_argument("--reason", default=None, help="skipped only: no_setup, spread, cap, time, earnings_to_come or halt")
    ca.add_argument("--refusal-code", default=None, help="refused only: the open's refusal code")
    ca.add_argument("--scan-rank", type=int, default=None)
    ca.add_argument("--seen-utc", default=None, help="UTC time like 2026-12-18T15:05:00Z; default now")
    dp = sub.add_parser("departures")
    dsub = dp.add_subparsers(dest="departures_command", required=True, parser_class=_Parser)
    da = dsub.add_parser("add")
    da.add_argument("--step", required=True, help="the skill step departed from")
    da.add_argument("--did", required=True, help="what was done instead")
    da.add_argument("--why", required=True, help="the reason")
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
    candidates_dir: object = None     # where `candidates add` writes; default engine.spreadtrade.candidates.CANDIDATES_DIR
    departures_dir: object = None     # where `departures add` writes; default engine.spreadtrade.departures.DEPARTURES_DIR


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
        self.facts = []          # spec 42: what the numeric checks measured (engine.governor.Decision.facts shape)
        self.order_size = None   # spec 42: the order the refusal was about, written beside the facts

    def add(self, code, message, fact=None):
        self.items.append((code, message))
        if fact is not None:
            self.facts.append(dict(fact))

    def sized(self, symbol, side, qty, est_price, notional_usd):
        """Say what order the numeric checks were about: the unit key, open or close, the contracts, the net price
        and the most possible loss."""
        self.order_size = {"symbol": symbol, "side": side, "qty": qty, "est_price": est_price,
                           "notional_usd": notional_usd}

    def governor(self, verdict):
        """The governor's reasons, each as code governor, and the governor's own facts beside them."""
        for why in verdict.reasons:
            self.add("governor", why)
        self.facts.extend(dict(f) for f in verdict.facts)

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
    if reasons.facts:                       # spec 42: only a refusal over a number carries facts and the order's size
        payload["facts"] = list(reasons.facts)
        payload["order_size"] = reasons.order_size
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


def _held_by_account(broker, cfg, records, now):
    """(account units {key: contracts}, error type or None) from the account's own `osp-` fills. The reading window
    starts a day before the pot's first order, so a unit held for weeks is read whole."""
    since = None
    for r in records:
        if r["kind"] == "order":
            try:
                since = datetime.fromisoformat(r["ts_utc"].replace("Z", "+00:00")) - timedelta(days=1)
            except (ValueError, AttributeError):
                since = None
            break
    try:
        return broker.spread_units_by_prefix(cfg.prefix, since=since, now=now), None
    except Exception as e:
        return None, type(e).__name__


def _reconcile(broker, cfg, state, records, now):
    acct, err = _held_by_account(broker, cfg, records, now)
    mine = {u.key: u.qty for u in state.units}
    if acct is None:
        return {"agree": False, "error_type": err, "ledger": mine, "account": None, "differences": []}
    diffs = [{"unit": k, "ledger": mine.get(k, 0), "account": int(acct.get(k, 0))}
             for k in sorted(set(mine) | set(acct)) if mine.get(k, 0) != int(acct.get(k, 0))]
    return {"agree": not diffs, "ledger": mine, "account": {k: int(v) for k, v in acct.items()},
            "differences": diffs}


# ---- marks -------------------------------------------------------------------------------------------------------------

def _previous_marks(records):
    """The last recorded entry of each unit across the `marks` notes."""
    out = {}
    for r in records:
        p = r["payload"]
        if r["kind"] == "note" and p.get("msg") == "marks" and isinstance(p.get("units"), dict):
            out.update({k: v for k, v in p["units"].items() if isinstance(v, dict)})
    return out


def _open_shadows(records):
    """(open shadow units {key: its shadow_open payload}, the last recorded mark of each {key: entry}). A shadow unit
    is open from its `shadow_open` note until a marks note's `shadow` part carries it with `ended` true."""
    open_, last = {}, {}
    for r in records:
        p = r["payload"]
        if r["kind"] != "note":
            continue
        if p.get("msg") == "shadow_open" and isinstance(p.get("unit"), str):
            open_[p["unit"]] = p
            last.pop(p["unit"], None)
        elif p.get("msg") == "marks" and isinstance(p.get("shadow"), dict):
            for k, v in p["shadow"].items():
                if not isinstance(v, dict):
                    continue
                last[k] = v
                if v.get("ended"):
                    open_.pop(k, None)
    return open_, last


def _shadow_due(cfg, p, now):
    """A shadow unit ends by the date rule of a real one: the guard closes a unit from `guard_from` on its exit_by day
    (and on any later day), so the first marks note then is its closing mark."""
    exit_by = p.get("exit_by")
    if not isinstance(exit_by, str):
        return False
    day = _ny_date(now).isoformat()
    return day > exit_by or (day == exit_by and now.astimezone(NY).time() >= cfg.guard_from)


def _write_marks(d, cfg, ledger, ledger_path, state, now):
    """Read both legs of every held unit and of every open shadow unit and write one `marks` note. A unit with no
    fresh pair of quotes keeps its last mark with basis `stale`; one with no mark ever is left out (nothing to book).
    The `units` part is the real units; the `shadow` part is the shadow units, which nothing real reads. Returns a
    summary dict."""
    records = _records(ledger, cfg)
    shadows, shadow_last = _open_shadows(records)
    if not state.units and not shadows:
        return {"written": False, "reason": "no_units"}
    units = {u.key: (u.net_side, u.long_symbol, u.short_symbol, u.width) for u in state.units}
    shadow_units = {k: (p["net_side"], p["long_symbol"], p["short_symbol"], Decimal(str(p["width"])))
                    for k, p in shadows.items()}
    symbols = sorted({s for v in list(units.values()) + list(shadow_units.values()) for s in v[1:3]})
    got, err = {}, None
    try:
        got = d.leg_quotes(symbols, now)
    except Exception as e:
        err = type(e).__name__
    mu = qmod.marks_units(cfg, units, got, now, _previous_marks(records)) if units else {}
    booked = {k: v for k, v in mu.items() if v.get("value") is not None}
    unmarked = sorted(set(mu) - set(booked))
    ms = qmod.marks_units(cfg, shadow_units, got, now, shadow_last) if shadow_units else {}
    shadow_booked, shadow_unmarked = {}, []
    for k, v in ms.items():
        ended = _shadow_due(cfg, shadows[k], now)
        if v.get("value") is None and not ended:
            shadow_unmarked.append(k)
            continue
        shadow_booked[k] = {**v, **({"ended": True, "ended_reason": "exit_by"} if ended else {})}
    out = {"written": False, "units": booked, "unmarked": unmarked, "shadow": shadow_booked,
           "shadow_unmarked": sorted(shadow_unmarked), **({"quotes_error": err} if err else {})}
    if not booked and not shadow_booked:
        return {**out, "reason": "no_marks"}
    out["written"] = _note(ledger, "marks", {"broker": cfg.broker, "at": _stamp(now), "units": booked,
                                             "shadow": shadow_booked}, ledger_path)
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


# ---- spec 42: what a refusal's numeric checks measured -------------------------------------------------------------------
# Every limit is read from the SpreadConfig (config/options_spread.yaml) or the limits the governor was handed; a
# number is only ever a variable the check already compares. A fact that cannot be built is None: a refusal is never
# blocked or changed by its facts.

def _f(x):
    return None if x is None else float(x)


def _fact(code, rule, limit_key=None, limit=None, cap=None, measured=None, unit="count"):
    return {"code": code, "rule": rule, "limit_key": limit_key, "limit": _f(limit), "cap": _f(cap),
            "measured": _f(measured), "unit": unit}


def _sized(r, dd, qty):
    """The order the open's checks were about: contracts sized so far (0 before sizing) and their most possible loss."""
    r.sized(dd.key, "open", qty, _f(dd.limit_net), _f(qty * dd.max_loss_per_contract))


def _zero_qty_facts(dd, state, cfg, factor):
    """One fact for each of the three rooms that is smaller than one contract's most possible loss (size_spread's
    own comparison): the room is the cap, the contract's loss the measured value."""
    per, eq = dd.max_loss_per_contract, _dec(state.equity)
    note = " (halved under de-risk)" if state.derisk else ""
    rooms = (("spread_max_loss_pct", cfg.spread_max_loss_pct, eq * _dec(cfg.spread_max_loss_pct) / 100 * factor,
              "one contract's most possible loss within spread_max_loss_pct of equity"),
             ("spread_open_risk_pct", cfg.spread_open_risk_pct,
              eq * _dec(cfg.spread_open_risk_pct) / 100 * factor - _dec(state.open_spread_risk_usd),
              "one contract's most possible loss within the open-risk room, spread_open_risk_pct of equity less the "
              "open spreads' risk"),
             (None, None, _dec(state.free_cash), "one contract's most possible loss within the pot's free cash"))
    return [_fact("zero_qty", rule + note, key, limit, room, per, "usd") for key, limit, room, rule in rooms if room < per]


def _latch_facts(state, cfg):
    out = []
    if state.halt_latched:
        out.append(_fact("latch", "no new spread while the drawdown or assignment halt is latched"))
    if state.stop_today:
        out.append(_fact("latch", "no new spread once today's loss reaches daily_loss_stop_pct of equity",
                         "daily_loss_stop_pct", cfg.daily_loss_stop_pct,
                         _dec(state.equity) * _dec(cfg.daily_loss_stop_pct) / 100, state.loss_today, "usd"))
    return out


def _leg_facts(cfg, code, which, q, oi, now):
    """The fact of one leg's numeric code, or None (a missing or crossed quote has no number)."""
    try:
        if code == qmod.QUOTE_STALE:
            return _fact(code, f"the {which} leg's quote is no older than max_quote_age_s", "max_quote_age_s",
                         cfg.max_quote_age_s, cfg.max_quote_age_s, (now.astimezone(UTC) - q.at).total_seconds())
        if code == qmod.LEG_TOO_WIDE:
            allowed = max(_dec(cfg.max_leg_width_frac) * q.mid, _dec(cfg.max_leg_width_usd))
            return _fact(code, f"the {which} leg's bid-ask width is within the larger of max_leg_width_frac of its mid "
                               "and max_leg_width_usd", "max_leg_width_frac", cfg.max_leg_width_frac, allowed,
                         q.ask - q.bid, "usd")
        if code == qmod.OPEN_INTEREST_LOW:
            return _fact(code, f"the {which} leg's open interest is at least min_open_interest", "min_open_interest",
                         cfg.min_open_interest, cfg.min_open_interest, oi)
    except Exception:
        return None
    return None


def _net_facts(cfg, code, dd, nq):
    try:
        if code == qmod.PRICE_MOVED:
            room = _dec(cfg.max_price_move_frac) * nq.width
            cap = dd.limit_net + room if dd.kind == "debit" else dd.limit_net - room
            return _fact(code, "the net mid has moved from the decision's limit by no more than max_price_move_frac "
                               "of the width", "max_price_move_frac", cfg.max_price_move_frac, cap, nq.net_mid, "usd")
        if code == qmod.NET_OUT_OF_BOUNDS:
            return _fact(code, "the net mid is above 0 and below the width", None, None, nq.width, nq.net_mid, "usd")
    except Exception:
        return None
    return None


def _floor_measures(bars):
    """{last_close, median_dollar_volume} of the last daily bars, as stock_floor_reasons reads them; None when the
    bars cannot be read."""
    try:
        last = list(bars)[-qmod.HISTORY:]
        closes = [qmod._dec(qmod._get(b, "close")) for b in last]
        vols = [qmod._dec(qmod._get(b, "volume")) for b in last]
        return {"last_close": float(closes[-1]),
                "median_dollar_volume": float(statistics.median(c * v for c, v in zip(closes, vols)))}
    except Exception:
        return None


def _floor_facts(cfg, code, bars):
    m = _floor_measures(bars)
    if m is None:
        return None
    if code == qmod.STOCK_PRICE_LOW:
        return _fact(code, "the stock's last close is at least min_stock_price", "min_stock_price",
                     cfg.min_stock_price, cfg.min_stock_price, m["last_close"], "usd")
    if code == qmod.STOCK_VOLUME_LOW:
        return _fact(code, "the stock's median dollar volume is at least min_stock_dollar_volume",
                     "min_stock_dollar_volume", cfg.min_stock_dollar_volume, cfg.min_stock_dollar_volume,
                     m["median_dollar_volume"], "usd")
    return None


# ---- open ------------------------------------------------------------------------------------------------------------------

def _check_pot(state, cfg, reasons):
    facts = _latch_facts(state, cfg)
    if state.halt_latched:
        reasons.add("latch", "the drawdown halt (or an assignment halt) is latched: no new spread until the owner "
                             "clears it", facts.pop(0))
    if state.stop_today:
        reasons.add("latch", f"daily_loss_stop: today's loss of ${state.loss_today:.2f} is at the limit "
                             f"({cfg.daily_loss_stop_pct:g}% of equity); no new spread today", facts.pop(0))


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
            reasons.add(c, f"{which} leg {sym}", _leg_facts(cfg, c, which, q, oi, now))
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
                           f"{dd.width}", _net_facts(cfg, c, dd, nq))
    if dd.underlying not in cfg.etfs:
        try:
            bars = d.daily_bars(dd.underlying, now)
        except Exception as e:
            reasons.add("bars_unavailable", f"no daily bars for {dd.underlying} ({type(e).__name__})")
        else:
            for c in qmod.stock_floor_reasons(cfg, dd.underlying, bars):
                reasons.add(c, f"{dd.underlying} fails the stock floor", _floor_facts(cfg, c, bars))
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


# What the governor says when a spread is refused for a limit alone (the rooms, the day stop, the drawdown halt).
LIMIT_REASONS = ("exceeds spread_max_loss_pct", "exceeds spread_open_risk_pct", "exceeds the pot's free cash",
                 "daily loss stop reached", "drawdown halt")


def _shadow_open(a, ledger, cfg, state, now, r, dd, facts, qty):
    """Keep a decision refused only for a limit as a shadow unit: one `shadow_open` note. It is no order: nothing is
    sent, no client order id is made, and the pot's compute reads none of it. Returns what was done, for the output."""
    if a.dry:
        return {"written": False, "reason": "dry"}
    open_, _last = _open_shadows(_records(ledger, cfg))
    if dd.key in open_:
        return {"written": False, "reason": "already_shadowed", "unit": dd.key}
    sid = f"shadow-{state.session_date}-{uuid.uuid4().hex[:8]}"
    body = {"broker": cfg.broker, "msg": "shadow_open", "shadow_id": sid, "unit": dd.key,
            "underlying": dd.underlying, "expiry": dd.expiry.isoformat(), "right": dd.right,
            "long_symbol": dd.long_symbol, "short_symbol": dd.short_symbol, "long_strike": float(dd.long_strike),
            "short_strike": float(dd.short_strike), "width": float(dd.width), "net_side": dd.kind, "qty": qty,
            "limit_net": float(dd.limit_net), "entry_net": float(dd.limit_net), "price_basis": "limit",
            "max_loss_per_contract": float(dd.max_loss_per_contract), "target_net": float(dd.target_net),
            "stop_net": float(dd.stop_net), "exit_by": dd.exit_by.isoformat(), "refused_for": r.codes,
            "reasons": r.messages, "decision": dd.record(), "quotes": facts, "at": _stamp(now),
            "pot": {"session_date": state.session_date, "cash": _plain(state.cash), "equity": _plain(state.equity),
                    "free_cash": _plain(state.free_cash), "open_spread_risk_usd": _plain(state.open_spread_risk_usd),
                    "day_start_equity": _plain(state.day_start_equity), "loss_today": _plain(state.loss_today),
                    "derisk": state.derisk, "halt_latched": state.halt_latched, "stop_today": state.stop_today}}
    ok = _write(ledger, "note", body, a.ledger)
    return {"written": ok, "shadow_id": sid, "unit": dd.key, "qty": qty, "entry_net": dd.limit_net}


def _limit_refusal(a, ledger, cfg, state, now, r, dd, facts, qty):
    """The refusal record as always, then the shadow unit. Exit code 1 and no order, as before."""
    res, code = _refusal(a, ledger, cfg.broker, r, now, decision=dd, quotes=facts, **({"qty": qty} if qty else {}))
    res["shadow"] = _shadow_open(a, ledger, cfg, state, now, r, dd, facts, qty)
    return res, code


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
    if dd is not None:
        _sized(r, dd, 0)                      # spec 42: the order the numeric checks below are about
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
    latch = None
    if r and dd is not None and r.codes == ["latch"]:
        # refused only for a latch: read the rest (the exit date, the quotes, the floor) so that, if all is well, the
        # decision is kept as a shadow unit with a price. A failure there is a plain refusal, the latch included.
        latch, r = r, Reasons()
        _sized(r, dd, 0)
    elif r:
        return _refusal(a, ledger, cfg.broker, r, now, decision=dd, err=derr)

    _check_exit_by(d, dd, now, r)
    facts = _check_legs(d, cfg, dd, now, r)
    if r:
        if latch is not None:
            r.items, r.facts = latch.items + r.items, latch.facts + r.facts
        return _refusal(a, ledger, cfg.broker, r, now, decision=dd, quotes=facts)
    if latch is not None:
        r.items, r.facts = latch.items, latch.facts
        qty = dec.size_spread(dd, state.equity, state.open_spread_risk_usd, state.free_cash, cfg,
                              float(_factor(limits, state)))
        _sized(r, dd, qty)
        return _limit_refusal(a, ledger, cfg, state, now, r, dd, facts, qty)

    f = _factor(limits, state)
    qty = dec.size_spread(dd, state.equity, state.open_spread_risk_usd, state.free_cash, cfg, float(f))
    if qty <= 0:
        r.add("zero_qty", f"not even one contract fits the three rooms: one contract can lose "
                          f"${dd.max_loss_per_contract}, equity ${state.equity:.2f}, open risk "
                          f"${state.open_spread_risk_usd:.2f}, free cash ${state.free_cash:.2f}"
                          + (" (rooms halved under de-risk)" if state.derisk else ""))
        r.facts.extend(_zero_qty_facts(dd, state, cfg, f))
        return _limit_refusal(a, ledger, cfg, state, now, r, dd, facts, 0)

    gs = state.governor_state()
    verdict = governor.check_spread(dd.order(qty, "open"), gs, limits)
    if not verdict.allowed:
        _sized(r, dd, qty)
        r.governor(verdict)
        if all(any(m in w for m in LIMIT_REASONS) for w in verdict.reasons):
            return _limit_refusal(a, ledger, cfg, state, now, r, dd, facts, qty)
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


# ---- close -----------------------------------------------------------------------------------------------------------------

WORTHLESS = ("a debit unit worth nothing cannot be closed: the governor needs a net price above 0 and no one pays "
             "for a worthless spread. The unit is left alone: its loss is already capped at its entry debit. The "
             "pot keeps valuing it at 0")


def _close(a, d):
    now = d.now()
    cfg, limits, cfg_err = _load_config(d)
    if cfg is None:
        r = Reasons()
        r.add("config_unreadable", cfg_err)
        ledger = Ledger(a.ledger) if Path(a.ledger).exists() else None
        return _refusal(a, ledger, "alpaca_paper_osp", r, now, unit=a.unit)
    ledger = Ledger(a.ledger)
    state = pot.from_ledger(a.ledger, cfg, now, limits=limits)
    r = Reasons()
    if not state.ok:
        r.add("ledger_unreadable", f"the pot's ledger cannot be read or verified ({state.reason}); no order")
        return _refusal(a, ledger, cfg.broker, r, now, unit=a.unit)
    try:
        return _close_checked(a, d, now, cfg, limits, ledger, state)
    finally:
        _write_latch_notes(ledger, state, a.ledger)


def _close_why(u, now, source):
    """Spec 42: why the unit is closed, worked out from the unit's own due list at the time of the close (never from
    the session's text). kind is the first of stop, target, exit_by that is due (for the guard, exit_by first when it
    is due), else early. Every number is the unit's own. None when it cannot be worked out: a close is never blocked."""
    try:
        today = _ny_date(now)
        due = _due(u, today)
        order = ("exit_by", "stop", "target") if source == "guard" else ("stop", "target", "exit_by")
        kind = next((k for k in order if k in due), "early")
        num = lambda x: None if x is None else float(x)  # noqa: E731
        mark, target, stop = num(u.last_mark), num(u.target_net), num(u.stop_net)
        side = "at or above" if u.net_side == "debit" else "at or below"
        other = "at or below" if u.net_side == "debit" else "at or above"
        rule = {"target": f"the mark {mark} is {side} target_net {target}",
                "stop": f"the mark {mark} is {other} stop_net {stop}",
                "exit_by": f"exit_by {u.exit_by} is reached on {today.isoformat()}",
                "early": f"none of target_net {target}, stop_net {stop} or exit_by {u.exit_by} is reached "
                         f"(mark {mark})"}[kind]
        return {"kind": kind, "rule": rule, "at": _stamp(now), "mark": mark, "target_net": target, "stop_net": stop,
                "exit_by": u.exit_by, "source": source}
    except Exception:
        return None


def _close_checked(a, d, now, cfg, limits, ledger, state):
    r = Reasons()
    info, merr = _market(d, now)
    _market_open(info, merr, now, r)
    u = state.units_by_key().get(a.unit)
    if u is None:
        r.add("not_held", f"{a.unit} is not a unit the pot holds")
        return _refusal(a, ledger, cfg.broker, r, now, unit=a.unit)
    qty = u.qty if a.qty is None else a.qty
    covered = sum(e["qty"] - e["filled"] for e in _order_book(_records(ledger, cfg)).values()
                  if e["intent"] == "close" and e["unit"] == u.key and not e["final"])
    if qty <= 0:
        r.add("qty_invalid", "--qty must be 1 or more contracts")
    elif qty > u.qty:
        r.add("qty_invalid", f"{qty} contracts asked but {u.qty} are held")
    elif qty + covered > u.qty:
        r.add("close_pending", f"a close order for {covered} of the {u.qty} held contracts is not final: refresh, "
                               "or cancel it")
    try:
        limit = Decimal(str(a.limit_net))
        if not limit.is_finite():
            raise ValueError
    except Exception:
        limit = None
        r.add("limit_invalid", f"--limit-net {a.limit_net!r} is not a number")
    if limit is not None:
        if limit <= 0 or limit >= u.width or limit != limit.quantize(Decimal("0.01")):
            r.add("limit_invalid", f"--limit-net {limit} must be above 0 and below the width {u.width}, in whole "
                                   "cents")
    quote_facts, worthless = _close_quotes(d, cfg, u, now)
    if worthless:
        r.add("worthless_unit", WORTHLESS)
    if r:
        return _refusal(a, ledger, cfg.broker, r, now, unit=a.unit, qty=qty)

    try:
        broker = d.make_broker(ledger, limits, cfg, d.stop_path)
    except Exception as e:
        r.add("broker_unavailable", f"the paper broker could not be built ({type(e).__name__})")
        return _refusal(a, ledger, cfg.broker, r, now, unit=a.unit)
    rec = _reconcile(broker, cfg, state, _records(ledger, cfg), now)
    if not rec["agree"]:
        if rec.get("error_type"):
            r.add("account_unreadable", f"the account's `osp-` orders could not be read ({rec['error_type']}); "
                                        "no close without them")
        else:
            r.add("refresh_needed", f"the ledger's held units differ from the account's `osp-` fills "
                                    f"({rec['differences']}): run refresh first")
        return _refusal(a, ledger, cfg.broker, r, now, unit=a.unit, reconcile=rec)

    gs = state.governor_state()
    per_unit = u.max_loss_usd * qty / u.qty
    coid = f"{cfg.prefix}{state.session_date}-{state.orders_today + 1}-{uuid.uuid4().hex[:8]}"
    so = SpreadOrder(
        unit=u.key, underlying=u.underlying, expiry=u.expiry, right=u.right, long_symbol=u.long_symbol,
        short_symbol=u.short_symbol, long_strike=float(u.long_strike), short_strike=float(u.short_strike), qty=qty,
        net_side=u.net_side, limit_net=float(limit), intent="close", coid=coid, max_loss_usd=float(per_unit))
    verdict = governor.check_spread(so.to_governor(), gs, limits)
    if not verdict.allowed:
        r.sized(u.key, "close", qty, float(limit), float(per_unit))
        r.governor(verdict)
        return _refusal(a, ledger, cfg.broker, r, now, unit=a.unit, qty=qty, limit_net=float(limit))
    shown = {"command": "close", "dry": bool(a.dry), "unit": u.key, "client_order_id": coid, "kind": u.net_side,
             "qty": qty, "limit_net": limit, "mark": u.last_mark, "reason": a.reason, "fetched_at": _stamp(now)}
    body = {"broker": cfg.broker, "client_order_id": coid, "intent": "close", "unit": u.key, "qty": qty,
            "limit_net": float(limit), "reason": a.reason, "quotes": quote_facts,
            "pot": {"session_date": state.session_date, "cash": _plain(state.cash), "equity": _plain(state.equity),
                    "orders_today": state.orders_today}}
    why = _close_why(u, now, getattr(a, "source", "session"))
    if why is not None:                                           # spec 42: the field is added, nothing else moves
        body["why"] = why
    if a.dry:
        if not _note(ledger, "dry_run", {**body, "command": "close"}, a.ledger):
            r.add("ledger_write_failed", "the dry_run note could not be written")
            return _refusal(a, ledger, cfg.broker, r, now, unit=a.unit)
        return {**shown, "outcome": "dry_run", "sent": False, "record_written": True, "reasons": [], "codes": []}, 0
    if not _note(ledger, "close_request", body, a.ledger):     # the request first; no record, no order
        r.add("ledger_write_failed", "the close request could not be written to the ledger; no order sent")
        return _refusal(a, ledger, cfg.broker, r, now, unit=a.unit)
    out, code = _send(a, d, cfg, ledger, broker, so, gs, shown, r, now)
    if out.get("outcome") == "filled":
        out["pot"] = _pot_summary(pot.from_ledger(a.ledger, cfg, d.now(), limits=limits), cfg, limits, d.now())
    return out, code


def _close_quotes(d, cfg, u, now):
    """(facts for the record, worthless). Best effort: a close reduces risk, so a missing quote never blocks it. A debit
    unit is worthless when what closing it would bring in is not above 0 (the quotes, else the last mark)."""
    facts = {}
    try:
        got = d.leg_quotes([u.long_symbol, u.short_symbol], now)
        lq, sq = got.get(u.long_symbol), got.get(u.short_symbol)
    except Exception as e:
        lq = sq = None
        facts["error_type"] = type(e).__name__
    worthless = False
    if lq is not None and sq is not None:
        nq = qmod.net_quote(lq, sq, u.width, u.net_side)
        facts.update(net_mid=_plain(nq.net_mid), natural=_plain(nq.natural), mark=_plain(nq.mark))
        if u.net_side == "debit":
            # closing sells the long leg at its bid and buys the short leg back at its ask
            worthless = lq.bid - sq.ask <= 0 and nq.mark <= 0
    elif u.net_side == "debit" and u.last_mark is not None:
        worthless = u.last_mark <= 0
    return facts, worthless


# ---- cancel ----------------------------------------------------------------------------------------------------------------

def _cancel(a, d):
    now = d.now()
    cfg, limits, cfg_err = _load_config(d)
    if cfg is None:
        r = Reasons()
        r.add("config_unreadable", cfg_err)
        ledger = Ledger(a.ledger) if Path(a.ledger).exists() else None
        return _refusal(a, ledger, "alpaca_paper_osp", r, now)
    ledger = Ledger(a.ledger)
    r = Reasons()
    want = a.client_order_id or a.order_id
    try:
        broker = d.make_broker(ledger, limits, cfg, d.stop_path)
    except Exception as e:
        r.add("broker_unavailable", f"the paper broker could not be built ({type(e).__name__})")
        return _refusal(a, ledger, cfg.broker, r, now)
    if a.client_order_id is not None and not a.client_order_id.startswith(cfg.prefix):
        r.add("not_ours", f"{a.client_order_id} does not start with {cfg.prefix}: only this pot's orders are cancelled")
        return _refusal(a, ledger, cfg.broker, r, now)
    try:
        open_orders = broker.open_orders_by_prefix(cfg.prefix, now=now)
    except Exception as e:
        r.add("orders_unreadable", f"the account's open `osp-` orders could not be read ({type(e).__name__}); no cancel")
        return _refusal(a, ledger, cfg.broker, r, now)
    mine = [o for o in open_orders if not o["is_leg"]
            and (o["client_order_id"] == a.client_order_id if a.client_order_id is not None
                 else o["order_id"] == a.order_id)]
    if not mine:
        r.add("not_open", f"no open `{cfg.prefix}` order matches {want}: it is final, unknown, or another pot's")
        return _refusal(a, ledger, cfg.broker, r, now)
    o = mine[0]
    ours = _order_book(_records(ledger, cfg)).get(o["client_order_id"])
    if o["filled_qty"] > 0 or (ours is not None and ours["filled"] > 0):
        r.add("partly_filled", f"{o['client_order_id']} has filled {o['filled_qty']:g} contracts: only an unfilled "
                               "order is cancelled")
        return _refusal(a, ledger, cfg.broker, r, now)
    res = broker.cancel_order_by_id(o["order_id"], prefix=cfg.prefix)
    out = {"command": "cancel", "client_order_id": o["client_order_id"], "order_id": o["order_id"],
           "fetched_at": _stamp(now)}
    if not res.ok:
        return {**out, "outcome": "cancel_failed", "sent": True, "reasons": list(res.reasons),
                "codes": ["cancel_failed"]}, 1
    conf = broker.confirm_cancel(o["order_id"], tries=max(1, min(d.polls, 5)), wait_s=min(d.poll_wait, 1.0),
                                 sleep=d.sleep)
    try:
        broker.refresh_pending(STALE_MINUTES, now=d.now())          # writes the order's final note
    except Exception:
        pass
    if conf.status == "filled" or _dec(conf.filled_qty or 0) > 0:
        return {**out, "outcome": "filled", "sent": True, "order_status": conf.status,
                "note": "the order filled before the cancel took: run refresh"}, 1
    if conf.status in ("canceled", "expired"):
        return {**out, "outcome": "cancelled", "sent": True, "order_status": conf.status}, 0
    return {**out, "outcome": "cancel_unconfirmed", "sent": True, "order_status": conf.status or None,
            "note": "the cancel was accepted but the order does not read back canceled: run refresh"}, 1


# ---- refresh ---------------------------------------------------------------------------------------------------------------

def _refresh(a, d):
    now = d.now()
    cfg, limits, cfg_err = _load_config(d)
    if cfg is None:
        return {"command": "refresh", "outcome": "failed", "error": "config_unreadable", "reason": cfg_err,
                "fetched_at": _stamp(now)}, 1
    ledger = Ledger(a.ledger)
    try:
        _ensure_dir(a.ledger)
        broker = d.make_broker(ledger, limits, cfg, d.stop_path)
        before = sum(1 for _ in ledger)
        fu = broker.refresh_pending(STALE_MINUTES, now=now)     # never cancel_stale: an order lapses at the close
    except Exception as e:
        return {"command": "refresh", "outcome": "failed", "error_type": type(e).__name__,
                "fetched_at": _stamp(now)}, 1
    state = pot.from_ledger(a.ledger, cfg, d.now(), limits=limits)
    marks, rec = None, None
    if state.ok:
        marks = _write_marks(d, cfg, ledger, a.ledger, state, d.now())
        state = pot.from_ledger(a.ledger, cfg, d.now(), limits=limits)
        rec = _reconcile(broker, cfg, state, _records(ledger, cfg), d.now())
    _write_latch_notes(ledger, state, a.ledger)
    final = pot.from_ledger(a.ledger, cfg, d.now(), limits=limits)
    new = [x for x in ledger if x["seq"] > before]
    fills = [{"seq": x["seq"], "client_order_id": x["payload"].get("client_order_id"),
              "unit": x["payload"].get("unit"), "intent": x["payload"].get("intent"),
              "qty": x["payload"].get("qty"), "net_price": x["payload"].get("net_price")}
             for x in new if x["kind"] == "fill"]
    brief = [{"seq": x["seq"], "kind": x["kind"], "msg": x["payload"].get("msg"),
              "client_order_id": x["payload"].get("client_order_id")} for x in new]
    out = {"command": "refresh", "outcome": "refreshed", "updated": list(fu.updated), "still_open": list(fu.still_open),
           "stale": list(fu.stale), "errors": [{"client_order_id": c, "error_type": t} for c, t in fu.errors],
           "warnings": [{"client_order_id": c, "what": w} for c, w in fu.warnings], "fills": fills,
           "marks": marks, "reconcile": rec, "new_records": brief,
           "pot": _pot_summary(final, cfg, limits, d.now()), "fetched_at": _stamp(now)}
    loud = []
    if fu.warnings:
        loud.append("A SPREAD ORDER'S LEGS CANNOT BE RECORDED (uneven or missing): its fills are not booked. "
                    "Look at the order at Alpaca before anything else is sent.")
    if rec is not None and not rec["agree"]:
        loud.append("THE LEDGER AND THE ACCOUNT DISAGREE on the held units "
                    + (f"({rec.get('error_type')})" if rec.get("error_type") else str(rec["differences"]))
                    + ": do not close or open until they agree.")
    if loud:
        out["loud"] = " | ".join(loud)
    return out, 1 if loud or not final.ok else 0


# ---- hold add --------------------------------------------------------------------------------------------------------------

HOLD_MSG = "agent_hold"


def _hold_refusal(r, now, unit):
    """A refused hold writes nothing (spec 42): the ledger cannot fill with them. Only the answer is printed."""
    return {"command": "hold", "outcome": "refused", "sent": False, "written": False, "record_written": False,
            "unit": unit, "reasons": r.messages, "codes": r.codes, "fetched_at": _stamp(now)}, 1


def _hold_add(a, d):
    """Write one agent_hold note for a unit the pot holds, on a cap. No broker, no request, no order."""
    now = d.now()
    r = Reasons()
    cfg, limits, cfg_err = _load_config(d)
    if cfg is None:
        r.add("config_unreadable", cfg_err)
        return _hold_refusal(r, now, a.unit)
    state = pot.from_ledger(a.ledger, cfg, now, limits=limits)
    if not state.ok:
        r.add("ledger_unreadable", f"the pot's ledger cannot be read or verified ({state.reason}); no hold note")
        return _hold_refusal(r, now, a.unit)
    ledger = Ledger(a.ledger)
    inputs = [{"kind": k, "ref": ref, "time": t} for k, ref, t in a.input]
    try:
        dec.parse_hold({"unit": a.unit, "reason": a.reason, "inputs": inputs, "written_at": _stamp(now)}, now)
    except dec.DecisionError as e:
        for p in e.problems:
            r.add("decision_invalid", p)
    info, merr = _market(d, now)
    if _market_open(info, merr, now, r) and now.astimezone(NY).time() >= cfg.guard_from:
        r.add("guard_hold", f"from {cfg.guard_from:%H:%M} New York time the close guard holds the ledger: "
                            "no hold note")
    u = state.units_by_key().get(a.unit)
    if u is None:
        r.add("not_held", f"{a.unit} is not a unit the pot holds: nothing to hold")
    notes = [rec for rec in _records(ledger, cfg) if rec["kind"] == "note" and rec["payload"].get("msg") == HOLD_MSG]
    used = sum(1 for rec in notes
               if datetime.fromisoformat(rec["ts_utc"]).astimezone(NY).date().isoformat() == state.session_date)
    if used >= cfg.hold_notes_per_session:
        r.add("hold_cap", f"{used} hold notes are written today; the session may write {cfg.hold_notes_per_session}")
    last = None
    for rec in notes:
        p = rec["payload"]
        if p.get("unit") == a.unit and isinstance(p.get("at"), str):
            try:
                t = datetime.fromisoformat(p["at"].replace("Z", "+00:00"))
            except ValueError:
                continue
            last = t if last is None or t > last else last
    if last is not None and now - last < timedelta(minutes=cfg.hold_gap_minutes):
        r.add("hold_gap", f"the last hold note for {a.unit} is {int((now - last).total_seconds() // 60)} minutes "
                          f"old; the gap is {cfg.hold_gap_minutes} minutes")
    if r:
        return _hold_refusal(r, now, a.unit)
    payload = {"msg": HOLD_MSG, "source": SOURCE, "broker": cfg.broker, "unit": a.unit, "qty_held": u.qty,
               "reason": a.reason, "inputs": inputs, "at": _stamp(now)}
    if not _write(ledger, "note", payload, a.ledger):
        r.add("ledger_write_failed", "the hold note could not be written to the ledger")
        return _hold_refusal(r, now, a.unit)
    return {"command": "hold", "outcome": "recorded", "sent": False, "written": True, "unit": a.unit,
            "qty_held": u.qty, "holds_today": used + 1, "holds_left": cfg.hold_notes_per_session - used - 1,
            "at": payload["at"], "reasons": [], "codes": [], "fetched_at": _stamp(now)}, 0

# ---- candidates add --------------------------------------------------------------------------------------------------------

def _candidates_add(a, d):
    """Append one checked candidate record. Touches no broker, key, ledger, config, pot or limit."""
    now = d.now()
    seen = a.seen_utc if a.seen_utc is not None else _stamp(now)
    candidate = {"symbol": a.symbol, "seen_utc": seen, "scan_rank": a.scan_rank, "outcome": a.outcome,
                 "reason": a.reason, "refusal_code": a.refusal_code}
    fail = {"command": "candidates", "outcome": "invalid", "error": "candidate_invalid", "written": False,
            "fetched_at": _stamp(now)}
    try:
        lines = scandidates.build(candidate)
        seen_at = datetime.strptime(lines[0]["record"]["seen_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
        date = _ny_date(seen_at).isoformat()
    except (analytics_shapes.ShapeError, ValueError) as e:
        return {**fail, "reasons": [str(e)]}, 1
    try:
        path = scandidates.append(lines, d.candidates_dir or scandidates.CANDIDATES_DIR, date)
    except OSError as e:
        return {**fail, "error": "write_failed", "error_type": type(e).__name__}, 1
    try:
        shown = str(path.relative_to(ROOT))
    except ValueError:
        shown = path.name
    return {"command": "candidates", "outcome": "recorded", "written": True, "file": shown, "lines": len(lines),
            "symbol": a.symbol, "fetched_at": _stamp(now)}, 0


# ---- departures add --------------------------------------------------------------------------------------------------------

def _departures_add(a, d):
    """Append one departure record to the New York day's file. Touches no broker, key, ledger, config, pot or limit, and
    is never a reason to hold an order up. Logging a departure is not permission for it."""
    now = d.now()
    fail = {"command": "departures", "outcome": "invalid", "error": "departure_invalid", "written": False,
            "fetched_at": _stamp(now)}
    try:
        record = sdepartures.build(_stamp(now), a.step, a.did, a.why)
    except sdepartures.DepartureError as e:
        return {**fail, "reasons": [str(e)]}, 1
    try:
        path = sdepartures.append(record, d.departures_dir or sdepartures.DEPARTURES_DIR, _ny_date(now).isoformat())
    except OSError as e:
        return {**fail, "error": "write_failed", "error_type": type(e).__name__}, 1
    try:
        shown = str(path.relative_to(ROOT))
    except ValueError:
        shown = path.name
    return {"command": "departures", "outcome": "recorded", "written": True, "file": shown, "lines": 1,
            "step": a.step, "fetched_at": _stamp(now)}, 0


# ---- main ------------------------------------------------------------------------------------------------------------------

@calllog.logged("spread_order", subcommands=("status", "open", "close", "cancel", "refresh", "candidates", "hold", "departures"))
def main(argv=None, env=None, out=None, deps=None):
    out = sys.stdout if out is None else out
    try:
        a = _parser().parse_args(argv)
        env = os.environ if env is None else env
        d = _fill_deps(deps or Deps(), env)
        handler = {"open": _open, "status": _status, "close": _close, "cancel": _cancel,
                   "refresh": _refresh, "hold": _hold_add, "candidates": _candidates_add,
                   "departures": _departures_add}[a.command]
        result, code = handler(a, d)
    except UsageError as e:
        result, code = {"error": str(e)}, 2
    except Exception as e:     # a client's message may echo request details: the type only
        result, code = {"error": "unexpected error", "error_type": type(e).__name__}, 2
    print(json.dumps(result, allow_nan=False, default=str), file=out)
    return code


if __name__ == "__main__":
    sys.exit(main())
