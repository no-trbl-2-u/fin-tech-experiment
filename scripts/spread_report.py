"""The day's report for the options spread paper pot (spec 43, chunk 43.13, A13; ADR-0069).

  python3 scripts/spread_report.py [--ledger PATH] [--day YYYY-MM-DD] [--no-broker] [--out DIR]

Read only. Reads the pot's ledger (default data/spreadtrade/ledger.jsonl) and checks its hash chain; reads, unless
--no-broker, the paper account's `osp-` orders with ONE read-only request (nested, so each order's two legs come with
it); reads SPY's daily closes from the broker's data API for the pot's own dates. No order call of any kind. Writes
results/spreadtrade/<day>.json and <day>.md (default --day: today, New York) and prints one JSON object. Everything in
it is PAPER money (a virtual $2,000 pot); nothing in it is a claim about real money.

The report holds, for the New York `day`: the day's decisions, orders, fills and refusals; every open unit with its mark
and the mark's basis (entry = no mark yet, quote, stale); the pot's equity, free cash, open risk and latches; the
reconcile of the ledger against the account's `osp-` orders LEG BY LEG; and SPY held on the same dates beside the pot.

Reconcile. For each ledger `order` (not refused, not a send Alpaca never received): the account must have the order, at
the same contract count, with exactly the two legs the ledger names (the bought leg and the sold leg, the sides an open
or a close has), each leg's filled quantity equal to the ledger's fills for the order and each leg's average fill price
within a cent of the ledger's fills' price for that leg. An `osp-` order in the account that the ledger does not have is
an extra. The net contracts of every leg symbol from the ledger's fills are set against the account's. Any difference
is shown first, in capitals, in both files, and the exit code is 1. An account that was asked for and could not be read
is also exit 1 (the ledger is unconfirmed); --no-broker skips the account and says so.

Exit codes: 0 the report is written and the ledger and the account agree (or the account was not asked for); 1 the
report is written and the reconcile fails, or the account could not be read, or the pot's state is not ok; or the
ledger or the config cannot be read or fails its check (nothing written); 2 a usage error or an unexpected error.

This is a copy of the crypto report's layout, not an import of it: this pot never imports another pot's code.
"""
import argparse
import json
import os
import sys
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import envkeys  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.spreadtrade import calllog  # noqa: E402
from engine.spreadtrade import config as sconfig  # noqa: E402
from engine.spreadtrade import pot as potmod  # noqa: E402

UTC = timezone.utc
NY = ZoneInfo("America/New_York")
DEFAULT_LEDGER = ROOT / "data" / "spreadtrade" / "ledger.jsonl"
DEFAULT_OUT = ROOT / "results" / "spreadtrade"
LIMITS_PATH = ROOT / "config" / "limits.yaml"
SCHEMA = 1
LABEL = "PAPER: a virtual $2,000 pot at Alpaca's paper endpoint. Nothing here is a claim about real money."
FILLS_NEEDED = 30
DRAWDOWN_RATIO = 0.75
ONE_MONTH_DAYS = 30
PRICE_TOLERANCE = Decimal("0.01")
NOT_RECEIVED = "not_received"
NOTE = "Plumbing and gross-failure check, not an edge test (charter stage 3, ADR-0069 item 13)."
ZERO = Decimal(0)


class UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(f"usage: {message}")


class _ReadOnlyOrders:
    """The one thing the report may ask the trading client: its orders."""

    def __init__(self, client):
        self._client = client

    def get_orders(self, filter=None):
        return self._client.get_orders(filter=filter)


@dataclass
class Deps:
    now: object = None            # () -> aware datetime
    spy_closes: object = None     # (start date, end date) -> {"YYYY-MM-DD": close}
    broker_orders: object = None  # (since datetime) -> list of order dicts (with "legs") or objects
    config_path: object = sconfig.CONFIG_PATH
    limits_path: object = LIMITS_PATH


def _keys(env):  # pragma: no cover - needs keys
    key, secret = envkeys.resolve(env)
    if not key or not secret:
        raise RuntimeError("no paper keys in the environment")
    return key, secret


def _real_spy_closes(env):   # pragma: no cover - needs alpaca-py, keys and the network
    def get(start, end):
        from alpaca.data.enums import DataFeed
        from alpaca.data.historical.stock import StockHistoricalDataClient
        from alpaca.data.requests import StockBarsRequest
        from alpaca.data.timeframe import TimeFrame
        client = StockHistoricalDataClient(*_keys(env))
        req = StockBarsRequest(symbol_or_symbols="SPY", timeframe=TimeFrame.Day, feed=DataFeed.IEX,
                               start=datetime.combine(start, time.min, tzinfo=NY).astimezone(UTC),
                               end=datetime.combine(end, time.max, tzinfo=NY).astimezone(UTC))
        res = client.get_stock_bars(req)
        bars = res.data.get("SPY", []) if hasattr(res, "data") else res["SPY"]
        return {b.timestamp.astimezone(NY).date().isoformat(): float(b.close) for b in bars}
    return get


def _real_broker_orders(env, prefix):   # pragma: no cover - needs alpaca-py and keys
    def get(since):
        from engine import alpaca_adapter as aa
        from alpaca.trading.client import TradingClient
        client = _ReadOnlyOrders(TradingClient(*_keys(env), paper=True))
        orders = list(client.get_orders(filter=aa._orders_filter(
            status="all", nested=True, limit=aa.ORDERS_PAGE_MAX, after=since)))
        if len(orders) >= aa.ORDERS_PAGE_MAX:
            raise RuntimeError("a full page of orders, more may exist")
        return [_order_dict(o) for o in orders if str(o.client_order_id or "").startswith(prefix)]
    return get


def _order_dict(o):   # pragma: no cover - alpaca objects
    def one(x):
        return {"symbol": str(x.symbol), "side": str(getattr(x.side, "value", x.side)),
                "position_intent": None if getattr(x, "position_intent", None) is None
                else str(getattr(x.position_intent, "value", x.position_intent)),
                "qty": None if x.qty is None else str(x.qty),
                "filled_qty": None if x.filled_qty is None else str(x.filled_qty),
                "filled_avg_price": None if getattr(x, "filled_avg_price", None) is None else str(x.filled_avg_price)}
    return {"client_order_id": str(o.client_order_id or ""), "status": str(getattr(o.status, "value", o.status)),
            "qty": None if o.qty is None else str(o.qty),
            "filled_qty": None if o.filled_qty is None else str(o.filled_qty),
            "legs": [one(x) for x in (getattr(o, "legs", None) or [])]}


# ---- small helpers -----------------------------------------------------------------------------------------------------

def _when(ts):
    return datetime.fromisoformat(str(ts).replace("Z", "+00:00")).astimezone(UTC)


def _ny(dt):
    return dt.astimezone(NY).date()


def _day_end(day):
    return datetime.combine(day, time.max, tzinfo=NY).astimezone(UTC)


def _dec(x):
    return Decimal(str(x))


def _f(x, places=4):
    return None if x is None else round(float(x), places)


def _mine(r, cfg):
    p = r.get("payload")
    return isinstance(p, dict) and p.get("broker") == cfg.broker


def _get(o, k):
    return o.get(k) if isinstance(o, dict) else getattr(o, k, None)


def _status(s):
    return str(getattr(s, "value", s) or "").lower().rsplit(".", 1)[-1]


def _read_ledger(path):
    led = Ledger(path)
    ok, bad = led.verify()
    if not ok:
        raise ValueError(f"ledger failed verification at seq {bad}")
    return list(led)


def _write_atomic(path, text):
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _shown(p):
    try:
        return Path(p).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return Path(p).name


def _on_day(r, day):
    return _ny(_when(r["ts_utc"])) == day


# ---- the day's records ---------------------------------------------------------------------------------------------------

def _order_final(records, cfg, end):
    """{client_order_id: final status} from the `order_final` notes."""
    out = {}
    for r in records:
        p = r["payload"]
        if _mine(r, cfg) and r["kind"] == "note" and p.get("msg") == "order_final" and _when(r["ts_utc"]) <= end \
                and p.get("client_order_id"):
            out[p["client_order_id"]] = p.get("status")
    return out


def _reason_codes(p):
    codes = p.get("codes")
    if isinstance(codes, (list, tuple)) and codes:
        return [str(c) for c in codes]
    reasons = p.get("reasons")
    if isinstance(reasons, (list, tuple)) and reasons:
        return [str(reasons[0])]
    return [str(p.get("code") or p.get("reason") or "unknown")]


def _day_rows(records, cfg, day, end):
    mine = [r for r in records if _mine(r, cfg) and _when(r["ts_utc"]) <= end]
    final = _order_final(records, cfg, end)
    decisions, orders, fills, refusals, dry, notes = [], [], [], [], [], {}
    for r in mine:
        if not _on_day(r, day):
            continue
        p, k = r["payload"], r["kind"]
        at = _when(r["ts_utc"]).isoformat()
        if k == "decision":
            d = p.get("decision") if isinstance(p.get("decision"), dict) else {}
            decisions.append({"at": at, "client_order_id": p.get("client_order_id"), "unit": p.get("unit"),
                              "kind": d.get("kind"), "qty": p.get("qty"), "limit_net": d.get("limit_net"),
                              "target_net": d.get("target_net"), "stop_net": d.get("stop_net"),
                              "exit_by": d.get("exit_by"), "max_loss_usd": p.get("max_loss_usd"),
                              "reason": d.get("reason")})
        elif k == "order":
            cid = p.get("client_order_id")
            orders.append({"at": at, "client_order_id": cid, "intent": p.get("intent"), "unit": p.get("unit"),
                           "qty": p.get("qty"), "net_side": p.get("net_side"), "limit_net": p.get("limit_net"),
                           "max_loss_usd": p.get("max_loss_usd"), "status": final.get(cid, "open")})
        elif k == "fill":
            fills.append({"at": _when(p["filled_at"]).isoformat() if p.get("filled_at") else at,
                          "client_order_id": p.get("client_order_id"), "intent": p.get("intent"),
                          "unit": p.get("unit"), "qty": p.get("qty"), "net_side": p.get("net_side"),
                          "net_price": p.get("net_price"), "long_price": p.get("long_price"),
                          "short_price": p.get("short_price"), "fees_usd": p.get("fees_usd", 0)})
        elif k == "refusal":
            refusals.append({"at": at, "client_order_id": p.get("client_order_id"), "command": p.get("command"),
                             "dry": bool(p.get("dry")), "unit": p.get("unit"), "codes": _reason_codes(p),
                             "reasons": [str(x)[:200] for x in (p.get("reasons") or [])][:5]})
        elif k == "note":
            msg = p.get("msg")
            if msg == "dry_run":
                dry.append({"at": at, "unit": p.get("unit"), "qty": p.get("qty"), "command": p.get("command", "open")})
            elif msg in ("send_failed", "close_request", "assignment_seen", "guard_run", "cancel_requested",
                         "cancel_result", "safety_latch_set", "safety_latch_cleared"):
                notes[msg] = notes.get(msg, 0) + 1
    by_code = {}
    for x in refusals:
        for c in x["codes"]:
            by_code[c] = by_code.get(c, 0) + 1
    fee_total = sum((_dec(x["fees_usd"] or 0) for x in fills), ZERO)
    return {"decisions": decisions, "orders": orders, "fills": fills, "fills_count": len(fills),
            "fees_usd": _f(fee_total, 4), "refusals": refusals, "refusals_by_code": dict(sorted(by_code.items())),
            "refusals_total": len(refusals), "dry_runs": dry, "notes": dict(sorted(notes.items()))}


# ---- the units, with the mark and its basis ---------------------------------------------------------------------------

def _last_marks(records, cfg, end):
    """({unit: last marks entry plus its time}, shadow units in the last marks note)."""
    out, shadow = {}, 0
    for r in records:
        p = r["payload"]
        if _mine(r, cfg) and r["kind"] == "note" and p.get("msg") == "marks" and _when(r["ts_utc"]) <= end \
                and isinstance(p.get("units"), dict):
            at = p.get("at") or r["ts_utc"]
            for k, v in p["units"].items():
                if isinstance(v, dict):
                    out[k] = {**v, "at": at}
            shadow = len(p["shadow"]) if isinstance(p.get("shadow"), dict) else 0
    return out, shadow


def _due(u, day):
    """Which of exit_by, target and stop the unit has reached (as scripts/spread_order.py reads them)."""
    out = []
    if u.exit_by and u.exit_by <= day.isoformat():
        out.append("exit_by")
    m = u.last_mark
    if m is not None:
        debit = u.net_side == "debit"
        if u.target_net is not None and (m >= u.target_net if debit else m <= u.target_net):
            out.append("target")
        if u.stop_net is not None and (m <= u.stop_net if debit else m >= u.stop_net):
            out.append("stop")
    return out


def _unit_rows(state, marks, day):
    rows = []
    for u in state.units:
        m = marks.get(u.key, {})
        rows.append({
            "unit": u.key, "underlying": u.underlying, "kind": u.net_side, "right": u.right, "expiry": u.expiry,
            "long_symbol": u.long_symbol, "short_symbol": u.short_symbol, "qty": u.qty, "width": _f(u.width),
            "entry_net": _f(u.entry_net), "mark": _f(u.last_mark), "mark_basis": u.mark_basis,
            "mark_at": m.get("at"), "long_mid": m.get("long_mid"), "short_mid": m.get("short_mid"),
            "value_usd": _f(u.value_usd, 2), "max_loss_usd": _f(u.max_loss_usd, 2), "target_net": _f(u.target_net),
            "stop_net": _f(u.stop_net), "exit_by": u.exit_by, "due": _due(u, day)})
    return rows


def _pot_block(state):
    return {"ok": state.ok, "reason": state.reason, "equity": _f(state.equity, 2), "equity_basis": state.equity_basis,
            "cash": _f(state.cash, 2), "free_cash": _f(state.free_cash, 2),
            "open_spread_risk_usd": _f(state.open_spread_risk_usd, 2),
            "since_start_usd": _f(state.equity - state.pot_usd, 2),
            "since_start_pct": _f((state.equity / state.pot_usd - 1) * 100, 4),
            "day_start_equity": _f(state.day_start_equity, 2), "loss_today_usd": _f(state.loss_today, 2),
            "peak_equity": _f(state.peak, 2), "drawdown_pct": _f(state.drawdown_pct, 4),
            "latches": {**state.latches}, "halt_reason": state.halt_reason, "orders_today": state.orders_today,
            "pending": [{"client_order_id": p.client_order_id, "unit": p.unit, "qty": p.qty, "filled": p.filled,
                         "held_usd": _f(p.max_loss_usd, 2)} for p in state.pending],
            "stale": state.equity_basis in ("stale", "mixed") or any(u.mark_basis == "stale" for u in state.units),
            "warnings": list(state.warnings)}


# ---- the reconcile, leg by leg -----------------------------------------------------------------------------------------

def _num(x):
    return None if x is None else _dec(x)


def _reconcile(records, cfg, end, broker_orders):
    if broker_orders is None:
        return {"checked": False, "reconciled": None, "differences": [], "legs": [], "note": "account not read"}
    ledger, refused, filled, later = {}, set(), {}, set()
    prices = {}          # cid -> {"long": [(qty, price)], "short": [...]}
    net = {}             # leg symbol -> net contracts from the ledger's fills
    legs_of = {}
    for r in records:
        if not _mine(r, cfg):
            continue
        p, kind = r["payload"], r["kind"]
        cid = p.get("client_order_id")
        if _when(r["ts_utc"]) > end:
            if cid:
                later.add(cid)
            continue
        if kind == "order" and cid:
            ledger.setdefault(cid, {"intent": p.get("intent"), "unit": p.get("unit"), "qty": _num(p.get("qty")),
                                    "long": p.get("long_symbol"), "short": p.get("short_symbol")})
        elif kind == "refusal" and cid:
            refused.add(cid)
        elif kind == "note" and cid and p.get("msg") == "order_final" and p.get("status") == NOT_RECEIVED:
            refused.add(cid)
        elif kind == "fill" and cid:
            q = _dec(p["qty"])
            filled[cid] = filled.get(cid, ZERO) + q
            for side in ("long", "short"):
                if p.get(f"{side}_price") is not None:
                    prices.setdefault(cid, {"long": [], "short": []})[side].append((q, _dec(p[f"{side}_price"])))
    for r in records:      # the legs of a fill's order, for the net by symbol
        if _mine(r, cfg) and r["kind"] == "fill" and _when(r["ts_utc"]) <= end:
            o = ledger.get(r["payload"].get("client_order_id"))
            if o:
                q = _dec(r["payload"]["qty"])
                sign = 1 if o["intent"] == "open" else -1
                net[o["long"]] = net.get(o["long"], ZERO) + sign * q
                net[o["short"]] = net.get(o["short"], ZERO) - sign * q
    for c in refused:
        ledger.pop(c, None)
    account = {}
    for o in broker_orders:
        cid = str(_get(o, "client_order_id") or "")
        if cid.startswith(cfg.prefix) and cid not in later:
            account[cid] = o
    diffs, anet = [], {}

    def diff(code, cid, **kw):
        diffs.append({"code": code, "client_order_id": cid, **kw})

    for cid, info in sorted(ledger.items()):
        o = account.get(cid)
        if o is None:
            diff("missing_in_account", cid, unit=info["unit"])
            continue
        oq, ofill = _num(_get(o, "qty")), filled.get(cid, ZERO)
        if oq is not None and info["qty"] is not None and oq != info["qty"]:
            diff("qty_mismatch", cid, ledger_qty=str(info["qty"]), account_qty=str(oq))
        af = _num(_get(o, "filled_qty"))
        if af is not None and af != ofill:
            diff("filled_qty_mismatch", cid, ledger_filled=str(ofill), account_filled=str(af),
                 account_status=_status(_get(o, "status")))
        legs = list(_get(o, "legs") or [])
        if len(legs) != 2:
            diff("legs_not_two", cid, account_legs=len(legs))
            continue
        open_ = info["intent"] == "open"
        want = {info["long"]: ("buy" if open_ else "sell", "long"), info["short"]: ("sell" if open_ else "buy", "short")}
        got = {str(_get(lg, "symbol")): lg for lg in legs}
        for sym in sorted(set(want) - set(got)):
            diff("leg_missing", cid, symbol=sym)
        for sym in sorted(set(got) - set(want)):
            diff("leg_extra", cid, symbol=sym)
        for sym, (side, which) in want.items():
            lg = got.get(sym)
            if lg is None:
                continue
            ls = _status(_get(lg, "side"))
            if ls != side:
                diff("leg_side_mismatch", cid, symbol=sym, ledger=side, account=ls)
            lq, lf = _num(_get(lg, "qty")), _num(_get(lg, "filled_qty")) or ZERO
            if lq is not None and info["qty"] is not None and lq != info["qty"]:
                diff("leg_qty_mismatch", cid, symbol=sym, ledger_qty=str(info["qty"]), account_qty=str(lq))
            if lf != ofill:
                diff("leg_filled_qty_mismatch", cid, symbol=sym, ledger_filled=str(ofill), account_filled=str(lf))
            ap = _num(_get(lg, "filled_avg_price"))
            rows = prices.get(cid, {}).get(which, [])
            if ap is not None and rows and lf > 0:
                tot = sum((q for q, _ in rows), ZERO)
                avg = sum((q * px for q, px in rows), ZERO) / tot
                if abs(avg - ap) > PRICE_TOLERANCE:
                    diff("leg_price_mismatch", cid, symbol=sym, ledger_avg=str(avg.quantize(Decimal("0.0001"))),
                         account_avg=str(ap))
    for cid in sorted(set(account) - set(ledger)):
        diff("extra_in_account", cid, status=_status(_get(account[cid], "status")))
    for cid, o in account.items():
        for lg in _get(o, "legs") or []:
            q = _num(_get(lg, "filled_qty")) or ZERO
            sign = 1 if _status(_get(lg, "side")) == "buy" else -1
            sym = str(_get(lg, "symbol"))
            anet[sym] = anet.get(sym, ZERO) + sign * q
    held = []
    for sym in sorted(set(net) | set(anet)):
        l, a = net.get(sym, ZERO), anet.get(sym, ZERO)
        if l == 0 and a == 0:
            continue
        held.append({"symbol": sym, "ledger": str(l), "account": str(a), "agree": l == a})
        if l != a:
            diff("leg_position_mismatch", None, symbol=sym, ledger=str(l), account=str(a))
    return {"checked": True, "reconciled": not diffs, "differences": diffs, "legs": held,
            "ledger_orders": len(ledger), "account_orders": len(account)}


# ---- SPY beside the pot ------------------------------------------------------------------------------------------------

def _max_dd(values):
    peak, worst = None, 0.0
    for v in values:
        peak = v if peak is None or v > peak else peak
        worst = max(worst, (peak - v) / peak * 100 if peak > 0 else 0.0)
    return worst


def _weekdays(a, b):
    d, out = a, []
    while d <= b:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def _yardstick(records, cfg, start, day, spy_closes):
    """The pot's equity and SPY (the same dollars held in SPY) on the same dates, from the pot's first day to `day`."""
    pot_usd = float(cfg.pot_usd)
    spy = {d: float(c) for d, c in (spy_closes or {}).items() if c and start.isoformat() <= d <= day.isoformat()}
    have = bool(spy)
    dates = sorted(spy) if have else _weekdays(start, day)
    rows = []
    for d in dates:
        s = potmod.compute(records, cfg, _day_end(date.fromisoformat(d)))
        rows.append({"date": d, "pot_equity": _f(s.equity, 2), "pot_basis": s.equity_basis})
    if have:
        base = spy[dates[0]]
        for row in rows:
            row["spy_close"] = spy[row["date"]]
            row["spy_held_usd"] = round(pot_usd * spy[row["date"]] / base, 2)
    pot_vals = [pot_usd] + [r["pot_equity"] for r in rows]
    out = {"available": have, "dates": rows, "pot_max_drawdown_pct": round(_max_dd(pot_vals), 4)}
    if rows:
        out["pot_return_pct"] = round((rows[-1]["pot_equity"] / pot_usd - 1) * 100, 4)
    if have:
        sv = [r["spy_held_usd"] for r in rows]
        out.update({"start_date": dates[0], "end_date": dates[-1], "spy_final_usd": sv[-1],
                    "spy_return_pct": round((sv[-1] / pot_usd - 1) * 100, 4),
                    "spy_max_drawdown_pct": round(_max_dd(sv), 4)})
    return out


def _stage_3(records, cfg, day, end, start, yard):
    filled_orders = len({r["payload"].get("client_order_id") for r in records
                         if _mine(r, cfg) and r["kind"] == "fill" and _when(r["ts_utc"]) <= end})
    days = (day - start).days
    spy_dd = yard.get("spy_max_drawdown_pct")
    dd_pass = None if spy_dd is None else yard["pot_max_drawdown_pct"] <= DRAWDOWN_RATIO * spy_dd
    ret_pass = None if not yard.get("available") or "pot_return_pct" not in yard \
        else yard["pot_return_pct"] >= yard["spy_return_pct"]
    return {"days_since_start": days, "one_month_met": days >= ONE_MONTH_DAYS,
            "filled_orders_so_far": filled_orders, "filled_orders_needed": FILLS_NEEDED,
            "filled_orders_met": filled_orders >= FILLS_NEEDED,
            "pot_max_drawdown_pct": yard["pot_max_drawdown_pct"], "spy_max_drawdown_pct": spy_dd,
            "drawdown_limit_ratio": DRAWDOWN_RATIO, "drawdown_pass": dd_pass,
            "return_at_least_spy": ret_pass, "note": NOTE}


# ---- the report -------------------------------------------------------------------------------------------------------

def build_report(records, cfg, day, spy_closes, broker_orders=None):
    """The day's report dict for the New York date `day`. Raises potmod.PotError on a record the pot cannot make
    sense of. Pure: reads nothing, writes nothing."""
    end = _day_end(day)
    mine = [r for r in records if _mine(r, cfg) and _when(r["ts_utc"]) <= end]
    start = min((_ny(_when(r["ts_utc"])) for r in mine), default=day)
    state = potmod.compute(records, cfg, end)
    if not state.ok:     # pragma: no cover - compute raises, from_ledger fails closed
        raise potmod.PotError(state.reason or "pot not ok")
    marks, shadow = _last_marks(records, cfg, end)
    rows = _day_rows(records, cfg, day, end)
    recon = _reconcile(records, cfg, end, broker_orders)
    yard = _yardstick(records, cfg, start, day, spy_closes)
    return {"schema": SCHEMA, "label": LABEL, "day": day.isoformat(), "start_date": start.isoformat(),
            "broker": cfg.broker, **rows,
            "units": _unit_rows(state, marks, day), "shadow_units": shadow, "pot": _pot_block(state),
            "reconcile": recon, "reconciled": recon["reconciled"], "spy": yard,
            "stage_3": _stage_3(records, cfg, day, end, start, yard)}


def _money(x):
    return "n/a" if x is None else f"${x:,.2f}"


def render_markdown(rep):
    p, s3, rc, y = rep["pot"], rep["stage_3"], rep["reconcile"], rep["spy"]
    lines = []
    if rc["checked"] and not rc["reconciled"]:
        lines += ["# !!! RECONCILE MISMATCH: THE LEDGER AND THE ACCOUNT DISAGREE !!!", ""]
        lines += [f"- **{x['code'].upper()}** " + " ".join(f"{k}={v}" for k, v in x.items() if k != "code" and v is not None)
                  for x in rc["differences"]]
        lines += ["", "Do not open or close anything until they agree.", ""]
    elif not rc["checked"]:
        lines += ["# !!! ACCOUNT NOT READ: THE LEDGER IS UNCONFIRMED !!!" if rep.get("warnings") else
                  "# Account not read (--no-broker)", ""]
    lines += [f"# Options spread pot, {rep['day']} (New York)", "", f"_{rep['label']}_", "",
              f"- Equity {_money(p['equity'])} ({p['since_start_pct']:+.2f}% since {rep['start_date']}), basis "
              f"{p['equity_basis']}{' (STALE marks)' if p['stale'] else ''}; cash {_money(p['cash'])}, free cash "
              f"{_money(p['free_cash'])}, open risk {_money(p['open_spread_risk_usd'])}",
              f"- Day: start {_money(p['day_start_equity'])}, loss {_money(p['loss_today_usd'])}, peak "
              f"{_money(p['peak_equity'])}, drawdown {p['drawdown_pct']:.2f}%",
              f"- Latches: " + ", ".join(f"{k} {'ON' if v else 'off'}" for k, v in p["latches"].items())
              + (f" (halt: {p['halt_reason']})" if p["halt_reason"] else ""),
              f"- Decisions {len(rep['decisions'])}, orders {len(rep['orders'])}, fills {rep['fills_count']} "
              f"(fees {_money(rep['fees_usd'])}), refusals {rep['refusals_total']} {rep['refusals_by_code'] or ''}".rstrip(),
              f"- Notes: {rep['notes'] or 'none'}; dry runs {len(rep['dry_runs'])}; shadow units {rep['shadow_units']}",
              "", "## Open units", ""]
    if not rep["units"]:
        lines.append("None.")
    for u in rep["units"]:
        lines.append(f"- `{u['unit']}` {u['kind']} x{u['qty']}: entry {u['entry_net']}, mark {u['mark']} "
                     f"(basis {u['mark_basis']}{', at ' + str(u['mark_at']) if u['mark_at'] else ''}), value "
                     f"{_money(u['value_usd'])}, max loss {_money(u['max_loss_usd'])}, target {u['target_net']}, stop "
                     f"{u['stop_net']}, exit by {u['exit_by']}" + (f", DUE: {', '.join(u['due'])}" if u["due"] else ""))
    for title, key, cols in (
            ("Decisions", "decisions", ("at", "unit", "kind", "qty", "limit_net", "reason")),
            ("Orders", "orders", ("at", "client_order_id", "intent", "unit", "qty", "limit_net", "status")),
            ("Fills", "fills", ("at", "client_order_id", "intent", "unit", "qty", "net_price", "long_price",
                                "short_price", "fees_usd")),
            ("Refusals", "refusals", ("at", "command", "unit", "codes"))):
        lines += ["", f"## {title}", ""]
        lines += [f"- " + "; ".join(f"{c} {x.get(c)}" for c in cols) for x in rep[key]] or []
        if not rep[key]:
            lines.append("None.")
    lines += ["", "## Reconcile (ledger against the account's orders, leg by leg)", ""]
    if not rc["checked"]:
        lines.append("Account not read.")
    elif rc["reconciled"]:
        lines.append(f"Reconciled: {rc['ledger_orders']} ledger orders, {rc['account_orders']} account orders, every leg agrees.")
    else:
        lines.append(f"MISMATCH: {len(rc['differences'])} difference(s), listed at the top.")
    for g in rc.get("legs", []):
        lines.append(f"- leg {g['symbol']}: ledger {g['ledger']}, account {g['account']} " + ("ok" if g["agree"] else "DIFFERENT"))
    lines += ["", "## SPY beside the pot (the same dollars, the same dates)", ""]
    if not y["available"]:
        lines.append("SPY closes not available.")
    else:
        lines.append(f"- Pot {y.get('pot_return_pct'):+.2f}% (max drawdown {y['pot_max_drawdown_pct']:.2f}%); SPY held "
                     f"{_money(y['spy_final_usd'])} ({y['spy_return_pct']:+.2f}%, max drawdown {y['spy_max_drawdown_pct']:.2f}%)")
        lines += ["", "| date | pot equity | SPY close | SPY held |", "|---|---|---|---|"]
        lines += [f"| {r['date']} | {_money(r['pot_equity'])} | {r['spy_close']} | {_money(r['spy_held_usd'])} |"
                  for r in y["dates"]]
    lines += ["", f"- Stage 3: day {s3['days_since_start']}, filled orders {s3['filled_orders_so_far']}/"
                  f"{s3['filled_orders_needed']}, pot drawdown {s3['pot_max_drawdown_pct']:.2f}% vs SPY "
                  f"{s3['spy_max_drawdown_pct']}% (pass {s3['drawdown_pass']}), return at least SPY's "
                  f"{s3['return_at_least_spy']}. {s3['note']}"]
    if rep.get("warnings"):
        lines += ["", "Warnings: " + "; ".join(rep["warnings"])]
    return "\n".join(lines) + "\n"


def run(a, d, env):
    now = d.now()
    today = _ny(now)
    try:
        day = today if a.day is None else date.fromisoformat(a.day)
    except ValueError:
        raise UsageError("usage: --day must be YYYY-MM-DD")
    if day > today:
        raise UsageError("usage: --day is in the future")
    try:
        cfg = sconfig.load(d.config_path)
        records = _read_ledger(a.ledger)
    except Exception as e:
        return {"ok": False, "error": "ledger_or_config_unreadable", "error_type": type(e).__name__,
                "reason": str(e)[:200]}, 1
    mine = [r for r in records if _mine(r, cfg)]
    start = min((_ny(_when(r["ts_utc"])) for r in mine), default=day)
    start = min(start, day)
    warnings = []
    try:
        spy = (d.spy_closes or _real_spy_closes(env))(start, day)
    except Exception as e:
        spy, _ = {}, warnings.append(f"spy closes not read: {type(e).__name__}")
    orders = None
    if not a.no_broker:
        try:
            orders = (d.broker_orders or _real_broker_orders(env, cfg.prefix))(
                datetime.combine(start, time.min, tzinfo=NY).astimezone(UTC) - timedelta(days=1))
        except Exception as e:
            warnings.append(f"account not read: {type(e).__name__}")
    try:
        rep = build_report(records, cfg, day, spy, orders)
    except Exception as e:
        return {"ok": False, "error": "report_failed", "error_type": type(e).__name__, "reason": str(e)[:200]}, 1
    rep["warnings"] = warnings
    rep["generated_at"] = now.astimezone(UTC).isoformat()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    jp, mp = out / f"{day.isoformat()}.json", out / f"{day.isoformat()}.md"
    _write_atomic(jp, json.dumps(rep, indent=2, allow_nan=False, default=str) + "\n")
    _write_atomic(mp, render_markdown(rep))
    unread = not a.no_broker and orders is None
    bad = rep["reconcile"]["checked"] and not rep["reconcile"]["reconciled"]
    res = {"ok": not (bad or unread), "day": day.isoformat(), "label": "paper", "json": _shown(jp),
           "markdown": _shown(mp), "fills": rep["fills_count"], "equity": rep["pot"]["equity"],
           "open_units": len(rep["units"]), "reconciled": rep["reconciled"], "stage_3": rep["stage_3"],
           "warnings": warnings}
    if bad:
        res["loud"] = ("RECONCILE MISMATCH: the ledger and the account's osp- orders disagree on "
                       f"{len(rep['reconcile']['differences'])} point(s); see the report")
    elif unread:
        res["loud"] = "ACCOUNT NOT READ: the ledger is not confirmed against the account"
    return res, 1 if (bad or unread) else 0


@calllog.logged("spread_report")
def main(argv=None, env=None, out=None, deps=None):
    out = sys.stdout if out is None else out
    try:
        ap = _Parser(prog="spread_report.py", description=__doc__.split("\n")[0])
        ap.add_argument("--ledger", default=str(DEFAULT_LEDGER))
        ap.add_argument("--day", default=None, help="the New York date (default: today)")
        ap.add_argument("--no-broker", action="store_true", help="do not read the account's orders")
        ap.add_argument("--out", default=str(DEFAULT_OUT))
        a = ap.parse_args(argv)
        env = os.environ if env is None else env
        d = deps or Deps()
        d.now = d.now or (lambda: datetime.now(UTC))
        result, code = run(a, d, env)
    except UsageError as e:
        result, code = {"error": str(e)}, 2
    except Exception as e:
        result, code = {"error": "unexpected error", "error_type": type(e).__name__}, 2
    print(json.dumps(result, allow_nan=False, default=str), file=out)
    return code


if __name__ == "__main__":
    sys.exit(main())
