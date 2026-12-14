"""A broker that keeps refusing (spec 37, chunk 37.21, A?refusal-backoff). Standard library only.

state(records, broker_name, now) reads the pot's ledger records, in order, and says whether the last
`needed` (3) sends that raised carried the same HTTP status from 400 to 499 and the same broker code, with no
accepted order between them. Then the pot is `broker_refusing`: the scripts stop resending, and let one probe a
coin through every `probe_minutes` (30). The first accepted order ends it.

A raised send is the ledger note "submit outcome unknown" (chunk 37.20) with http_status, broker_code. A note with
no http_status key (written before 37.20) counts as no HTTP answer. The note does not name the coin: the `order`
record just before it, under the same client_order_id, does.

An accepted order is a record that shows Alpaca took an order of this pot: a `fill`, a note "order submitted, not
yet filled" or "stop_placed", or a note "order_final" with an order_id that closes a send which had raised (the
lookup found the order: Alpaca took it after all). An order_final for an order accepted earlier (a stop that was
cancelled, say) shows no new acceptance and is ignored; so is a not_received final, with a null order_id, which is
how a refused send is closed.

Any raised send with another status or code, a 5xx, or no HTTP answer ends the run.
"""
from datetime import datetime, timedelta, timezone

PROBE_MINUTES = 30
NEEDED = 3
CODE = "broker_refusing"
UNKNOWN_MSG = "submit outcome unknown"
_ACCEPT_MSGS = ("order submitted, not yet filled", "stop_placed")


def _parse(ts):
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _iso(dt):
    return dt.astimezone(timezone.utc).isoformat()


def _kind(payload):
    """The kind of order an `order` record sent: "stop" (stop_limit or stop), else its side "buy" or "sell", else
    None (unreadable: it never blocks anything)."""
    o = payload.get("order") if isinstance(payload.get("order"), dict) else {}
    t = payload.get("type") or o.get("order_type")
    if t in ("stop_limit", "stop"):
        return "stop"
    side = o.get("side")
    return side if side in ("buy", "sell") else None


def _is_accept(kind, p, raised):
    if kind == "fill":
        return True
    if kind != "note":
        return False
    msg = p.get("msg")
    if msg in _ACCEPT_MSGS:
        return True
    return msg == "order_final" and p.get("order_id") is not None and p.get("client_order_id") in raised


def _refusal_key(p):
    """(http_status, broker_code) of a raised send when it is a 4xx answer, else None."""
    hs = p.get("http_status")
    if isinstance(hs, bool) or not isinstance(hs, int) or not 400 <= hs <= 499:
        return None
    bc = p.get("broker_code")
    if isinstance(bc, bool) or not (bc is None or isinstance(bc, int)):
        return None
    return hs, bc


def state(records, broker_name, now, probe_minutes=PROBE_MINUTES, needed=NEEDED):
    """None, or {http_status, broker_code, count, since, last, probes, next_try} for the trailing run of
    identical 4xx refusals of at least `needed` sends. `now` is accepted for symmetry and is not read."""
    symbols = {}          # client_order_id -> (symbol, kind), from the order records
    run = []              # [(key, ts, symbol)]
    raised = set()        # client_order_ids of every raised send seen
    for r in records:
        p = r.get("payload")
        if not isinstance(p, dict) or p.get("broker") != broker_name:
            continue
        kind = r.get("kind")
        if kind == "order":
            o = p.get("order")
            if isinstance(o, dict) and isinstance(p.get("client_order_id"), str):
                symbols[p["client_order_id"]] = (o.get("symbol"), _kind(p))
            continue
        if kind == "note" and p.get("msg") == UNKNOWN_MSG:
            raised.add(p.get("client_order_id"))
        if _is_accept(kind, p, raised):
            run = []
        elif kind == "note" and p.get("msg") == UNKNOWN_MSG:
            key = _refusal_key(p)
            if key is None:
                run = []
            else:
                if run and run[-1][0] != key:
                    run = []
                run.append((key, r.get("ts_utc"), *symbols.get(p.get("client_order_id"), (None, None))))
    if len(run) < needed:
        return None
    (hs, bc) = run[-1][0]
    probes, next_try = {}, {}
    for _k, ts, sym, kind in run:
        t = _parse(ts)
        if sym is None or kind is None or t is None:
            continue
        probes.setdefault(sym, {})[kind] = _iso(t)
        next_try.setdefault(sym, {})[kind] = _iso(t + timedelta(minutes=probe_minutes))
    return {"http_status": hs, "broker_code": bc, "count": len(run), "since": run[0][1], "last": run[-1][1],
            "probes": probes, "next_try": next_try}


def may_send(st, symbol, kind, now):
    """True when there is no state, the coin has no refused send of this kind ("stop", "sell" or "buy") in the run,
    or that kind's next_try has come. Each kind has its own clock: a refused stop does not block a market sell."""
    if not st:
        return True
    nt = st["next_try"].get(symbol, {}).get(kind)
    if nt is None:
        return True
    return now >= _parse(nt)


def last_probe_due(st, now, probe_minutes=PROBE_MINUTES):
    """True when `probe_minutes` have passed since the run's last refused send."""
    t = _parse(st["last"])
    return t is None or now >= t + timedelta(minutes=probe_minutes)


def public(st):
    """The part a status or refresh prints."""
    if not st:
        return None
    return {k: st[k] for k in ("http_status", "broker_code", "count", "since", "last", "next_try")}
