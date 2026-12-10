"""The weekly readback (plan/26, chunk 26.26, finding TW-6, D93): what the loop's own logs show.

  python3 scripts/loop_readback.py --decisions <pc>/log/decisions.jsonl --trials <pc>/log/trials.jsonl \
      --postmortem <pc>/log/postmortem.json --bar-watch <pc>/log/bar-watch.jsonl --date 2026-12-11 \
      --out <tmp>/readback.json

Reads the decision log, the trial registry, the post-mortem and the bar watch (all read only) and writes one
JSON file, --out: kept and changed days; how often each limb of the evidence bar was the one that failed (and
how often it failed at all) in the bar watch; how far limb 4 (the Deflated Sharpe) was from 0.95 over the last
20 sessions of the bar watch; the rules tried; and the US sessions since the first logged day on which the loop
left no line. A file that is missing gives a null for its sections and a line in `notes`; a file that is there
but cannot be read is exit 2 and nothing is written. Three lines on stdout say what it shows.

Reports only: it changes no rule, no limit and no threshold, reads no git and no network, and writes nothing
but --out. The thresholds are the bar's own (`scripts/loop_decision.py`), imported, not copied.

Exit 0: written. Exit 2: bad input (a corrupt file, a bad or future --date); a message on stderr beginning
`loop_readback: bad input:`; nothing written.
Spec: docs/specs/loop-log.md, "The weekly readback".
"""
import argparse
import json
import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import loop_decision as ld  # noqa: E402

from engine import loop_log, trials  # noqa: E402

SCHEMA = 1
WINDOW = 20                    # sessions of the bar watch read for limb 4 (the bar's own change window)


class ReadbackError(ValueError):
    """Bad input; the message starts with the file at fault."""


def _lines(path, name):
    """The JSON objects of a JSON-lines file, or None when the file does not exist."""
    if not os.path.exists(path):
        return None
    try:
        with open(path, "rb") as f:
            raw = f.read()
        parts = raw.split(b"\n")
        if parts[-1] == b"":
            parts.pop()
        elif parts != [b""]:
            raise ReadbackError(f"{name}: the file's last line does not end in a newline")
        out = []
        for n, part in enumerate(parts, 1):
            try:
                d = json.loads(part.decode("utf-8"))
            except (ValueError, UnicodeDecodeError) as e:
                raise ReadbackError(f"{name}: line {n}: {e}") from None
            if not isinstance(d, dict):
                raise ReadbackError(f"{name}: line {n}: not a JSON object")
            out.append(d)
        return out
    except OSError as e:
        raise ReadbackError(f"{name}: {e}") from None


def _ok(limb, value):
    """Whether a bar-watch limb value meets the bar (the bar's own thresholds); not known fails."""
    if value is None:
        return False
    if limb == "challenger_sessions":
        return value >= ld.MIN_CHALLENGER_SESSIONS
    if limb == "dwell":
        return value >= ld.MIN_DWELL
    if limb == "change_budget":
        return value <= ld.MAX_CHANGES
    if limb == "deflated_sharpe":
        return value >= ld.DSR_BAR
    if limb == "beats_shadow":
        return isinstance(value, dict) and value["challenger"] > value["shadow"]
    if limb == "not_fragile":
        return value is not True
    raise ReadbackError(f"bar-watch: unknown limb {limb}")


def decisions_section(lines):
    kept = [d["date"] for d in lines if d["action"] == "kept"]
    changed = [d for d in lines if d["action"] == "changed"]
    return {"days": len(lines), "kept": len(kept), "changed": len(changed),
            "first_date": lines[0]["date"] if lines else None, "last_date": lines[-1]["date"] if lines else None,
            "changes": [{"date": d["date"], "from": loop_log.rule_key(d["rule_before"]),
                         "to": loop_log.rule_key(d["rule_after"])} for d in changed]}


def limbs_section(watch):
    """How often each limb failed, and how often it was the only one failing, over the bar watch's lines (a rule
    on a day). A stale line has no values and is counted apart."""
    out = {k: {"failed": 0, "only_failure": 0} for k in ld.LIMBS}
    scored = stale = 0
    for l in watch:
        if l.get("stale"):
            stale += 1
            continue
        limbs = l.get("limbs")
        if not isinstance(limbs, dict):
            raise ReadbackError("bar-watch: a line has no limbs")
        scored += 1
        bad = [k for k in ld.LIMBS if not _ok(k, limbs.get(k))]
        for k in bad:
            out[k]["failed"] += 1
        if len(bad) == 1:
            out[bad[0]]["only_failure"] += 1
    return {"lines": scored, "stale_lines": stale, "limbs": out}


def limb4_section(watch):
    """Limb 4 against 0.95 over the last WINDOW sessions of the bar watch: each session's best value among the
    rules, and its distance below the bar (negative: past it)."""
    best = {}
    for l in watch:
        if l.get("stale"):
            continue
        v = (l.get("limbs") or {}).get("deflated_sharpe")
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            d = l["date"]
            best[d] = v if d not in best else max(best[d], v)
    days = sorted(best)[-WINDOW:]
    rows = [{"date": d, "best": round(best[d], 4), "gap": round(ld.DSR_BAR - best[d], 4)} for d in days]
    gaps = [r["gap"] for r in rows]
    return {"bar": ld.DSR_BAR, "sessions": rows, "last_gap": gaps[-1] if gaps else None,
            "mean_gap": round(sum(gaps) / len(gaps), 4) if gaps else None,
            "smallest_gap": min(gaps) if gaps else None}


def not_run_section(decisions, day):
    """US sessions from the first logged day to the day before `day` with no decision line."""
    if not decisions:
        return {"count": 0, "days": [], "from": None}
    from engine import data
    first = date.fromisoformat(decisions[0]["date"])
    end = date.fromisoformat(day) - timedelta(days=1)
    logged = {d["date"] for d in decisions}
    if end < first:
        return {"count": 0, "days": [], "from": first.isoformat()}
    clock = data.SessionClock(first, end)
    missing = [s.isoformat() for s in clock.sessions(first, end) if s.isoformat() not in logged]
    return {"count": len(missing), "days": missing, "from": first.isoformat()}


def postmortem_section(pm):
    if not isinstance(pm, dict):
        raise ReadbackError("postmortem: not a JSON object")
    eps = pm.get("episodes") or []
    since = pm.get("since_last") or {}
    return {"date": pm.get("date"), "label": pm.get("label"), "episodes": len(eps),
            "deepest": max((e.get("depth", 0.0) for e in eps), default=0.0),
            "new_episodes": since.get("new_episodes"), "deeper": since.get("deeper")}


def build(decisions=None, registry=None, postmortem=None, watch=None, day=None):
    """The readback as a dict. Each input is None when its file is missing: its sections are null and `notes`
    says so. `registry` is the trial registry's counts, `postmortem` the stored post-mortem."""
    notes = {}
    out = {"schema": SCHEMA, "date": day}
    missing = {"decisions": decisions is None, "trials": registry is None, "postmortem": postmortem is None,
               "bar-watch": watch is None}
    out["decisions"] = None if decisions is None else decisions_section(decisions)
    out["not_run"] = None if decisions is None else not_run_section(decisions, day)
    out["limbs"] = None if watch is None else limbs_section(watch)
    out["limb4"] = None if watch is None else limb4_section(watch)
    if decisions is None and registry is None:
        out["rules_tried"] = None
    else:
        out["rules_tried"] = {"attempt_count": decisions[-1]["attempt_count"] if decisions else None,
                              "registry": registry}
    out["postmortem"] = None if postmortem is None else postmortem_section(postmortem)
    for name, gone in missing.items():
        if gone:
            notes[name] = "file missing: its sections are null"
    if watch is not None and not watch:
        notes["bar-watch"] = "file is empty: no limb counts and no limb 4 distance yet"
    out["notes"] = notes
    out["note"] = "Information only: it changes no rule, no limit and no threshold of the bar."
    return out


def summary(rb):
    """Three lines for the day's page."""
    d, n, w, p = rb["decisions"], rb["not_run"], rb["limbs"], rb["limb4"]
    a = ("decisions: not known (no decision log)" if d is None else
         f"decisions: {d['days']} logged days, {d['kept']} kept, {d['changed']} changed; "
         f"{'not known' if n is None else n['count']} sessions with no line"
         + ("" if rb["rules_tried"] is None or rb["rules_tried"]["attempt_count"] is None
            else f"; {rb['rules_tried']['attempt_count']} rules tried"))
    if w is None or not w["lines"]:
        b = "bar watch: not known (no bar-watch lines)"
    else:
        only = {k: v["only_failure"] for k, v in w["limbs"].items() if v["only_failure"]}
        b = (f"bar watch: {w['lines']} rule-days; the only failing limb: "
             + (", ".join(f"{k} {v}" for k, v in only.items()) if only else "none")
             + "; limb 4 "
             + ("not known" if p["last_gap"] is None else
                f"{p['last_gap']:+.2f} from {p['bar']} now, {p['mean_gap']:+.2f} on average over {len(p['sessions'])} sessions"))
    pm = rb["postmortem"]
    c = ("post-mortem: not known (no post-mortem)" if pm is None else
         f"post-mortem: {pm['label']} on {pm['date']}: {pm['episodes']} drawdown episode(s), deepest {pm['deepest']:.1%}")
    return [a, b, c]


def _arg(a, name):
    return getattr(a, name.replace("-", "_"))


def main(argv=None, now=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--decisions", required=True, help="log/decisions.jsonl")
    ap.add_argument("--trials", required=True, help="log/trials.jsonl")
    ap.add_argument("--postmortem", required=True, help="log/postmortem.json")
    ap.add_argument("--bar-watch", required=True, help="log/bar-watch.jsonl")
    ap.add_argument("--date", required=True, help="the loop day, YYYY-MM-DD")
    ap.add_argument("--out", required=True, help="the readback file, <tmp>/readback.json")
    a = ap.parse_args(argv)
    try:
        try:
            day = date.fromisoformat(a.date).isoformat()
        except ValueError:
            raise ReadbackError("date: must be a date, YYYY-MM-DD") from None
        if day != a.date or day > loop_log.today_ny(now):
            raise ReadbackError(f"date: {a.date} is not a past or present New York date, YYYY-MM-DD")
        try:
            decisions = loop_log.read(a.decisions) if os.path.exists(a.decisions) else None
        except loop_log.LoopLogError as e:
            raise ReadbackError(f"decisions: {e}") from None
        try:
            registry = trials.counts(trials.read(a.trials)) if os.path.exists(a.trials) else None
        except trials.TrialsError as e:
            raise ReadbackError(f"trials: {e}") from None
        pm = None
        if os.path.exists(a.postmortem):
            try:
                with open(a.postmortem, encoding="utf-8") as f:
                    pm = json.load(f)
            except (OSError, ValueError) as e:
                raise ReadbackError(f"postmortem: {e}") from None
        watch = _lines(_arg(a, "bar-watch"), "bar-watch")
        rb = build(decisions, registry, pm, watch, day)
    except (ReadbackError, KeyError, TypeError) as e:
        print(f"loop_readback: bad input: {e}", file=sys.stderr)
        return 2
    folder = os.path.dirname(os.path.abspath(a.out))
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".readback-", suffix=".tmp")
    with os.fdopen(fd, "wb") as f:
        f.write((json.dumps(rb, indent=1, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8"))
    os.replace(tmp, a.out)
    for line in summary(rb):
        print(f"loop_readback: {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
