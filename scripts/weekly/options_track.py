"""The options pot's week, worked from its own ledger records (plan 38, the options chunk, ADR-0069).

Read only. It is handed the pot's ledger records (already read and chain-checked by scripts/weekly_review.py) and returns
the week's figures for the fourth track, `options_trader`: spreads opened and closed, the week's result after fees,
the open units at their last mark, the latches. Every amount of money comes from engine/spreadtrade/pot.py (the pot's
own state), so the week agrees with the pot's own day reports by construction. The pot's day files
(results/spreadtrade/<New York day>.json) are read only for whether each day's ledger and account agreed.

This is the only file outside the pot that names it (a named exception in tests/test_spread_trade_isolation.py: owner's
call of 2026-12-17, plan 38, ADR-0069). The names live here so that scripts/weekly_review.py stays free of them.

Only the pot's config and its state module are imported: no write function of the ledger, no order script, no adapter,
no broker. No file is opened for writing and no network is used. Nothing here sends, cancels or changes an order.
Everything in it is PAPER money (a virtual pot); nothing is a claim about real money or an edge.
"""
import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from engine import analytics_shapes as shapes
from engine.spreadtrade import config as sconfig
from engine.spreadtrade import departures as sdepartures
from engine.spreadtrade import pot as potmod
from scripts.weekly import analytics_blocks

UTC = timezone.utc
NY = ZoneInfo("America/New_York")
RESULTS_DIR = "results/spreadtrade"      # the pot's own day files, <New York day>.json each
HUNDRED = Decimal(100)
STAMPS_SUB = "stamps"      # <results folder>/stamps/<DATE>.json: where the options-trader skill writes the session's stamp
TRACES_SUB = "traces"      # <results folder>/traces/<DATE>.json: where it writes the session trace
GUARD_SUB = "guard"        # calls/guard/<DATE>.jsonl: the close guard's own call log (its scheduled session is separate)
HINT_STAMP = " (no results folder is known, so the default stamps/ folder in it is not read; name a folder with --options-stamps-dir)"
HINT_TRACE = " (no results folder is known, so the default traces/ folder in it is not read; name a folder with --options-trace-dir)"
LATCH_NOTES = ("safety_latch_set", "safety_latch_cleared")   # the notes the pot's halt latch is written with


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
    """(branch, path in that branch) of the pot's ledger: the branch is the config's, never retyped. The file sits at
    the root of the branch, as the one file `ledger.jsonl`."""
    cfg = cfg or sconfig.load()
    return cfg.ledger_branch, "ledger.jsonl"


def load_config():
    return sconfig.load()


def results_dir(option, repo):
    """The pot's day-file folder: the option when given, else <repo>/results/spreadtrade when a repo is read, else None."""
    if option:
        return Path(option)
    return (Path(repo) / RESULTS_DIR) if repo else None


def _ts(r):
    try:
        t = datetime.fromisoformat(str(r.get("ts_utc")))
    except ValueError:
        return None
    return t if t.tzinfo else None     # the pot refuses a time with no zone, so there is no guess at one here


def _mine(r, cfg):
    p = r.get("payload")
    return isinstance(p, dict) and p.get("broker") == cfg.broker


def _num(x, n=6):
    return None if x is None else round(float(x), n)


def _dec(x):
    return Decimal(str(x)) if x not in (None, "") else Decimal(0)


def _codes(p):
    codes = p.get("codes")
    if isinstance(codes, (list, tuple)) and codes:
        return [str(c) for c in codes]
    reasons = p.get("reasons")
    if isinstance(reasons, (list, tuple)) and reasons:
        return [str(reasons[0])]
    return [str(p.get("code") or p.get("reason") or "unknown")]


def _unit_row(u):
    return {"unit": u.key, "underlying": u.underlying, "kind": u.net_side, "right": u.right, "expiry": u.expiry,
            "qty": u.qty, "entry_net": _num(u.entry_net), "mark": _num(u.last_mark), "mark_basis": u.mark_basis,
            "value_usd": _num(u.value_usd, 2), "max_loss_usd": _num(u.max_loss_usd, 2), "exit_by": u.exit_by}


def _latches(s):
    return {**s.latches, "halt_reason": s.halt_reason, "drawdown_pct": _num(s.drawdown_pct, 4),
            "peak_equity_usd": _num(s.peak)}


def figures(records, cfg, from_utc, to_utc, due_days):
    """The week [from_utc, to_utc) for the pot. `due_days` is the list of dates (YYYY-MM-DD) a session was due.
    Raises potmod.PotError (or any error from the pot) when the records cannot be worked, or when the pot's state is
    not ok; the caller makes that a no_record."""
    s0 = potmod.compute(records, cfg, from_utc - timedelta(microseconds=1))
    s1 = potmod.compute(records, cfg, to_utc - timedelta(microseconds=1))
    if not (s0.ok and s1.ok):
        raise potmod.PotError(s1.reason or s0.reason or "the pot's state is not ok")

    held = {u.key: u.qty for u in s0.units}      # contracts held, moved by the week's fills
    opened, closed, order_ids = set(), set(), set()
    contracts_open = contracts_close = 0
    fees = realized = Decimal(0)
    fills = refusals = assignments = 0
    by_code, run_days, latch_notes = {}, set(), 0
    for i, r in enumerate(records):
        t = _ts(r)
        if not _mine(r, cfg) or t is None or not (from_utc <= t < to_utc):
            continue
        p, kind = r["payload"], r.get("kind")
        day = t.astimezone(potmod.NY).date().isoformat()
        if kind == "fill":
            q, key = int(_dec(p.get("qty"))), p.get("unit")
            fills += 1
            run_days.add(day)
            fees += _dec(p.get("fees_usd"))
            px = _dec(p.get("net_price"))
            if p.get("intent") == "open":
                opened.add(key)
                contracts_open += q
                held[key] = held.get(key, 0) + q
            else:
                before = potmod.compute(records[:i], cfg, to_utc).units_by_key().get(key)
                if before is None:
                    raise potmod.PotError(f"close fill for a unit not held: {key}")
                per = (px - before.entry_net) if p.get("net_side") == "debit" else (before.entry_net - px)
                realized += per * q * HUNDRED
                contracts_close += q
                held[key] = held.get(key, 0) - q
                if held[key] <= 0:
                    closed.add(key)
        elif kind == "order":
            order_ids.add(p.get("client_order_id"))
            run_days.add(day)
        elif kind == "decision":
            run_days.add(day)
        elif kind == "refusal":
            if p.get("dry"):          # a dry run is not a session (its refusals are dated apart)
                continue
            run_days.add(day)
            refusals += 1
            for c in _codes(p):
                by_code[c] = by_code.get(c, 0) + 1
        elif kind == "note":
            if p.get("msg") == "assignment_seen":
                assignments += 1
            elif p.get("msg") in LATCH_NOTES:
                latch_notes += 1
    realized_after_fees = realized - fees        # fees on opens and closes both come off the week
    start, end = s0.equity, s1.equity
    stale = s1.equity_basis in ("stale", "mixed") or any(u.mark_basis == "stale" for u in s1.units)
    return {
        "pot": {"equity_start_usd": _num(start), "equity_end_usd": _num(end), "pnl_usd": _num(end - start),
                "pnl_pct": _num((end - start) / start * 100) if start > 0 else None,
                "realized_usd": _num(realized_after_fees), "equity_basis_end": s1.equity_basis,
                "pot_usd": _num(s1.pot_usd), "open_positions_end": [u.key for u in s1.units],
                "note": "Profit and loss is the change in the pot's equity after fees; an open spread is valued at its "
                        "last recorded mark (its entry price until a first mark). Realized is the closed contracts' "
                        "result less all the week's fees. Paper money."},
        "fees_paid_usd": _num(fees),
        "spreads": {"opened": len(opened), "closed": len(closed), "contracts_opened": contracts_open,
                    "contracts_closed": contracts_close, "orders_sent": len(order_ids), "fills": fills,
                    "note": "A spread is one unit (underlying, expiry, right, two strikes); opened and closed count units "
                            "with a fill in the week, a unit counted as closed when its last contract went out."},
        "open_units_end": [_unit_row(u) for u in s1.units],
        "open_risk_usd_end": _num(s1.open_spread_risk_usd, 2),
        "marks_stale_end": stale,
        "latches": {"start": _latches(s0), "end": _latches(s1), "latch_notes_in_week": latch_notes,
                    "assignments_seen_in_week": assignments,
                    "note": "daily_loss_stop, derisk and halt as the pot's state holds them at each end of the week."},
        "refusals_total": refusals,
        "refusals_by_code": dict(sorted(by_code.items())),
        "sessions": {"run": len(run_days), "due": len(due_days), "run_dates": sorted(run_days),
                     "due_dates": list(due_days), "missed_dates": [x for x in due_days if x not in run_days],
                     "note": "Due = every Monday to Friday of the week; no exchange calendar is read, so a market "
                             "holiday shows as missed."},
    }


def day_files(days, results_folder):
    """What the pot's own day files say of the week, read only and never fatal: the dates that have a file, how many
    could not be read, and the days whose ledger and account did not agree. Null with a reason when there is no
    folder or no file for a day of the week."""
    base = Path(results_folder) if results_folder else None
    if base is None:
        return {"dates": None, "why": "no results folder is known; name one with --options-results-dir"}
    if not base.is_dir():
        return {"dates": None, "why": "the day-file folder is not there"}
    found, unreadable, not_reconciled, unconfirmed = [], 0, [], []
    h = hashlib.sha256()
    for d in days:
        p = base / f"{d}.json"
        if not p.is_file():
            continue
        try:
            txt = p.read_text(encoding="utf-8")
            doc = json.loads(txt)
            if not isinstance(doc, dict):
                raise ValueError
        except (OSError, UnicodeDecodeError, ValueError):
            unreadable += 1
            continue
        found.append(d)
        h.update(f"{d}\0".encode() + txt.encode("utf-8") + b"\0")
        if doc.get("reconciled") is False:
            not_reconciled.append(d)
        elif doc.get("reconciled") is None:
            unconfirmed.append(d)
    if not found:
        return {"dates": [], "unreadable": unreadable, "not_reconciled": [], "unconfirmed": [], "sha256": None,
                "why": "no day file for a day of the week"}
    return {"dates": sorted(found), "unreadable": unreadable, "not_reconciled": not_reconciled,
            "unconfirmed": unconfirmed, "sha256": h.hexdigest(), "why": None}


# ---- the session records (plan 40, chunk 40.?osp-weekly): the same blocks as the other readers, from the pot's own folders ----

class _Reader:
    """Reads one folder of per-day files named <DATE><suffix>. Never raises: a file that cannot be read or does not fit
    its shape is counted as unreadable and skipped."""

    def __init__(self, folder, dates, suffix):
        self.folder, self.suffix = (Path(folder) if folder else None), suffix
        self.dates = list(dates)
        self.unreadable = 0
        self.found = []          # the dates that have a file
        self._h = hashlib.sha256()

    def texts(self):
        out = []
        if self.folder is None or not self.folder.is_dir():
            return out
        for d in self.dates:
            p = self.folder / f"{d}{self.suffix}"
            if not p.is_file():
                continue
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
    """The week's analytics blocks for the options pot (analytics_blocks.build). `days` are the New York dates
    (YYYY-MM-DD) of the week; `results_folder` holds analytics/<DATE>.json, calls/<DATE>.jsonl, calls/guard/<DATE>.jsonl
    and candidates/<DATE>.jsonl; `stamps_dir` and `trace_dir` hold <DATE>.json (a stamp, and a session trace); each
    defaults to stamps/ and traces/ inside the results folder, where the options-trader skill writes them, and a missing
    one is null with a reason. A unit held for days is on the analytics file of every day it was open: the latest copy of
    each opening order is kept, so a unit counts once (open until the day it closed). Reads only."""
    base = Path(results_folder) if results_folder else None
    stamps_dir = stamps_dir or (base / STAMPS_SUB if base else None)
    trace_dir = trace_dir or (base / TRACES_SUB if base else None)
    sub = (lambda n: base / n) if base else (lambda n: None)
    ra = _Reader(sub("analytics"), days, ".json")
    more = [next_day(days)] if days else []
    rc = _Reader(sub("calls"), [*days, *more], ".jsonl")      # named by the UTC date: the day after the week is read too
    rk = _Reader(sub("candidates"), days, ".jsonl")           # named by the New York date (engine/spreadtrade/candidates.py)
    rs = _Reader(stamps_dir, days, ".json")
    rt = _Reader(trace_dir, days, ".json")

    env = {d: v for d, v in ra.json_files().items() if isinstance(v, dict)}
    latest, day_recs = {}, []
    deps_by_day, deps_bad = None, 0       # the day analytics' `departures` lists (40.?osp-departures); None until a file carries one
    for d in sorted(env):
        e = env[d]
        dl = e.get("departures")
        if isinstance(dl, list):
            deps_by_day = deps_by_day if deps_by_day is not None else {}
            deps_by_day[d] = [x for x in dl if sdepartures.check_line(x)]
            deps_bad += len(dl) - len(deps_by_day[d])
        for t in _checked("trade", e.get("trades") if isinstance(e.get("trades"), list) else [], ra):
            latest[t["client_order_id"]] = t
        day = e.get("day")
        if isinstance(day, dict):
            ok = _ok("day", day, ra)
            day_recs += [ok] if ok else []
    trades = [latest[k] for k in sorted(latest)]
    # a call log is named by the UTC date the call started on (engine/spreadtrade/calllog.py), and the pot's days are New
    # York days, so each line goes to the New York date of its start (ny_key)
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
    # the guard's scheduled session writes its own file (calls/guard/<DATE>.jsonl), so its pull request and the
    # trading session's never write the same file; a day's calls are both, by start time
    rcg = _Reader(sub("calls") / GUARD_SUB if base else None, [*days, *more], ".jsonl")
    add_calls(rcg)
    for d in calls:
        calls[d] = sorted(calls[d], key=lambda x: str(x.get("start_utc") or ""))
    for rd in (rc, rcg):
        rd.found = [d for d in rd.found if d in dayset]      # the day after the week is read, not counted
    cand, helpers = {}, {}
    for d, rows in rk.jsonl_files().items():
        cand[d], helpers[d] = [], []
        for x in rows:
            if isinstance(x, dict) and x.get("kind") in ("candidate", "helper") and isinstance(x.get("record"), dict):
                ok = _ok(x["kind"], x["record"], rk)
                if ok:
                    (cand if x["kind"] == "candidate" else helpers)[d] += [ok]
            else:
                rk.unreadable += 1
    traces = {d: t for d, t in ((d, _ok("trace", v, rt)) for d, v in rt.json_files().items()) if t}
    stamps = {d: s for d, s in ((d, _ok("stamp", _stamp_of(v), rs)) for d, v in rs.json_files().items()) if s}

    read = {
        "trades": trades, "days": day_recs, "passed_over": None, "calls": calls, "candidates": cand,
        "helpers": helpers, "traces": traces, "stamps": stamps,
        "why": {"calls": rc.why("call log"), "trace": rt.why("session trace", HINT_TRACE),
                "candidates": rk.why("candidates"),
                "passed_over": "a skipped underlying names no spread, so no hypothetical can be computed for the options pot",
                "trades": ra.why("trade analytics"), "stamps": rs.why("stamp", HINT_STAMP)},
        "sources": {"analytics": ra.info(), "calls": rc.info(), "candidates": rk.info(), "stamps": rs.info(),
                    "trace": rt.info()},
    }
    out = analytics_blocks.build(read)
    out["departures"] = analytics_blocks.departures_block(
        deps_by_day, deps_bad, "no departures key in the day's analytics files (spread_analytics.py writes one)")
    return out
