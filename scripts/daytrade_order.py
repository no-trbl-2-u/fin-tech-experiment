"""The ONE way a day-trading paper order is sent (spec 35, chunk 35.5, A6 to A8; ADR-0049, ADR-0013).

  python3 scripts/daytrade_order.py [--ledger PATH] status
  python3 scripts/daytrade_order.py [--ledger PATH] buy --decision decision.json [--dry]
  python3 scripts/daytrade_order.py [--ledger PATH] refresh
  python3 scripts/daytrade_order.py [--ledger PATH] sell --symbol SYMBOL --reason TEXT [--cash-for SYMBOL|"none yet"]
        --input KIND REF TIME [--input KIND REF TIME ...] [--qty N]
  python3 scripts/daytrade_order.py [--ledger PATH] hold add --symbol SYMBOL --reason TEXT
        --input KIND REF TIME [--input KIND REF TIME ...]
  python3 scripts/daytrade_order.py candidates add --symbol SYMBOL --outcome taken|skipped|refused
        [--reason CODE] [--refusal-code CODE] [--scan-rank N] [--seen-utc TIME]
        [--helper-verdict go|no_go|unclear --helper-model MODEL --helper-seconds N [--helper-reread-agreed yes|no]]
  python3 scripts/daytrade_order.py departures add --step STEP --did WHAT --why REASON

Plain code outside the AI. It sizes the order from the stop, runs the pot's limits and the governor, writes the
decision record and sends one bracket (entry, stop, target) to the Alpaca PAPER endpoint, and it fails closed:
anything it cannot read or check is a refusal. Long only, whole shares. The AI session is told to place an order
by no other means.

  status   the pot's state as JSON (cash, equity, positions, trades left, latches, the entry window, the market
           clock), so the session can look before it decides. Writes nothing.
  buy      refuses, sends nothing, writes a `refusal` record, prints the reasons and exits 1 when: the decision
           record is missing or invalid; the market is closed or it is outside the entry window; the day's trades
           are taken; the stop is at or above the entry or the target at or below it; the quote is stale, crossed
           or has moved away from the decision; the sized quantity is zero; the position would pass the cap; the
           pot's cash is short; a latch is set; the governor refuses; the config, limits or ledger cannot be read.
           Otherwise: the decision record goes into the ledger FIRST (kind `decision`, carrying the client order id
           `dt-<date>-<n>-<uuid>` and the whole decision), then submit_bracket judges the POT's state (not the
           account's) and sends. A failure to write the decision stops the order. --dry does all of it but the
           send: it writes a `dry_run` note, no order record, so it counts as no trade.
  refresh  asks Alpaca about the orders still open in the ledger and writes their fills (the entry, and the stop or
           target leg when one fills); prints what changed. Run it before `buy` and after a position may have
           exited.

  sell     (ADR-0062) the ONE way the session sells: the whole of a position the pot holds, on its own judgment, to
           free cash. `--reason` (the session's own words) and at least one `--input` (what it read) are mandatory;
           `--cash-for` names the trade the cash is for (default "none yet"). `--qty` is optional and refused unless
           it is the whole position. Refuses, sends and cancels nothing, writes a `refusal` record, prints the reasons
           and exits 1 when: the record is invalid; the market is closed; it is before the entry time or inside the
           flatten's hold (from the flat-by time, when the flatten job writes the ledger); a latch is set (halt, daily
           loss stop or de-risk); the STOP flag is set; the pot holds no such position, or not a whole number of
           shares, or `--qty` is not all of it; the ledger and the broker do not show the same quantity (run
           refresh); a dt- order of the symbol other than its two bracket legs is still open; the quote is missing,
           stale or crossed; the position has no stop to measure R against; the governor refuses; the config, limits
           or ledger cannot be read. Otherwise, in this order: the decision record goes into the ledger FIRST (kind
           `decision`, action `sell`: the position's result so far in dollars and in R from the bid, the trade the cash
           is for, the inputs, the client order id `dt-<date>-s-<n>-<uuid>`); the position's open bracket legs are
           cancelled (the target first, the stop last; a leg the broker has already closed counts as cancelled; ANY
           other failure sends NO sell); the cancels are waited for; one market sell of the whole position is sent
           (the pot's `dt-` positions only, never more than the smaller of what the ledger and the broker show); it
           is followed to a final state and its fills are recorded. If the legs are gone and the sell then fails, is
           refused, fills in part or does not fill in time, the position is left WITHOUT A STOP: outcome
           `unprotected`, code `position_unprotected` (with the cause), exit 1, `unprotected: true`, a `warning`, and a
           `sell_unprotected` note in the ledger. Nothing here can re-place a stop, so the flatten (flat-by time)
           sells what is left, or `sell` is run again for what is left.
  hold add  (spec 42, A9) writes ONE ledger `note` with msg `agent_hold` (source, symbol, qty_held, reason, inputs, at):
           the session looked at a position the pot holds and chose to keep it. Nothing else: no broker is built, no
           request is sent, no order is changed, and the stop is untouched. It refuses (exit 1, outcome refused, and
           NOTHING is written, not even a refusal record) when the config or the pot's ledger cannot be read, the
           market is closed, from the flat-by time on (the flatten holds the ledger), when the pot does not hold the
           symbol, the reason or an input is not valid (as `sell` checks them), the last hold for the symbol is
           younger than `hold_gap_minutes`, or the session day has `hold_notes_per_session` holds already (both
           keys of config/daytrade.yaml). A refusal or failure of it never stops or delays an order.

  candidates add  appends one checked candidate record (and the helper's answer when the helper options are given) to
           results/daytrade/candidates/<DATE>.jsonl, the track's own results folder (spec 40, A7). A pure local file
           append: it builds no broker, reads no key, never opens the ledger or the config, and cannot change what `buy`,
           `status` or `refresh` do. A bad record (an unknown reason code, a missing refusal code, a field outside the
           shape) is refused with a JSON error, exit 1, and nothing is written.

  departures add  appends one line (time, step, what was done instead, why) to results/daytrade/departures/<DATE>.jsonl
           whenever the session departs from a step of the skill (ADR-0062 item 6). A pure local file append like
           `candidates add`: no broker, no key, no ledger, no config, and it never holds an order up. An empty field is
           refused with a JSON error, exit 1, and nothing is written. Logging a departure is not permission for it.

Exit codes: 0 an order was sent, a dry run completed, or a read command worked; 1 a refusal or a failure that sent
nothing (or may have sent: see `send_failed`); 2 a usage error or an unexpected error.
Output is one JSON object on stdout. A client exception is named by its type only; keys are never read here, put
in a record or printed. There is no option for an account, an endpoint or real-money trading: the broker is built with
paper=True, and the ledger path is the one argument. The default ledger is git-ignored; it travels on its own
branch, `daytrade-ledger`, moved by a later chunk.
"""
import argparse
import json
import os
import sys
import time as _time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import governor  # noqa: E402
from engine import analytics_shapes  # noqa: E402
from engine.alpaca_adapter import (ALREADY_CLOSED, DEFAULT_STOP_PATH, UNKNOWN, AlpacaPaperBroker,  # noqa: E402
                                   BracketOrder)
from engine.broker import Fill, Pending, Rejection  # noqa: E402
from engine.daytrade import config as dtconfig  # noqa: E402
from engine.daytrade.calllog import logged  # noqa: E402
from engine.daytrade import candidates as dtcandidates  # noqa: E402
from engine.daytrade import departures as dtdepartures  # noqa: E402
from engine.daytrade import decision as dec  # noqa: E402
from engine.daytrade import pot  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.stop import is_stopped  # noqa: E402
import daytrade_flatten as flatten  # noqa: E402   (sell reuses its ownership check and its wait-for-cancels loop)

UTC = timezone.utc
NY = ZoneInfo("America/New_York")
DEFAULT_LEDGER = ROOT / "data" / "daytrade" / "ledger.jsonl"      # data/daytrade/ is git-ignored
SOURCE = "daytrade_order"
ASK_TOLERANCE_OF_RISK = Decimal("0.10")    # D?daytrade-ask-tolerance: the ask may sit this share of the risk above the entry
MIN_TOLERANCE = Decimal("0.01")
QUOTE_MAX_AGE_SECONDS = 60                 # the same line engine.daytrade.data draws for a stale quote
STALE_MINUTES = 30                         # refresh reports an order open this long as stale (it never cancels)
SELL_SETTLE_TRIES = 8                      # sell: looks for the cancelled legs to be gone, and for the sell to end ...
SELL_SETTLE_SECONDS = 2.0                  # ... this far apart (16 s at most each); the flatten's own numbers
EPS = 1e-9


class UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(f"usage: {message}")


def _parser():
    ap = _Parser(prog="daytrade_order.py", description=__doc__.split("\n")[0])
    ap.add_argument("--ledger", default=str(DEFAULT_LEDGER), help="the pot's ledger file")
    sub = ap.add_subparsers(dest="command", required=True, parser_class=_Parser)
    sub.add_parser("status")
    b = sub.add_parser("buy")
    b.add_argument("--decision", required=True, help="the decision record: a JSON file")
    b.add_argument("--dry", action="store_true", help="do everything but send; write a dry_run note")
    sub.add_parser("refresh")
    sl = sub.add_parser("sell")
    sl.add_argument("--symbol", required=True, help="the pot's position to sell, whole")
    sl.add_argument("--reason", required=True, help="why, in the session's own words (ADR-0062 item 2)")
    sl.add_argument("--cash-for", default=dec.NONE_YET, help='the symbol of the trade the cash is for, or "none yet"')
    sl.add_argument("--input", action="append", nargs=3, metavar=("KIND", "REF", "TIME"), default=[],
                    help="what the session read: kind (bars, quote, news, filing, scan, clock), ref, ISO time; repeat")
    sl.add_argument("--qty", default=None, help="optional; refused unless it is the whole position")
    h = sub.add_parser("hold")
    hsub = h.add_subparsers(dest="hold_command", required=True, parser_class=_Parser)
    ha = hsub.add_parser("add")
    ha.add_argument("--symbol", required=True, help="the pot's position the session chose to keep")
    ha.add_argument("--reason", required=True, help="why, in the session's own words")
    ha.add_argument("--input", action="append", nargs=3, metavar=("KIND", "REF", "TIME"), default=[],
                    help="what the session read: kind (bars, quote, news, filing, scan, clock), ref, ISO time; repeat")
    c = sub.add_parser("candidates")
    csub = c.add_subparsers(dest="candidates_command", required=True, parser_class=_Parser)
    ca = csub.add_parser("add")
    ca.add_argument("--symbol", required=True)
    ca.add_argument("--outcome", required=True, help="taken, skipped or refused")
    ca.add_argument("--reason", default=None, help="skipped only: a reason code from the closed list")
    ca.add_argument("--refusal-code", default=None, help="refused only: the order script's code")
    ca.add_argument("--scan-rank", type=int, default=None)
    ca.add_argument("--seen-utc", default=None, help="UTC time like 2026-12-11T14:45:00Z; default now")
    ca.add_argument("--helper-verdict", default=None, help="go, no_go or unclear")
    ca.add_argument("--helper-model", default=None)
    ca.add_argument("--helper-seconds", type=float, default=None)
    ca.add_argument("--helper-reread-agreed", choices=("yes", "no"), default=None)
    dp = sub.add_parser("departures")
    dsub = dp.add_subparsers(dest="departures_command", required=True, parser_class=_Parser)
    da = dsub.add_parser("add")
    da.add_argument("--step", required=True, help="the skill step departed from")
    da.add_argument("--did", required=True, help="what was done instead")
    da.add_argument("--why", required=True, help="the reason")
    return ap


# ---- what is injected in tests, and what is real ---------------------------------------------------------------------

def default_broker(ledger, limits, cfg, stop_path):
    """The paper broker for the pot: paper=True always, the config's broker name in every record. Keys come from
    the environment inside the adapter, which refuses without a pair and never stores or prints them."""
    return AlpacaPaperBroker(ledger, limits, cfg.pot_usd, paper=True, stop_path=stop_path, broker_name=cfg.broker)


@dataclass
class Deps:
    now: object = None            # () -> aware datetime
    clock: object = None          # () -> engine.daytrade.data.clock's dict
    quote: object = None          # (symbol) -> engine.daytrade.data.quote's dict
    make_broker: object = None    # (ledger, limits, cfg, stop_path) -> a broker
    config_path: object = dtconfig.CONFIG_PATH
    limits_path: object = dtconfig.LIMITS_PATH
    stop_path: object = DEFAULT_STOP_PATH
    candidates_dir: object = None     # where `candidates add` writes; default engine.daytrade.candidates.CANDIDATES_DIR
    departures_dir: object = None     # where `departures add` writes; default engine.daytrade.departures.DEPARTURES_DIR


def _fill_deps(d, env):
    """Real defaults for what a caller did not inject. The data context (alpaca-py) is built only when asked for."""
    holder = {}

    def ctx():
        if "ctx" not in holder:
            from engine.daytrade import data
            holder["ctx"] = data.build_context(env)
        return holder["ctx"]

    def real_clock():
        from engine.daytrade import data
        return data.clock(ctx())

    def real_quote(symbol):
        from engine.daytrade import data
        return data.quote(ctx(), symbol)
    return Deps(now=d.now or (lambda: datetime.now(UTC)), clock=d.clock or real_clock, quote=d.quote or real_quote,
                make_broker=d.make_broker or default_broker, config_path=d.config_path, limits_path=d.limits_path,
                stop_path=d.stop_path, candidates_dir=d.candidates_dir, departures_dir=d.departures_dir)


# ---- small helpers -----------------------------------------------------------------------------------------------------

def _stamp(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _f(x):
    return None if x is None else float(x)


def _finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and abs(x) != float("inf")


def _ensure_dir(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)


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

    def sized(self, symbol, side, qty, est_price):
        """Say what order the numeric checks were about. The notional is qty x est_price."""
        self.order_size = {"symbol": symbol, "side": side, "qty": qty, "est_price": est_price,
                           "notional_usd": None if est_price is None else float(Decimal(repr(qty)) * Decimal(repr(est_price)))}

    def governor(self, verdict):
        """The governor's reasons, each with its own facts, and the governor's facts beside them."""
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


def _refusal(a, ledger, broker, reasons, now, decision=None, err=None, **extra):
    """Write the refusal record (best effort) and return (result, 1). Sends nothing."""
    payload = {"source": SOURCE, "broker": broker, "command": a.command, "dry": bool(getattr(a, "dry", False)),
               "reasons": reasons.messages, "codes": reasons.codes,
               "decision": decision.record() if decision is not None else (getattr(err, "obj", None))}
    if decision is None and getattr(err, "text", None) is not None:
        payload["decision_text"] = err.text
    if reasons.facts:                       # spec 42: only a refusal over a number carries facts and the order's size
        payload["facts"] = list(reasons.facts)
        payload["order_size"] = reasons.order_size
    written = _write(ledger, "refusal", payload, a.ledger) if ledger is not None else False
    res = {"command": a.command, "dry": payload["dry"], "outcome": "refused", "sent": False,
           "reasons": reasons.messages, "codes": reasons.codes, "record_written": written,
           "fetched_at": _stamp(now), **extra}
    return res, 1


def _pot_summary(s):
    return {"ok": s.ok, "reason": s.reason, "as_of": _stamp(s.as_of), "session_date": s.session_date,
            "broker": s.broker, "pot_usd": s.pot_usd, "cash": s.cash, "equity": s.equity,
            "equity_basis": s.equity_basis,
            "positions": [{"symbol": p.symbol, "qty": p.qty, "avg_entry": p.avg_entry, "stop": p.stop,
                           "target": p.target} for p in s.positions],
            "realized_today": s.realized_today, "realized_total": s.realized_total, "unrealized": s.unrealized,
            "trades_today": s.trades_today, "trades_remaining": s.trades_remaining, "orders_today": s.orders_today,
            "loss_today_usd": s.loss_today_usd, "daily_loss_limit_usd": s.daily_loss_limit_usd,
            "peak_equity": s.peak_equity, "drawdown_pct": s.drawdown_pct,
            "latches": {"halt": s.halt_latched, "daily_loss_stop": s.daily_loss_stop, "derisk": s.derisk},
            "entries_blocked": s.entries_blocked, "block_reasons": list(s.block_reasons),
            "effective_max_position_usd": s.effective_max_position_usd, "effective_risk_usd": s.effective_risk_usd,
            "latch_note_pending": bool(s.latch_notes()), "warnings": list(s.warnings)}


def _write_latch_notes(ledger, state, ledger_path):
    """Put a latch the pot has tripped into the ledger (engine.safety's own note shape)."""
    if state is None or not state.ok:
        return
    for kind, payload in state.latch_notes():
        _write(ledger, kind, payload, ledger_path)


def _load_config(d):
    try:
        cfg = dtconfig.load(d.config_path, d.limits_path)
        limits = governor.load_limits(d.limits_path)
        # ADR-0053: the day-trading pot's position cap is its own (config/daytrade.yaml: max_position_usd as a share
        # of pot_usd), not the daily track's max_position_pct. config/limits.yaml is not edited; every other limit
        # of it (risk a trade, the daily loss stop, orders a day, the drawdown stops) is used as it stands.
        limits = {**limits, "max_position_pct": cfg.max_position_usd / cfg.pot_usd * 100}
    except (dtconfig.DayTradeConfigError, governor.LimitsError, OSError) as e:
        return None, None, f"{type(e).__name__}: {e}"[:300]
    return cfg, limits, None


def _market(d, now):
    """(info or None, error type or None): the market clock, as engine.daytrade.data.clock gives it."""
    try:
        info = d.clock()
        if not isinstance(info, dict):
            raise TypeError("clock")
        return info, None
    except Exception as e:     # a client's message may echo request details: the type only
        return None, type(e).__name__


def _close_of(info):
    c = info.get("close")
    if c == "16:00":
        return dtconfig.REGULAR_CLOSE
    if c == "13:00":
        return dtconfig.EARLY_CLOSE
    return None


# ---- status ----------------------------------------------------------------------------------------------------------------

def _status(a, d):
    now = d.now()
    cfg, _limits, err = _load_config(d)
    if cfg is None:
        return {"command": "status", "ok": False, "entries_blocked": True, "error": "config_unreadable",
                "reason": err, "fetched_at": _stamp(now)}, 1
    state = pot.from_ledger(a.ledger, cfg, now)
    out = _pot_summary(state)
    out.update(command="status", max_trades_per_day=cfg.max_trades_per_day, fetched_at=_stamp(now))
    info, err_type = _market(d, now)
    out["market"] = {"error_type": err_type} if info is None else {
        k: info.get(k) for k in ("is_open", "market_day", "date", "open", "close", "early_close", "now_ny")}
    out["entry_window"] = None
    close = _close_of(info) if info is not None else None
    if close is not None:
        first, last = cfg.entry_window(close)
        t = now.astimezone(NY).time()
        out["entry_window"] = {"first": f"{first:%H:%M}", "last": f"{last:%H:%M}",
                               "flat_by": f"{cfg.flat_by_for(close):%H:%M}", "close": f"{close:%H:%M}",
                               "early_close": close == dtconfig.EARLY_CLOSE,
                               "open_now": bool(info.get("is_open") and info.get("market_day")
                                                and info.get("date") == now.astimezone(NY).date().isoformat()
                                                and first <= t < last)}
    return out, 0 if state.ok else 1


# ---- buy -------------------------------------------------------------------------------------------------------------------

def _check_market(info, err_type, now, cfg, reasons):
    """The market is open today and `now` is inside the entry window of today's close."""
    if info is None:
        reasons.add("market_closed", f"the market clock could not be read ({err_type}); no order without it")
        return
    ny = now.astimezone(NY)
    if info.get("date") != ny.date().isoformat():
        reasons.add("market_closed", "the market clock answered for another day")
        return
    if not info.get("market_day") or not info.get("is_open"):
        reasons.add("market_closed", "the market is closed")
        return
    close = _close_of(info)
    if close is None:
        reasons.add("market_closed", f"today's close is {info.get('close')!r}, not 16:00 or 13:00")
        return
    first, last = cfg.entry_window(close)
    if not first <= ny.time() < last:
        reasons.add("outside_entry_window",
                    f"it is {ny:%H:%M:%S} New York time; entries run from {first:%H:%M} until {last:%H:%M} "
                    f"(flat by {cfg.flat_by_for(close):%H:%M})")


def _check_pot(state, cfg, reasons):
    if "max_trades_per_day" in state.block_reasons:
        reasons.add("max_trades", f"{state.trades_today} of {cfg.max_trades_per_day} trades are taken today")
    if state.halt_latched:
        reasons.add("latch", "the drawdown halt is latched: no new entry until the owner clears it")
    if state.daily_loss_stop:
        reasons.add("latch", f"daily_loss_stop: today's loss of ${state.loss_today_usd:.2f} is at the limit "
                             f"(${state.daily_loss_limit_usd:.2f}); no new entry today")


def _check_quote(q, dd, reasons):
    """Refuse a quote that is missing, stale, crossed, or has moved away from the decision. Returns the ask as a
    Decimal when it is usable, else None."""
    bid, ask = q.get("bid"), q.get("ask")
    if not (_finite(bid) and _finite(ask)) or bid <= 0 or ask <= 0:
        reasons.add("quote_unavailable", "the quote has no usable bid and ask")
        return None
    if q.get("crossed") or ask < bid:
        reasons.add("quote_crossed", f"the book is crossed (bid {bid}, ask {ask})")
        return None
    age = q.get("quote_age_seconds")
    if q.get("stale") or not _finite(age) or age > QUOTE_MAX_AGE_SECONDS:
        reasons.add("quote_stale", f"the quote is {age} s old (the limit is {QUOTE_MAX_AGE_SECONDS} s)")
        return None
    bid_d, ask_d = Decimal(repr(float(bid))), Decimal(repr(float(ask)))
    tol = max(MIN_TOLERANCE, (dd.entry - dd.stop) * ASK_TOLERANCE_OF_RISK)
    if ask_d > dd.entry + tol:
        reasons.add("price_moved", f"the ask {ask_d} is more than {tol} above the decision's entry {dd.entry}")
    if ask_d >= dd.target:
        reasons.add("price_moved", f"the ask {ask_d} is at or above the target {dd.target}")
    if bid_d <= dd.stop:
        reasons.add("price_moved", f"the bid {bid_d} is at or below the stop {dd.stop}")
    return ask_d


def _decision_code(err):
    return "bad_levels" if any(p.startswith("levels:") for p in err.problems) else "decision_invalid"


def _fit_one_share(basis, stop, risk_usd):
    """(lowest stop, highest entry) in whole cents that allow one share at this risk: the stop no further below
    the basis than the risk, or the basis no higher above the stop than the risk. Rounded the safe way."""
    cent = Decimal("0.01")
    return ((basis - risk_usd).quantize(cent, rounding="ROUND_CEILING"),
            (stop + risk_usd).quantize(cent, rounding="ROUND_FLOOR"))


def _size_facts(sz, dd, gs, held, limits, cfg):
    """The three sizing codes as facts (spec 42): each limit is read from the limits or the config handed to the
    sizer, each measured value is what one more share would have taken."""
    risk_key = "risk_per_trade_pct"
    risk_limit = limits[risk_key] if risk_key in limits else cfg.risk_per_trade_pct
    return {
        "zero_qty": {"code": "zero_qty", "rule": "one share's distance from the stop within the dollars allowed at risk",
                     "limit_key": risk_key, "limit": risk_limit, "cap": float(sz.risk_usd),
                     "measured": float(sz.basis - dd.stop), "unit": "usd"},
        "position_cap": {"code": "position_cap", "rule": "one more share within the pot's position cap",
                         "limit_key": "max_position_pct", "limit": limits["max_position_pct"],
                         "cap": float(sz.cap_usd), "measured": float((Decimal(repr(float(held))) + 1) * sz.basis),
                         "unit": "usd"},
        "cash_short": {"code": "cash_short", "rule": "one share within the pot's cash", "limit_key": None,
                       "limit": None, "cap": float(gs["cash"]), "measured": float(sz.basis), "unit": "usd"}}


def _buy(a, d):
    now = d.now()
    cfg, limits, cfg_err = _load_config(d)
    if cfg is None:
        r = Reasons()
        r.add("config_unreadable", cfg_err)
        ledger = Ledger(a.ledger) if Path(a.ledger).exists() else None
        return _refusal(a, ledger, dtconfig.FIXED["broker"], r, now)
    ledger = Ledger(a.ledger)
    state = pot.from_ledger(a.ledger, cfg, now)
    if not state.ok:
        r = Reasons()
        r.add("ledger_unreadable", f"the pot's ledger cannot be read or verified ({state.reason}); no order")
        return _refusal(a, ledger, cfg.broker, r, now)
    try:
        return _buy_checked(a, d, now, cfg, limits, ledger, state)
    finally:
        _write_latch_notes(ledger, state, a.ledger)


def _buy_checked(a, d, now, cfg, limits, ledger, state):
    r = Reasons()
    dd, derr = None, None
    try:
        dd = dec.load(a.decision, now)
    except dec.DecisionMissing as e:
        derr = e
        r.add("decision_missing", "there is no decision record at that path: write it first")
    except dec.DecisionError as e:
        derr = e
        for p in e.problems:
            r.add(_decision_code(e) if p.startswith("levels:") else "decision_invalid", p)
    info, err_type = _market(d, now)
    _check_market(info, err_type, now, cfg, r)
    _check_pot(state, cfg, r)
    if r:
        return _refusal(a, ledger, cfg.broker, r, now, decision=dd, err=derr)

    try:
        q = d.quote(dd.symbol)
        if not isinstance(q, dict):
            raise TypeError("quote")
    except Exception as e:
        r.add("quote_unavailable", f"no quote for {dd.symbol} ({type(e).__name__}); no order without one")
        return _refusal(a, ledger, cfg.broker, r, now, decision=dd)
    ask = _check_quote(q, dd, r)
    if r:
        return _refusal(a, ledger, cfg.broker, r, now, decision=dd)

    gs = state.governor_state()
    held = float(gs["positions"].get(dd.symbol, 0.0))
    sz = dec.size_order(entry=dd.entry, stop=dd.stop, ask=ask, equity=gs["equity"], cash=gs["cash"],
                        effective_risk_usd=state.effective_risk_usd,
                        effective_max_position_usd=state.effective_max_position_usd, held_qty=held,
                        derisk=state.derisk, cfg=cfg, limits=limits)
    sized = {"qty": sz.qty, "basis": float(sz.basis), "risk_usd": float(sz.risk_usd), "cap_usd": float(sz.cap_usd),
             "risk_qty": sz.risk_qty, "cap_qty": sz.cap_qty, "cash_qty": sz.cash_qty,
             "float_backoff": sz.float_backoff, "notional_usd": float(sz.notional)}
    lo_stop, hi_basis = _fit_one_share(sz.basis, dd.stop, sz.risk_usd)
    say = {"zero_qty": f"${sz.risk_usd:.2f} at risk allows no whole share at ${sz.basis - dd.stop} from the stop; "
                       f"one share fits with a stop distance of at most ${sz.risk_usd:.2f} "
                       f"(a stop of ${lo_stop} or higher at ${sz.basis}) or an entry of at most ${hi_basis} "
                       f"(at the stop ${dd.stop}), at the pot's risk right now",
           "position_cap": f"no room for a share under the ${sz.cap_usd:.2f} position cap "
                           f"({held:g} already held in {dd.symbol})",
           "cash_short": f"the pot's cash (${gs['cash']:.2f}) buys no share at ${sz.basis}"}
    r.sized(dd.symbol, "buy", sz.qty, float(dd.entry))
    size_facts = _size_facts(sz, dd, gs, held, limits, cfg)
    for code in sz.reasons:
        r.add(code, say[code], size_facts[code])
    if sz.qty < 1 and not r:
        r.add("zero_qty", "the sized quantity is zero", size_facts["zero_qty"])
    if r:
        return _refusal(a, ledger, cfg.broker, r, now, decision=dd)

    order = {"symbol": dd.symbol, "asset_class": "us_equity", "side": "buy", "qty": sz.qty,
             "est_price": float(dd.entry), "order_type": "market", "stop_price": float(dd.stop)}
    verdict = governor.check(order, gs, limits)
    if not verdict.allowed:
        r.governor(verdict)
        return _refusal(a, ledger, cfg.broker, r, now, decision=dd)

    coid = f"{cfg.client_order_id_prefix}{state.session_date}-{state.trades_today + 1}-{uuid.uuid4()}"
    shown = {"command": "buy", "dry": bool(a.dry), "symbol": dd.symbol, "client_order_id": coid, "qty": sz.qty,
             "entry": float(dd.entry), "stop": float(dd.stop), "target": float(dd.target),
             "basis": float(sz.basis), "risk_usd": float(sz.risk_usd), "notional_usd": float(sz.notional),
             "fetched_at": _stamp(now)}
    body = {"broker": cfg.broker, "client_order_id": coid, "decision": dd.record(), **sized,
            "quote": {k: q.get(k) for k in ("bid", "ask", "quote_time", "quote_age_seconds")},
            "pot": {"session_date": state.session_date, "cash": state.cash, "equity": state.equity,
                    "trades_today": state.trades_today}}

    if a.dry:
        if not _write(ledger, "note", {"msg": "dry_run", **body}, a.ledger):
            r.add("ledger_write_failed", "the dry_run note could not be written")
            return _refusal(a, ledger, cfg.broker, r, now, decision=dd)
        return {**shown, "outcome": "dry_run", "sent": False, "record_written": True, "reasons": [], "codes": []}, 0

    try:
        broker = d.make_broker(ledger, limits, cfg, d.stop_path)
    except Exception as e:
        r.add("broker_unavailable", f"the paper broker could not be built ({type(e).__name__})")
        return _refusal(a, ledger, cfg.broker, r, now, decision=dd)
    if not _write(ledger, "decision", body, a.ledger):         # A8: the decision first; no record, no order
        r.add("ledger_write_failed", "the decision record could not be written to the ledger; no order sent")
        return _refusal(a, ledger, cfg.broker, r, now, decision=dd)
    try:
        res = broker.submit_bracket(BracketOrder(dd.symbol, sz.qty, float(dd.entry), float(dd.stop), float(dd.target),
                                                 coid), cfg.client_order_id_prefix, gov_state=gs)
    except Exception as e:
        # Something raised after the order may have been sent. Do not retry: look it up with `refresh`.
        r.add("send_failed", f"the send raised {type(e).__name__}; the order may have been sent: run refresh, "
                             "do not send again")
        res_out, _ = _refusal(a, ledger, cfg.broker, r, now, decision=dd)
        res_out.update(shown, outcome="unknown", sent=None)
        return res_out, 1
    if isinstance(res, Rejection):
        for why in res.reasons:
            r.add("adapter_refused", f"{res.source}: {why}")
        return {**shown, "outcome": "refused", "sent": False, "reasons": r.messages, "codes": r.codes,
                "record_written": True}, 1
    if isinstance(res, Fill):
        return {**shown, "outcome": "filled", "sent": True, "price": res.price, "order_id": res.order_id,
                "record_written": True, "reasons": [], "codes": []}, 0
    unknown = isinstance(res, Pending) and res.status == UNKNOWN
    out = {**shown, "outcome": "pending", "sent": True, "order_id": res.order_id, "status": res.status,
           "record_written": True, "reasons": [], "codes": []}
    if unknown:
        out.update(outcome_unknown=True, note="the send call raised: Alpaca may have the order. Run refresh; "
                                              "do not send it again.")
    return out, 0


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
        fu = broker.refresh_pending(STALE_MINUTES, now=now)
    except Exception as e:
        return {"command": "refresh", "outcome": "failed", "error_type": type(e).__name__,
                "fetched_at": _stamp(now)}, 1
    new = [rec for rec in ledger if rec["seq"] > before]
    state = pot.from_ledger(a.ledger, cfg, now if not new else datetime.fromisoformat(new[-1]["ts_utc"]))
    _write_latch_notes(ledger, state, a.ledger)
    fills = [{"seq": rec["seq"], "symbol": rec["payload"].get("symbol"), "side": rec["payload"].get("side"),
              "qty": rec["payload"].get("qty"), "price": rec["payload"].get("price"),
              "leg": rec["payload"].get("leg"), "client_order_id": rec["payload"].get("client_order_id")}
             for rec in new if rec["kind"] == "fill"]
    brief = [{"seq": rec["seq"], "kind": rec["kind"], "msg": rec["payload"].get("msg"),
              "client_order_id": rec["payload"].get("client_order_id")} for rec in ledger if rec["seq"] > before]
    return {"command": "refresh", "outcome": "refreshed", "updated": list(fu.updated),
            "still_open": list(fu.still_open), "stale": list(fu.stale),
            "errors": [{"client_order_id": c, "error_type": t} for c, t in fu.errors], "fills": fills,
            "new_records": brief, "pot": _pot_summary(state), "fetched_at": _stamp(now)}, 0


# ---- sell ------------------------------------------------------------------------------------------------------------------

def _sleep(seconds):
    _time.sleep(seconds)        # a test replaces this: the fake clock and the fake broker move on instead of waiting


class _Attempt:
    """What a refusal keeps of a sell that was asked for (the shape _refusal reads from a decision error)."""
    text = None

    def __init__(self, obj):
        self.obj = obj


def _check_sell_time(info, err_type, now, cfg, reasons):
    """The market is open today, `now` is not before the entry time, and not inside the flatten's hold: from the
    flat-by time the flatten job writes the pot's ledger, and a second writer would race it."""
    if info is None:
        reasons.add("market_closed", f"the market clock could not be read ({err_type}); no sell without it")
        return None
    ny = now.astimezone(NY)
    if info.get("date") != ny.date().isoformat():
        reasons.add("market_closed", "the market clock answered for another day")
        return None
    if not info.get("market_day") or not info.get("is_open"):
        reasons.add("market_closed", "the market is closed")
        return None
    close = _close_of(info)
    if close is None:
        reasons.add("market_closed", f"today's close is {info.get('close')!r}, not 16:00 or 13:00")
        return None
    flat_by = cfg.flat_by_for(close)
    if ny.time() < cfg.entry_open:
        reasons.add("outside_session", f"it is {ny:%H:%M:%S} New York time; the session runs from "
                                       f"{cfg.entry_open:%H:%M} until {flat_by:%H:%M}")
    elif ny.time() >= flat_by:
        reasons.add("flatten_hold", f"it is {ny:%H:%M:%S} New York time; from {flat_by:%H:%M} the flatten job holds "
                                    "the ledger and sells what is left: no sell by the session")
    return close


def _check_bid(q, reasons):
    """The bid as a Decimal when the quote is usable (present, not crossed, not stale), else None."""
    bid, ask = q.get("bid"), q.get("ask")
    if not (_finite(bid) and _finite(ask)) or bid <= 0 or ask <= 0:
        reasons.add("quote_unavailable", "the quote has no usable bid and ask")
        return None
    if q.get("crossed") or ask < bid:
        reasons.add("quote_crossed", f"the book is crossed (bid {bid}, ask {ask})")
        return None
    age = q.get("quote_age_seconds")
    if q.get("stale") or not _finite(age) or age > QUOTE_MAX_AGE_SECONDS:
        reasons.add("quote_stale", f"the quote is {age} s old (the limit is {QUOTE_MAX_AGE_SECONDS} s)")
        return None
    return Decimal(repr(float(bid)))


def _sell(a, d):
    now = d.now()
    cfg, limits, cfg_err = _load_config(d)
    if cfg is None:
        r = Reasons()
        r.add("config_unreadable", cfg_err)
        ledger = Ledger(a.ledger) if Path(a.ledger).exists() else None
        return _refusal(a, ledger, dtconfig.FIXED["broker"], r, now)
    ledger = Ledger(a.ledger)
    state = pot.from_ledger(a.ledger, cfg, now)
    if not state.ok:
        r = Reasons()
        r.add("ledger_unreadable", f"the pot's ledger cannot be read or verified ({state.reason}); no sell")
        return _refusal(a, ledger, cfg.broker, r, now)
    try:
        return _sell_checked(a, d, now, cfg, limits, ledger, state)
    finally:
        _write_latch_notes(ledger, state, a.ledger)


def _held_now(broker, a, cfg, prefix, d):
    """What the pot still holds of the symbol, after a refresh: the smaller of the ledger's figure (what `status`
    reads) and the broker's prefix position, as a whole number of shares. None when either cannot be read (the
    caller then keeps the figure it had)."""
    now = d.now()
    try:
        broker.refresh_pending(STALE_MINUTES, now=now)
    except Exception:
        pass
    try:
        st = pot.from_ledger(a.ledger, cfg, now)
        if not st.ok:
            return None
        pos = next((p for p in st.positions if p.symbol == a.symbol), None)
        in_ledger = pos.qty if pos is not None else 0.0
        at_broker = broker.positions_by_prefix(prefix, now=now).get(a.symbol, {}).get("qty", 0.0)
    except Exception:
        return None
    return max(int(min(in_ledger, at_broker) + EPS), 0)


def _sold_by(ledger, coid):
    """(shares, proceeds) of the sell order `coid` as the ledger holds its fills."""
    sold, proceeds = 0.0, 0.0
    for rec in ledger:
        p = rec["payload"]
        if rec["kind"] == "fill" and p.get("client_order_id") == coid and p.get("side") == "sell":
            sold += float(p["qty"])
            proceeds += float(p["qty"]) * float(p["price"])
    return sold, proceeds


def _legs_filled_since(ledger, symbol, seq):
    """The exit legs (stop_loss / take_profit) of the symbol that have a fill record after `seq`."""
    return sorted({str(rec["payload"].get("leg")) for rec in ledger
                   if rec["seq"] > seq and rec["kind"] == "fill" and rec["payload"].get("leg")
                   and rec["payload"].get("symbol") == symbol})


def _sell_checked(a, d, now, cfg, limits, ledger, state):
    r = Reasons()
    attempt = {"symbol": a.symbol, "reason": a.reason, "cash_for": a.cash_for,
               "inputs": [{"kind": k, "ref": ref, "time": t} for k, ref, t in a.input], "written_at": _stamp(now)}

    def refuse(**extra):
        return _refusal(a, ledger, cfg.broker, r, now, err=_Attempt(attempt), **extra)
    sd = None
    try:
        sd = dec.parse_sell(attempt, now)
    except dec.DecisionError as e:
        for p in e.problems:
            r.add("decision_invalid", p)
    info, err_type = _market(d, now)
    close = _check_sell_time(info, err_type, now, cfg, r)
    if state.halt_latched:
        r.add("latch", "the drawdown halt is latched: the session does not sell until the owner clears it "
                       "(the flatten still sells at the flat-by time)")
    if state.daily_loss_stop:
        r.add("latch", f"daily_loss_stop: today's loss of ${state.loss_today_usd:.2f} is at the limit "
                       f"(${state.daily_loss_limit_usd:.2f}); no sell by the session (the flatten still sells)")
    if state.derisk:
        r.add("latch", "de-risk is on: no sell by the session (the flatten still sells)")
    if is_stopped(d.stop_path):
        r.add("stop_flag", "the STOP flag is set (or unreadable): the sell would be refused after the legs were "
                           "cancelled, so nothing is cancelled or sent")
    pos = next((p for p in state.positions if p.symbol == a.symbol), None)
    if pos is None:
        r.add("no_position", f"the pot holds no {a.symbol}: nothing to sell")
    else:
        if pos.qty < 1 or abs(pos.qty - round(pos.qty)) > EPS:
            r.add("qty_not_whole", f"the pot's {a.symbol} is {pos.qty:g} shares, not a whole number of shares")
        if a.qty is not None:
            try:
                asked = Decimal(a.qty)
                ok = asked.is_finite() and abs(float(asked) - pos.qty) <= EPS
            except Exception:
                ok = False
            if not ok:
                r.add("not_whole_position", f"--qty {a.qty!r} is not the whole position ({pos.qty:g} {a.symbol}): "
                                            "a sell is the whole position or nothing")
    if r:
        return refuse()

    qty = int(round(pos.qty))
    prefix = cfg.client_order_id_prefix
    try:
        broker = d.make_broker(ledger, limits, cfg, d.stop_path)
    except Exception as e:
        r.add("broker_unavailable", f"the paper broker could not be built ({type(e).__name__})")
        return refuse()
    try:
        orders = broker.open_orders_by_prefix(prefix, now=now)
        held = broker.positions_by_prefix(prefix, now=now)
    except Exception as e:
        r.add("broker_unreadable", f"the pot's orders or positions could not be read ({type(e).__name__}); no sell")
        return refuse()
    seen = held.get(a.symbol, {}).get("qty", 0.0)
    if abs(seen - pos.qty) > EPS:
        r.add("position_mismatch", f"the ledger shows {pos.qty:g} {a.symbol} and the broker {seen:g}: run refresh "
                                   "and look again; no sell until they agree")
    mine = [o for o in orders if o["symbol"] == a.symbol and flatten._mine(o, prefix)]
    legs = [o for o in mine if o["is_leg"]]
    other = [o for o in mine if not o["is_leg"]]
    if other:
        r.add("order_open", f"a dt- order of {a.symbol} other than its bracket legs is still open "
                            f"({', '.join(o['client_order_id'] for o in other)}): wait for it, or run refresh")
    if r:
        return refuse()

    try:
        q = d.quote(a.symbol)
        if not isinstance(q, dict):
            raise TypeError("quote")
    except Exception as e:
        r.add("quote_unavailable", f"no quote for {a.symbol} ({type(e).__name__}); no sell without one")
        return refuse()
    bid = _check_bid(q, r)
    avg = Decimal(repr(float(pos.avg_entry)))
    risk_ps = avg - Decimal(repr(float(pos.stop))) if pos.stop is not None else None
    if risk_ps is None or risk_ps <= 0:
        r.add("no_risk_basis", f"{a.symbol} has no stop below its average entry on record: its result in R cannot "
                               "be written, so the session does not sell it (the flatten does)")
    if r:
        return refuse()
    result_usd = (bid - avg) * qty
    result_r = result_usd / (risk_ps * qty)
    gs = state.governor_state()
    order = {"symbol": a.symbol, "asset_class": "us_equity", "side": "sell", "qty": qty, "est_price": float(bid),
             "order_type": "market"}
    verdict = governor.check(order, gs, limits)
    if not verdict.allowed:
        r.sized(a.symbol, "sell", qty, float(bid))
        r.governor(verdict)
        return refuse()

    today = state.session_date
    done = sum(1 for rec in ledger if rec["kind"] == "decision" and rec["payload"].get("action") == "sell"
               and rec["payload"].get("broker") == cfg.broker
               and datetime.fromisoformat(rec["ts_utc"]).astimezone(NY).date().isoformat() == today)
    coid = f"{prefix}{today}-s-{done + 1}-{uuid.uuid4()}"
    cents, fine = Decimal("0.01"), Decimal("0.0001")
    shown = {"command": "sell", "symbol": a.symbol, "qty": qty, "client_order_id": coid, "bid": float(bid),
             "avg_entry": float(avg), "result_usd": float(result_usd.quantize(cents)),
             "result_r": float(result_r.quantize(fine)), "cash_for": a.cash_for, "fetched_at": _stamp(now)}
    body = {"broker": cfg.broker, "client_order_id": coid, "action": "sell", "decision": sd.record(),
            "symbol": a.symbol, "qty": qty, "avg_entry": float(avg), "stop": pos.stop, "target": pos.target,
            "bid": float(bid), "result_usd": shown["result_usd"], "result_r": shown["result_r"],
            "risk_per_share_usd": float(risk_ps), "cash_for": a.cash_for,
            "legs": [o["order_id"] for o in legs],
            "quote": {k: q.get(k) for k in ("bid", "ask", "quote_time", "quote_age_seconds")},
            "pot": {"session_date": state.session_date, "cash": state.cash, "equity": state.equity,
                    "trades_today": state.trades_today}}
    if not _write(ledger, "decision", body, a.ledger):       # the record first: no record, no cancel, no sell
        r.add("ledger_write_failed", "the sell's decision record could not be written to the ledger; nothing "
                                     "cancelled or sent")
        return refuse()
    decision_seq = max((rec["seq"] for rec in ledger), default=0)

    cancelled, closed, failed = [], [], []
    for o in sorted(legs, key=lambda o: o.get("role") == "stop_loss" or o.get("type") in ("stop", "stop_limit")):
        try:      # the target first and the stop last: if a cancel fails, the stop is the leg most likely still there
            res = broker.cancel_by_id(o["order_id"], prefix, now=now)
        except Exception as e:
            failed.append({"order_id": o["order_id"], "error_type": type(e).__name__})
            break
        if res.ok and res.result == ALREADY_CLOSED:      # the other leg's cancel took it: not a failure
            closed.append(o["order_id"])
        elif res.ok:
            cancelled.append(o["order_id"])
        else:
            failed.append({"order_id": o["order_id"], "reasons": list(res.reasons)})
            break
    gone = cancelled + closed
    if failed:
        return _sell_stopped(a, ledger, cfg, shown, "leg_cancel_failed",
                             f"a bracket leg of {a.symbol} could not be cancelled; no sell was sent",
                             gone=gone, left=[o["order_id"] for o in legs if o["order_id"] not in gone],
                             failed=failed)
    sleeper = SimpleNamespace(sleep=_sleep)
    try:
        snap = flatten._settle(broker, sleeper, prefix, now, lambda os_, _p: not any(
            o["is_leg"] and o["symbol"] == a.symbol for o in os_))
        still = [o["order_id"] for o in snap[0] if o["is_leg"] and o["symbol"] == a.symbol]
    except Exception:
        still = [o["order_id"] for o in legs]
    if still:
        return _sell_stopped(a, ledger, cfg, shown, "leg_cancel_unconfirmed",
                             f"the cancelled legs of {a.symbol} are still listed open; no sell was sent",
                             gone=gone, left=still, failed=[])

    def closed_by_leg(sold_so_far=0.0):
        """A leg filled in the cancel window: the position is already closed by it. Not a failure, no warning."""
        legs_hit = _legs_filled_since(ledger, a.symbol, decision_seq)
        after = pot.from_ledger(a.ledger, cfg, d.now())
        _write(ledger, "note", {"msg": "sell_closed_by_leg", "source": SOURCE, "broker": cfg.broker,
                                "symbol": a.symbol, "client_order_id": coid, "legs_filled": legs_hit,
                                "legs_cancelled": gone, "sold_qty": sold_so_far}, a.ledger)
        _write_latch_notes(ledger, after, a.ledger)
        note = (f"the {' and '.join(legs_hit) or 'a bracket leg'} of {a.symbol} filled while the legs were being "
                "cancelled: the position is closed by it, so no sell was needed")
        return {**shown, "sent": False, "sold_qty": sold_so_far, "sell_price": None, "legs_cancelled": cancelled,
                "legs_already_closed": closed, "legs_filled": legs_hit, "pot": _pot_summary(after),
                "record_written": True, "outcome": "closed_by_leg", "unprotected": False, "note": note,
                "reasons": [], "codes": []}, 0

    held = _held_now(broker, a, cfg, prefix, d)      # a leg may have filled while the cancels were in flight
    if held is not None and held < 1:
        return closed_by_leg()
    if held is not None and held < qty:              # a leg partly filled: sell only what is left
        qty = held
        shown["qty"] = qty
        shown["result_usd"] = float(((bid - avg) * qty).quantize(cents))
        shown["qty_reduced_from"] = int(round(pos.qty))
        shown["qty_note"] = (f"a leg partly filled while the legs were cancelled: only {qty} of "
                             f"{int(round(pos.qty))} {a.symbol} are left, and only those are sold")

    cause, detail, sent_res = None, [], None
    try:
        sent_res = broker.sell_by_prefix(a.symbol, qty, float(bid), coid, prefix, now=now)
    except Exception as e:
        cause, detail = "sell_error", [f"the send raised {type(e).__name__}"]
    if isinstance(sent_res, Rejection):
        cause, detail = "sell_refused", [f"{sent_res.source}: {w}" for w in sent_res.reasons]
    if cause is None:
        flat_by = cfg.flat_by_for(close)

        def ended(os_, _p):
            return not any(o["client_order_id"] == coid for o in os_) or d.now().astimezone(NY).time() >= flat_by
        try:
            snap = flatten._settle(broker, sleeper, prefix, now, ended, follow=True)
            working = any(o["client_order_id"] == coid for o in snap[0])
        except Exception:
            working = True        # could not look: do not say it ended
    sold, proceeds = _sold_by(ledger, coid)
    if cause is None and sold < qty - EPS:
        if isinstance(sent_res, Pending) and sent_res.status == UNKNOWN and not sold:
            cause, detail = "sell_unknown", ["the send call raised: the broker may have the order; run refresh"]
        elif working:
            cause, detail = "sell_working", [f"the sell is still open after {SELL_SETTLE_TRIES * SELL_SETTLE_SECONDS:g}"
                                             " s (or the flat-by time came); it may still fill"]
        elif sold:
            cause, detail = "sell_partial", [f"the sell ended with {sold:g} of {qty} shares sold"]
        else:
            cause, detail = "sell_unfilled", ["the sell ended with nothing sold"]
    held = None
    if cause in ("sell_error", "sell_refused", "sell_unknown"):    # nothing sold yet: did a leg close it meanwhile?
        held = _held_now(broker, a, cfg, prefix, d)             # (it refreshes first, so a late fill is counted)
        if not any(rec["kind"] == "fill" and rec["payload"].get("client_order_id") == coid for rec in ledger):
            if held is not None and held < 1 and _legs_filled_since(ledger, a.symbol, decision_seq):
                return closed_by_leg()
        sold, proceeds = _sold_by(ledger, coid)                 # the refresh may have recorded the sell's fill
    after = pot.from_ledger(a.ledger, cfg, d.now())
    _write_latch_notes(ledger, after, a.ledger)
    out = {**shown, "sent": None if cause == "sell_unknown" else True, "sold_qty": sold,
           "sell_price": round(proceeds / sold, 8) if sold else None, "legs_cancelled": cancelled,
           "legs_already_closed": closed, "pot": _pot_summary(after), "record_written": True}
    if cause is None:
        return {**out, "outcome": "sold", "unprotected": False, "reasons": [], "codes": []}, 0
    left_qty = qty - sold if held is None else float(held)     # a fresh count says what is really still held
    warning = (f"POSITION LEFT WITHOUT A STOP: {left_qty:g} {a.symbol} are held and the bracket legs are gone "
               f"({cause}). Nothing here re-places a stop: the flatten sells what is left at the flat-by time, or run "
               f"sell for {a.symbol} again.")
    _write(ledger, "note", {"msg": "sell_unprotected", "source": SOURCE, "broker": cfg.broker, "symbol": a.symbol,
                            "client_order_id": coid, "cause": cause, "qty_left": left_qty, "sold_qty": sold,
                            "legs_cancelled": gone}, a.ledger)
    return {**out, "outcome": "unprotected", "unprotected": True, "qty_left": left_qty, "warning": warning,
            "reasons": [f"position_unprotected: {warning}"] + [f"{cause}: {w}" for w in detail],
            "codes": ["position_unprotected", cause]}, 1


def _sell_stopped(a, ledger, cfg, shown, code, why, gone, left, failed):
    """The legs could not all be cancelled (or are not gone): no sell was sent. A leg that was cancelled is a leg the
    position no longer has, so say so."""
    reduced = bool(gone)
    warning = (f"{len(gone)} of {len(gone) + len(left)} bracket legs of {a.symbol} are cancelled and the rest are "
               "still open: the position's protection is reduced" if reduced else
               f"no leg was cancelled: {a.symbol} is protected as before")
    _write(ledger, "note", {"msg": "sell_stopped", "source": SOURCE, "broker": cfg.broker, "symbol": a.symbol,
                            "client_order_id": shown["client_order_id"], "code": code, "legs_cancelled": gone,
                            "legs_left_open": left, "cancel_failed": failed}, a.ledger)
    return {**shown, "outcome": "cancel_failed", "sent": False, "legs_cancelled": gone, "legs_left_open": left,
            "cancel_failed": failed, "protection_reduced": reduced, "warning": warning, "record_written": True,
            "reasons": [f"{code}: {why}"], "codes": [code]}, 1


# ---- hold add --------------------------------------------------------------------------------------------------------------

HOLD_MSG = "agent_hold"


def _hold_refusal(r, now, symbol):
    """A refused hold writes nothing (spec 42, A9): the ledger cannot fill with them. Only the answer is printed."""
    return {"command": "hold", "outcome": "refused", "sent": False, "written": False, "record_written": False,
            "symbol": symbol, "reasons": r.messages, "codes": r.codes, "fetched_at": _stamp(now)}, 1


def _hold_notes(ledger, cfg):
    """The agent_hold notes of this pot, oldest first, as (note payload, ledger record)."""
    return [(rec["payload"], rec) for rec in ledger if rec["kind"] == "note"
            and rec["payload"].get("msg") == HOLD_MSG and rec["payload"].get("broker") == cfg.broker]


def _hold_add(a, d):
    """Write one agent_hold note for a position the pot holds, on a cap. No broker, no request, no order."""
    now = d.now()
    r = Reasons()
    cfg, _limits, cfg_err = _load_config(d)
    if cfg is None:
        r.add("config_unreadable", cfg_err)
        return _hold_refusal(r, now, a.symbol)
    state = pot.from_ledger(a.ledger, cfg, now)
    if not state.ok:
        r.add("ledger_unreadable", f"the pot's ledger cannot be read or verified ({state.reason}); no hold note")
        return _hold_refusal(r, now, a.symbol)
    ledger = Ledger(a.ledger)
    attempt = {"symbol": a.symbol, "reason": a.reason, "cash_for": dec.NONE_YET,
               "inputs": [{"kind": k, "ref": ref, "time": t} for k, ref, t in a.input], "written_at": _stamp(now)}
    try:
        dec.parse_sell(attempt, now)           # the same checks of the words and the inputs as a sell
    except dec.DecisionError as e:
        for p in e.problems:
            r.add("decision_invalid", p)
    info, err_type = _market(d, now)
    if info is None:
        r.add("market_closed", f"the market clock could not be read ({err_type}); no hold note without it")
    elif info.get("date") != now.astimezone(NY).date().isoformat() or not info.get("market_day") \
            or not info.get("is_open"):
        r.add("market_closed", "the market is closed (or the clock answered for another day)")
    else:
        close = _close_of(info)
        if close is None:
            r.add("market_closed", f"today's close is {info.get('close')!r}, not 16:00 or 13:00")
        else:
            flat_by = cfg.flat_by_for(close)
            if now.astimezone(NY).time() >= flat_by:
                r.add("flatten_hold", f"from {flat_by:%H:%M} New York time the flatten job holds the ledger: "
                                      "no hold note")
    pos = next((p for p in state.positions if p.symbol == a.symbol), None)
    if pos is None:
        r.add("not_held", f"the pot holds no {a.symbol}: nothing to hold")
    notes = _hold_notes(ledger, cfg)
    today = state.session_date
    used = sum(1 for _p, rec in notes
               if datetime.fromisoformat(rec["ts_utc"]).astimezone(NY).date().isoformat() == today)
    if used >= cfg.hold_notes_per_session:
        r.add("hold_cap", f"{used} hold notes are written today; the session may write {cfg.hold_notes_per_session}")
    last = None
    for p, _rec in notes:
        if p.get("symbol") == a.symbol and isinstance(p.get("at"), str):
            try:
                t = datetime.fromisoformat(p["at"].replace("Z", "+00:00"))
            except ValueError:
                continue
            last = t if last is None or t > last else last
    if last is not None and now - last < timedelta(minutes=cfg.hold_gap_minutes):
        r.add("hold_gap", f"the last hold note for {a.symbol} is {int((now - last).total_seconds() // 60)} minutes "
                          f"old; the gap is {cfg.hold_gap_minutes} minutes")
    if r:
        return _hold_refusal(r, now, a.symbol)
    qty = pos.qty
    payload = {"msg": HOLD_MSG, "source": SOURCE, "broker": cfg.broker, "symbol": a.symbol, "qty_held": qty,
               "reason": a.reason, "inputs": attempt["inputs"], "at": _stamp(now)}
    if not _write(ledger, "note", payload, a.ledger):
        r.add("ledger_write_failed", "the hold note could not be written to the ledger")
        return _hold_refusal(r, now, a.symbol)
    return {"command": "hold", "outcome": "recorded", "sent": False, "written": True, "symbol": a.symbol,
            "qty_held": qty, "holds_today": used + 1, "holds_left": cfg.hold_notes_per_session - used - 1,
            "at": payload["at"], "reasons": [], "codes": [], "fetched_at": _stamp(now)}, 0


# ---- candidates add --------------------------------------------------------------------------------------------------------

def _candidates_add(a, d):
    """Append one checked candidate (and helper) record. Touches no broker, key, ledger, config, pot or limit."""
    now = d.now()
    seen = a.seen_utc if a.seen_utc is not None else _stamp(now)
    candidate = {"symbol": a.symbol, "seen_utc": seen, "scan_rank": a.scan_rank, "outcome": a.outcome,
                 "reason": a.reason, "refusal_code": a.refusal_code}
    helper = None
    given = [a.helper_verdict, a.helper_model, a.helper_seconds]
    if any(x is not None for x in given + [a.helper_reread_agreed]):
        helper = {"symbol": a.symbol, "verdict": a.helper_verdict, "model": a.helper_model,
                  "seconds": a.helper_seconds,
                  "reread_agreed": None if a.helper_reread_agreed is None else a.helper_reread_agreed == "yes"}
    fail = {"command": "candidates", "outcome": "invalid", "error": "candidate_invalid", "written": False,
            "fetched_at": _stamp(now)}
    try:
        if helper is not None and helper["seconds"] is not None and not _finite(helper["seconds"]):
            raise analytics_shapes.ShapeError("helper.seconds: must be a finite number")
        lines = dtcandidates.build(candidate, helper)
        date = lines[0]["record"]["seen_utc"][:10]
    except analytics_shapes.ShapeError as e:
        return {**fail, "reasons": [str(e)]}, 1
    try:
        path = dtcandidates.append(lines, d.candidates_dir or dtcandidates.CANDIDATES_DIR, date)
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
    """Append one departure record (ADR-0062 item 6). Touches no broker, key, ledger, config, pot or limit, and is never
    a reason to hold an order up. Logging a departure is not permission for it."""
    now = d.now()
    fail = {"command": "departures", "outcome": "invalid", "error": "departure_invalid", "written": False,
            "fetched_at": _stamp(now)}
    try:
        record = dtdepartures.build(_stamp(now), a.step, a.did, a.why)
    except dtdepartures.DepartureError as e:
        return {**fail, "reasons": [str(e)]}, 1
    try:
        path = dtdepartures.append(record, d.departures_dir or dtdepartures.DEPARTURES_DIR, record["time"][:10])
    except OSError as e:
        return {**fail, "error": "write_failed", "error_type": type(e).__name__}, 1
    try:
        shown = str(path.relative_to(ROOT))
    except ValueError:
        shown = path.name
    return {"command": "departures", "outcome": "recorded", "written": True, "file": shown, "lines": 1,
            "step": a.step, "fetched_at": _stamp(now)}, 0


# ---- main ------------------------------------------------------------------------------------------------------------------

@logged("daytrade_order", subcommands=('buy', 'status', 'refresh', 'sell', 'hold', 'candidates', 'departures'))
def main(argv=None, env=None, out=None, deps=None):
    out = sys.stdout if out is None else out
    try:
        a = _parser().parse_args(argv)
        env = os.environ if env is None else env
        d = _fill_deps(deps or Deps(), env)
        handler = {"buy": _buy, "status": _status, "refresh": _refresh, "sell": _sell, "hold": _hold_add,
                   "candidates": _candidates_add, "departures": _departures_add}[a.command]
        result, code = handler(a, d)
    except UsageError as e:
        result, code = {"error": str(e)}, 2
    except Exception as e:     # a client's message may echo request details: the type only
        result, code = {"error": "unexpected error", "error_type": type(e).__name__}, 2
    print(json.dumps(result, allow_nan=False, default=str), file=out)
    return code


if __name__ == "__main__":
    sys.exit(main())
