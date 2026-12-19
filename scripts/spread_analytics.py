"""The options pot's analytics for one New York day, from the pot's own ledger alone (plan spec 40, chunk 40.?osp-analytics).

    python3 scripts/spread_analytics.py --date 2026-12-18 [--ledger data/spreadtrade/ledger.jsonl]
        [--candidates-dir results/spreadtrade/candidates] [--departures-dir results/spreadtrade/departures]
        [--out-dir results/spreadtrade]

Writes `<out-dir>/analytics/<date>.json` in the shapes of engine/analytics_shapes.py. It reads the ledger and, when it is
there, the day's candidates file (to count the underlyings looked at and left alone). It reads no bars, no key and no
network, never opens the ledger for writing, builds no broker and sends nothing.

A spread is held for days, so a trade record is one unit (one cycle from its first opening fill to the close that took
its contracts to zero) CLOSED on that New York date, whatever day it opened, plus every unit still open at the end of the
day with exit_kind "open". `symbol` is the unit key and `client_order_id` is its opening order's.

  seconds_in_trade     from the opening fill's filled_at to the closing fill's (open units: to the end of the day).
  exit_kind            from the close request's `why.kind` when the ledger has one (target, stop, exit_by -> flatten,
                       early -> other), else from its reason text: "guard: exit_by" -> flatten, a word target -> target,
                       a word stop -> stop, anything else (or no request) -> other.
  mfe_r, mae_r         the best and the worst of the unit's recorded marks between its open and its close (or the end of
                       the day), as the change in the unit's value for its holder over R, where R is the most a share can
                       lose (debit: the entry net; credit: the width less the entry net). Null with a why when no mark
                       was recorded in that time.
  quote_age_seconds    the older of the two leg quotes in the opening decision's record.
  decision_to_order_seconds, order_to_fill_seconds   record times matched by client order id (the fill's own filled_at).
  spread_at_entry      the net quote's ask less its bid when both legs' bid and ask were recorded: the two legs' widths
                       added (debit and credit alike); else null.

The day's figures: the window is the config's session (New York) as UTC times; benchmark_symbol is "SPY" and
benchmark_return_pct is null (the day report holds SPY from daily closes; no bars are read here); pot_return_pct is the
pot's equity at the day's last fill or marks over its equity at the start of the day, as engine/spreadtrade/pot.py works
them (null when the day had neither).

departures is the lines of the day's departures file (results/spreadtrade/departures/<date>.jsonl, read only): each is
{time, step, did, why}, copied as written, in file order. No file is an empty list and no missing row (a day with no
departure is the usual day); a line that is not a record is left out and has a missing row. They feed no figure.

passed_over is empty: a skipped underlying names no spread, so no hypothetical can be computed (said under "missing").
A decision refused only for a limit is a shadow unit, kept apart under "shadow" with its recorded marks, marked
hypothetical, and never added to any figure.

Same ledger, same bytes. A date inside the sealed 2024-12-03 to 2026-12-02 window is a usage error (exit 2) before
anything is read. Exit codes: 0 written; 1 the ledger is unverified or unreadable, or the config is unreadable; 2 a usage
error or an unexpected error. Output is one JSON object on stdout.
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

from engine import analytics_shapes as shapes  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.spreadtrade import calllog  # noqa: E402
from engine.spreadtrade import config as sconfig  # noqa: E402
from engine.spreadtrade import departures as sdepartures  # noqa: E402
from engine.spreadtrade import pot as potmod  # noqa: E402

UTC = timezone.utc
NY = ZoneInfo("America/New_York")
SCHEMA = 1
DEFAULT_OUT_DIR = ROOT / "results" / "spreadtrade"
DEFAULT_LEDGER = ROOT / "data" / "spreadtrade" / "ledger.jsonl"
SUBFOLDER = "analytics"
HOLDOUT = (date(2024, 12, 3), date(2026, 12, 2))          # sealed: never read or scored
BENCHMARK = "SPY"
WHY_KINDS = {"target": "target", "stop": "stop", "exit_by": "flatten", "early": "other"}


class UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(f"usage: {message}")


def _parser():
    ap = _Parser(prog="spread_analytics.py", description=__doc__.split("\n")[0])
    ap.add_argument("--date", default=None, help="the New York date (default: today)")
    ap.add_argument("--ledger", default=str(DEFAULT_LEDGER), help="the pot's ledger file (read only)")
    ap.add_argument("--candidates-dir", default=None,
                    help="the day's candidates files (read only; default: candidates/ beside analytics/)")
    ap.add_argument("--departures-dir", default=None,
                    help="the day's departures files (read only; default: departures/ beside analytics/)")
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR),
                    help="the track's results folder; the file goes in its analytics/ subfolder")
    return ap


@dataclass
class Deps:
    now: object = None                    # () -> aware datetime
    config_path: object = sconfig.CONFIG_PATH


class _Missing:
    """The figures left null, each with its why (in the order found)."""

    def __init__(self):
        self.rows = []

    def add(self, where, field, why):
        self.rows.append({"where": where, "field": field, "why": why})


# ---- small helpers ---------------------------------------------------------------------------------------------------

def _iso(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _shown(path):
    p = Path(path)
    try:
        return p.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return p.name


def _ts(x):
    try:
        t = x if isinstance(x, datetime) else datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t.astimezone(UTC) if t.tzinfo else None


def _num(x):
    if isinstance(x, bool) or not isinstance(x, (int, float, str, Decimal)):
        return None
    try:
        d = Decimal(str(x))
    except Exception:
        return None
    return d if d.is_finite() else None


def _r(x, n=6):
    return None if x is None else round(float(x), n)


def _day(a, now):
    today = now.astimezone(NY).date()
    if a.date is None:
        return today
    try:
        d = date.fromisoformat(a.date)
    except ValueError:
        raise UsageError("usage: --date must be YYYY-MM-DD")
    if d > today:
        raise UsageError("usage: --date is in the future")
    if HOLDOUT[0] <= d <= HOLDOUT[1]:
        raise UsageError("usage: that date is inside the sealed 2024-12-03 to 2026-12-02 window and is never read")
    return d


def _ny_bounds(day):
    start = datetime.combine(day, time.min, tzinfo=NY).astimezone(UTC)
    end = datetime.combine(day + timedelta(days=1), time.min, tzinfo=NY).astimezone(UTC)
    return start, end


# ---- the ledger, replayed into unit cycles -----------------------------------------------------------------------------

def _replay(records, cfg, cut):
    """(cycles, orders, decisions, requests, marks, shadows) from the pot's own records written up to `cut`.
    A cycle is a unit from its first opening fill until its contracts are zero; open ones are in `cycles` with
    closed_at None."""
    orders, decisions, requests, marks, shadow_opens = {}, {}, {}, [], []
    open_, cycles = {}, []
    for r in records:
        p, t = r.get("payload"), _ts(r.get("ts_utc"))
        if not isinstance(p, dict) or p.get("broker") != cfg.broker or t is None or t >= cut:
            continue
        kind, msg = r.get("kind"), p.get("msg") if r.get("kind") == "note" else None
        cid = p.get("client_order_id")
        if kind == "order" and cid:
            orders[cid] = {"t": t, "p": p}
        elif kind == "decision" and cid:
            decisions[cid] = {"t": t, "p": p}
        elif msg == "close_request" and cid:
            requests[cid] = {"t": t, "p": p}
        elif msg == "marks" and isinstance(p.get("units"), dict):
            at = _ts(p.get("at")) or t
            marks.append({"at": at, "units": p["units"], "shadow": p.get("shadow") if isinstance(p.get("shadow"), dict) else {}})
        elif msg == "shadow_open" and isinstance(p.get("unit"), str):
            shadow_opens.append({"t": _ts(p.get("at")) or t, "p": p})
        elif kind == "fill":
            key, intent = p.get("unit"), p.get("intent")
            q, px = _num(p.get("qty")), _num(p.get("net_price"))
            ft = _ts(p.get("filled_at")) or t
            if not key or q is None or px is None:
                continue
            if intent == "open":
                c = open_.get(key)
                if c is None:
                    o = orders.get(cid, {}).get("p", {})
                    ls, ss = _num(o.get("long_strike")), _num(o.get("short_strike"))
                    c = open_[key] = {
                        "unit": key, "underlying": o.get("underlying") or key.split("|")[0], "open_cid": cid,
                        "net_side": p.get("net_side"), "width": abs(ls - ss) if ls is not None and ss is not None else None,
                        "exit_by": o.get("exit_by"), "qty": Decimal(0), "entry": Decimal(0), "opened_at": ft,
                        "first_fill_cid": cid, "closes": [], "closed_at": None}
                    cycles.append(c)
                tot = c["qty"] + q
                c["entry"] = (c["entry"] * c["qty"] + px * q) / tot
                c["qty"] = tot
            elif intent == "close":
                c = open_.get(key)
                if c is None:
                    continue
                c["qty"] -= q
                c["closes"].append({"cid": cid, "at": ft})
                if c["qty"] <= 0:
                    c["closed_at"] = ft
                    del open_[key]
    return cycles, orders, decisions, requests, marks, shadow_opens


def _r_share(c):
    """The most a share can lose: debit the entry net; credit the width less the entry net."""
    if c["net_side"] == "debit":
        return c["entry"]
    if c["net_side"] == "credit" and c["width"] is not None:
        return c["width"] - c["entry"]
    return None


def _excursion(c, marks, start, end):
    """(mfe_r, mae_r, last_r) from the unit's recorded marks in [start, end]; None x3 when there is none."""
    rs = _r_share(c)
    if rs is None or rs <= 0:
        return None, None, None
    sign = 1 if c["net_side"] == "debit" else -1
    pts = []
    for m in marks:
        v = m["units"].get(c["unit"])
        v = _num(v.get("value")) if isinstance(v, dict) else None
        if v is not None and start <= m["at"] <= end:
            pts.append(sign * (v - c["entry"]) / rs)
    if not pts:
        return None, None, None
    return max(pts), min(pts), pts[-1]


def _exit_kind(c, requests):
    for x in reversed(c["closes"]):
        rq = requests.get(x["cid"])
        if rq is None:
            continue
        p = rq["p"]
        why = p.get("why")
        if isinstance(why, dict) and why.get("kind") in WHY_KINDS:
            return WHY_KINDS[why["kind"]]
        text = p.get("reason")
        text = text.lower() if isinstance(text, str) else ""
        if text.startswith("guard: exit_by"):
            return "flatten"
        words = set(text.replace(":", " ").replace(",", " ").replace(".", " ").split())
        if "target" in words:
            return "target"
        if "stop" in words:
            return "stop"
        return "other"
    return "other"


def _quote_age(dec):
    q = dec["p"].get("quotes") if dec else None
    ages = []
    for leg in ("long", "short"):
        e = q.get(leg) if isinstance(q, dict) else None
        qq = e.get("quote") if isinstance(e, dict) else None
        a = _num(qq.get("age_s")) if isinstance(qq, dict) else None
        if a is not None:
            ages.append(a)
    return max(ages) if ages else None


def _spread_at_entry(dec):
    q = dec["p"].get("quotes") if dec else None
    total = Decimal(0)
    for leg in ("long", "short"):
        e = q.get(leg) if isinstance(q, dict) else None
        qq = e.get("quote") if isinstance(e, dict) else None
        bid, ask = (_num(qq.get(k)) for k in ("bid", "ask")) if isinstance(qq, dict) else (None, None)
        if bid is None or ask is None:
            return None
        total += ask - bid
    return total


def _trade(c, orders, decisions, requests, marks, cut, miss):
    where = c["unit"]
    closed = c["closed_at"] is not None
    end = c["closed_at"] if closed else cut
    secs = (end - c["opened_at"]).total_seconds()
    mfe, mae, _last = _excursion(c, marks, c["opened_at"], end)
    if mfe is None:
        miss.add(where, "mfe_r", "no mark was recorded between the open and the " + ("close" if closed else "end of the day")
                 + ", or the unit's risk is not known")
        miss.add(where, "mae_r", "no mark was recorded between the open and the " + ("close" if closed else "end of the day")
                 + ", or the unit's risk is not known")
    order, dec = orders.get(c["open_cid"]), decisions.get(c["open_cid"])
    age = _quote_age(dec)
    if age is None:
        miss.add(where, "quote_age_seconds", "the decision record or its recorded leg quotes are not in the ledger")
    d2o = None
    if dec and order and order["t"] >= dec["t"]:
        d2o = (order["t"] - dec["t"]).total_seconds()
    else:
        miss.add(where, "decision_to_order_seconds", "the decision or order record is not in the ledger")
    o2f = None
    if order and order["t"] <= c["opened_at"]:
        o2f = (c["opened_at"] - order["t"]).total_seconds()
    elif order:
        miss.add(where, "order_to_fill_seconds", "the fill's own time is before the order record was written")
    else:
        miss.add(where, "order_to_fill_seconds", "the opening order is not in the ledger")
    spr = _spread_at_entry(dec)
    if spr is None:
        miss.add(where, "spread_at_entry", "the leg quotes' bid and ask were not both recorded")
    return {"symbol": c["unit"], "client_order_id": c["open_cid"], "seconds_in_trade": _r(secs, 3),
            "exit_kind": _exit_kind(c, requests) if closed else "open", "mfe_r": _r(mfe), "mae_r": _r(mae),
            "quote_age_seconds": _r(age, 3), "decision_to_order_seconds": _r(d2o, 3),
            "order_to_fill_seconds": _r(o2f, 3), "spread_at_entry": _r(spr, 4)}


def _open_row(c, marks, cut):
    mfe, mae, last = _excursion(c, marks, c["opened_at"], cut)
    held = [m for m in marks if m["at"] >= c["opened_at"] and isinstance(m["units"].get(c["unit"]), dict)]
    lm = _num(held[-1]["units"][c["unit"]].get("value")) if held else None
    return {"unit": c["unit"], "underlying": c["underlying"], "client_order_id": c["open_cid"],
            "net_side": c["net_side"], "qty": int(c["qty"]), "entry_net": _r(c["entry"]), "last_mark": _r(lm),
            "exit_by": c["exit_by"], "mfe_r": _r(mfe), "mae_r": _r(mae), "r_now": _r(last)}


def _shadow_rows(shadow_opens, marks, day_start, cut):
    """Shadow units opened on the day, each with the marks its key got until the next shadow of the same key. They are
    hypothetical and sit beside the day's figures, in none of them."""
    out = []
    for i, s in enumerate(shadow_opens):
        if not day_start <= s["t"] < cut:
            continue
        p = s["p"]
        nxt = next((x["t"] for x in shadow_opens[i + 1:] if x["p"]["unit"] == p["unit"]), None)
        entry, width = _num(p.get("entry_net")), _num(p.get("width"))
        c = {"unit": p["unit"], "net_side": p.get("net_side"), "entry": entry, "width": width}
        pts, last_v, ended = [], None, False
        for m in marks:
            v = m["shadow"].get(p["unit"])
            if not isinstance(v, dict) or m["at"] < s["t"] or (nxt is not None and m["at"] >= nxt):
                continue
            val = _num(v.get("value"))
            if val is not None:
                pts.append({"at": _iso(m["at"]), "value": _r(val)})
                last_v = val
            ended = ended or bool(v.get("ended"))
        mfe = mae = res = None
        if entry is not None and c["net_side"] in ("debit", "credit") and _r_share(c) and _r_share(c) > 0 and pts:
            sign = 1 if c["net_side"] == "debit" else -1
            rr = [sign * (Decimal(str(x["value"])) - entry) / _r_share(c) for x in pts]
            mfe, mae, res = max(rr), min(rr), rr[-1]
        out.append({"shadow_id": p.get("shadow_id"), "unit": p["unit"], "underlying": p.get("underlying"),
                    "net_side": p.get("net_side"), "qty": p.get("qty"), "entry_net": _r(entry),
                    "refused_for": p.get("refused_for"), "opened_at": _iso(s["t"]), "hypothetical": True,
                    "ended": ended, "marks": pts, "mfe_r": _r(mfe), "mae_r": _r(mae), "last_r": _r(res)})
    return out


def _candidates(path):
    """(skipped or refused, all) underlyings on the day's candidates file; (None, None) when there is no file."""
    if path is None or not Path(path).is_file():
        return None, None
    seen = set()
    left = set()
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return None, None
    for ln in lines:
        try:
            x = json.loads(ln)
            rec = x["record"]
            if x.get("kind") != "candidate" or not isinstance(rec, dict):
                continue
            sym, out = rec["symbol"], rec["outcome"]
        except (ValueError, KeyError, TypeError):
            continue
        seen.add(sym)
        if out in ("skipped", "refused"):
            left.add(sym)
    return len(left), len(seen)


def _read_departures(path, miss):
    """The day's departure records, in file order. A missing file is no departure; a bad line is a `missing` row."""
    path = Path(path)
    if not path.is_file():
        return []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        miss.add("departures", "departures", f"the departures file could not be read ({type(e).__name__})")
        return []
    out = []
    for n, raw in enumerate(text.splitlines(), 1):
        if not raw.strip():
            continue
        try:
            obj = json.loads(raw)
        except ValueError:
            obj = None
        if sdepartures.check_line(obj):
            out.append({k: obj[k] for k in sdepartures.FIELDS})
        else:
            miss.add(f"departures line {n}", "departures", "the line is not a valid departure record")
    return out


def build(records, cfg, day, candidates_path=None, departures_path=None):
    day_start, cut = _ny_bounds(day)
    miss = _Missing()
    cycles, orders, decisions, requests, marks, shadow_opens = _replay(records, cfg, cut)
    rows, open_rows, trades = [], [], []
    for c in cycles:
        if c["closed_at"] is None:
            open_rows.append(c)
        elif day_start <= c["closed_at"] < cut:
            rows.append(c)
    for c in sorted(rows + open_rows, key=lambda c: (c["opened_at"], c["unit"], c["open_cid"] or "")):
        trades.append(_trade(c, orders, decisions, requests, marks, cut, miss))
    units_open = [_open_row(c, marks, cut) for c in sorted(open_rows, key=lambda c: (c["opened_at"], c["unit"]))]

    last = cut - timedelta(microseconds=1)
    state = potmod.compute(records, cfg, last)
    had_point = False
    for r in records:
        p, t = r.get("payload"), _ts(r.get("ts_utc"))
        if not isinstance(p, dict) or p.get("broker") != cfg.broker or t is None or t > last:
            continue
        if r.get("kind") == "fill" or (r.get("kind") == "note" and p.get("msg") == "marks"):
            at = _ts(p.get("filled_at") or p.get("at")) or t
            had_point = had_point or at.astimezone(NY).date() == day
    pot_ret = None
    if had_point and state.day_start_equity > 0:
        pot_ret = _r((state.equity - state.day_start_equity) / state.day_start_equity * 100)
    else:
        miss.add("day", "pot_return_pct", "no fill or marks record on the day" if not had_point
                 else "the pot's equity at the start of the day is not above 0")
    miss.add("day", "benchmark_return_pct", "no bars are read here; the day report holds SPY from daily closes")
    left, seen = _candidates(candidates_path)
    if left is None:
        why = "no candidates file for the day; a skipped underlying names no spread, so no hypothetical can be computed"
    else:
        why = (f"{left} of the {seen} underlyings looked at were skipped or refused; a skipped underlying names no spread, "
               "so no hypothetical can be computed")
    miss.add("passed_over", "records", why)
    departures = _read_departures(departures_path, miss) if departures_path is not None else []
    daymeta = {"date": day.isoformat(),
               "window_start_utc": _iso(datetime.combine(day, cfg.session_open, tzinfo=NY)),
               "window_end_utc": _iso(datetime.combine(day, cfg.session_close, tzinfo=NY)),
               "benchmark_symbol": BENCHMARK, "benchmark_return_pct": None, "pot_return_pct": pot_ret,
               "trades": len(trades)}
    for t in trades:
        shapes.validate("trade", t)
    shapes.validate("day", daymeta)
    return {"schema": SCHEMA, "date": day.isoformat(), "paper_only": True, "trades": trades, "day": daymeta,
            "passed_over": [], "departures": departures, "shadow": _shadow_rows(shadow_opens, marks, day_start, cut), "units_open": units_open,
            "missing": miss.rows,
            "notes": ["A trade is one unit closed on the New York date, whatever day it opened, plus each unit still open at "
                      "the end of the day (exit_kind open); an open unit is on every day it stays open.",
                      "mfe_r and mae_r come from the unit's recorded marks (the mid of each leg), in R = the most a share can "
                      "lose; they are before fees. pot_return_pct is the pot's equity change after fees.",
                      "Shadow units (a decision refused only for a limit) are hypothetical, are marked from their own marks, "
                      "and are in no pot, profit, average or trade count."]}


def _write_atomic(path, text):
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def run(a, d):
    now = d.now()
    day = _day(a, now)
    try:
        cfg = sconfig.load(d.config_path)
    except (sconfig.SpreadConfigError, OSError) as e:
        return {"ok": False, "error": "config_unreadable", "reason": f"{type(e).__name__}: {e}"[:300]}, 1
    try:
        led = Ledger(a.ledger)
        ok, _bad = led.verify()
        records = list(led) if ok else []
    except Exception as e:
        return {"ok": False, "error": "ledger_unreadable", "error_type": type(e).__name__}, 1
    if not ok:
        return {"ok": False, "error": "ledger_unverified", "ledger": _shown(a.ledger)}, 1
    cdir = Path(a.candidates_dir) if a.candidates_dir else Path(a.out_dir) / "candidates"
    ddir = Path(a.departures_dir) if a.departures_dir else Path(a.out_dir) / "departures"
    try:
        rec = build(records, cfg, day, cdir / f"{day.isoformat()}.jsonl",
                    departures_path=ddir / f"{day.isoformat()}.jsonl")
    except Exception as e:     # a record the pot cannot make sense of: named by its type only
        return {"ok": False, "error": "pot_unreadable", "error_type": type(e).__name__}, 1
    out_dir = Path(a.out_dir) / SUBFOLDER
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{day.isoformat()}.json"
    _write_atomic(path, json.dumps(rec, indent=2, sort_keys=True, allow_nan=False) + "\n")
    return {"ok": True, "outcome": "written", "date": day.isoformat(), "file": _shown(path),
            "trades": len(rec["trades"]), "units_open": len(rec["units_open"]), "shadow": len(rec["shadow"]),
            "departures": len(rec["departures"]), "missing": len(rec["missing"])}, 0


@calllog.logged("spread_analytics")
def main(argv=None, env=None, out=None, deps=None):
    out = sys.stdout if out is None else out
    try:
        a = _parser().parse_args(argv)
        d = deps or Deps()
        d = Deps(now=d.now or (lambda: datetime.now(UTC)), config_path=d.config_path)
        result, code = run(a, d)
    except UsageError as e:
        result, code = {"error": str(e)}, 2
    except Exception as e:     # the type only: a message may echo a path or a value
        result, code = {"error": "unexpected error", "error_type": type(e).__name__}, 2
    print(json.dumps(result, allow_nan=False, default=str), file=out)
    return code


if __name__ == "__main__":
    sys.exit(main())
