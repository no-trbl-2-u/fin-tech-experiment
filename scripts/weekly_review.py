"""The week's paper results of the four tracks, added up in one file (plan 38, chunks 38.2, 38.3, 38.4, 38.5 and the options track).

  python3 scripts/weekly_review.py --week YYYY-Www [--out-dir results/weekly] [--repo DIR] [--fetch]

Read only. The week runs from Saturday 00:00 UTC to the next Saturday 00:00 UTC and is named for the ISO week of the
Monday inside it (2026-W50 is Saturday 2026-12-05 to Saturday 2026-12-12). It writes one file,
<out-dir>/YYYY-Www.json, with sorted keys and no run time inside, so a second run on the same records writes the same
bytes. Nothing else is written: no ledger, no branch, no config. It never checks a branch out and never pushes.

Where the records come from. With --repo (the default when no input option is given) each record is read with
`git show origin/<branch>:<path>`, the way the daily loop reads them; --fetch runs `git fetch origin <branches>` first
(it never fetches by itself). For tests and hand runs each record can be named as a file instead:

  --paper-ledger FILE    the buy-and-hold track's ledger         (branch paper-ledger, ledger.jsonl)
  --decisions FILE       the daily loop's decisions              (branch paper-config, log/decisions.jsonl)
  --forward-dir DIR      the daily simulation's forward files    (branch daily-sim, forward/YYYY-MM-DD.json)
  --stock-ledger FILE    the stock day trader's pot ledger       (its own ledger branch)
  --coin-ledger FILE     the crypto trader's pot ledger          (its own ledger branch)
  --stock-results-dir D  the stock day trader's results folder: analytics/, calls/ and candidates/ (plan 40, 40.9);
                         default: the track's own folder in the repo, when the records are read from a repo
  --stock-stamps-dir D   the stock day trader's stamps, one <DATE>.json each (default: stamps/ in the results folder)
  --stock-trace-dir D    the stock day trader's session traces, one <DATE>.json each (default: traces/ in the results folder)
  --coin-results-dir D   the crypto trader's results folder: analytics/, calls/ and candidates/ (plan 40, 40.7);
                         default: the track's own folder in the repo, when the records are read from a repo
  --coin-stamps-dir D    the crypto trader's stamps, one <DATE>.json each (default: stamps/ in the results folder)
  --coin-trace-dir D     the crypto trader's session traces, one <DATE>.json each (default: traces/ in the results folder)
  --options-ledger FILE  the options pot's ledger                (its own ledger branch, the one file ledger.jsonl)
  --options-results-dir D  the options pot's day files, one <DATE>.json each; read only for whether each day's ledger and
                         account agreed (default: the track's own folder in the repo, when the records are read from a repo)
  --options-stamps-dir D   the options pot's stamps, one <DATE>.json each (default: stamps/ in the results folder)
  --options-trace-dir D  the options pot's session traces, one <DATE>.json each (default: traces/ in the results folder)
  --actions-json FILE    a recorded answer of GET /repos/{owner}/{repo}/actions/runs?created=FROM..TO

A track whose record is missing or unreadable is written as status "no_record" with a reason; the other tracks are
still written (A5). A figure with no source is null with a "why", never a guess. The combined view is a sum shown
in this file only: nothing in engine/, scripts/ or .github/workflows/ reads it (A6; tests/test_weekly_review.py).
The holdout (2024-12-03 to 2026-12-02) is never read: a week that touches it is refused with exit code 2.

Exit codes: 0 the file is written; 2 a usage error, a refused week or an unexpected error. One JSON object on stdout.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.weekly import analytics_blocks, coin_track, options_track, stock_track  # noqa: E402  (the pots' figures, one folder down)

UTC = timezone.utc
SCHEMA = 1
DEFAULT_OUT_DIR = ROOT / "results" / "weekly"
HOLDOUT_FIRST, HOLDOUT_LAST = date(2024, 12, 3), date(2026, 12, 2)   # sealed; paper records start after it
NOT_EVIDENCE = "A week of paper results is not evidence of an edge (ADR-0037)."
CLAUDE_USAGE_WHY = "no source the script can read (plan 38 open question 3)"
NO_LOOP_RECORDS = "this track writes no stamp or trace yet (plan 40 chunk 40.8); it sends no order and scans no candidate"
GENESIS = "0" * 64
TESTS_FILE = "tests.yml"       # .github/workflows/tests.yml defines the `tests` job
FAILED = ("failure", "timed_out", "startup_failure")

BUY_HOLD_BRANCH, BUY_HOLD_PATH = "paper-ledger", "ledger.jsonl"
DECISIONS_BRANCH, DECISIONS_PATH = "paper-config", "log/decisions.jsonl"
FORWARD_BRANCH, FORWARD_DIR = "daily-sim", "forward"
BUY_HOLD_BROKER = "alpaca_paper"


class UsageError(Exception):
    pass


class ReadError(Exception):
    """A record that is missing or unreadable; the message becomes the track's reason."""


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(f"usage: {message}")


def _parser():
    ap = _Parser(prog="weekly_review.py", description=__doc__.split("\n")[0])
    ap.add_argument("--week", required=True, help="the ISO week, YYYY-Www (Saturday before its Monday to the next)")
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR), help="where YYYY-Www.json is written")
    ap.add_argument("--repo", default=None, help="a git checkout to read the branches of (default: this one, "
                    "when no input file is named)")
    ap.add_argument("--fetch", action="store_true", help="run git fetch origin on the record branches first")
    ap.add_argument("--paper-ledger", default=None)
    ap.add_argument("--decisions", default=None)
    ap.add_argument("--forward-dir", default=None)
    ap.add_argument("--stock-ledger", default=None)
    ap.add_argument("--stock-results-dir", default=None,
                    help="the stock day trader's results folder (analytics/, calls/, candidates/ inside it); the money "
                         "figures are worked from the ledger alone")
    ap.add_argument("--stock-stamps-dir", default=None, help="stamps, <DATE>.json each (default: stamps/ in the results folder)")
    ap.add_argument("--stock-trace-dir", default=None, help="session traces, <DATE>.json each (default: traces/ in the results folder)")
    ap.add_argument("--coin-ledger", default=None)
    ap.add_argument("--coin-results-dir", default=None,
                    help="the crypto trader's results folder (analytics/, calls/, candidates/ inside it); the money "
                         "figures are worked from the ledger alone")
    ap.add_argument("--coin-stamps-dir", default=None, help="stamps, <DATE>.json each (default: stamps/ in the results folder)")
    ap.add_argument("--coin-trace-dir", default=None, help="session traces, <DATE>.json each (default: traces/ in the results folder)")
    ap.add_argument("--options-ledger", default=None)
    ap.add_argument("--options-results-dir", default=None,
                    help="the options pot's day files, <DATE>.json each, and its analytics/, calls/ and candidates/ folders; "
                         "the money figures are worked from the ledger alone")
    ap.add_argument("--options-stamps-dir", default=None, help="stamps, <DATE>.json each (default: stamps/ in the results folder)")
    ap.add_argument("--options-trace-dir", default=None, help="session traces, <DATE>.json each (default: traces/ in the results folder)")
    ap.add_argument("--actions-json", default=None)
    return ap


# ---- the week ----------------------------------------------------------------------------------------------------

def week_range(week):
    """(from_utc, to_utc, monday) of ISO week `week`: Saturday 00:00 UTC before its Monday to the next Saturday."""
    m = re.fullmatch(r"(\d{4})-W(\d{2})", week or "")
    if not m:
        raise UsageError("usage: --week must look like 2026-W50")
    try:
        monday = date.fromisocalendar(int(m.group(1)), int(m.group(2)), 1)
    except ValueError:
        raise UsageError(f"usage: {week} is not an ISO week")
    start = monday - timedelta(days=2)
    f = datetime(start.year, start.month, start.day, tzinfo=UTC)
    return f, f + timedelta(days=7), monday


def refuse_holdout(from_utc, to_utc):
    """Raise UsageError when the week overlaps the sealed holdout, whole days 2024-12-03 to 2026-12-02 (A: plan 38)."""
    first = datetime(HOLDOUT_FIRST.year, HOLDOUT_FIRST.month, HOLDOUT_FIRST.day, tzinfo=UTC)
    after = datetime(HOLDOUT_LAST.year, HOLDOUT_LAST.month, HOLDOUT_LAST.day, tzinfo=UTC) + timedelta(days=1)
    if from_utc < after and to_utc > first:
        raise UsageError(f"the week {from_utc:%Y-%m-%d} to {to_utc:%Y-%m-%d} overlaps the sealed holdout "
                         f"({HOLDOUT_FIRST} to {HOLDOUT_LAST}); it is not read")


def weekdays(from_utc, to_utc):
    out, d = [], from_utc.date()
    while d < to_utc.date():
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def all_days(from_utc, to_utc):
    out, d = [], from_utc.date()
    while d < to_utc.date():
        out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def _ts(s):
    try:
        t = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=UTC)


def _in(s, f, t):
    x = _ts(s)
    return x is not None and f <= x < t


# ---- reading records ---------------------------------------------------------------------------------------------

def _run(cmd, cwd=None):
    """(returncode, stdout, stderr) of a read-only command. The one place a subprocess starts."""
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as e:
        return 127, "", f"{type(e).__name__}"
    return p.returncode, p.stdout, p.stderr


class Sources:
    """Where each record is read from: a named file, or `git show origin/<branch>:<path>` in the repo."""

    def __init__(self, a):
        self.a = a
        named = any(getattr(a, k) for k in ("paper_ledger", "decisions", "forward_dir", "stock_ledger",
                                              "coin_ledger", "options_ledger", "actions_json"))
        self.repo = a.repo if a.repo else (None if named else str(ROOT))
        self.used = []

    def fetch(self, branches):
        if self.repo and self.a.fetch:
            rc, _o, err = _run(["git", "-C", self.repo, "fetch", "origin", *branches])
            if rc != 0:
                return f"git fetch failed: {err.strip()[:120]}"
        return None

    def _git(self, branch, path):
        rc, out, err = _run(["git", "-C", self.repo, "show", f"origin/{branch}:{path}"])
        if rc != 0:
            raise ReadError(f"cannot read origin/{branch}:{path}: {(err.strip() or 'not found')[:120]}")
        rc, h, _e = _run(["git", "-C", self.repo, "log", "-1", "--format=%H", f"origin/{branch}", "--", path])
        return out, {"branch": branch, "path": path, "last_commit": h.strip() or None if rc == 0 else None}

    def text(self, name, option, branch, path):
        """(text, source) of record `name`; ReadError when there is no source or it cannot be read."""
        if option:
            try:
                txt = Path(option).read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as e:
                raise ReadError(f"cannot read {option}: {type(e).__name__}")
            src = {"branch": None, "path": str(option), "last_commit": None}
        elif self.repo:
            txt, src = self._git(branch, path)
        else:
            raise ReadError("no source given for this record")
        src = {"name": name, **src, "sha256": hashlib.sha256(txt.encode("utf-8")).hexdigest()}
        self.used.append(src)
        return txt, src

    def forward(self, f_utc, t_utc):
        """(file name, parsed json) of the latest forward file named for a date before the week's end."""
        names = []
        if self.a.forward_dir:
            d = Path(self.a.forward_dir)
            if not d.is_dir():
                raise ReadError(f"{d} is not a folder")
            names = [p.name for p in d.iterdir() if p.is_file()]
        elif self.repo:
            rc, out, err = _run(["git", "-C", self.repo, "ls-tree", "--name-only", f"origin/{FORWARD_BRANCH}",
                                 FORWARD_DIR + "/"])
            if rc != 0:
                raise ReadError(f"cannot list origin/{FORWARD_BRANCH}:{FORWARD_DIR}: {(err.strip() or 'no')[:120]}")
            names = [x.rsplit("/", 1)[-1] for x in out.split()]
        else:
            raise ReadError("no source given for the forward files")
        cand = sorted(n for n in names if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.json", n)
                      and date.fromisoformat(n[:10]) < t_utc.date())
        if not cand:
            raise ReadError("no forward file dated before the end of the week")
        name = cand[-1]
        txt, _src = self.text(f"forward/{name}", str(Path(self.a.forward_dir) / name) if self.a.forward_dir else None,
                              FORWARD_BRANCH, f"{FORWARD_DIR}/{name}")
        try:
            return name, json.loads(txt)
        except ValueError:
            raise ReadError(f"forward/{name} is not JSON")


def parse_ledger(text):
    """(records, error). A ledger line is one JSON record; the hash chain is checked the way engine.ledger does it
    (sha256 of the canonical record without its hash, each prev_hash the one before, seq from 1). A broken chain or
    a bad line gives (None, reason)."""
    recs, prev = [], GENESIS
    for n, line in enumerate((x for x in text.splitlines() if x.strip()), 1):
        try:
            r = json.loads(line)
            body = {k: v for k, v in r.items() if k != "hash"}
            good = (r.get("seq") == n and r.get("prev_hash") == prev and isinstance(r.get("payload"), dict)
                    and r.get("hash") == hashlib.sha256(json.dumps(
                        body, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                        allow_nan=False).encode("utf-8")).hexdigest())
        except (ValueError, TypeError, AttributeError):
            good = False
        if not good:
            return None, f"the ledger fails its hash chain at seq {n}"
        recs.append(r)
        prev = r["hash"]
    return recs, None


def parse_lines(text):
    out = []
    for n, line in enumerate((x for x in text.splitlines() if x.strip()), 1):
        try:
            r = json.loads(line)
        except ValueError:
            raise ReadError(f"line {n} is not JSON")
        if not isinstance(r, dict):
            raise ReadError(f"line {n} is not an object")
        out.append(r)
    return out


def _no_record(reason):
    return {"status": "no_record", "reason": reason}


def _r(x, n=6):
    return None if x is None else round(x, n)


# ---- track 1: buy and hold (the daily loop) ----------------------------------------------------------------------

def _curve_return(curve, f_utc, t_utc):
    """(return, base_date, end_date, why) of a [[date, equity], ...] curve over the week: from its last point before
    the week to its last point inside it."""
    pts = sorted((str(d), float(v)) for d, v in curve)
    before = [p for p in pts if p[0] < f_utc.date().isoformat()]
    inside = [p for p in pts if f_utc.date().isoformat() <= p[0] < t_utc.date().isoformat()]
    if not inside:
        return None, None, None, "the curve has no point inside the week"
    base = before[-1] if before else pts[0]
    end = inside[-1]
    if end[0] <= base[0] or base[1] <= 0:
        return None, base[0], end[0], "the curve has only one point to work from"
    return round(end[1] / base[1] - 1, 8), base[0], end[0], None


def forward_figures(name, fw, f_utc, t_utc):
    out = {"source_file": f"forward/{name}", "rule_label": None, "rule_return": None, "spy_return": None,
           "base_date": None, "end_date": None, "last_date": fw.get("last_date"), "why": None}
    cur = [r for r in fw.get("results", []) if isinstance(r, dict) and r.get("current")]
    if len(cur) != 1 or not isinstance(cur[0].get("curve"), list):
        out["why"] = "the forward file has no single current rule with a curve"
    else:
        out["rule_label"] = cur[0].get("label")
        out["rule_return"], out["base_date"], out["end_date"], out["why"] = _curve_return(cur[0]["curve"], f_utc, t_utc)
    spy = fw.get("benchmark_curve")
    if isinstance(spy, list):
        out["spy_return"], b, e, why = _curve_return(spy, f_utc, t_utc)
        if why and not out["why"]:
            out["why"] = "SPY: " + why
    else:
        out["why"] = out["why"] or "the forward file has no benchmark curve"
    return out


def buy_hold(src, f_utc, t_utc):
    try:
        ltxt, _ = src.text("paper_ledger", src.a.paper_ledger, BUY_HOLD_BRANCH, BUY_HOLD_PATH)
        recs, err = parse_ledger(ltxt)
        if err:
            raise ReadError(err)
        dtxt, _ = src.text("decisions", src.a.decisions, DECISIONS_BRANCH, DECISIONS_PATH)
        decs = parse_lines(dtxt)
    except ReadError as e:
        return _no_record(str(e))
    fills = [r for r in recs if r.get("kind") == "fill" and r["payload"].get("broker") == BUY_HOLD_BROKER
             and _in(r.get("ts_utc"), f_utc, t_utc)]
    wk = [d for d in decs if isinstance(d.get("date"), str)
          and f_utc.date().isoformat() <= d["date"] < t_utc.date().isoformat()]
    upto = sorted((d for d in decs if isinstance(d.get("date"), str) and d["date"] < t_utc.date().isoformat()),
                  key=lambda d: d["date"])
    changes = [{k: d.get(k) for k in ("date", "action", "rule_before", "rule_after")} for d in wk
               if d.get("action") != "kept" or d.get("rule_before") != d.get("rule_after")]
    have = {d["date"] for d in decs if isinstance(d.get("date"), str)}
    due = weekdays(f_utc, t_utc)
    out = {
        "status": "ok",
        "analytics": analytics_blocks.not_recorded(NO_LOOP_RECORDS),
        "rule_in_force": upto[-1].get("rule_after") if upto else None,
        "rule_in_force_why": None if upto else "no decision line before the end of the week",
        "rule_changes": changes,
        "decisions_in_week": len(wk),
        "fills": {"count": len(fills), "buys": sum(1 for r in fills if r["payload"].get("side") == "buy"),
                  "sells": sum(1 for r in fills if r["payload"].get("side") == "sell")},
        "paper_equity": {"start": None, "end": None, "pnl_usd": None, "pnl_pct": None,
                         "why": "the paper ledger holds no starting-cash record and no account value, so the "
                                "paper account's equity cannot be worked from it"},
        "missed_runs": {"due": due, "missed": [d for d in due if d not in have],
                        "note": "Due = every Monday to Friday of the week; no exchange calendar is read, so a "
                                "market holiday shows as missed."},
    }
    try:
        name, fw = src.forward(f_utc, t_utc)
        out["forward"] = forward_figures(name, fw, f_utc, t_utc)
    except ReadError as e:
        out["forward"] = {"rule_return": None, "spy_return": None, "why": str(e)}
    return out


# ---- track 2: the stock day trader ---------------------------------------------------------------------------------

def stock_trader(src, f_utc, t_utc):
    try:
        cfg = stock_track.load_config()
        branch, path = stock_track.branch_and_path(cfg)
        txt, _ = src.text("stock_ledger", src.a.stock_ledger, branch, path)
        recs, err = parse_ledger(txt)
        if err:
            raise ReadError(err)
    except ReadError as e:
        return _no_record(str(e))
    except Exception as e:
        return _no_record(f"the day trader's config cannot be read: {type(e).__name__}")
    try:
        figs = stock_track.figures(recs, cfg, f_utc, t_utc, weekdays(f_utc, t_utc))
    except Exception as e:
        return _no_record(f"the pot cannot be worked from its ledger: {type(e).__name__}: {e}"[:200])
    try:
        ana = stock_track.analytics(all_days(f_utc, t_utc), stock_track.results_dir(src.a.stock_results_dir, src.repo),
                                    src.a.stock_stamps_dir, src.a.stock_trace_dir)
    except Exception as e:     # the analytics never take the money figures down with them
        ana = analytics_blocks.not_recorded(f"the session records cannot be read: {type(e).__name__}")
    return {"status": "ok", **figs, "analytics": ana}


# ---- track 3: the crypto trader (spec 37; chunk 38.4) ---------------------------------------------------------------

def crypto_trader(src, f_utc, t_utc):
    try:
        cfg = coin_track.load_config()
        branch, path = coin_track.branch_and_path(cfg)
        txt, _ = src.text("coin_ledger", src.a.coin_ledger, branch, path)
        recs, err = parse_ledger(txt)
        if err:
            raise ReadError(err)
    except ReadError as e:
        return _no_record(str(e))
    except Exception as e:
        return _no_record(f"the crypto trader's config cannot be read: {type(e).__name__}")
    try:
        figs = coin_track.figures(recs, cfg, f_utc, t_utc, all_days(f_utc, t_utc))
    except Exception as e:
        return _no_record(f"the pot cannot be worked from its ledger: {type(e).__name__}: {e}"[:200])
    try:
        ana = coin_track.analytics(all_days(f_utc, t_utc), coin_track.results_dir(src.a.coin_results_dir, src.repo),
                                   src.a.coin_stamps_dir, src.a.coin_trace_dir)
    except Exception as e:     # the analytics never take the money figures down with them
        ana = analytics_blocks.not_recorded(f"the session records cannot be read: {type(e).__name__}")
    return {"status": "ok", **figs, "analytics": ana}


# ---- track 4: the options trader (plan 43 pot; read the way the crypto trader is) ----------------------------------------

def options_trader(src, f_utc, t_utc):
    try:
        cfg = options_track.load_config()
        branch, path = options_track.branch_and_path(cfg)
        txt, _ = src.text("options_ledger", src.a.options_ledger, branch, path)
        recs, err = parse_ledger(txt)
        if err:
            raise ReadError(err)
    except ReadError as e:
        return _no_record(str(e))
    except Exception as e:
        return _no_record(f"the options trader's config cannot be read: {type(e).__name__}")
    try:
        figs = options_track.figures(recs, cfg, f_utc, t_utc, weekdays(f_utc, t_utc))
    except Exception as e:
        return _no_record(f"the pot cannot be worked from its ledger: {type(e).__name__}: {e}"[:200])
    try:
        files = options_track.day_files(all_days(f_utc, t_utc), options_track.results_dir(src.a.options_results_dir, src.repo))
    except Exception as e:     # the day files never take the money figures down with them
        files = {"dates": None, "why": f"the day files cannot be read: {type(e).__name__}"}
    try:
        ana = options_track.analytics(all_days(f_utc, t_utc), options_track.results_dir(src.a.options_results_dir, src.repo),
                                      src.a.options_stamps_dir, src.a.options_trace_dir)
    except Exception as e:     # the analytics never take the money figures down with them
        ana = analytics_blocks.not_recorded(f"the session records cannot be read: {type(e).__name__}")
    return {"status": "ok", **figs, "day_files": files, "analytics": ana}


# ---- combined -----------------------------------------------------------------------------------------------------

TRACKS = ("buy_hold", "stock_daytrader", "crypto_trader", "options_trader")      # the four tracks, in page order
POT_TRACKS = ("stock_daytrader", "crypto_trader", "options_trader")              # the ones whose pot holds the equity


def combined(tracks):
    start = end = 0.0
    counted, absent = [], []
    for name, t in tracks.items():
        if t.get("status") != "ok":
            absent.append({"track": name, "why": t.get("reason", "no record")})
        elif name in POT_TRACKS:
            counted.append(name)
            start += t["pot"]["equity_start_usd"]
            end += t["pot"]["equity_end_usd"]
        elif name == "buy_hold":
            pe = t["paper_equity"]
            if pe["start"] is None or pe["end"] is None:
                absent.append({"track": name, "why": pe["why"]})
            else:
                counted.append(name)
                start += pe["start"]
                end += pe["end"]
        else:
            absent.append({"track": name, "why": "no equity figure"})
    bh = tracks.get("buy_hold", {})
    spy = (bh.get("forward") or {}).get("spy_return") if bh.get("status") == "ok" else None
    return {"start_usd": _r(start) if counted else None, "end_usd": _r(end) if counted else None,
            "difference_usd": _r(end - start) if counted else None,
            "tracks_expected": list(TRACKS), "tracks_counted": counted, "tracks_absent": absent,
            "spy_return": spy,
            "spy_why": None if spy is not None else "SPY's return for the week could not be worked from the forward files",
            "note": NOT_EVIDENCE}


# ---- costs ---------------------------------------------------------------------------------------------------------

def costs_from_runs(answers, source):
    """The week's Actions use from recorded GitHub answers (a dict, or a list of pages): minutes by workflow
    (updated_at minus run_started_at), the `tests` runs' count and average length, and failed runs (A7)."""
    runs = []
    for a in answers if isinstance(answers, list) else [answers]:
        if not isinstance(a, dict) or not isinstance(a.get("workflow_runs"), list):
            return {"status": "no_record", "reason": "the answer has no workflow_runs list", **_usage()}
        runs += [r for r in a["workflow_runs"] if isinstance(r, dict)]
    by, unmeasured, failed, tests = {}, 0, 0, []
    for r in runs:
        path = r.get("path")
        # group by the workflow file (a run's display name can differ run to run); the name only when no path
        name = os.path.basename(path) if isinstance(path, str) and path else str(r.get("name") or "unnamed")
        is_tests = name == TESTS_FILE or (not path and r.get("name") == "tests")
        a, b = _ts(r.get("run_started_at")), _ts(r.get("updated_at"))
        if r.get("conclusion") in FAILED:
            failed += 1
        if a is None or b is None or b < a:
            unmeasured += 1
            minutes = None
        else:
            minutes = (b - a).total_seconds() / 60
            by[name] = by.get(name, 0.0) + minutes
        if is_tests:
            tests.append(minutes)
    ok = [m for m in tests if m is not None]
    return {"status": "ok", "source": source, "runs": len(runs),
            "minutes_by_workflow": {k: round(v, 4) for k, v in sorted(by.items())},
            "total_minutes": round(sum(by.values()), 4),
            "tests_runs": {"count": len(tests), "average_minutes": round(sum(ok) / len(ok), 4) if ok else None,
                           "why": None if ok else "no `tests` run with both times"},
            "failed_runs": failed, "unmeasured_runs": unmeasured,
            "failed_means": list(FAILED), **_usage()}


def _usage():
    return {"claude_usage": {"value": None, "why": CLAUDE_USAGE_WHY}}


def _gh_pages(repo, f_utc, t_utc):
    """The Actions runs of the week through `gh api` (GET only, read only), 100 a page. ReadError on any failure."""
    created = f"{f_utc:%Y-%m-%dT%H:%M:%SZ}..{t_utc:%Y-%m-%dT%H:%M:%SZ}"
    pages = []
    for n in range(1, 21):
        rc, out, err = _run(["gh", "api", "--method", "GET",
                             f"repos/{{owner}}/{{repo}}/actions/runs?created={created}&per_page=100&page={n}"],
                            cwd=repo)
        if rc != 0:
            raise ReadError(f"gh api failed: {(err.strip() or 'no answer')[:120]}")
        try:
            page = json.loads(out)
        except ValueError:
            raise ReadError("gh api answered something that is not JSON")
        pages.append(page)
        got = len(page.get("workflow_runs") or []) if isinstance(page, dict) else 0
        if got < 100 or n * 100 >= int(page.get("total_count") or 0):
            return pages
    raise ReadError("more than 20 pages of runs; not read")


def costs(src, f_utc, t_utc):
    a = src.a
    try:
        if a.actions_json:
            txt, s = src.text("actions_runs", a.actions_json, None, None)
            try:
                answers = json.loads(txt)
            except ValueError:
                raise ReadError(f"{a.actions_json} is not JSON")
            return costs_from_runs(answers, "recorded answer " + Path(a.actions_json).name)
        if src.repo:
            return costs_from_runs(_gh_pages(src.repo, f_utc, t_utc), "gh api repos/{owner}/{repo}/actions/runs")
        raise ReadError("no --actions-json and no repository to ask")
    except ReadError as e:
        return {"status": "no_record", "reason": str(e), **_usage()}


# ---- the file ------------------------------------------------------------------------------------------------------

def build(a):
    f, t, monday = week_range(a.week)
    iso = monday.isocalendar()
    name = f"{iso[0]}-W{iso[1]:02d}"
    refuse_holdout(f, t)
    src = Sources(a)
    branches = [BUY_HOLD_BRANCH, DECISIONS_BRANCH, FORWARD_BRANCH, stock_track.branch_and_path()[0]]
    try:
        branches.append(coin_track.branch_and_path()[0])
    except Exception:       # a config that will not load is told by the track itself, as no_record
        pass
    fetch_note = src.fetch(branches)
    try:      # its own fetch: a pot whose branch is not on the remote yet must not stop the other branches being fetched
        notes = [n for n in (fetch_note, src.fetch([options_track.branch_and_path()[0]])) if n]
        fetch_note = "; ".join(notes) or None
    except Exception:
        pass
    tracks = {"buy_hold": buy_hold(src, f, t), "stock_daytrader": stock_trader(src, f, t),
              "crypto_trader": crypto_trader(src, f, t),
              "options_trader": options_trader(src, f, t)}
    doc = {"week": name, "from_utc": f.strftime("%Y-%m-%dT%H:%M:%SZ"), "to_utc": t.strftime("%Y-%m-%dT%H:%M:%SZ"),
           "tracks": tracks, "combined": combined(tracks), "costs": costs(src, f, t),
           "small_sample": analytics_blocks.small_sample(),
           "sources": sorted(src.used, key=lambda s: s["name"]),
           "generated_by": {"script": "scripts/weekly_review.py", "plan": "38", "schema": SCHEMA,
                            "fetch_note": fetch_note}}
    return name, doc


def write_atomic(path, text):
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def main(argv=None, out=None):
    out = sys.stdout if out is None else out
    try:
        a = _parser().parse_args(argv)
        name, doc = build(a)
        out_dir = Path(a.out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"{name}.json"
        write_atomic(path, json.dumps(doc, indent=2, sort_keys=True, allow_nan=False) + "\n")
        result = {"ok": True, "week": name, "file": str(path),
                  "tracks": {k: v["status"] for k, v in doc["tracks"].items()}, "costs": doc["costs"]["status"]}
        code = 0
    except UsageError as e:
        result, code = {"ok": False, "error": str(e)}, 2
    except Exception as e:     # the type only: a message may echo a path or a command
        result, code = {"ok": False, "error": "unexpected error", "error_type": type(e).__name__}, 2
    print(json.dumps(result, allow_nan=False, default=str), file=out)
    return code


if __name__ == "__main__":
    sys.exit(main())
