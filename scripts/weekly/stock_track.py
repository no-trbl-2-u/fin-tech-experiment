"""The stock day trader's week, worked from its own ledger records (plan 38, chunk 38.3, A3).

Read only. It is handed the pot's ledger records (already read and chain-checked by scripts/weekly_review.py) and
returns the week's figures. Every figure that is an amount of money comes from engine/daytrade/pot.py (the pot's
own state) or engine/daytrade/report.py (the same code that writes the day's record), so the week agrees with
the day report's records for the same days by construction; tests/test_weekly_review.py compares them.

This file is kept out of scripts/weekly_review.py on purpose: tests/test_daytrade_isolation.py keeps every file that
sits directly in scripts/ and engine/ from naming the day-trading track. The names live here, one folder down.

No write function of the ledger is imported. Nothing here sends, cancels or changes an order.
"""
import hashlib
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from engine import analytics_shapes as shapes
from scripts.weekly import analytics_blocks
from engine.daytrade import config as dtconfig
from engine.daytrade import departures as dtdepartures
from engine.daytrade import pot as potmod
from engine.daytrade import report

UTC = timezone.utc
ROOT = Path(__file__).resolve().parent.parent.parent
RESULTS_DIR = "results/daytrade"      # the track's own results folder; analytics/, calls/ and candidates/ sit in it
FLATTEN_SUB = "flatten"             # calls/flatten/<DATE>.jsonl: the flatten task's own call log (ADR-0068 follow-up)
NY = ZoneInfo("America/New_York")
EPS = 1e-9
TAGS = ("earnings", "other", "none")
TAG_RE = re.compile(r"^\s*catalyst:\s*(earnings|other|none)\b", re.I)
SESSION_KINDS = ("decision", "order", "fill", "refusal")


def next_day(days):
    """The date (YYYY-MM-DD) after the last of `days`, or None for no days. This New York pot reads the UTC-named files
    of that date as well: the evening of its last New York day (from 19:00 or 20:00 on) is the next UTC date."""
    return (date.fromisoformat(max(days)) + timedelta(days=1)).isoformat() if days else None


def ny_key(file_date, utc_text, days):
    """The New York date (YYYY-MM-DD) a line of a UTC-named file belongs to, or None when it is outside `days`.

    The call logs are named by the UTC date each line starts on (engine/*/calllog.py: start_utc[:10]) and the stock
    pot's candidates file by the UTC date of seen_utc, but this pot's days are New York days: a line started on Sunday
    19:30 New York sits in Monday's UTC file and belongs to Sunday; one started on Friday 20:00 New York sits in
    Saturday's file and belongs to Friday. `file_date` is the file's name, `utc_text` the line's time. A line whose time
    does not read, or whose UTC date is not the file's name (a file the writer did not name), keeps the file's name."""
    try:
        t = datetime.strptime(str(utc_text), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
        key = t.astimezone(NY).date().isoformat() if t.date().isoformat() == file_date else file_date
    except ValueError:
        key = file_date
    return key if key in days else None


def branch_and_path(cfg=None):
    """(branch, path in that branch) of the pot's ledger: the branch is the config's, never retyped."""
    cfg = cfg or dtconfig.load()
    return cfg.ledger_branch, "ledger.jsonl"


def load_config():
    return dtconfig.load()


def _ts(r):
    try:
        t = datetime.fromisoformat(str(r.get("ts_utc")).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=UTC)


def _mine(r, cfg):
    p = r.get("payload")
    return isinstance(p, dict) and p.get("broker") == cfg.broker


def _codes(p):
    codes = p.get("codes")
    if isinstance(codes, list) and codes:
        return [str(c) for c in codes]
    return [f"adapter:{p.get('source') or 'unknown'}"]


def _entry_id(c, buys):
    """The client order id of the entry a closed trade belongs to. A bracket exit carries the entry's id; a flatten
    sell carries its own, so the entry is then the latest buy order of that symbol sent before the exit."""
    if c.get("client_order_id") in buys["by_id"]:
        return c["client_order_id"]
    before = [(t, i) for t, sym, i in buys["rows"] if sym == c["symbol"] and t <= c["ts_utc"]]
    return max(before)[1] if before else None


def _r_multiple(c, decisions, buys):
    """(exit - average entry) / (decision's entry - decision's stop) for one closed trade; None when the decision's
    entry and stop are not both on record or the risk is not above zero."""
    d = decisions.get(_entry_id(c, buys)) or {}
    entry, stop = d.get("entry"), d.get("stop")
    if isinstance(entry, bool) or isinstance(stop, bool) or not isinstance(entry, (int, float)) \
            or not isinstance(stop, (int, float)) or entry - stop <= EPS:
        return None
    return (c["exit"] - c["entry"]) / (entry - stop)


def figures(records, cfg, from_utc, to_utc, due_days):
    """The week [from_utc, to_utc) for the pot. `due_days` is the list of weekday dates (YYYY-MM-DD) a session was due.
    Raises potmod.PotError (or any error from the pot) when the records cannot be worked; the caller makes that a
    no_record."""
    s0 = potmod.compute(records, cfg, from_utc - timedelta(microseconds=1))
    s1 = potmod.compute(records, cfg, to_utc - timedelta(microseconds=1))
    in_week = [r for r in records if _mine(r, cfg) and (t := _ts(r)) is not None and from_utc <= t < to_utc]
    refused = {r["payload"].get("client_order_id") for r in records
               if _mine(r, cfg) and r.get("kind") == "refusal" and r["payload"].get("client_order_id")}
    decisions = {r["payload"].get("client_order_id"): r["payload"].get("decision") for r in records
                 if _mine(r, cfg) and r.get("kind") == "decision" and isinstance(r["payload"].get("decision"), dict)}

    # sessions run: New York dates with a decision, order, fill, refusal or dry run in the week
    run_days = set()
    for r in in_week:
        p = r["payload"]
        if r.get("kind") in SESSION_KINDS or (r.get("kind") == "note" and p.get("msg") == "dry_run"):
            run_days.add(_ts(r).astimezone(NY).date())
    day_recs = {}
    for day in sorted(run_days):
        day_recs[day.isoformat()] = report.build(
            records, cfg, day, now=report.day_end(day),
            ledger_info={"verified": True, "records": len(records), "path": None})

    realized = sum(d["pnl"]["realized_today"] or 0.0 for d in day_recs.values())
    entries = sum(d["trades"]["entries"] for d in day_recs.values())
    exits = sum(d["trades"]["exits"] for d in day_recs.values())
    wins = sum(d["trades"]["wins"] for d in day_recs.values())
    losses = sum(d["trades"]["losses"] for d in day_recs.values())
    by_code = {}
    for d in day_recs.values():
        for k, v in d["refusals_by_code"].items():
            by_code[k] = by_code.get(k, 0) + v
    closed = [c for d in day_recs.values() for c in d["trades"]["closed"]]

    buys = {"rows": [(r["ts_utc"], (r["payload"].get("order") or {}).get("symbol"), r["payload"].get("client_order_id"))
                     for r in records if _mine(r, cfg) and r.get("kind") == "order"
                     and (r["payload"].get("order") or {}).get("side") == "buy"]}
    buys["by_id"] = {i for _t, _s, i in buys["rows"]}

    # entries by catalyst tag (the decision's reason starts "catalyst: earnings|other|none")
    tags = {t: {"trades": 0, "realized_usd": 0.0} for t in (*TAGS, "untagged")}
    tag_of = {}
    for r in in_week:
        p = r["payload"]
        if r.get("kind") == "order" and (p.get("order") or {}).get("side") == "buy" \
                and p.get("client_order_id") not in refused:
            m = TAG_RE.match(str((decisions.get(p.get("client_order_id")) or {}).get("reason") or ""))
            tag = m.group(1).lower() if m else "untagged"
            tag_of[p.get("client_order_id")] = tag
            tags[tag]["trades"] += 1
    for c in closed:
        t = tags[tag_of.get(_entry_id(c, buys), "untagged")]
        t["realized_usd"] += c["pnl"]
    for t in tags.values():
        t["realized_usd"] = round(t["realized_usd"], 6)

    rs = [x for x in (_r_multiple(c, decisions, buys) for c in closed) if x is not None]
    if rs:
        avg_r = {"value": round(sum(rs) / len(rs), 6), "trades_counted": len(rs), "why": None}
    else:
        avg_r = {"value": None, "trades_counted": 0,
                 "why": "no closed trade with a decision that holds both an entry and a stop" if closed
                 else "no closed trade in the week"}

    flat = [d for d, rec in day_recs.items() if rec["pot"].get("ok") and not rec["pot"]["positions"]]
    start, end = s0.equity, s1.equity
    return {
        "pot": {"equity_start_usd": round(start, 6), "equity_end_usd": round(end, 6),
                "pnl_usd": round(end - start, 6),
                "pnl_pct": round((end - start) / start * 100, 6) if start > 0 else None,
                "realized_usd": round(realized, 6), "equity_basis_end": s1.equity_basis,
                "pot_usd": s1.pot_usd, "open_positions_end": [p.symbol for p in s1.positions],
                "note": "Equity values an open position at its stop when no mark is given (conservative)."},
        "trades": {"entries": entries, "round_trips": exits, "wins": wins, "losses": losses,
                   "flat": exits - wins - losses,
                   "note": "A round trip is one closing sell fill; a bracket that fills in parts counts each part."},
        "average_r": avg_r,
        "refusals_by_code": dict(sorted(by_code.items())),
        "trades_by_catalyst": tags,
        "days_flat_at_close": {"count": len(flat), "of_sessions_run": len(day_recs), "dates": flat},
        "sessions": {"run": len(day_recs), "due": len(due_days), "run_dates": sorted(day_recs),
                     "due_dates": list(due_days),
                     "missed_dates": [d for d in due_days if d not in day_recs],
                     "note": "Due = every Monday to Friday of the week; no exchange calendar is read, so a "
                             "market holiday shows as missed."},
    }


# ---- the session's own records (plan 40, chunk 40.9): read only, nothing is written ---------------------------------------

HINT_STAMP = " (no results folder is known, so the default stamps/ folder in it is not read; name a folder with --stock-stamps-dir)"
HINT_TRACE = " (no results folder is known, so the default traces/ folder in it is not read; name a folder with --stock-trace-dir)"
STAMPS_SUB = "stamps"      # <results folder>/stamps/<DATE>.json: where the day-trader skill writes the session's stamp (chunk 40.10)
TRACES_SUB = "traces"      # <results folder>/traces/<DATE>.json: where it writes the session trace


def results_dir(option, repo):
    """The track's results folder: the option when given, else <repo>/results/daytrade when a repo is read, else None."""
    if option:
        return Path(option)
    return (Path(repo) / RESULTS_DIR) if repo else None


class _Reader:
    """Reads one folder of per-day files named <DATE><suffix>. Never raises: a file that cannot be read or does not fit
    its shape is counted as unreadable and skipped."""

    def __init__(self, folder, dates, suffix):
        self.folder, self.suffix = (Path(folder) if folder else None), suffix
        self.dates = list(dates)
        self.unreadable = 0
        self.found = []          # the dates that have a file
        self._h = hashlib.sha256()

    def files(self):
        if self.folder is None or not self.folder.is_dir():
            return []
        out = []
        for d in self.dates:
            p = self.folder / f"{d}{self.suffix}"
            if p.is_file():
                out += [(d, p)]
        return out

    def texts(self):
        out = []
        for d, p in self.files():
            try:
                txt = p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                self.unreadable += 1
                continue
            self.found += [d]
            self._h.update(f"{d}{self.suffix}\0".encode() + txt.encode("utf-8") + b"\0")
            out += [(d, txt)]
        return out

    def json_files(self):
        out = {}
        for d, txt in self.texts():
            try:
                out[d] = json.loads(txt)
            except ValueError:
                self.unreadable += 1
        return out

    def jsonl_files(self):
        out = {}
        for d, txt in self.texts():
            rows = []
            for line in (x for x in txt.splitlines() if x.strip()):
                try:
                    rows += [json.loads(line)]
                except ValueError:
                    self.unreadable += 1
            out[d] = rows
        return out

    def info(self):
        return {"dates": sorted(self.found), "unreadable": self.unreadable,
                "sha256": self._h.hexdigest() if self.found else None}

    def why(self, what, hint=""):
        if self.folder is None:
            return f"no folder given for the {what}{hint}"
        if not self.folder.is_dir():
            return f"the {what} folder is not there"
        return f"no {what} file for a day of the week"


def _ok(kind, rec, rd):
    try:
        return shapes.validate(kind, rec)
    except shapes.ShapeError:
        rd.unreadable += 1
        return None


def _checked(kind, rows, rd):
    return [r for r in (_ok(kind, x, rd) for x in rows) if r is not None]


def _stamp_of(obj):
    return obj.get("stamp") if isinstance(obj, dict) and isinstance(obj.get("stamp"), dict) else obj


def analytics(days, results_folder, stamps_dir, trace_dir):
    """The week's analytics blocks for the pot's track (analytics_blocks.build). `days` are the dates (YYYY-MM-DD) of the
    week, New York dates for this pot (a call log and the candidates file are named by the UTC date and read by the
    New York date of each line); `results_folder` holds analytics/<DATE>.json, calls/<DATE>.jsonl and candidates/<DATE>.jsonl; `stamps_dir` and
    `trace_dir` hold <DATE>.json (a stamp, and a session trace); each defaults to stamps/ and traces/ inside the results
    folder, where the day-trader skill writes them (chunk 40.10), and a missing one is null with a reason."""
    base = Path(results_folder) if results_folder else None
    stamps_dir = stamps_dir or (base / STAMPS_SUB if base else None)
    trace_dir = trace_dir or (base / TRACES_SUB if base else None)
    sub = (lambda n: base / n) if base else (lambda n: None)
    ra = _Reader(sub("analytics"), days, ".json")
    more = [next_day(days)] if days else []
    # the call logs and the candidates file are named by the UTC date, so each also reads the day after the week
    rc = _Reader(sub("calls"), [*days, *more], ".jsonl")
    rk = _Reader(sub("candidates"), [*days, *more], ".jsonl")
    rs = _Reader(stamps_dir, days, ".json")
    rt = _Reader(trace_dir, days, ".json")

    env = {d: v for d, v in ra.json_files().items() if isinstance(v, dict)}
    trades, day_recs, passed = [], [], None
    sold_by_day, sold_bad = None, 0       # the day analytics' `sold_early` lists (35.25); None until a file carries one
    deps_by_day, deps_bad = None, 0       # the day analytics' `departures` lists (35.22); None until a file carries one
    for d in sorted(env):
        e = env[d]
        trades += _checked("trade", e.get("trades") if isinstance(e.get("trades"), list) else [], ra)
        day = e.get("day")
        if isinstance(day, dict):
            ok = _ok("day", day, ra)
            day_recs += [ok] if ok else []
        dl = e.get("departures")
        if isinstance(dl, list):
            deps_by_day = deps_by_day if deps_by_day is not None else {}
            deps_by_day[d] = [x for x in dl if dtdepartures.check_line(x)]
            deps_bad += len(dl) - len(deps_by_day[d])
        sl = e.get("sold_early")
        if isinstance(sl, list):
            sold_by_day = sold_by_day if sold_by_day is not None else {}
            sold_by_day[d] = [x for x in sl if analytics_blocks.sold_row_ok(x)]
            sold_bad += len(sl) - len(sold_by_day[d])
        po = e.get("passed_over")
        if isinstance(po, dict):
            po = po.get("records")
        if isinstance(po, list):
            passed = (passed or []) + po
    # a call log is named by the UTC date the call started on (engine/daytrade/calllog.py), and the pot's days are New York
    # days, so each line goes to the New York date of its start (ny_key)
    dayset = set(days)
    calls = {}

    def add_calls(rd):
        for d, rows in rd.jsonl_files().items():
            if d in dayset:
                calls.setdefault(d, [])
            for r in _checked("call", rows, rd):
                k = ny_key(d, r.get("start_utc"), dayset)
                if k:
                    calls[k] = calls.get(k, []) + [r]

    add_calls(rc)
    # the flatten task's own calls land in calls/flatten/<DATE>.jsonl, so its pull request and the session's never
    # write the same file (2026-12-16: PR #288 conflicted on calls/<DATE>.jsonl); a day's calls are both, by start time
    rcf = _Reader(sub("calls") / FLATTEN_SUB if base else None, [*days, *more], ".jsonl")
    add_calls(rcf)
    for d in calls:
        calls[d] = sorted(calls[d], key=lambda x: str(x.get("start_utc") or "") if isinstance(x, dict) else "")
    cand, helpers = {}, {}
    for d, rows in rk.jsonl_files().items():
        if d in dayset:
            cand.setdefault(d, [])
            helpers.setdefault(d, [])
        last, seen = None, False       # a helper line follows its candidate's line and goes to the same day
        for x in rows:
            if isinstance(x, dict) and x.get("kind") in ("candidate", "helper") and isinstance(x.get("record"), dict):
                ok = _ok(x["kind"], x["record"], rk)
                if ok:
                    # the file is named by the UTC date of seen_utc (scripts/daytrade_order.py), the day is New York's
                    k = ny_key(d, ok.get("seen_utc") if x["kind"] == "candidate" else None, dayset)
                    if x["kind"] == "candidate":
                        last, seen = k, True
                    elif seen:
                        k = last
                    if k:
                        dest = cand if x["kind"] == "candidate" else helpers
                        dest[k] = dest.get(k, []) + [ok]
            else:
                rk.unreadable += 1
    for k in set(cand) | set(helpers):
        cand.setdefault(k, [])
        helpers.setdefault(k, [])
    for rd in (rc, rcf, rk):
        rd.found = [d for d in rd.found if d in dayset]      # the day after the week is read, not counted
    traces = {d: t for d, t in ((d, _ok("trace", v, rt)) for d, v in rt.json_files().items()) if t}
    stamps = {d: s for d, s in ((d, _ok("stamp", _stamp_of(v), rs)) for d, v in rs.json_files().items()) if s}

    read = {
        "trades": trades, "days": day_recs, "passed_over": passed, "calls": calls, "candidates": cand,
        "helpers": helpers, "traces": traces, "stamps": stamps,
        "why": {"calls": rc.why("call log"), "trace": rt.why("session trace", HINT_TRACE),
                "candidates": rk.why("candidates"),
                "passed_over": "no passed_over key in the day's analytics files (plan 40 chunk 40.6)",
                "trades": ra.why("trade analytics"), "stamps": rs.why("stamp", HINT_STAMP)},
        "sources": {"analytics": ra.info(), "calls": rc.info(), "candidates": rk.info(), "stamps": rs.info(),
                    "trace": rt.info()},
    }
    out = analytics_blocks.build(read)
    out["departures"] = analytics_blocks.departures_block(
        deps_by_day, deps_bad, "no departures key in the day's analytics files (plan 35 chunk 35.22)")
    out["sold_early"] = analytics_blocks.sold_early_block(
        sold_by_day, sold_bad, "no sold_early key in the day's analytics files (plan 35 chunk 35.25)")
    return out
