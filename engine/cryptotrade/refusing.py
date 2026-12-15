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

The probe (chunk 37.23). While the state holds, `buy` is always refused. `refresh` sends one probe when the pot holds
no coin (dust aside) and `probe_minutes` have passed since the run's last refused send: a limit buy, gtc, at half the
coin's bid and worth about $10 there, under the client order id `cdt-probe-<UTC date>-<uuid8>`. No probe goes inside
`probe_minutes` of the last probe attempt of ANY outcome (`last_probe_attempt`: the newest `order` or `refusal` record
with probe true) nor of the run's last refused send (`probe_due_at` takes the later). A probe is never an
entry: it has no decision record and the pot, the report and the weekly counts do not count it. Its ledger records,
all with the pot's `broker` key:

  order     {order: {symbol, side "buy", qty, est_price (the limit), asset_class "crypto", order_type "limit"},
             client_order_id, sent_as "qty", type "limit", qty_str, limit_price, probe: true}     always written first
  A send that raised (the usual way while the broker refuses):
  note      {msg "submit outcome unknown", error, http_status, broker_code, request_id, broker_message,
             client_order_id}                          in `state` it counts as kind "probe": count +1, `last` moves
  A send Alpaca took (an order id came back):
  note      {msg "order submitted, not yet filled", order_id, status, client_order_id}      ends the state
  note      {msg "probe_accepted", order_id, client_order_id, symbol, limit_price, qty}    ends the state
  note      cancel_requested, cancel_result, cancel_confirmed                               the adapter's own notes
  note      {msg "probe_cancelled", order_id, client_order_id, symbol, status}              the cancel is confirmed
         or {msg "probe_cancel_failed", order_id, client_order_id, symbol, reason}          `open_probes` lists it, and
                                                      the next `refresh` and the flatten try the cancel again first
         or {msg "probe_filled", order_id, client_order_id, symbol, filled_qty}             it filled before the cancel
  fill      {..., probe: true}                          a probe that filled is a real fill and a real position
  refusal   {..., probe: true}                          the governor, the stop flag or Alpaca refused it at once

`unsettled_raised_probes(records, broker_name)` is every probe whose send raised and that has no `order_final` yet: Alpaca
may have taken it. `refresh` then reads the open orders once and cancels a probe-prefixed one that `open_probes` does
not list, after writing its `probe_accepted` note (so the ledger shows it).
`open_probes(records, broker_name)` is every `probe_accepted` with no later `probe_cancelled`, `probe_filled` or
`order_final` for the same order id.
"""
from datetime import datetime, timedelta, timezone

PROBE_MINUTES = 30
NEEDED = 3
CODE = "broker_refusing"
UNKNOWN_MSG = "submit outcome unknown"
_ACCEPT_MSGS = ("order submitted, not yet filled", "stop_placed", "probe_accepted")
PROBE_COID_PREFIX = "cdt-probe-"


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
    if payload.get("probe") is True:
        return "probe"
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
            "last_symbol": run[-1][2], "probes": probes, "next_try": next_try}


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


def probe_next_try(st, probe_minutes=PROBE_MINUTES):
    """ISO time of the next probe the run allows: `probe_minutes` after its last refused send (None when unreadable)."""
    t = _parse(st["last"])
    return None if t is None else _iso(t + timedelta(minutes=probe_minutes))


def last_probe_attempt(records, broker_name):
    """The newest time (aware datetime) of an `order` or `refusal` record of the pot with probe true, whatever became
    of it (raised, refused by the governor or the stop flag, rejected at once, accepted); None when there is none."""
    best = None
    for r in records:
        p = r.get("payload")
        if r.get("kind") not in ("order", "refusal") or not isinstance(p, dict) or p.get("probe") is not True \
                or p.get("broker") != broker_name:
            continue
        t = _parse(r.get("ts_utc"))
        if t is not None and (best is None or t > best):
            best = t
    return best


def probe_due_at(st, records, broker_name, probe_minutes=PROBE_MINUTES):
    """ISO time the next probe may go: `probe_minutes` after the later of the run's last refused send and the last
    probe attempt of any outcome (chunk 37.23). None when neither time is readable."""
    times = [t for t in (_parse(st["last"]), last_probe_attempt(records, broker_name)) if t is not None]
    return _iso(max(times) + timedelta(minutes=probe_minutes)) if times else None


def unsettled_raised_probes(records, broker_name):
    """Client order ids of probes whose send raised (a `submit outcome unknown` note) and that have no `order_final`
    yet: Alpaca may have taken one (chunk 37.23). `refresh` reads the open orders only while this is not empty."""
    probes, raised, settled = [], set(), set()
    for r in records:
        p = r.get("payload")
        if not isinstance(p, dict) or p.get("broker") != broker_name:
            continue
        coid = p.get("client_order_id")
        if r.get("kind") == "order" and p.get("probe") is True and coid not in probes:
            probes.append(coid)
        elif r.get("kind") == "note" and p.get("msg") == UNKNOWN_MSG:
            raised.add(coid)
        elif r.get("kind") == "note" and p.get("msg") == "order_final":
            settled.add(coid)
    return [c for c in probes if c in raised and c not in settled]


def open_probes(records, broker_name):
    """[{order_id, client_order_id, symbol}] for every `probe_accepted` of the pot not yet closed by a later
    `probe_cancelled`, `probe_filled` or `order_final` with the same order id (chunk 37.23)."""
    open_, order = {}, []
    for r in records:
        p = r.get("payload")
        if r.get("kind") != "note" or not isinstance(p, dict) or p.get("broker") != broker_name:
            continue
        oid = p.get("order_id")
        if p.get("msg") == "probe_accepted" and isinstance(oid, str) and oid:
            if oid not in open_:
                order.append(oid)
            open_[oid] = {"order_id": oid, "client_order_id": p.get("client_order_id"), "symbol": p.get("symbol")}
        elif p.get("msg") in ("probe_cancelled", "probe_filled", "order_final") and oid in open_:
            del open_[oid]
            order.remove(oid)
    return [open_[o] for o in order]


def public(st):
    """The part a status or refresh prints."""
    if not st:
        return None
    return {k: st[k] for k in ("http_status", "broker_code", "count", "since", "last", "next_try")}
