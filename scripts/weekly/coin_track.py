"""The crypto trader's week, worked from its own ledger records (plan 38, chunk 38.4, A4).

Read only. It is handed the pot's ledger records (already read and chain-checked by scripts/weekly_review.py) and
returns the week's figures: the same ones as the stock day trader's (pot equity at the start and end of the week, profit
and loss, trades, wins, losses, average R, refusals by reason, days flat, sessions run) plus the fees paid. Every
amount of money comes from engine/cryptotrade/pot.py (the pot's own state) or engine/cryptotrade/report.py (the code
that writes the day's report), so the week agrees with the day reports for the same days by construction.

This is the only file outside the crypto track that names the crypto pot (a named exception in
tests/test_crypto_trade_isolation.py: owner, 2026-12-11, plan 38 chunk 38.4, ADR-0059). The names live here so that
scripts/weekly_review.py stays free of them.

No write function of the ledger is imported, no file is opened for writing, and no broker is called: the day report
is built with broker_orders=None, and no price series is fetched (marks, SPY and BTC closes are left empty, so an
open coin is valued at its resting stop, the conservative figure). Nothing here sends, cancels or changes an order.
"""
import hashlib
import json
from datetime import datetime, time, timedelta, timezone
from pathlib import Path

from engine import analytics_shapes as shapes
from scripts.weekly import analytics_blocks
from engine.cryptotrade import config as cconfig
from engine.cryptotrade import departures as cdepartures
from engine.cryptotrade import pot as potmod
from engine.cryptotrade import report

UTC = timezone.utc
RESULTS_DIR = "results/cryptotrade"   # the track's own results folder; analytics/, calls/, candidates/, stamps/ and traces/ sit in it
FLATTEN_SUB = "flatten"             # calls/flatten/<DATE>.jsonl: the flatten task's own call log (ADR-0068 follow-up)
SESSION_KINDS = ("decision", "order", "fill", "refusal")   # a dry run is not a session: it is dated apart (CDT-0001)


def branch_and_path(cfg=None):
    """(branch, path in that branch) of the pot's ledger: the branch is the config's, never retyped. The file sits at
    the root of the branch (checked on origin/crypto-ledger, 2026-12-11)."""
    cfg = cfg or cconfig.load()
    return cfg.ledger_branch, "ledger.jsonl"


def load_config():
    return cconfig.load()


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


def figures(records, cfg, from_utc, to_utc, due_days):
    """The week [from_utc, to_utc) for the pot. `due_days` is the list of UTC dates (YYYY-MM-DD) a session was due.
    Raises potmod.CryptoPotError (or any error from the pot) when the records cannot be worked; the caller makes that
    a no_record."""
    s0 = potmod.compute(records, cfg, from_utc - timedelta(microseconds=1))
    s1 = potmod.compute(records, cfg, to_utc - timedelta(microseconds=1))

    # one day report for each UTC day of the week (broker_orders=None: the account is never read)
    days = [from_utc.date() + timedelta(days=k) for k in range((to_utc.date() - from_utc.date()).days)]
    day_recs, entries = {}, 0
    for day in days:
        day_recs[day.isoformat()] = report.build_report(records, cfg, day, {}, {}, {}, None)
        entries += potmod.compute(records, cfg, datetime.combine(day, time.max, tzinfo=UTC)).trades_today

    # sessions run: UTC dates with a decision, order, fill or refusal in the week; a dry run alone is not one, and
    # neither is a probe (chunk 37.23): its order and refusal records are not a session's work
    run_days = set()
    for r in records:
        t = _ts(r)
        if r.get("payload", {}).get("probe") is True and r.get("kind") in ("order", "refusal"):
            continue
        if _mine(r, cfg) and t is not None and from_utc <= t < to_utc and potmod.record_kind(r) in SESSION_KINDS:
            run_days.add(t.astimezone(UTC).date().isoformat())

    # each round trip once: an open trade is on every later day's report, so the latest copy of a row is kept
    rows = {}
    for key in sorted(day_recs):
        for t in day_recs[key]["trades"]:
            rows[(t["client_order_id"], t["entry_time"])] = t
    closed = [t for t in rows.values() if t["outcome"] != "open" and t["exit_time"] is not None
              and from_utc <= datetime.fromisoformat(t["exit_time"]) < to_utc]
    wins = sum(1 for t in closed if t["pnl_usd"] is not None and t["pnl_usd"] > 0)
    losses = sum(1 for t in closed if t["pnl_usd"] is not None and t["pnl_usd"] < 0)

    by_reason = {}
    for rec in day_recs.values():
        for k, v in rec["refusals"].items():
            by_reason[k] = by_reason.get(k, 0) + v

    rs = [t["r_multiple"] for t in closed if t["r_multiple"] is not None]
    if rs:
        avg_r = {"value": round(sum(rs) / len(rs), 6), "trades_counted": len(rs), "why": None}
    else:
        avg_r = {"value": None, "trades_counted": 0,
                 "why": "no closed trade with a stop on record" if closed else "no closed trade in the week"}

    fees_usd = round(sum(rec["fees"]["usd"] or 0.0 for rec in day_recs.values()), 6)
    fees_coin = round(sum(rec["fees"]["coin_qty"] or 0.0 for rec in day_recs.values()), 12)
    fills = sum(rec["fills"] for rec in day_recs.values())
    flat = [k for k in sorted(run_days) if day_recs[k]["pot"]["ok"] and not day_recs[k]["pot"]["open_positions"]]
    start, end = s0.equity, s1.equity
    return {
        "pot": {"equity_start_usd": _num(start), "equity_end_usd": _num(end), "pnl_usd": _num(end - start),
                "pnl_pct": _num((end - start) / start * 100) if start > 0 else None,
                "realized_usd": _num(s1.realized_total - s0.realized_total), "equity_basis_end": s1.equity_basis,
                "pot_usd": _num(s1.pot_usd), "open_positions_end": [p.symbol for p in s1.positions],
                "note": "Equity values an open coin at its resting stop when no mark is given (conservative). "
                        "Profit and loss is after fees."},
        "fees_paid_usd": fees_usd,
        "fees": {"usd": fees_usd, "coin_qty": fees_coin, "fills": fills,
                 "note": "A buy's fee is taken in the coin and valued at the fill price; a record's own fee_usd is "
                         "used when it has one (engine/cryptotrade/report.py)."},
        "trades": {"entries": entries, "round_trips": len(closed), "wins": wins, "losses": losses,
                   "flat": len(closed) - wins - losses,
                   "note": "An entry is a buy order sent and not refused; a round trip is a position closed in the "
                           "week; wins and losses are after fees."},
        "average_r": avg_r,
        "refusals_by_code": dict(sorted(by_reason.items())),
        "days_flat_at_close": {"count": len(flat), "of_sessions_run": len(run_days), "dates": flat},
        "sessions": {"run": len(run_days), "due": len(due_days), "run_dates": sorted(run_days),
                     "due_dates": list(due_days),
                     "missed_dates": [x for x in due_days if x not in run_days],
                     "note": "Due = every day of the week (the session runs daily, UTC)."},
    }


# ---- the session records (plan 40, chunk 40.7, A11): the same blocks as the stock reader, from the track's own folders ----

HINT_STAMP = " (no results folder is known, so the default stamps/ folder in it is not read; name a folder with --coin-stamps-dir)"
HINT_TRACE = " (no results folder is known, so the default traces/ folder in it is not read; name a folder with --coin-trace-dir)"
STAMPS_SUB = "stamps"      # <results folder>/stamps/<DATE>.json: where the crypto-trader skill writes the session's stamp
TRACES_SUB = "traces"      # <results folder>/traces/<DATE>.json: where it writes the session trace


def results_dir(option, repo):
    """The track's results folder: the option when given, else <repo>/results/cryptotrade when a repo is read, else None."""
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
    """The week's analytics blocks for the crypto pot's track (analytics_blocks.build). `days` are the UTC dates
    (YYYY-MM-DD) of the week; `results_folder` holds analytics/<DATE>.json, calls/<DATE>.jsonl and
    candidates/<DATE>.jsonl; `stamps_dir` and `trace_dir` hold <DATE>.json (a stamp, and a session trace); each defaults
    to stamps/ and traces/ inside the results folder, where the crypto-trader skill writes them, and a missing one is
    null with a reason. Reads only; the shapes are engine.analytics_shapes."""
    base = Path(results_folder) if results_folder else None
    stamps_dir = stamps_dir or (base / STAMPS_SUB if base else None)
    trace_dir = trace_dir or (base / TRACES_SUB if base else None)
    sub = (lambda n: base / n) if base else (lambda n: None)
    ra = _Reader(sub("analytics"), days, ".json")
    rc = _Reader(sub("calls"), days, ".jsonl")
    rk = _Reader(sub("candidates"), days, ".jsonl")
    rs = _Reader(stamps_dir, days, ".json")
    rt = _Reader(trace_dir, days, ".json")

    env = {d: v for d, v in ra.json_files().items() if isinstance(v, dict)}
    trades, day_recs, passed = [], [], None
    sold_by_day, sold_bad = None, 0       # the day analytics' `sold_early` lists (37.13); None until a file carries one
    est_by_day, est_bad = None, 0         # the day analytics' `estimates` blocks (37.15); None until a file carries one
    shadow_by_day, shadow_bad = None, 0   # the day analytics' `shadow` blocks (37.17); None until a file carries the key
    deps_by_day, deps_bad = None, 0       # the day analytics' `departures` lists (40.?crypto-departures); None until a file carries one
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
            deps_by_day[d] = [x for x in dl if cdepartures.check_line(x)]
            deps_bad += len(dl) - len(deps_by_day[d])
        sl = e.get("sold_early")
        if isinstance(sl, list):
            sold_by_day = sold_by_day if sold_by_day is not None else {}
            sold_by_day[d] = [x for x in sl if analytics_blocks.sold_row_ok(x)]
            sold_bad += len(sl) - len(sold_by_day[d])
        if "estimates" in e:
            est_by_day = est_by_day if est_by_day is not None else {}
            if analytics_blocks.estimates_ok(e["estimates"]):
                est_by_day[d] = e["estimates"]
            else:
                est_bad += 1
        if "shadow" in e:
            shadow_by_day = shadow_by_day if shadow_by_day is not None else {}
            if e["shadow"] is None:
                shadow_by_day[d] = None
            elif analytics_blocks.shadow_ok(e["shadow"]):
                shadow_by_day[d] = e["shadow"]
            else:
                shadow_bad += 1
        po = e.get("passed_over")
        if isinstance(po, dict):
            po = po.get("records")
        if isinstance(po, list):
            passed = (passed or []) + po
    calls = {d: _checked("call", rows, rc) for d, rows in rc.jsonl_files().items()}
    # the flatten task's own calls land in calls/flatten/<DATE>.jsonl, so its pull request and the session's never
    # write the same file (2026-12-16: PR #288 conflicted on calls/<DATE>.jsonl); a day's calls are both, by start time
    rcf = _Reader(sub("calls") / FLATTEN_SUB if base else None, days, ".jsonl")
    for d, rows in rcf.jsonl_files().items():
        both = calls.get(d, []) + _checked("call", rows, rcf)
        calls[d] = sorted(both, key=lambda x: str(x.get("start_utc") or "") if isinstance(x, dict) else "")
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
        "trades": trades, "days": day_recs, "passed_over": passed, "calls": calls, "candidates": cand,
        "helpers": helpers, "traces": traces, "stamps": stamps,
        "why": {"calls": rc.why("call log"), "trace": rt.why("session trace", HINT_TRACE),
                "candidates": rk.why("candidates"),
                "passed_over": "no passed_over key in the day's analytics files (crypto_analytics.py writes one)",
                "trades": ra.why("trade analytics"), "stamps": rs.why("stamp", HINT_STAMP)},
        "sources": {"analytics": ra.info(), "calls": rc.info(), "candidates": rk.info(), "stamps": rs.info(),
                    "trace": rt.info()},
    }
    out = analytics_blocks.build(read)
    out["departures"] = analytics_blocks.departures_block(
        deps_by_day, deps_bad, "no departures key in the day's analytics files (crypto_analytics.py writes one)")
    out["sold_early"] = analytics_blocks.sold_early_block(
        sold_by_day, sold_bad, "no sold_early key in the day's analytics files (crypto_analytics.py writes one)")
    out["estimates"] = analytics_blocks.estimates_block(      # from the day files alone: the raw estimates are never read
        est_by_day, est_bad, "no estimates key in the day's analytics files (crypto_analytics.py writes one)")
    out["shadow"] = analytics_blocks.shadow_block(            # from the day files alone: the raw shadow book is never read
        shadow_by_day, shadow_bad, "no shadow key in the day's analytics files (crypto_analytics.py writes one)")
    return out
