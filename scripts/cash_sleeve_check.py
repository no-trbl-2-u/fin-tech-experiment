"""The 60-session check on the paper cash sleeve (spec 23, chunk 23.7, A9, ADR-0043).

  python3 scripts/cash_sleeve_check.py --ledger <paper ledger .jsonl> [--forward <forward JSON or folder> ...] \
      [--activities <account activities JSON or JSONL>] [--cash-symbol BIL] [--min-sessions 60] [--out <report JSON>]

Reads the paper ledger, the forward file's `opens` and, when given, a file of the account's activities, and reports
for the sessions it has since the first one that ran with the cash symbol on (a submit `decision` whose
`cash_symbol` is set, chunk 23.5):
  - sessions: distinct signal dates of those decisions (dry runs are not sessions);
  - the BIL sleeve: the paper fills of the cash symbol, the dividends, the mark, the return after spread;
  - the spread: what each BIL fill paid against the forward file's open of the session after its order's
    signal date (a buy paying above the open, a sell receiving below it, is a cost); a fill with no open is
    counted and left out, never counted as zero;
  - orders per leg (the rule's symbols, and the cash symbol): refused (governor, broker or stop refusals) and
    failed (Alpaca ended the order or could not build it, or the send's outcome is unknown).
    `cash_leg_dropped` notes are counted apart: a dropped leg is not a refusal.

Return after spread = (sells - buys - fees + the mark on the units still held + dividends) over the average BIL
holding. The fill prices are what paper paid, so the spread is already inside them; "before spread" adds it back.
The average holding is the mean, over the sessions, of the units held after the fills of orders signalled by that
session, at the latest BIL fill price. The mark is the newest forward file's last BIL open (that file holds opens,
no closes; it is dividend-adjusted, so a payment already in the adjusted open is not in paper's price and the two
can differ slightly: reported, not corrected), or the ledger's last BIL fill price when no forward file is given. Dividends are `DIV*` activities for the cash symbol dated on or after the first session, summed
as net_amount, from the Alpaca account activities shape (activity_type, symbol, net_amount, date). Nothing here
is wired to the broker: the file is given. With no file, or one that is missing, the dividends are unread and the
return test is skipped (said on the output), because a T-bill fund's return is mostly its dividends.

Verdict (the last line; ADR-0043 "What would change this", the kill line of spec 23):
  "too early (under 60 sessions)"  fewer sessions than --min-sessions: the figures so far are still printed;
  "kill"          at 60 or more: the return after spread is under zero (when the dividends are read), or any BIL
                  order was refused by the governor or the broker (not the STOP flag), or any order of either leg
                  was refused for "max_orders_per_day" (the extra orders used the day's allowance);
  "not killed"    otherwise, and only when the return test ran (dividends read); at 60 sessions or more with
                  the dividends unread and no kill reason, the verdict is NO_VERDICT and the exit is 2 (fail closed).
Exit 0 for every successful read with a verdict; 2 for no verdict (above) or for input it cannot read (a ledger that is missing or fails its hash chain, a
forward file that is missing or has no `opens`). Read only: no broker client, no network, no order.
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from engine import sim_gap  # noqa: E402
from engine.alpaca_adapter import UNKNOWN  # noqa: E402
from sim_gap import read_forwards, read_ledger  # noqa: E402

MIN_SESSIONS = 60
REFUSAL_SOURCES = ("governor", "broker", "stop")      # a refusal before the order reached Alpaca
FAILED_SOURCES = ("alpaca",)                          # Alpaca ended it at once, or the request could not be built
NOT_CAUSED_BY_EXTRA = ("stop",)                       # the STOP flag is nobody's order
ORDERS_LIMIT = "max_orders_per_day"
TOO_EARLY = f"too early (under {MIN_SESSIONS} sessions)"
NO_VERDICT = "none: past the session count, but the return test needs the account's dividends (--activities)"


def read_activities(path):
    """The activities in `path` (a JSON list or JSON lines). Returns (list or None, note). A path that is not
    given, is missing or cannot be parsed gives (None, why): the dividends are then unread, never zero."""
    if not path:
        return None, "no activities file given"
    p = Path(path)
    if not p.is_file():
        return None, f"activities file not found: {path}"
    try:
        text = p.read_text(encoding="utf-8")
        try:
            data = json.loads(text)
        except ValueError:
            data = [json.loads(line) for line in text.splitlines() if line.strip()]
    except (OSError, ValueError):
        return None, f"activities file cannot be read: {path}"
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list) or not all(isinstance(x, dict) for x in data):
        return None, f"activities file is not a list of records: {path}"
    return data, ""


def _day(v):
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def _num(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x and abs(x) != float("inf") else None


def dividends(activities, symbol, since):
    """Sum of net_amount of the `DIV*` activities of `symbol` dated on or after `since`. (usd, count)."""
    total, n = 0.0, 0
    for x in activities:
        t, d, amt = str(x.get("activity_type", "")), _day(x.get("date") or x.get("transaction_time")), _num(x.get("net_amount"))
        if t.startswith("DIV") and x.get("symbol") == symbol and amt is not None and d is not None and d >= since:
            total, n = total + amt, n + 1
    return total, n


def _paper(r, kind):
    return r.get("kind") == kind and r["payload"].get("broker") == sim_gap.PAPER_BROKER


def check(records, forwards, activities, act_note, cash_symbol="BIL", min_sessions=MIN_SESSIONS):
    """The report, a dict, for the ledger `records`, `forwards` [(label, forward dict)], `activities` (a list or
    None) and the cash symbol. Pure: reads nothing, writes nothing."""
    decs = [r for r in records if r["kind"] == "decision" and r["payload"].get("cash_symbol") == cash_symbol
            and r["payload"].get("dry_run") is False]
    report = {"cash_symbol": cash_symbol, "min_sessions": min_sessions}
    if not decs:
        return {**report, "sessions": 0, "first_session": None, "last_session": None, "verdict": TOO_EARLY,
                "note": f"no session ran with the cash symbol {cash_symbol} on"}
    start = min(r.get("seq", 0) for r in decs)
    window = [r for r in records if r.get("seq", 0) >= start]
    sessions = sorted({_day(r["payload"].get("signal_date")) for r in decs} - {None})
    report.update(sessions=len(sessions), first_session=sessions[0].isoformat(), last_session=sessions[-1].isoformat())
    cash_basis = [f.get("cash_basis") for _, f in forwards]
    report["forward_cash_basis"] = cash_basis[-1] if cash_basis else None

    orders = {}                                              # client_order_id -> the order payload
    for r in window:
        p = r["payload"]
        if _paper(r, "order") and isinstance(p.get("order"), dict) and p.get("client_order_id"):
            orders.setdefault(p["client_order_id"], p["order"])

    def leg(sym):
        return cash_symbol if sym == cash_symbol else "rule"

    legs = {k: {"refused": 0, "failed": 0, "refused_by_extra_orders": 0} for k in ("rule", cash_symbol)}
    for r in window:
        p = r["payload"]
        if r["kind"] == "refusal" and p.get("broker") == sim_gap.PAPER_BROKER and not p.get("probe") \
                and isinstance(p.get("order"), dict) and p.get("action") != "cancel":
            sym, src = p["order"].get("symbol"), p.get("source")
            reasons = " ".join(str(x) for x in p.get("reasons", []))
            if src in REFUSAL_SOURCES:
                legs[leg(sym)]["refused"] += 1
                if src not in NOT_CAUSED_BY_EXTRA and (sym == cash_symbol or ORDERS_LIMIT in reasons):
                    legs[leg(sym)]["refused_by_extra_orders"] += 1
            elif src in FAILED_SOURCES:
                legs[leg(sym)]["failed"] += 1
        elif r["kind"] == "note" and p.get("msg") == UNKNOWN and p.get("broker") == sim_gap.PAPER_BROKER:
            o = orders.get(p.get("client_order_id"))
            if o:
                legs[leg(o.get("symbol"))]["failed"] += 1
    report["legs"] = legs
    report["cash_leg_dropped"] = sum(1 for r in window if r["kind"] == "note"
                                     and r["payload"].get("msg") == "cash_leg_dropped")

    opens_by_file = [sim_gap.check_opens(f.get("opens")).get(cash_symbol, [])
                     for _, f in sorted(forwards, key=lambda x: (str(x[1].get("last_date", "")), str(x[0])))]
    buys = sells = fees = spread = 0.0
    qty = 0.0
    fills = no_open = 0
    held_at = []                                             # (signal date, qty after this fill, its price)
    last_px = None
    for r in window:
        p = r["payload"]
        if not (_paper(r, "fill") and p.get("symbol") == cash_symbol and p.get("side") in ("buy", "sell")):
            continue
        q, px = _num(p.get("qty")), _num(p.get("price"))
        if not q or not px or q <= 0 or px <= 0:
            continue
        fills += 1
        sign = 1 if p["side"] == "buy" else -1
        qty += sign * q
        buys, sells = buys + (q * px if sign > 0 else 0), sells + (q * px if sign < 0 else 0)
        fees += _num(p.get("fee")) or 0.0
        last_px = px
        sig = _day((orders.get(p.get("client_order_id")) or {}).get("signal_date"))
        held_at.append((sig, qty, px))
        sess = next((s for s in (sim_gap._session(d, sig) for d in opens_by_file) if s), None) if sig else None
        if sess is None:
            no_open += 1
        else:
            spread += sign * (px - sess[1]) * q
    mark, mark_source = last_px, "the ledger's last BIL fill price"
    if opens_by_file and fills and opens_by_file[-1]:
        mark, mark_source = opens_by_file[-1][-1][1], f"the forward file's last BIL open ({opens_by_file[-1][-1][0].isoformat()})"
    report["bil"] = {"fills": fills, "fills_without_open": no_open, "bought_usd": round(buys, 2),
                     "sold_usd": round(sells, 2), "fees_usd": round(fees, 2), "units_held": round(qty, 6),
                     "mark_price": mark, "mark_source": mark_source,
                     "spread_usd": round(spread, 2) if forwards else None,
                     "spread_source": "fill price against the forward file's open of the session after the signal"}
    divs, ndiv = (dividends(activities, cash_symbol, sessions[0]) if activities is not None else (None, 0))
    report["dividends"] = {"read": activities is not None, "usd": None if divs is None else round(divs, 2),
                           "count": ndiv, "note": act_note or "from the account's activities, not wired to the broker"}
    avg = None
    if held_at:
        vals = []
        for s in sessions:
            q_s = px_s = None
            for sig, q, px in held_at:
                if sig is not None and sig <= s:
                    q_s, px_s = q, px
            vals.append((q_s or 0.0) * (px_s or 0.0))
        avg = sum(vals) / len(vals)
    report["avg_holding_usd"] = None if not avg else round(avg, 2)
    years = max(((sessions[-1] - sessions[0]).days + 1) / 365.0, 1 / 365.0)
    pnl = ret = ret_before = div_pct = None
    if fills:
        pnl = sells - buys - fees + qty * mark + (divs or 0.0)
        if avg:
            ret = 100 * pnl / avg
            if forwards:
                ret_before = 100 * (pnl + spread) / avg
            if divs is not None:
                div_pct = 100 * divs / avg / years
    report["pnl_after_spread_usd"] = None if pnl is None else round(pnl, 2)
    report["return_after_spread_pct"] = None if ret is None else round(ret, 4)
    report["return_before_spread_pct"] = None if ret_before is None else round(ret_before, 4)
    report["dividends"]["pct_a_year_on_avg_holding"] = None if div_pct is None else round(div_pct, 4)

    return_test = pnl is not None and avg is not None and activities is not None
    bil_refusals = legs[cash_symbol]["refused_by_extra_orders"] + legs["rule"]["refused_by_extra_orders"]
    reasons = []
    if return_test and pnl < 0:
        reasons.append(f"return after spread {ret:.4f}% is under zero")
    if bil_refusals:
        reasons.append(f"{bil_refusals} order(s) refused because of the extra orders")
    report["return_test"] = "run" if return_test else "skipped (dividends unread or no BIL holding)"
    report["kill_reasons"] = reasons
    if len(sessions) < min_sessions:
        report["verdict"] = TOO_EARLY
    elif reasons:
        report["verdict"] = "kill"
    elif return_test:
        report["verdict"] = "not killed"
    else:   # fail closed: BIL's price falls between payouts, so "not killed" needs the dividends read
        report["verdict"] = NO_VERDICT
    return report


def _fmt(x, f="{:+.2f}", none="n/a"):
    return none if x is None else f.format(x)


def lines(r):
    if r["sessions"] == 0:
        return [r["note"], f"verdict: {r['verdict']}"]
    b, d = r["bil"], r["dividends"]
    out = [f"cash sleeve ({r['cash_symbol']}): {r['sessions']} session(s), {r['first_session']} to {r['last_session']}"
           f"; forward file cash basis: {r['forward_cash_basis'] or 'none'}",
           f"  fills {b['fills']} (no open for {b['fills_without_open']}); bought {b['bought_usd']:.2f} sold "
           f"{b['sold_usd']:.2f} fees {b['fees_usd']:.2f}; units held {b['units_held']}; mark {_fmt(b['mark_price'], '{:.4f}')} ({b['mark_source']})",
           f"  spread paid {_fmt(b['spread_usd'])} USD ({b['spread_source']})",
           f"  dividends {_fmt(d['usd'], '{:.2f}', 'unread')} USD in {d['count']} payment(s); "
           f"{_fmt(d['pct_a_year_on_avg_holding'], '{:.4f}', 'n/a')} % a year on the average holding"
           + ("" if d["read"] else f" [{d['note']}]"),
           f"  average holding {_fmt(r['avg_holding_usd'], '{:.2f}')} USD; P&L after spread {_fmt(r['pnl_after_spread_usd'])} USD; "
           f"return after spread {_fmt(r['return_after_spread_pct'], '{:+.4f}')} %, before spread {_fmt(r['return_before_spread_pct'], '{:+.4f}')} %"
           f" (return test: {r['return_test']})"]
    for k, v in r["legs"].items():
        out.append(f"  leg {k}: refused {v['refused']}, failed {v['failed']}")
    out.append(f"  cash_leg_dropped notes (not refusals): {r['cash_leg_dropped']}")
    if r["kill_reasons"]:
        out.append("  kill line hit: " + "; ".join(r["kill_reasons"]))
    out.append(f"verdict: {r['verdict']}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ledger", required=True, help="the paper ledger (JSON lines)")
    ap.add_argument("--forward", nargs="*", default=[], help="forward JSON files or folders (their `opens`)")
    ap.add_argument("--activities", help="the account's activities, JSON or JSON lines (never fetched here)")
    ap.add_argument("--cash-symbol", default="BIL")
    ap.add_argument("--min-sessions", type=int, default=MIN_SESSIONS)
    ap.add_argument("--out", help="also write the report as JSON here")
    a = ap.parse_args(argv)
    try:
        records = read_ledger(a.ledger)
        forwards = read_forwards(a.forward) if a.forward else []
        acts, note = read_activities(a.activities)
        report = check(records, forwards, acts, note, a.cash_symbol, a.min_sessions)
    except (ValueError, sim_gap.GapError) as e:
        print(f"cash_sleeve_check: bad input: {e}", file=sys.stderr)
        return 2
    if a.out:
        Path(a.out).write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print("\n".join(lines(report)))
    return 2 if report["verdict"] == NO_VERDICT else 0


if __name__ == "__main__":
    sys.exit(main())
