"""The options spread pot's state, computed from its own ledger alone (spec 43, chunk 43.4, A4).

compute(records, cfg, now_utc, marks=None, limits=None) is pure. from_ledger(path, cfg, now_utc, marks=None,
limits=None) reads and verifies the file first and fails closed (ok False, halt latched, nothing tradable, reason
set). A ledger file that is not there yet is a fresh pot. The structure follows the crypto pot's (copied, not
imported); what differs is the unit: a two-leg spread, counted as one thing with contracts, x100, a net price and a
mark, never as single legs.

Numbers: cash, prices, equity and risk are decimal.Decimal (exact; payload numbers are read through str()). The
percent figures (drawdown) are floats, as engine.governor works them. governor_state() hands the governor floats.
The de-risk, resume and halt percentages come from engine.governor.drawdown_limits(limits): the limits file's value
where it has the key, else the ADR-0038 default. Every other percentage comes from the SpreadConfig.

Records read (only payloads whose "broker" is cfg.broker; other pots' records are ignored). Shapes are the spec's
"Record shapes" (plan/43-options-spread-paper-stage.md). A unit's key is engine.governor.spread_key's.

  order    {client_order_id, intent open|close, unit, underlying, expiry, right, long_symbol, short_symbol,
            long_strike, short_strike, qty, net_side debit|credit, limit_net, max_loss_usd, order_class, and for an
            open target_net, stop_net, exit_by}. Counts as an order the New York day it is sent unless a refusal
            with the same client_order_id follows. An opening order holds its max_loss_usd (scaled to the contracts
            not yet filled) against free cash and the open risk until its fills cover it or an order_final note.
  fill     {client_order_id, intent, unit, qty, net_side, net_price, long_price, short_price, fees_usd, filled_at}.
            Cash: open debit and close of a credit unit pay qty x 100 x net_price; open credit and close of a debit
            unit receive it; fees always come off. An open adds contracts (entry_net quantity-weighted), a close
            removes them; a unit at zero contracts is gone.
  refusal  {client_order_id?}: with an id, that order was never taken.
  note     msg "marks" {at, units {key: {value, ...}}}: a history point and the units' last marks.
           msg "order_final" {client_order_id, status}. msg "assignment_seen": halts from that record on.
           msg safety_latch_set / safety_latch_cleared with latch "halt": as engine.safety writes them.

Fails closed (PotError, which from_ledger turns into the failed state): a close fill for more contracts than the
unit holds or for a unit not held, a fill whose order is unknown, a fill whose unit differs from its order's, a
negative price, a fill whose net_side or intent differs from its unit's or order's, an unusable number.

Day: the New York date. Day start = equity at the last fill or marks record before today's New York date, else
pot_usd. Equity = cash + debit units' value - credit units' value, value = qty x 100 x mark, the mark kept in
[0, width] and, until a first mark, the entry price. Latches step at every history point and at the current equity.
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from engine import governor, safety
from engine.ledger import Ledger

NY = ZoneInfo("America/New_York")
ZERO = Decimal(0)
HUNDRED = Decimal(100)
BLOCK_UNREADABLE = "ledger_unreadable"
HALT_DRAWDOWN = "drawdown_halt"
HALT_ASSIGNMENT = "assignment_seen"
HALT_NOTE = "latch_note"


class PotError(Exception):
    """A record the pot cannot make sense of."""


@dataclass(frozen=True)
class Unit:
    key: str
    underlying: str
    expiry: str
    right: str
    long_symbol: str
    short_symbol: str
    long_strike: Decimal
    short_strike: Decimal
    qty: int                      # contracts held
    net_side: str                 # "debit" | "credit"
    entry_net: Decimal            # a share, quantity-weighted over the opens
    max_loss_usd: Decimal         # the most the held contracts can lose
    target_net: Decimal = None
    stop_net: Decimal = None
    exit_by: str = None
    last_mark: Decimal = None     # a share, kept in [0, width]; None until a first mark
    mark_basis: str = "entry"     # "entry" (no mark yet) | "quote" | "stale"

    @property
    def width(self):
        return abs(self.long_strike - self.short_strike)

    @property
    def value_per_share(self):
        return self.entry_net if self.last_mark is None else self.last_mark

    @property
    def value_usd(self):
        return self.qty * HUNDRED * self.value_per_share

    @property
    def risk_usd(self):
        """The most the held contracts can lose: qty x 100 x (debit: entry_net; credit: width - entry_net)."""
        return self.qty * HUNDRED * (self.entry_net if self.net_side == "debit" else self.width - self.entry_net)


@dataclass(frozen=True)
class PendingOrder:
    client_order_id: str
    unit: str
    qty: int                      # contracts ordered
    filled: int                   # contracts filled so far
    max_loss_usd: Decimal         # held: the order's max_loss_usd scaled to the unfilled contracts


@dataclass(frozen=True)
class SpreadPotState:
    ok: bool
    reason: str
    as_of: datetime
    session_date: str                 # the New York date of as_of
    broker: str
    pot_usd: Decimal
    cash: Decimal
    free_cash: Decimal
    units: tuple
    pending: tuple
    equity: Decimal
    equity_basis: str                 # "flat" | "marked" | "entry" | "stale" | "mixed"
    day_start_equity: Decimal
    loss_today: Decimal
    stop_today: bool
    peak: Decimal
    drawdown_pct: float
    derisk: bool
    halt_latched: bool
    halt_reason: str
    halt_note_standing: bool
    open_spread_risk_usd: Decimal
    orders_today: int
    warnings: list = field(default_factory=list)
    _halt_detail: dict = field(default_factory=dict, repr=False, compare=False)

    @property
    def peak_equity(self):
        return self.peak

    @property
    def latches(self):
        return {"daily_loss_stop": self.stop_today, "derisk": self.derisk, "halt": self.halt_latched}

    def units_by_key(self):
        return {u.key: u for u in self.units}

    def governor_state(self):
        """The account_state engine.governor.check_spread takes (floats, as the governor works them)."""
        return {
            "equity": float(max(ZERO, self.equity)), "cash": float(self.cash), "positions": {},
            "cumulative_loss_usd": float(max(ZERO, self.pot_usd - self.equity)),
            "today_loss_usd": float(self.loss_today), "orders_today": self.orders_today,
            "derisk": self.derisk, "halt_latched": self.halt_latched, "peak_equity": float(self.peak),
            "free_cash": float(self.free_cash), "open_spread_risk_usd": float(self.open_spread_risk_usd),
            "spreads": {u.key: u.qty for u in self.units}}

    def latch_notes(self):
        """[(kind, payload)] to append so a tripped halt is in the ledger; empty when not latched or already noted."""
        if not self.halt_latched or self.halt_note_standing:
            return []
        why = ("an assignment, exercise or expiry was seen" if self.halt_reason == HALT_ASSIGNMENT
               else "equity at or below the drawdown halt")
        return [("note", {"msg": safety.LATCH_SET_NOTE, "latch": safety.HALT, "broker": self.broker,
                          "why": why, **self._halt_detail})]


def _failed(cfg, now, reason):
    z, pot = ZERO, Decimal(str(cfg.pot_usd))
    return SpreadPotState(
        ok=False, reason=reason, as_of=now, session_date=now.astimezone(NY).date().isoformat(), broker=cfg.broker,
        pot_usd=pot, cash=z, free_cash=z, units=(), pending=(), equity=z, equity_basis="flat", day_start_equity=pot,
        loss_today=pot, stop_today=True, peak=pot, drawdown_pct=100.0, derisk=True, halt_latched=True,
        halt_reason=BLOCK_UNREADABLE, halt_note_standing=False, open_spread_risk_usd=z, orders_today=0,
        warnings=[reason])


def _dec(x, what, positive=False):
    """A finite non-negative Decimal (positive: above zero) from a decimal string or a number."""
    if isinstance(x, bool) or not isinstance(x, (str, int, float, Decimal)):
        raise PotError(f"{what} unusable: {x!r}")
    try:
        d = Decimal(str(x))
    except Exception:
        raise PotError(f"{what} unusable: {x!r}")
    if not d.is_finite() or (d <= 0 if positive else d < 0):
        raise PotError(f"{what} unusable: {x!r}")
    return d


def _contracts(x, what):
    d = _dec(x, what, positive=True)
    if d != d.to_integral_value():
        raise PotError(f"{what} is not a whole number of contracts: {x!r}")
    return int(d)


def _when(ts, what):
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError):
        raise PotError(f"bad {what}: {ts!r}")
    if dt.tzinfo is None:
        raise PotError(f"{what} has no zone: {ts!r}")
    return dt.astimezone(timezone.utc)


def _ny_date(dt):
    return dt.astimezone(NY).date().isoformat()


def _text(p, k):
    v = p.get(k)
    if not isinstance(v, str) or not v:
        raise PotError(f"order without {k}")
    return v


def compute(records, cfg, now_utc, marks=None, limits=None):
    """The pot's SpreadPotState at `now_utc` from ledger `records` (dicts with ts_utc, kind, payload). `marks` (unit
    key -> a share's value) overrides the recorded marks for the current equity only. `limits` (the limits file's
    dict, optional) is read only through governor.drawdown_limits. Raises PotError on a record that makes no
    sense; from_ledger turns that into a failed (halted) state."""
    if now_utc.tzinfo is None:
        raise PotError("now_utc must carry a time zone")
    now = now_utc.astimezone(timezone.utc)
    today = _ny_date(now)
    pot_usd = Decimal(str(cfg.pot_usd))
    stop_pct = Decimal(str(cfg.daily_loss_stop_pct))
    dd = governor.drawdown_limits(limits or {})
    dd_derisk, dd_resume, dd_halt = dd["derisk_drawdown_pct"], dd["derisk_resume_pct"], dd["halt_drawdown_pct"]

    cash = pot_usd
    units = {}                   # key -> dict of the unit's fields (mutable while replaying)
    orders = {}                  # client_order_id -> dict
    refused, finals = set(), set()
    history, warnings = [], []
    peak, derisk, halt, halt_note, halt_reason, halt_detail = pot_usd, False, False, False, None, {}

    def value_of(u, mark=None):
        m = u["mark"] if mark is None else mark
        v = u["entry"] if m is None else m
        total = u["qty"] * HUNDRED * v
        return total if u["net_side"] == "debit" else -total

    def equity_now():
        return cash + sum((value_of(u) for u in units.values()), ZERO)

    def step(eq):
        nonlocal peak, derisk, halt, halt_reason, halt_detail
        if eq > peak:
            peak = eq
        d = governor.drawdown_pct(float(eq), float(peak))
        if not derisk and d >= dd_derisk:
            derisk = True
        elif derisk and d <= dd_resume:
            derisk = False
        if d >= dd_halt and not halt:
            halt, halt_reason = True, HALT_DRAWDOWN
            halt_detail = {"equity": float(eq), "peak_equity": float(peak), "drawdown_pct": d,
                           "halt_drawdown_pct": dd_halt}
        return d

    def point(date):
        eq = equity_now()
        history.append((date, eq))
        step(eq)

    def clamp(v, u):
        width = abs(u["long_strike"] - u["short_strike"])
        return min(max(v, ZERO), width)

    for r in records:
        kind, p = r.get("kind"), r.get("payload")
        if not isinstance(p, dict):
            raise PotError("record without a payload")
        t = _when(r.get("ts_utc"), "ts_utc")
        if t > now:
            continue
        msg = p.get("msg") if kind == "note" else None
        if kind == "note" and p.get("latch") == safety.HALT and p.get("broker", cfg.broker) == cfg.broker \
                and msg in (safety.LATCH_SET_NOTE, safety.LATCH_CLEARED_NOTE):
            if msg == safety.LATCH_SET_NOTE:
                halt, halt_note = True, True
                halt_reason = halt_reason or HALT_NOTE
            elif halt:
                halt, halt_note, halt_reason, derisk = False, False, None, False
                peak = equity_now()
            continue
        if p.get("broker") != cfg.broker:
            continue
        if kind == "order":
            cid = _text(p, "client_order_id")
            intent = p.get("intent")
            side = p.get("net_side")
            if intent not in ("open", "close") or side not in ("debit", "credit"):
                raise PotError("order with a bad intent or net_side")
            o = {"cid": cid, "intent": intent, "unit": _text(p, "unit"), "qty": _contracts(p.get("qty"), "order qty"),
                 "net_side": side, "filled": 0, "date": _ny_date(t),
                 "max_loss": _dec(p.get("max_loss_usd", 0), "order max_loss_usd"), "p": p}
            orders[cid] = o
        elif kind == "refusal":
            if p.get("client_order_id"):
                refused.add(p["client_order_id"])
        elif kind == "note" and msg == "order_final":
            if p.get("client_order_id"):
                finals.add(p["client_order_id"])
        elif kind == "note" and msg == "assignment_seen":
            if not halt:
                halt, halt_reason = True, HALT_ASSIGNMENT
            elif halt_reason != HALT_ASSIGNMENT:
                halt_reason = HALT_ASSIGNMENT
        elif kind == "note" and msg == "marks":
            held = p.get("units")
            if not isinstance(held, dict):
                raise PotError("marks note without units")
            for key, m in held.items():
                u = units.get(key)
                if u is None:
                    continue
                v = m.get("value") if isinstance(m, dict) else m
                u["mark"] = clamp(_dec_any(v, "mark value"), u)
                basis = m.get("basis") if isinstance(m, dict) else None
                u["basis"] = "stale" if basis == "stale" else "quote"
            at = _when(p["at"], "marks at") if p.get("at") else t
            point(_ny_date(at))
        elif kind == "fill":
            cid = p.get("client_order_id")
            o = orders.get(cid)
            if o is None:
                raise PotError(f"fill for an order not in the ledger: {cid!r}")
            key, intent, side = p.get("unit"), p.get("intent"), p.get("net_side")
            if key != o["unit"]:
                raise PotError(f"fill's unit {key!r} differs from its order's {o['unit']!r}")
            if intent != o["intent"]:
                raise PotError("fill's intent differs from its order's")
            if side != o["net_side"]:
                raise PotError("fill's net_side differs from its order's")
            q = _contracts(p.get("qty"), "fill qty")
            px = _dec(p.get("net_price"), "fill net_price")
            for k in ("long_price", "short_price"):
                if p.get(k) is not None:
                    _dec(p[k], f"fill {k}")
            fee = _dec(p.get("fees_usd", 0), "fill fees_usd")
            o["filled"] += q
            if o["filled"] > o["qty"]:
                raise PotError(f"fills of {cid} exceed its {o['qty']} contracts")
            u = units.get(key)
            if intent == "open":
                if u is None:
                    op = o["p"]
                    long_s, short_s = _dec(op.get("long_strike"), "long_strike", True), \
                        _dec(op.get("short_strike"), "short_strike", True)
                    if long_s == short_s:
                        raise PotError("order with equal strikes")
                    u = units[key] = {
                        "key": key, "underlying": _text(op, "underlying"), "expiry": _text(op, "expiry"),
                        "right": _text(op, "right"), "long_symbol": _text(op, "long_symbol"),
                        "short_symbol": _text(op, "short_symbol"), "long_strike": long_s, "short_strike": short_s,
                        "qty": 0, "net_side": side, "entry": ZERO, "mark": None, "basis": "entry",
                        "target": op.get("target_net"), "stop": op.get("stop_net"), "exit_by": op.get("exit_by")}
                elif u["net_side"] != side:
                    raise PotError("fill's net_side differs from its unit's")
                total = u["qty"] + q
                u["entry"] = (u["entry"] * u["qty"] + px * q) / total
                u["qty"] = total
                if px > abs(u["long_strike"] - u["short_strike"]):
                    raise PotError("fill's net price is above the width")
                cash += (-1 if side == "debit" else 1) * q * HUNDRED * px
            else:
                if u is None:
                    raise PotError(f"close fill for a unit not held: {key}")
                if u["net_side"] != side:
                    raise PotError("fill's net_side differs from its unit's")
                if q > u["qty"]:
                    raise PotError(f"close of {q} contracts of {key} but {u['qty']} held")
                cash += (1 if side == "debit" else -1) * q * HUNDRED * px
                u["qty"] -= q
                if u["qty"] == 0:
                    del units[key]
            cash -= fee
            point(_ny_date(_when(p["filled_at"], "filled_at")) if p.get("filled_at") else _ny_date(t))
        # decision, shadow_open, guard_run, dry_run and other notes carry no money

    # the current equity, with a supplied mark overriding the recorded one
    marks = marks or {}
    used = set()
    for key, u in units.items():
        raw = marks.get(key)
        if raw is not None:
            try:
                u["mark"], u["basis"] = clamp(_dec_any(raw, "mark"), u), "quote"
            except PotError:
                pass
        used.add(u["basis"])
    equity = equity_now()
    basis = "flat" if not units else (next(iter(used)) if len(used) == 1 else "mixed")
    basis = {"quote": "marked"}.get(basis, basis)
    dd_now = step(equity)

    day_start = pot_usd
    for d, e in history:
        if d < today:
            day_start = e
    loss_today = max(ZERO, day_start - equity)
    stop_today = equity <= 0 or loss_today >= equity * stop_pct / 100

    pending, held_back = [], ZERO
    for cid, o in orders.items():
        if o["intent"] != "open" or cid in finals or cid in refused or o["filled"] >= o["qty"]:
            continue
        left = o["qty"] - o["filled"]
        hold = o["max_loss"] * left / o["qty"]
        pending.append(PendingOrder(cid, o["unit"], o["qty"], o["filled"], hold))
        held_back += hold

    out, open_risk, credit_width = [], held_back, ZERO
    for key in sorted(units):
        u = units[key]
        unit = Unit(key=key, underlying=u["underlying"], expiry=u["expiry"], right=u["right"],
                    long_symbol=u["long_symbol"], short_symbol=u["short_symbol"], long_strike=u["long_strike"],
                    short_strike=u["short_strike"], qty=u["qty"], net_side=u["net_side"], entry_net=u["entry"],
                    max_loss_usd=ZERO, target_net=_opt(u["target"]), stop_net=_opt(u["stop"]), exit_by=u["exit_by"],
                    last_mark=u["mark"], mark_basis=u["basis"])
        unit = _with_loss(unit)
        out.append(unit)
        open_risk += unit.risk_usd
        if unit.net_side == "credit":
            credit_width += unit.width * HUNDRED * unit.qty
        if unit.mark_basis == "stale":
            warnings.append(f"{key}: no fresh quote, valued at its last mark")
    sent_today = [c for c, o in orders.items() if o["date"] == today and c not in refused]
    return SpreadPotState(
        ok=True, reason=None, as_of=now, session_date=today, broker=cfg.broker, pot_usd=pot_usd, cash=cash,
        free_cash=cash - credit_width - held_back, units=tuple(out), pending=tuple(pending), equity=equity,
        equity_basis=basis, day_start_equity=day_start, loss_today=loss_today, stop_today=stop_today, peak=peak,
        drawdown_pct=dd_now, derisk=derisk, halt_latched=halt, halt_reason=halt_reason, halt_note_standing=halt_note,
        open_spread_risk_usd=open_risk, orders_today=len(sent_today), warnings=warnings, _halt_detail=halt_detail)


def _dec_any(x, what):
    """A finite Decimal, any sign (a mark is clamped afterwards)."""
    if isinstance(x, bool) or not isinstance(x, (str, int, float, Decimal)):
        raise PotError(f"{what} unusable: {x!r}")
    try:
        d = Decimal(str(x))
    except Exception:
        raise PotError(f"{what} unusable: {x!r}")
    if not d.is_finite():
        raise PotError(f"{what} unusable: {x!r}")
    return d


def _opt(x):
    return None if x is None else _dec(x, "decision price")


def _with_loss(unit):
    from dataclasses import replace
    return replace(unit, max_loss_usd=unit.risk_usd)


def from_ledger(path, cfg, now_utc, marks=None, limits=None):
    """compute() on the ledger file at `path`, after verifying its hash chain and head record. Fails closed."""
    try:
        led = Ledger(path)
        ok, bad = led.verify()
        if not ok:
            return _failed(cfg, now_utc, f"ledger failed verification at seq {bad}")
        return compute(list(led), cfg, now_utc, marks, limits)
    except Exception as e:
        return _failed(cfg, now_utc, f"{type(e).__name__}: {e}"[:200])
