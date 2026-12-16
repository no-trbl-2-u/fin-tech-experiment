"""The day's report for the crypto day-trading pot (spec 37, chunk 37.9, A9).

Pure and read only. build_report(records, cfg, day, marks, spy_closes, btc_closes, broker_orders=None) turns the pot's
ledger records (only payloads whose broker is cfg.broker count) into one JSON-able dict for the UTC `day`:

  trades        each round trip that was entered, or exited, on the day or is still open at the day's end: symbol,
                entry time and price, qty (coins held after the buy fee), stop, target, exit time and price, outcome
                (target | stop | flatten | manual | open), pnl_usd after fees (None while open, unless a mark is
                given, then the unrealized figure), r_multiple (pnl / (coins bought x (entry - stop))).
  fills, fees   the day's fill count; fees in USD (the buy's fee is taken in the coin and valued at the fill price:
                qty x price x fee_taker_bps/10000, or the record's fee_usd) and the coins taken.
  refusals      by reason (the record's "code", else "reason", else "unknown"); a probe's refusal (chunk 37.23) is
                counted as "probe: <reason>".
  probes        how many probe orders were sent on the day (chunk 37.23). A probe is a limit buy that is cancelled at
                once: no trade, no fill, not in the reconcile. One that filled is a real fill and a real trade, and
                its trade row says probe true.
  pot           equity at the UTC day's end, since start, the day's realized profit and loss, latches (pot.compute).
  reconcile     each ledger cdt- order (order and stop_placed records) against the account's cdt- orders when
                broker_orders is given: missing_in_account, extra_in_account, qty_mismatch, status_mismatch. A
                refused order, or a send whose order_final note says not_received (the send raised and Alpaca has no
                such order), is not expected in the account (the 114 refused sends of 2026-12-13 and 14 were).
  spy, btc      the same $2,000 held from the pot's first day to `day` (SPY from the closes passed, BTC from the daily
                closes passed): final value, return, max drawdown, dates used.
  stage_3       days since start, fills so far (need 30), the pot's max drawdown against SPY's on the same dates
                (pass at or under 75% of SPY's), and the note that it is a plumbing and gross-failure check.

Outcome of a sell: a sell whose client order id is a stop_placed id is "stop"; a target_sell record's id (or the next
sell of that symbol after a target_sell record with no id) is "target"; an id holding "flat", or a fill at or after
cfg.flat_from UTC, is "flatten"; anything else is "manual". broker_orders is a list of dicts (or objects) with
client_order_id, status, qty, filled_qty, side, symbol. This module does not import engine.daytrade.
"""
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from engine.cryptotrade import pot as potmod
from engine.cryptotrade.pot import order_fields, record_kind

UTC = timezone.utc
SCHEMA = 1
ZERO = Decimal(0)
DUST = potmod.DUST
FILLS_NEEDED = 30
DRAWDOWN_RATIO = 0.75
ONE_MONTH_DAYS = 30
QTY_TOLERANCE = Decimal("1e-8")
QTY_STEP = Decimal("1e-9")      # Alpaca's crypto quantity step: a sale floors to it, so each can leave under one step
NOT_RECEIVED = "not_received"   # engine.alpaca_adapter.NOT_RECEIVED: an order_final of a send Alpaca never received
NOTE = "Plumbing and gross-failure check, not an edge test (charter stage 3, ADR-0037)."


def _when(ts):
    return datetime.fromisoformat(str(ts).replace("Z", "+00:00")).astimezone(UTC)


def _day_end(day):
    return datetime.combine(day, time.max, tzinfo=UTC)


def _dec(x):
    return Decimal(str(x))


def _f(x, places=8):
    return None if x is None else round(float(x), places)


def _mine(r, cfg):
    p = r.get("payload")
    return isinstance(p, dict) and p.get("broker") == cfg.broker


def _fill_date(r):
    p = r["payload"]
    return _when(p["filled_at"] if p.get("filled_at") else r["ts_utc"])


PROBE_PREFIX = "cdt-probe-"


def _is_probe(p):
    """An `order` or `refusal` payload of the labelled probe (chunk 37.23)."""
    return p.get("probe") is True or str(p.get("client_order_id") or "").startswith(PROBE_PREFIX)


def _reason(p):
    for k in ("code", "reason"):
        if isinstance(p.get(k), str) and p[k]:
            return p[k]
    for k in ("codes", "reasons"):
        v = p.get(k)
        if isinstance(v, (list, tuple)) and v and isinstance(v[0], str):
            return v[0]
    return "unknown"


# ---- trades and fees ------------------------------------------------------------------------------------------------

def _classify(p, t, cfg, stop_ids, target_ids, pending_target):
    coid = p.get("client_order_id") or ""
    if coid in stop_ids:
        return "stop"
    if coid in target_ids or pending_target.get(p["symbol"]):
        pending_target[p["symbol"]] = False
        return "target"
    if "flat" in coid.lower() or t.time() >= cfg.flat_from:
        return "flatten"
    return "manual"


def _trades_and_fees(records, cfg, end):
    keep = 1 - _dec(cfg.fee_taker_bps) / 10000
    fee_rate = _dec(cfg.fee_taker_bps) / 10000
    order_info, stop_ids, target_ids = {}, set(), set()
    open_t, trades, fills, pending_target = {}, [], [], {}
    for r in records:
        if not _mine(r, cfg) or _when(r["ts_utc"]) > end:
            continue
        kind, p = record_kind(r), r["payload"]
        if kind == "order" and p.get("client_order_id"):
            order_info[p["client_order_id"]] = {**order_fields(p), **{k: v for k, v in p.items() if k != "order"}}
        elif kind == "stop_placed":
            if p.get("client_order_id"):
                stop_ids.add(p["client_order_id"])
            tr = open_t.get(p.get("symbol"))
            if tr is not None and tr["stop"] is None:     # the first stop placed after the buy is the trade's stop
                tr["stop"] = p.get("stop_price")
        elif kind == "target_sell":
            if p.get("client_order_id"):
                target_ids.add(p["client_order_id"])
            else:
                pending_target[p.get("symbol")] = True
        elif kind == "fill":
            sym, side = p["symbol"], p["side"]
            q, px, t = _dec(p["qty"]), _dec(p["price"]), _fill_date(r)
            from_probe = p.get("probe") is True or str(p.get("client_order_id") or "").startswith(PROBE_PREFIX)
            fee_usd = None if p.get("fee_usd") is None else _dec(p["fee_usd"])
            if side == "buy":
                fee = q * px * fee_rate if fee_usd is None else fee_usd
                coins = q * keep if fee_usd is None else q - fee_usd / px
                fills.append({"t": t, "side": side, "fee_usd": fee, "fee_coin": q - coins})
                tr = open_t.get(sym)
                if tr is None:
                    oi = order_info.get(p.get("client_order_id"), {})
                    stop = oi.get("stop_price")    # else the stop_placed after this buy; never an earlier trade's
                    tr = open_t[sym] = {
                        "symbol": sym, "entry_time": t, "bought": ZERO, "paid": ZERO, "held": ZERO, "proceeds": ZERO,
                        "sold": ZERO, "sold_cost": ZERO, "fees": ZERO, "stop": stop, "target": oi.get("target_price"),
                        "exit_time": None, "exit_value": ZERO, "outcome": None, "client_order_id": p.get("client_order_id"),
                        "probe": from_probe}
                tr["bought"] += q
                tr["paid"] += q * px
                tr["held"] += coins
                tr["fees"] += fee
                tr["entry_px"] = tr["paid"] / tr["bought"]
            else:
                fee = q * px * fee_rate if fee_usd is None else fee_usd
                fills.append({"t": t, "side": side, "fee_usd": fee, "fee_coin": ZERO})
                tr = open_t.get(sym)
                if tr is None:
                    continue    # the pot itself refuses a sell of coins it does not hold
                outcome = _classify(p, t, cfg, stop_ids, target_ids, pending_target)
                tr["proceeds"] += q * px - fee
                tr["exit_value"] += q * px
                tr["sold"] += q
                tr["sales"] = tr.get("sales", 0) + 1
                tr["fees"] += fee
                tr["exit_time"], tr["outcome"] = t, outcome
                # the coins held are the buy less a fee taken at more decimals than a sale's floored quantity: under
                # one step a sale left is nothing (2026-12-15: 0.0206954 bought, 0.020643661 sold, 5e-10 left, and the
                # trade stayed open into the next day's buys)
                if tr["sold"] >= tr["held"] - DUST - QTY_STEP * tr["sales"]:
                    tr["exit_px"] = tr["exit_value"] / tr["sold"]
                    tr["closed"] = True
                    trades.append(open_t.pop(sym))
    return trades, list(open_t.values()), fills


def _trade_row(tr, marks, cfg):
    closed = tr.get("closed", False)
    pnl = None
    if closed:
        pnl = tr["proceeds"] - tr["paid"]
    else:
        m = marks.get(tr["symbol"])
        if m is not None:
            left = tr["held"] - tr["sold"]
            pnl = tr["proceeds"] + left * _dec(m) - tr["paid"]
    r_mult = None
    if pnl is not None and tr["stop"] is not None:
        risk = tr["bought"] * (tr["entry_px"] - _dec(tr["stop"]))
        if risk > 0:
            r_mult = pnl / risk
    return {"symbol": tr["symbol"], "client_order_id": tr["client_order_id"],
            "entry_time": tr["entry_time"].isoformat(), "entry_price": _f(tr["entry_px"]),
            "qty": _f(tr["held"], 12), "stop": _f(tr["stop"]) if tr["stop"] is not None else None,
            "target": _f(tr["target"]) if tr["target"] is not None else None,
            "exit_time": tr["exit_time"].isoformat() if closed else None,
            "exit_price": _f(tr["exit_px"]) if closed else None,
            "outcome": tr["outcome"] if closed else "open",
            "pnl_usd": _f(pnl, 4), "pnl_is_unrealized": bool(pnl is not None and not closed),
            "r_multiple": _f(r_mult, 3), "fees_usd": _f(tr["fees"], 4), **({"probe": True} if tr.get("probe") else {})}


# ---- the reconcile ----------------------------------------------------------------------------------------------------

def _get(o, k):
    return o.get(k) if isinstance(o, dict) else getattr(o, k, None)


def _status(s):
    s = str(getattr(s, "value", s) or "").lower()
    return s.rsplit(".", 1)[-1]


def _reconcile(records, cfg, end, broker_orders):
    if broker_orders is None:
        return {"checked": False, "reconciled": None, "differences": [], "note": "account not read"}
    ledger, refused, filled, later = {}, set(), {}, set()
    probes = {r["payload"].get("client_order_id") for r in records
              if _mine(r, cfg) and record_kind(r) == "order" and _is_probe(r["payload"])}
    for r in records:
        if not _mine(r, cfg):
            continue
        if _when(r["ts_utc"]) > end:
            later.add(r["payload"].get("client_order_id"))     # sent after the day: neither expected nor extra
            continue
        p, kind = r["payload"], record_kind(r)
        coid = p.get("client_order_id")
        if kind in ("order", "stop_placed") and coid:
            o = order_fields(p) if kind == "order" else p
            ledger.setdefault(coid, {"kind": kind, "symbol": o.get("symbol"), "qty": o.get("qty")})
        elif kind == "refusal" and coid:
            refused.add(coid)
        elif kind == "note" and coid and p.get("msg") == "order_final" and p.get("status") == NOT_RECEIVED:
            refused.add(coid)          # a send that raised and that Alpaca never received: as a refusal
        elif kind == "fill" and coid:
            filled[coid] = filled.get(coid, ZERO) + _dec(p["qty"])
    for c in refused:
        ledger.pop(c, None)
    for c in probes:             # a probe is cancelled at once: neither expected nor extra, unless it filled
        if c not in filled:
            ledger.pop(c, None)
    account = {}
    for o in broker_orders:
        coid = str(_get(o, "client_order_id") or "")
        if coid.startswith(cfg.client_order_id_prefix) and coid not in later and (coid not in probes or coid in filled):
            account[coid] = o
    diffs = []
    for coid, info in sorted(ledger.items()):
        o = account.get(coid)
        if o is None:
            diffs.append({"code": "missing_in_account", "client_order_id": coid, "symbol": info["symbol"]})
            continue
        st = _status(_get(o, "status"))
        if info["qty"] is not None and _get(o, "qty") is not None \
                and abs(_dec(info["qty"]) - _dec(_get(o, "qty"))) > QTY_TOLERANCE:
            diffs.append({"code": "qty_mismatch", "client_order_id": coid, "ledger_qty": str(_dec(info["qty"])),
                          "account_qty": str(_dec(_get(o, "qty")))})
        in_ledger = coid in filled
        if in_ledger and st != "filled":
            diffs.append({"code": "status_mismatch", "client_order_id": coid, "ledger": "filled", "account": st})
        elif not in_ledger and st in ("filled", "partially_filled"):
            diffs.append({"code": "status_mismatch", "client_order_id": coid, "ledger": "no fill", "account": st})
        elif in_ledger and _get(o, "filled_qty") is not None \
                and abs(filled[coid] - _dec(_get(o, "filled_qty"))) > QTY_TOLERANCE:
            diffs.append({"code": "qty_mismatch", "client_order_id": coid, "ledger_filled_qty": str(filled[coid]),
                          "account_filled_qty": str(_dec(_get(o, "filled_qty")))})
    for coid in sorted(set(account) - set(ledger)):
        diffs.append({"code": "extra_in_account", "client_order_id": coid,
                      "symbol": _get(account[coid], "symbol"), "status": _status(_get(account[coid], "status"))})
    return {"checked": True, "reconciled": not diffs, "differences": diffs, "ledger_orders": len(ledger),
            "account_orders": len(account)}


# ---- SPY, BTC and the drawdown ----------------------------------------------------------------------------------------

def _max_dd(values):
    peak, worst = None, 0.0
    for v in values:
        peak = v if peak is None or v > peak else peak
        worst = max(worst, (peak - v) / peak * 100 if peak > 0 else 0.0)
    return worst


def _held(closes, start, day, pot_usd):
    """The pot's dollars held in an asset over [start, day] by the closes on the dates the series has."""
    dates = sorted(d for d in (closes or {}) if start.isoformat() <= d <= day.isoformat() and closes[d])
    if len(dates) < 1:
        return {"available": False}
    base = float(closes[dates[0]])
    vals = [pot_usd * float(closes[d]) / base for d in dates]
    return {"available": True, "start_date": dates[0], "end_date": dates[-1], "dates": len(dates),
            "start_close": float(closes[dates[0]]), "end_close": float(closes[dates[-1]]),
            "final_usd": round(vals[-1], 2), "return_pct": round((vals[-1] / pot_usd - 1) * 100, 4),
            "max_drawdown_pct": round(_max_dd(vals), 4), "_dates": dates, "_values": vals}


def _pot_curve(records, cfg, start, day, marks, btc_closes):
    """[(date, equity)] at each UTC day's end from start to day, starting from the pot's dollars."""
    out, d = [], start
    while d <= day:
        m = dict(marks) if d == day else ({"BTC/USD": btc_closes[d.isoformat()]}
                                          if (btc_closes or {}).get(d.isoformat()) else {})
        s = potmod.compute(records, cfg, _day_end(d), m)
        out.append((d, s.equity))
        d += timedelta(days=1)
    return out


# ---- the report -------------------------------------------------------------------------------------------------------

def build_report(records, cfg, day, marks, spy_closes, btc_closes, broker_orders=None):
    """The day's report dict (see the module docstring). `day` is a UTC date. Raises potmod.CryptoPotError on a
    record the pot cannot make sense of."""
    marks = marks or {}
    end = _day_end(day)
    mine = [r for r in records if _mine(r, cfg) and _when(r["ts_utc"]) <= end]
    state = potmod.compute(records, cfg, end, marks)
    start = min((_when(r["ts_utc"]).date() for r in mine), default=day)
    trades, open_trades, fills = _trades_and_fees(records, cfg, end)
    rows = []
    for tr in trades + open_trades:
        if tr["entry_time"].date() == day or (tr.get("closed") and tr["exit_time"].date() == day) or not tr.get("closed"):
            rows.append(_trade_row(tr, marks, cfg))
    rows.sort(key=lambda x: x["entry_time"])
    today = [f for f in fills if f["t"].date() == day]
    refusals = {}
    for r in mine:
        if record_kind(r) == "refusal" and _when(r["ts_utc"]).date() == day:
            k = _reason(r["payload"])
            if _is_probe(r["payload"]):
                k = f"probe: {k}"
            refusals[k] = refusals.get(k, 0) + 1
    probes_sent = sum(1 for r in mine if record_kind(r) == "order" and _is_probe(r["payload"])
                      and _when(r["ts_utc"]).date() == day)
    fills_total = sum(1 for r in mine if record_kind(r) == "fill")
    pot_usd = float(cfg.pot_usd)
    curve = _pot_curve(records, cfg, start, day, marks, btc_closes)
    pot_dd = _max_dd([pot_usd] + [float(e) for _d, e in curve])
    spy, btc = _held(spy_closes, start, day, pot_usd), _held(btc_closes, start, day, pot_usd)
    days_since = (day - start).days
    if spy["available"]:
        dd_pass = pot_dd <= DRAWDOWN_RATIO * spy["max_drawdown_pct"]
    else:
        dd_pass = None
    stage3 = {"days_since_start": days_since, "one_month_met": days_since >= ONE_MONTH_DAYS,
              "fills_so_far": fills_total, "fills_needed": FILLS_NEEDED, "fills_met": fills_total >= FILLS_NEEDED,
              "pot_max_drawdown_pct": round(pot_dd, 4),
              "spy_max_drawdown_pct": spy.get("max_drawdown_pct"), "drawdown_limit_ratio": DRAWDOWN_RATIO,
              "drawdown_pass": dd_pass, "note": NOTE}
    for h in (spy, btc):
        h.pop("_dates", None)
        h.pop("_values", None)
    recon = _reconcile(records, cfg, end, broker_orders)
    return {
        "schema": SCHEMA, "day": day.isoformat(), "start_date": start.isoformat(), "broker": cfg.broker,
        "trades": rows, "fills": len(today),
        "fees": {"usd": _f(sum((f["fee_usd"] for f in today), ZERO), 4),
                 "coin_qty": _f(sum((f["fee_coin"] for f in today), ZERO), 12)},
        "refusals": dict(sorted(refusals.items())), "refusals_total": sum(refusals.values()),
        "probes": probes_sent,
        "pot": {"ok": state.ok, "equity": _f(state.equity, 4), "equity_basis": state.equity_basis,
                "since_start_usd": _f(state.equity - Decimal(str(cfg.pot_usd)), 4),
                "since_start_pct": _f((state.equity / Decimal(str(cfg.pot_usd)) - 1) * 100, 4),
                "realized_today": _f(state.realized_today, 4), "realized_total": _f(state.realized_total, 4),
                "open_positions": [{"symbol": p.symbol, "qty": _f(p.qty, 12)} for p in state.positions],
                "latches": state.latches, "entries_blocked": state.entries_blocked,
                "block_reasons": state.block_reasons, "drawdown_pct": _f(state.drawdown_pct, 4),
                "warnings": state.warnings},
        "reconcile": recon, "reconciled": recon["reconciled"],
        "spy": spy, "btc": btc, "stage_3": stage3,
    }


def render_markdown(rep):
    p, s3 = rep["pot"], rep["stage_3"]
    lines = [f"# Crypto pot, {rep['day']} (UTC)", "",
             f"- Equity ${p['equity']:.2f} ({p['since_start_pct']:+.2f}% since {rep['start_date']}); "
             f"realized today ${p['realized_today']:+.2f}",
             f"- Trades {len(rep['trades'])}, fills {rep['fills']}, fees ${rep['fees']['usd']:.2f}, "
             f"refusals {rep['refusals_total']} {rep['refusals'] or ''}".rstrip(),
             *([f"- Probes (limit buys cancelled at once, not trades) {rep['probes']}"] if rep.get("probes") else []),
             f"- Latches: {p['latches']}"]
    for t in rep["trades"]:
        lines.append(f"  - {t['symbol']}{' (probe fill)' if t.get('probe') else ''} {t['outcome']}: in {t['entry_price']} out {t['exit_price']}, "
                     f"P&L {t['pnl_usd']}, R {t['r_multiple']}")
    rc = rep["reconcile"]
    lines.append("- Reconcile: " + ("account not read" if not rc["checked"] else
                                    "reconciled" if rc["reconciled"] else f"{len(rc['differences'])} difference(s)"))
    for k in ("spy", "btc"):
        h = rep[k]
        lines.append(f"- {k.upper()} held: " + (f"${h['final_usd']:.2f} ({h['return_pct']:+.2f}%), max drawdown "
                                                f"{h['max_drawdown_pct']:.2f}%" if h["available"] else "not available"))
    lines.append(f"- Stage 3: day {s3['days_since_start']}, fills {s3['fills_so_far']}/{s3['fills_needed']}, "
                 f"pot drawdown {s3['pot_max_drawdown_pct']:.2f}% vs SPY {s3['spy_max_drawdown_pct']}% "
                 f"(pass {s3['drawdown_pass']}). {s3['note']}")
    return "\n".join(lines) + "\n"
