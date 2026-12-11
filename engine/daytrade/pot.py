"""The day-trading pot's state, computed from its own ledger alone (spec 35, chunk 35.2, A2; ADR-0049, ADR-0038).

compute(records, cfg, now, marks) is pure: it reads the ledger records it is handed and nothing else.
from_ledger(path, cfg, now, marks) reads and verifies the file first and fails closed: a hash-chain or head-record
failure, an unreadable file, or a record the pot cannot make sense of gives a state with ok False, the halt latched
and entries blocked (reason "ledger_unreadable"). A ledger file that is not there yet is a fresh pot.

What the pot reads (only records whose payload "broker" is cfg.broker; anything else in the file is ignored):

  order   {broker, client_order_id, order: {symbol, side, qty, est_price, ...},
           sent_as: "bracket", stop_price, target_price}   the adapter's own shape (AlpacaPaperBroker.submit_bracket);
                                                   a plain market order (sent_as "qty") has no stop or target.
                                                   A buy order is an entry: it counts as a trade the day it is sent
                                                   (New York date of ts_utc), filled or not, unless a refusal with
                                                   the same client_order_id follows it.
  refusal {broker, client_order_id?, ...}         with a client_order_id: that order was never taken.
  fill    {broker, symbol, side, qty, price, leg, client_order_id, fee?}
           side buy  -> no leg (the adapter writes none); client_order_id is the entry order's, which carries the
                        bracket.
           side sell -> leg "stop_loss" (a stop exit) or "take_profit" (a target exit), the adapter's names for a
                        bracket's exit legs, client_order_id the entry order's; or NO leg and a client_order_id that
                        starts with cfg.client_order_id_prefix: a flatten (AlpacaPaperBroker.sell_by_prefix goes
                        through submit(), which writes the fill with no leg). A sell of more than is held, a
                        non-positive qty or price, or any other leg is inconsistent and fails closed.
           The tests/test_daytrade_ledger_contract.py round trip writes these with the real adapter and reads them
           here; it is the guard against the two drifting apart.
  note    {msg: "safety_latch_set" | "safety_latch_cleared", latch: "halt", ...}   engine.safety's own notes, with
           no broker or this pot's. A set note latches the halt; the owner's clear (Safety.clear on this ledger)
           ends it. Other notes are ignored.

Money: cash = pot_usd + sale proceeds - purchases - fees. Cost is average cost. Realized profit and loss is the
sale less average cost, by the New York date of the fill. Equity = cash + open positions at a mark (marks[symbol]);
with no mark a position is valued at its bracket's stop (conservative; at its average entry when no stop is
recorded, with a warning). The end-of-fill equity history values positions at the last fill price. The peak is the
highest of the pot and that history (and of the current equity); drawdown is the percent below it.

Latches (numbers from the config, which reads config/limits.yaml; same hysteresis as engine.safety):
  daily loss stop: loss today (equity at the start of the New York day less equity now, never below 0) is at or
    above daily_loss_stop_pct of the equity now (the governor's own test). Blocks new entries today.
  de-risk: on at derisk_drawdown_pct below the peak, off at derisk_resume_pct. While on, the pot's position cap and
    risk per trade are multiplied by derisk_exposure_factor (D?daytrade-derisk-meaning).
  halt: at halt_drawdown_pct below the peak, at a fill or at the current equity. Latched: it stays until a clear
    note, which also starts the peak again from the equity at that moment (D?daytrade-halt-rebase).
"""
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from engine import governor, safety
from engine.daytrade import config as dtconfig
from engine.ledger import Ledger

NY = ZoneInfo("America/New_York")
LEG_NAMES = {"stop_loss": "stop", "take_profit": "target"}    # the adapter's exit legs -> the pot's names
FLATTEN = "flatten"
BLOCK_UNREADABLE = "ledger_unreadable"
EPS = 1e-9


class PotError(Exception):
    """A record the pot cannot make sense of."""


@dataclass(frozen=True)
class Position:
    symbol: str
    qty: float
    avg_entry: float
    stop: float = None
    target: float = None


@dataclass(frozen=True)
class PotState:
    ok: bool
    reason: str
    as_of: datetime
    session_date: str                 # the New York date of `as_of`, YYYY-MM-DD
    broker: str
    pot_usd: float
    cash: float
    positions: tuple
    realized_total: float
    realized_today: float
    unrealized: float
    equity: float
    equity_basis: str                 # "marked" | "conservative" | "mixed" | "flat"
    peak_equity: float
    drawdown_pct: float
    trades_today: int
    trades_remaining: int | None  # None = no daily cap
    orders_today: int
    loss_today_usd: float
    daily_loss_limit_usd: float
    daily_loss_stop: bool
    derisk: bool
    halt_latched: bool
    halt_note_standing: bool          # a set note is in the ledger and no clear after it
    effective_max_position_usd: float
    effective_risk_usd: float
    entries_blocked: bool
    block_reasons: list
    closed_trades: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    _halt_detail: dict = field(default_factory=dict, repr=False, compare=False)

    @property
    def cumulative_loss_usd(self):
        """Loss against the pot's start, never below 0 (the governor's permanent-stop figure)."""
        return max(0.0, self.pot_usd - self.equity)

    def governor_state(self):
        """The account_state dict engine.governor.check wants, for the pot alone (not the whole account)."""
        g = {"equity": max(0.0, float(self.equity)), "cash": float(self.cash),
             "positions": {p.symbol: float(p.qty) for p in self.positions},
             "cumulative_loss_usd": float(self.cumulative_loss_usd),
             "today_loss_usd": float(self.loss_today_usd), "orders_today": int(self.orders_today),
             "derisk": bool(self.derisk), "halt_latched": bool(self.halt_latched)}
        if self.peak_equity and self.peak_equity > 0:
            g["peak_equity"] = float(self.peak_equity)
        return g

    def latch_notes(self):
        """[(kind, payload)] to append to the pot's ledger so a latch this state has tripped is in the ledger
        (engine.safety's own note shape). Empty when the halt is not latched or its set note already stands."""
        if not self.halt_latched or self.halt_note_standing:
            return []
        return [("note", {"msg": safety.LATCH_SET_NOTE, "latch": safety.HALT, "broker": self.broker,
                          "why": "equity at or below the drawdown halt", **self._halt_detail})]


def _failed(cfg, now, reason):
    return PotState(
        ok=False, reason=reason, as_of=now, session_date=now.astimezone(NY).date().isoformat(),
        broker=cfg.broker, pot_usd=float(cfg.pot_usd), cash=0.0, positions=(), realized_total=0.0,
        realized_today=0.0, unrealized=0.0, equity=0.0, equity_basis="flat", peak_equity=float(cfg.pot_usd),
        drawdown_pct=100.0, trades_today=cfg.max_trades_per_day or 0, trades_remaining=0, orders_today=0,
        loss_today_usd=float(cfg.pot_usd), daily_loss_limit_usd=0.0, daily_loss_stop=True, derisk=True,
        halt_latched=True, halt_note_standing=False, effective_max_position_usd=0.0, effective_risk_usd=0.0,
        entries_blocked=True, block_reasons=[BLOCK_UNREADABLE], warnings=[reason])


def _num(x, positive=False):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        return False
    return x > 0 if positive else True


def _need(p, key, positive=True):
    v = p.get(key)
    if not _num(v, positive):
        raise PotError(f"fill has no usable {key}: {v!r}")
    return float(v)


def _ny_date(ts):
    try:
        dt = datetime.fromisoformat(ts)
    except (TypeError, ValueError):
        raise PotError(f"bad ts_utc: {ts!r}")
    if dt.tzinfo is None:
        raise PotError(f"ts_utc has no zone: {ts!r}")
    return dt, dt.astimezone(NY).date().isoformat()


def _bracket(p):
    """(stop, target) of a bracket order record (the adapter's sent_as "bracket"); (None, None) for any other."""
    if p.get("sent_as") != "bracket":
        return (None, None)
    stop, target = p.get("stop_price"), p.get("target_price")
    return (float(stop) if _num(stop, True) else None, float(target) if _num(target, True) else None)


def compute(records, cfg=None, now=None, marks=None):
    """The pot's PotState at `now` from ledger `records` (dicts with ts_utc, kind, payload). Raises PotError on a
    record that makes no sense; from_ledger turns that into a failed (halted) state."""
    cfg = cfg or dtconfig.load()
    now = (now or datetime.now(timezone.utc))
    if now.tzinfo is None:
        raise PotError("now must carry a time zone")
    if cfg.daily_loss_stop_pct is None:
        raise PotError("config/limits.yaml has no daily_loss_stop_pct: the pot reads the percent")
    today = now.astimezone(NY).date().isoformat()
    pot_usd = float(cfg.pot_usd)
    dd_derisk, dd_resume, dd_halt = cfg.derisk_drawdown_pct, cfg.derisk_resume_pct, cfg.halt_drawdown_pct

    cash, lots, last_px, bracket = pot_usd, {}, {}, {}
    orders, refused = {}, set()
    realized_total = realized_today = 0.0
    closed, warnings = [], []
    history = []                                   # (NY date, equity) after each fill
    peak, derisk, halt, halt_note = pot_usd, False, False, False
    halt_detail = {}

    def equity_at_last_fill():
        return cash + sum(q * last_px[s] for s, (q, _c) in lots.items())

    def step(eq):
        nonlocal peak, derisk, halt, halt_detail
        if eq > peak:
            peak = eq
        dd = governor.drawdown_pct(eq, peak)
        if not derisk and dd >= dd_derisk:
            derisk = True
        elif derisk and dd <= dd_resume:
            derisk = False
        if dd >= dd_halt and not halt:
            halt = True
            halt_detail = {"equity": round(eq, 8), "peak_equity": round(peak, 8), "drawdown_pct": dd,
                           "halt_drawdown_pct": dd_halt}
        return dd

    for r in records:
        kind, p = r.get("kind"), r.get("payload")
        if not isinstance(p, dict):
            raise PotError("record without a payload")
        t, date = _ny_date(r.get("ts_utc"))
        if t > now:
            continue
        mine = p.get("broker") == cfg.broker
        if kind == "note":
            if p.get("latch") != safety.HALT or p.get("broker", cfg.broker) != cfg.broker:
                continue
            if p.get("msg") == safety.LATCH_SET_NOTE:
                halt, halt_note = True, True
            elif p.get("msg") == safety.LATCH_CLEARED_NOTE and halt:
                halt, halt_note, derisk = False, False, False
                peak = equity_at_last_fill()           # the peak starts again from here (D?daytrade-halt-rebase)
            continue
        if not mine:
            continue
        if kind == "order":
            o = p.get("order")
            if not isinstance(o, dict) or o.get("side") not in ("buy", "sell"):
                raise PotError("order record without an order and a side")
            orders[p.get("client_order_id") or f"seq{r.get('seq')}"] = (date, o["side"], _bracket(p))
        elif kind == "refusal":
            if p.get("client_order_id"):
                refused.add(p["client_order_id"])
        elif kind == "fill":
            sym, side = p.get("symbol"), p.get("side")
            if not isinstance(sym, str) or not sym or side not in ("buy", "sell"):
                raise PotError("fill without a symbol and a side")
            q, px = _need(p, "qty"), _need(p, "price")
            fee = p.get("fee", 0.0) or 0.0
            if not _num(fee) or fee < 0:
                raise PotError(f"fill fee unusable: {fee!r}")
            fee = float(fee)
            leg = p.get("leg")
            held, cost = lots.get(sym, (0.0, 0.0))
            if side == "buy":
                if leg is not None:
                    raise PotError(f"a buy fill has no leg, not {leg!r}")
                lots[sym] = (held + q, cost + q * px + fee)
                cash -= q * px + fee
                bracket[sym] = orders.get(p.get("client_order_id"), (None, None, (None, None)))[2]
            else:
                coid = p.get("client_order_id")
                if leg is None and isinstance(coid, str) and coid.startswith(cfg.client_order_id_prefix):
                    leg = FLATTEN
                elif leg in LEG_NAMES:
                    leg = LEG_NAMES[leg]
                else:
                    raise PotError(f"a sell fill's leg is one of {tuple(LEG_NAMES)}, or none with a "
                                   f"{cfg.client_order_id_prefix!r} order id, not {leg!r}")
                if q > held + EPS:
                    raise PotError(f"sell of {q} {sym} but {held} held (long only)")
                avg = cost / held
                pnl = q * (px - avg) - fee
                realized_total += pnl
                if date == today:
                    realized_today += pnl
                closed.append({"ts_utc": r["ts_utc"], "date": date, "symbol": sym, "qty": q, "entry": avg,
                               "exit": px, "leg": leg, "pnl": pnl, "client_order_id": p.get("client_order_id")})
                cash += q * px - fee
                left = held - q
                if left <= EPS:
                    lots.pop(sym, None)
                    bracket.pop(sym, None)
                else:
                    lots[sym] = (left, cost - avg * q)
            cash = round(cash, 8)
            last_px[sym] = px
            eq = equity_at_last_fill()
            history.append((date, eq))
            step(eq)

    # equity now: marks where given, else the bracket's stop (conservative), else the average entry
    marks = marks or {}
    positions, mark_used, stop_used, value = [], 0, 0, 0.0
    for sym in sorted(lots):
        q, c = lots[sym]
        avg = c / q
        stop, target = bracket.get(sym, (None, None))
        positions.append(Position(sym, q, avg, stop, target))
        m = marks.get(sym)
        if _num(m, True):
            v, mark_used = float(m), mark_used + 1
        elif stop is not None:
            v, stop_used = stop, stop_used + 1
        else:
            v, stop_used = avg, stop_used + 1
            warnings.append(f"{sym}: no mark and no stop on record; valued at its average entry")
        value += q * v
    unrealized = value - sum(c for _q, c in lots.values())
    equity = round(cash + value, 8)
    basis = ("flat" if not positions else "marked" if not stop_used else "conservative" if not mark_used
             else "mixed")
    dd_now = step(equity)

    day_start = pot_usd
    for d, e in history:
        if d < today:
            day_start = e
    loss_today = max(0.0, round(day_start - equity, 8))
    limit = equity * cfg.daily_loss_stop_pct / 100
    stop_today = equity <= 0 or round(loss_today - limit, 9) >= 0

    trades = [c for c, (d, side, _b) in orders.items() if side == "buy" and d == today and c not in refused]
    sent_today = [c for c, (d, _s, _b) in orders.items() if d == today and c not in refused]
    n = len(trades)
    reasons = []
    if halt:
        reasons.append("halt")
    if stop_today:
        reasons.append("daily_loss_stop")
    if cfg.max_trades_per_day is not None and n >= cfg.max_trades_per_day:
        reasons.append("max_trades_per_day")
    f = cfg.derisk_exposure_factor if derisk else 1.0
    # ADR-0051: the caps follow the pot. The config's dollars ($10 risk, $500 a position) are the caps of a pot at
    # its starting size; the pot's equity now, as a share of that, scales both, up and down. No dollar ceiling.
    grow = max(0.0, equity) / pot_usd if pot_usd > 0 else 0.0
    return PotState(
        ok=True, reason=None, as_of=now, session_date=today, broker=cfg.broker, pot_usd=pot_usd, cash=cash,
        positions=tuple(positions), realized_total=round(realized_total, 8), realized_today=round(realized_today, 8),
        unrealized=round(unrealized, 8), equity=equity, equity_basis=basis, peak_equity=peak, drawdown_pct=dd_now,
        trades_today=n, trades_remaining=None if cfg.max_trades_per_day is None else max(0, cfg.max_trades_per_day - n), orders_today=len(sent_today),
        loss_today_usd=loss_today, daily_loss_limit_usd=limit, daily_loss_stop=stop_today, derisk=derisk,
        halt_latched=halt, halt_note_standing=halt_note, effective_max_position_usd=round(cfg.max_position_usd * grow * f, 8),
        effective_risk_usd=round(cfg.risk_usd * grow * f, 8), entries_blocked=bool(reasons), block_reasons=reasons,
        closed_trades=closed, warnings=warnings, _halt_detail=halt_detail)


def from_ledger(path, cfg=None, now=None, marks=None):
    """compute() on the ledger file at `path`, after verifying its hash chain and head record. Fails closed: any
    failure to read or verify, or a record the pot cannot read, is a halted state (ok False). A config that cannot
    be loaded raises, which the order script reads as a refusal."""
    cfg = cfg or dtconfig.load()
    now = now or datetime.now(timezone.utc)
    try:
        led = Ledger(path)
        ok, bad = led.verify()
        if not ok:
            return _failed(cfg, now, f"ledger failed verification at seq {bad}")
        return compute(list(led), cfg, now, marks)
    except Exception as e:      # unreadable file, bad JSON, a record that makes no sense
        return _failed(cfg, now, f"{type(e).__name__}: {e}"[:200])
