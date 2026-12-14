"""The crypto day-trading pot's state, computed from its own ledger alone (spec 37, chunk 37.3, A3).

compute(records, cfg, now_utc, marks=None) is pure. from_ledger(path, cfg, now_utc, marks=None) reads and verifies the
file first and fails closed (ok False, halt latched, entries blocked, reason "ledger_unreadable"). A ledger file that
is not there yet is a fresh pot. This module is separate from engine/daytrade/pot.py (the stock pot is untouched and
computes exactly as before); it follows the stock pot's latch logic, with fractional coins, the buy fee in the coin and
the UTC day.

Numbers: quantities, prices, cash and equity are decimal.Decimal (exact; payload numbers are read through str()). The
percent figures (drawdown) are floats, as engine.governor works them.

Records read (only payloads whose "broker" is cfg.broker, "alpaca_paper_cdt"; the stock pot's alpaca_paper_dt records
and dt- ids are ignored, and the stock pot ignores these). Quantities and prices are decimal strings or numbers.

  order        {broker, client_order_id "cdt-...", symbol "BTC/USD", side "buy"|"sell", qty "0.0123", est_price,
                stop_price?, target_price?}      a BUY order counts as a trade the day it is sent (UTC date of ts_utc),
                filled or not, unless a refusal with the same client_order_id follows it.
                A probe order (chunk 37.23, `probe: true`, id `cdt-probe-...`, see engine/cryptotrade/refusing.py) is skipped:
                it is no order, no trade and no cash. A fill of one is a fill like any other (a real position).
  refusal      {broker, client_order_id?, ...}   with a client_order_id: that order was never taken.
  fill         {broker, client_order_id, symbol "BTC/USD", side, qty "0.0123", price, filled_at, fee_usd?}
                buy:  q coins at p cost q*p dollars; the pot then holds q*(1 - fee_taker_bps/10000) coins (Alpaca takes
                      the crypto fee in the asset received). With an explicit fee_usd the pot holds q - fee_usd/p
                      coins instead. Average entry = dollars paid / coins held, so the fee is in the cost basis.
                sell: q at p credits q*p*(1 - fee_taker_bps/10000) dollars, or q*p - fee_usd with an explicit fee_usd.
                A sell of more than is held (past 1e-12 of a coin), or a non-positive qty or price, fails closed.
                filled_at (ISO, with a zone) gives the UTC day of the fill; without it the record's ts_utc does.
  stop_placed  {broker, client_order_id, symbol, stop_price, limit_price?, qty?, order_id?}   a resting stop-limit sell
                is live for the symbol until a stop_cancelled, or the position is closed. Marks with no supplied mark.
  stop_cancelled {broker, symbol, order_id?}     clears the resting stop (ignored when order_id names another stop).
  target_sell  {broker, symbol, client_order_id?, ...}   informational (the session's market sell on a target); the
                money moves only through the fill that follows.
  flatten_run  {broker, ...}                     informational (the flatten's own summary); no money.
  (stop_placed, stop_cancelled, target_sell, flatten_run and dry_run are written as kind `note` with that `msg`:
   engine.ledger accepts only its six kinds; record_kind() reads them back.)
  note         {msg: "safety_latch_set" | "safety_latch_cleared", latch: "halt", ...}   engine.safety's notes.

Day split: the crypto day is the UTC day. realized_today, trades_today and the 3% daily loss stop reset at 00:00 UTC.

Equity = cash + positions at a mark (marks[symbol]); with no mark, at the position's resting stop (conservative), else
its average entry (with a warning). Latches as the stock pot (config numbers from limits.yaml): daily loss stop (loss
today, from equity after the last fill of an earlier UTC day, is at or above daily_loss_stop_pct of equity now), de-risk
(on at derisk_drawdown_pct, off at derisk_resume_pct; scales both caps by derisk_exposure_factor), halt (at
halt_drawdown_pct, latched until a clear note, which restarts the peak). Caps follow equity: risk_usd and
max_position_usd are cfg.risk_usd(equity) and cfg.max_position_usd(equity) times the de-risk factor.
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import ROUND_FLOOR, Decimal

from engine import governor, safety
from engine.ledger import Ledger

BLOCK_UNREADABLE = "ledger_unreadable"
DUST = Decimal("1e-12")


def is_dust_by_spec(qty, min_order_size, min_trade_increment):
    """The dust rule: a holding below the coin's minimum order after flooring to its increment (what a floored stop
    sale leaves behind): nothing can be sold or protected. The one rule crypto_order uses."""
    qty, step = Decimal(str(qty)), Decimal(str(min_trade_increment))
    return (qty / step).to_integral_value(rounding=ROUND_FLOOR) * step < Decimal(str(min_order_size))


def is_dust_by_notional(qty, price, min_order_notional_usd):
    """The same idea where the coin's spec is not known (the estimate reads no asset list): a holding worth less than
    the config's minimum order notional at the price read cannot be sold either."""
    return Decimal(str(qty)) * Decimal(str(price)) < Decimal(str(min_order_notional_usd))
ZERO = Decimal(0)


# The pot's own events travel as ledger `note` records (engine.ledger.KINDS has no kind of their own), payload
# {"msg": <one of these>, "broker": "alpaca_paper_cdt", ...}; record_kind() reads them as their msg.
CDT_NOTES = ("stop_placed", "stop_cancelled", "target_sell", "flatten_run", "dry_run")


def order_fields(p):
    """An `order` record's order: the adapter nests it under "order" (as for the stock pot); a flat payload is read as is."""
    o = p.get("order")
    return o if isinstance(o, dict) else p


def record_kind(r):
    """A ledger record's kind, with a crypto pot note (`msg` in CDT_NOTES) read as its msg."""
    kind, p = r.get("kind"), r.get("payload")
    if kind == "note" and isinstance(p, dict) and p.get("msg") in CDT_NOTES:
        return p["msg"]
    return kind


class CryptoPotError(Exception):
    """A record the pot cannot make sense of."""


@dataclass(frozen=True)
class Position:
    symbol: str
    qty: Decimal
    avg_entry: Decimal
    stop: Decimal = None         # the resting stop's stop price, None when none is on record


@dataclass(frozen=True)
class CryptoPotState:
    ok: bool
    reason: str
    as_of: datetime
    session_date: str                 # the UTC date of as_of, YYYY-MM-DD
    broker: str
    pot_usd: Decimal
    cash: Decimal
    positions: tuple
    realized_total: Decimal
    realized_today: Decimal
    unrealized: Decimal
    equity: Decimal
    equity_basis: str                 # "marked" | "conservative" | "mixed" | "flat"
    peak_equity: Decimal
    drawdown_pct: float
    trades_today: int
    orders_today: int
    loss_today_usd: Decimal
    daily_loss_limit_usd: Decimal
    daily_loss_stop: bool
    derisk: bool
    halt_latched: bool
    halt_note_standing: bool
    risk_usd: Decimal                 # cfg.risk_usd(equity), times the de-risk factor
    max_position_usd: Decimal         # cfg.max_position_usd(equity), times the de-risk factor
    entries_blocked: bool
    block_reasons: list
    closed_trades: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    _halt_detail: dict = field(default_factory=dict, repr=False, compare=False)

    @property
    def latches(self):
        return {"daily_loss_stop": self.daily_loss_stop, "derisk": self.derisk, "halt": self.halt_latched}

    def positions_by_symbol(self):
        return {p.symbol: p for p in self.positions}

    def latch_notes(self):
        """[(kind, payload)] to append so a tripped halt is in the ledger; empty when not latched or already noted."""
        if not self.halt_latched or self.halt_note_standing:
            return []
        return [("note", {"msg": safety.LATCH_SET_NOTE, "latch": safety.HALT, "broker": self.broker,
                          "why": "equity at or below the drawdown halt", **self._halt_detail})]


def _failed(cfg, now, reason):
    z, pot = ZERO, Decimal(str(cfg.pot_usd))
    return CryptoPotState(
        ok=False, reason=reason, as_of=now, session_date=now.astimezone(timezone.utc).date().isoformat(),
        broker=cfg.broker, pot_usd=pot, cash=z, positions=(), realized_total=z, realized_today=z, unrealized=z,
        equity=z, equity_basis="flat", peak_equity=pot, drawdown_pct=100.0, trades_today=cfg.max_trades_per_day or 0,
        orders_today=0, loss_today_usd=pot, daily_loss_limit_usd=z, daily_loss_stop=True, derisk=True,
        halt_latched=True, halt_note_standing=False, risk_usd=z, max_position_usd=z, entries_blocked=True,
        block_reasons=[BLOCK_UNREADABLE], warnings=[reason])


def _dec(x, what, positive=True):
    """A Decimal from a decimal string or a number; CryptoPotError when unusable."""
    if isinstance(x, bool) or not isinstance(x, (str, int, float, Decimal)):
        raise CryptoPotError(f"{what} unusable: {x!r}")
    try:
        d = Decimal(str(x))
    except Exception:
        raise CryptoPotError(f"{what} unusable: {x!r}")
    if not d.is_finite() or (d <= 0 if positive else d < 0):
        raise CryptoPotError(f"{what} unusable: {x!r}")
    return d


def _when(ts, what):
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError):
        raise CryptoPotError(f"bad {what}: {ts!r}")
    if dt.tzinfo is None:
        raise CryptoPotError(f"{what} has no zone: {ts!r}")
    return dt.astimezone(timezone.utc)


def compute(records, cfg, now_utc, marks=None):
    """The pot's CryptoPotState at `now_utc` from ledger `records` (dicts with ts_utc, kind, payload). Raises
    CryptoPotError on a record that makes no sense; from_ledger turns that into a failed (halted) state."""
    if now_utc.tzinfo is None:
        raise CryptoPotError("now_utc must carry a time zone")
    if cfg.daily_loss_stop_pct is None:
        raise CryptoPotError("config/limits.yaml has no daily_loss_stop_pct: the pot reads the percent")
    now = now_utc.astimezone(timezone.utc)
    today = now.date().isoformat()
    pot_usd = Decimal(str(cfg.pot_usd))
    keep = 1 - Decimal(str(cfg.fee_taker_bps)) / 10000
    dd_derisk, dd_resume, dd_halt = cfg.derisk_drawdown_pct, cfg.derisk_resume_pct, cfg.halt_drawdown_pct

    cash, lots, last_px, stops = pot_usd, {}, {}, {}      # lots: symbol -> [coins held, dollars of cost]
    orders, refused = {}, set()
    realized_total = realized_today = ZERO
    closed, warnings, history = [], [], []
    peak, derisk, halt, halt_note, halt_detail = pot_usd, False, False, False, {}

    def equity_at_last_fill():
        return cash + sum(q * last_px[s] for s, (q, _c) in lots.items())

    def step(eq):
        nonlocal peak, derisk, halt, halt_detail
        if eq > peak:
            peak = eq
        dd = governor.drawdown_pct(float(eq), float(peak))
        if not derisk and dd >= dd_derisk:
            derisk = True
        elif derisk and dd <= dd_resume:
            derisk = False
        if dd >= dd_halt and not halt:
            halt = True
            halt_detail = {"equity": float(eq), "peak_equity": float(peak), "drawdown_pct": dd,
                           "halt_drawdown_pct": dd_halt}
        return dd

    for r in records:
        kind, p = r.get("kind"), r.get("payload")
        if not isinstance(p, dict):
            raise CryptoPotError("record without a payload")
        t = _when(r.get("ts_utc"), "ts_utc")
        if t > now:
            continue
        date = t.date().isoformat()
        if kind == "note" and p.get("msg") in CDT_NOTES:
            kind = p["msg"]
        if kind == "note":
            if p.get("latch") != safety.HALT or p.get("broker", cfg.broker) != cfg.broker:
                continue
            if p.get("msg") == safety.LATCH_SET_NOTE:
                halt, halt_note = True, True
            elif p.get("msg") == safety.LATCH_CLEARED_NOTE and halt:
                halt, halt_note, derisk = False, False, False
                peak = equity_at_last_fill()
            continue
        if p.get("broker") != cfg.broker:
            continue
        if kind == "order":
            if p.get("probe") is True:
                continue         # chunk 37.23: the labelled probe is never an order, a trade or cash; its fill is real
            o = order_fields(p)
            if o.get("side") not in ("buy", "sell"):
                raise CryptoPotError("order record without a side")
            orders[p.get("client_order_id") or f"seq{r.get('seq')}"] = (date, o["side"])
        elif kind == "refusal":
            if p.get("client_order_id"):
                refused.add(p["client_order_id"])
        elif kind == "stop_placed":
            sym = p.get("symbol")
            if isinstance(sym, str) and sym:
                stops[sym] = (_dec(p.get("stop_price"), "stop_placed stop_price"), p.get("order_id"))
        elif kind == "stop_cancelled":
            sym, oid = p.get("symbol"), p.get("order_id")
            if sym in stops and (oid is None or stops[sym][1] in (None, oid)):
                del stops[sym]
        elif kind == "fill":
            sym, side = p.get("symbol"), p.get("side")
            if not isinstance(sym, str) or not sym or side not in ("buy", "sell"):
                raise CryptoPotError("fill without a symbol and a side")
            q, px = _dec(p.get("qty"), "fill qty"), _dec(p.get("price"), "fill price")
            fee = p.get("fee_usd")
            fee = None if fee is None else _dec(fee, "fill fee_usd", positive=False)
            if p.get("filled_at") is not None:
                date = _when(p["filled_at"], "filled_at").date().isoformat()
            held, cost = lots.get(sym, (ZERO, ZERO))
            if side == "buy":
                got = q * keep if fee is None else q - fee / px
                if got <= 0:
                    raise CryptoPotError("buy fill fee leaves no coins")
                lots[sym] = (held + got, cost + q * px)
                cash -= q * px
            else:
                if q > held + DUST:
                    raise CryptoPotError(f"sell of {q} {sym} but {held} held (long only)")
                q = min(q, held)
                proceeds = q * px * keep if fee is None else q * px - fee
                avg = cost / held
                pnl = proceeds - avg * q
                realized_total += pnl
                if date == today:
                    realized_today += pnl
                closed.append({"ts_utc": r["ts_utc"], "date": date, "symbol": sym, "qty": q, "entry": avg,
                               "exit": px, "pnl": pnl, "client_order_id": p.get("client_order_id")})
                cash += proceeds
                left = held - q
                if left <= DUST:
                    lots.pop(sym, None)
                    stops.pop(sym, None)
                else:
                    lots[sym] = (left, cost - avg * q)
            last_px[sym] = px
            eq = equity_at_last_fill()
            history.append((date, eq))
            step(eq)
        # target_sell and flatten_run are informational: money moves only through fills

    marks = marks or {}
    positions, mark_used, stop_used, value = [], 0, 0, ZERO
    for sym in sorted(lots):
        q, c = lots[sym]
        avg = c / q
        stop = stops.get(sym, (None, None))[0]
        positions.append(Position(sym, q, avg, stop))
        m = marks.get(sym)
        try:
            m = _dec(m, "mark") if m is not None else None
        except CryptoPotError:
            m = None
        if m is not None:
            v, mark_used = m, mark_used + 1
        elif stop is not None:
            v, stop_used = stop, stop_used + 1
        else:
            v, stop_used = avg, stop_used + 1
            warnings.append(f"{sym}: no mark and no resting stop on record; valued at its average entry")
        value += q * v
    unrealized = value - sum((c for _q, c in lots.values()), ZERO)
    equity = cash + value
    basis = ("flat" if not positions else "marked" if not stop_used else "conservative" if not mark_used
             else "mixed")
    dd_now = step(equity)

    day_start = pot_usd
    for d, e in history:
        if d < today:
            day_start = e
    loss_today = max(ZERO, day_start - equity)
    limit = equity * Decimal(str(cfg.daily_loss_stop_pct)) / 100
    stop_today = equity <= 0 or loss_today >= limit

    trades = [c for c, (d, s) in orders.items() if s == "buy" and d == today and c not in refused]
    sent_today = [c for c, (d, _s) in orders.items() if d == today and c not in refused]
    n = len(trades)
    reasons = []
    if halt:
        reasons.append("halt")
    if stop_today:
        reasons.append("daily_loss_stop")
    if cfg.max_trades_per_day is not None and n >= cfg.max_trades_per_day:
        reasons.append("max_trades_per_day")
    f = Decimal(str(cfg.derisk_exposure_factor)) if derisk else Decimal(1)
    eq_f = float(max(ZERO, equity))
    return CryptoPotState(
        ok=True, reason=None, as_of=now, session_date=today, broker=cfg.broker, pot_usd=pot_usd, cash=cash,
        positions=tuple(positions), realized_total=realized_total, realized_today=realized_today,
        unrealized=unrealized, equity=equity, equity_basis=basis, peak_equity=peak, drawdown_pct=dd_now,
        trades_today=n, orders_today=len(sent_today), loss_today_usd=loss_today, daily_loss_limit_usd=limit,
        daily_loss_stop=stop_today, derisk=derisk, halt_latched=halt, halt_note_standing=halt_note,
        risk_usd=Decimal(str(cfg.risk_usd(eq_f))) * f, max_position_usd=Decimal(str(cfg.max_position_usd(eq_f))) * f,
        entries_blocked=bool(reasons), block_reasons=reasons, closed_trades=closed, warnings=warnings,
        _halt_detail=halt_detail)


def from_ledger(path, cfg, now_utc, marks=None):
    """compute() on the ledger file at `path`, after verifying its hash chain and head record. Fails closed."""
    try:
        led = Ledger(path)
        ok, bad = led.verify()
        if not ok:
            return _failed(cfg, now_utc, f"ledger failed verification at seq {bad}")
        return compute(list(led), cfg, now_utc, marks)
    except Exception as e:
        return _failed(cfg, now_utc, f"{type(e).__name__}: {e}"[:200])
