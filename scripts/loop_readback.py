"""The weekly readback (plan/26, chunk 26.26, finding TW-6, D93; 31.7 adds `expected`, `digest` and a fuller
`postmortem`): what the loop's own logs show.

  python3 scripts/loop_readback.py --decisions <pc>/log/decisions.jsonl --trials <pc>/log/trials.jsonl \
      --postmortem <pc>/log/postmortem.json --bar-watch <pc>/log/bar-watch.jsonl --date 2026-12-11 \
      [--forward <tmp>/forward.json] [--digest <pc>/log/scorecard.jsonl] --out <tmp>/readback.json

Reads the decision log, the trial registry, the post-mortem and the bar watch (all read only) and writes one
JSON file, --out: kept and changed days; how often each limb of the evidence bar was the one that failed (and
how often it failed at all) in the bar watch; how far limb 4 (the Deflated Sharpe) was from 0.95 over the last
20 sessions of the bar watch; the rules tried; and the US sessions since the first logged day on which the loop
left no line. With --forward: each prediction (`expected`) of the decision log checked once its horizon is
reached (the scorecard's own base point and return rule), `met`, `missed`, `not yet` or `not known`. With
--digest: the first and last of the last 20 lines of the kept digest and how many lines are missing. The
post-mortem's worst days and episodes are counted by regime tag. A file that is missing gives a null for its sections and a line in `notes`; a file that is there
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
import loop_scorecard as sc  # noqa: E402

from engine import loop_log, regime, trials  # noqa: E402

SCHEMA = 1
WINDOW = 20                    # sessions of the bar watch read for limb 4 (the bar's own change window)
DIGEST_WINDOW = 20             # lines of the kept digest read (31.7)
MIN_VERDICTS = 10              # decisions with a verdict before any calibration figure is given (31.7, A16)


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


def _by_tag(items, key):
    """Counts by regime tag: the four tags always, `unknown` only when one is there."""
    out = {t: 0 for t in regime.REGIMES}
    for it in items:
        t = it.get(key) if isinstance(it, dict) else None
        t = t if isinstance(t, str) and t else regime.UNKNOWN
        out[t] = out.get(t, 0) + 1
    return out


def postmortem_section(pm):
    """The stored post-mortem's summary, and (31.7, A17) the rule in use's worst days and drawdown episodes
    counted by regime tag, the deepest episode and today's tag. Counts are over what the file lists."""
    if not isinstance(pm, dict):
        raise ReadbackError("postmortem: not a JSON object")
    eps = pm.get("episodes") or []
    since = pm.get("since_last") or {}
    worst = pm.get("worst_days") or []
    regimes = pm.get("regimes") or []
    deep = max(eps, key=lambda e: e.get("depth", 0.0), default=None)
    return {"date": pm.get("date"), "label": pm.get("label"), "episodes": len(eps),
            "deepest": max((e.get("depth", 0.0) for e in eps), default=0.0),
            "new_episodes": since.get("new_episodes"), "deeper": since.get("deeper"),
            "worst_days_by_regime": _by_tag(worst, "regime"),
            "episodes_by_regime": _by_tag(eps, "regime_at_trough"),
            "deepest_episode": None if deep is None else {k: deep.get(k) for k in
                                                        ("peak", "trough", "depth", "sessions_down", "regime_at_trough")},
            "regime_today": regimes[-1][1] if regimes and isinstance(regimes[-1], list) and len(regimes[-1]) == 2 else None}


def expected_section(decisions, forward):
    """Each prediction (`expected`) of the decision log checked against the forward file (31.7, A16, D151).

    The base point and the return are the scorecard's own: `base_index` (the last curve day on or before the
    decision's date) and `_ret`, cut at the horizon, so the rounding and the strict `>` of `_beat` are the
    scorecard's. Working: a decision of 2026-12-04 with 3 sessions has its base on 12-04 and its end 3 curve
    days after it; fewer than 3 curve days after the base is `not yet`.
    Verdicts: `met` / `missed`; `not yet`; `not known` (a rule with no curve, or `beats_benchmark` against a
    benchmark not known to hold dividends: the scorecard claims no beat then). `not known` is read first, since
    waiting does not cure it."""
    try:
        ds, bench, curves = sc.load_forward(forward)
        bs = sc.benchmark_series(forward)
    except sc.ScorecardError as e:
        raise ReadbackError(f"forward: {e}") from None
    rows = []
    for d in decisions:
        ex = d.get("expected")
        if ex is None:
            continue
        h, claim = ex["horizon_sessions"], ex["claim"]
        new = curves.get(loop_log.rule_key(d["rule_after"]))
        if claim == "beats_before":
            other = curves.get(loop_log.rule_key(d["rule_before"]))
            why = ("the new rule has no curve in the forward file" if new is None else
                   "the old rule has no curve in the forward file" if other is None else None)
        else:
            other = bench
            why = ("the rule has no curve in the forward file" if new is None else
                   "the benchmark is not known to include dividends" if bs["dividends"] is not True else None)
        i = sc.base_index(ds, d["date"])
        row = {"date": d["date"], "claim": claim, "horizon_sessions": h, "confidence": ex["confidence"],
               "verdict": None, "from_date": None, "to_date": None, "new_return": None, "other_return": None}
        if why is not None:
            row["verdict"], row["why"] = "not known", why
        elif i < 0 or i + h >= len(ds):
            row["verdict"] = "not yet"
        else:
            j = i + h
            a, b = sc._ret(new[:j + 1], i), sc._ret(other[:j + 1], i)
            row.update(verdict="met" if sc._beat(a, b) is True else "missed", from_date=ds[i], to_date=ds[j],
                       new_return=a, other_return=b)
        rows.append(row)
    counts = {v: sum(r["verdict"] == v for r in rows) for v in ("met", "missed", "not yet", "not known")}
    done = counts["met"] + counts["missed"]
    cal = None
    if done >= MIN_VERDICTS:
        w = [r for r in rows if r["verdict"] in ("met", "missed")]
        cal = {"verdicts": done, "met_rate": round(counts["met"] / done, 4),
               "mean_confidence": round(sum(r["confidence"] for r in w) / done / 100, 4)}
    return {"checked": len(rows), **{k.replace(" ", "_"): v for k, v in counts.items()},
            "missed_list": [{"date": r["date"], "claim": r["claim"], "confidence": r["confidence"]}
                            for r in rows if r["verdict"] == "missed"],
            "calibration": cal,
            "calibration_note": None if cal else f"no calibration figure under {MIN_VERDICTS} decisions with a verdict",
            "rows": rows}


def digest_section(lines, decisions):
    """The first and last of the last DIGEST_WINDOW lines of the kept digest (log/scorecard.jsonl), and how many
    lines are missing: decision dates from the first digest line's date on that have no line (31.7, A17).
    Decision dates before the digest began (31.5) are not missing lines. Null `missing` with no digest line
    or no decision log."""
    for n, l in enumerate(lines, 1):
        if not isinstance(l.get("date"), str):
            raise ReadbackError(f"digest: line {n}: no date")

    def pick(l):
        luck = l.get("luck") if isinstance(l.get("luck"), dict) else {}
        return {"date": l["date"], "forward_days": l.get("forward_days"), "rules_tried": luck.get("rules_tried"),
                "months_needed": luck.get("months_needed"), "gap_per_year": luck.get("gap_per_year")}

    window = lines[-DIGEST_WINDOW:]
    missing = None
    if lines and decisions is not None:
        have, start = {l["date"] for l in lines}, min(l["date"] for l in lines)
        days = [d["date"] for d in decisions if d["date"] >= start and d["date"] not in have]
        missing = {"count": len(days), "days": days, "from": start}
    return {"lines": len(lines), "window": len(window), "first": pick(window[0]) if window else None,
            "last": pick(window[-1]) if window else None, "missing": missing}


def build(decisions=None, registry=None, postmortem=None, watch=None, day=None, forward=None, digest=None,
          given=("forward", "digest")):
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
    out["expected"] = None if decisions is None or forward is None else expected_section(decisions, forward)
    out["digest"] = None if digest is None else digest_section(digest, decisions)
    for name, gone in missing.items():
        if gone:
            notes[name] = "file missing: its sections are null"
    for name, val, sect in (("forward", forward, "expected"), ("digest", digest, "digest")):
        if val is None:
            notes[name] = (f"file missing: {sect} is null" if name in given else f"no --{name} given: {sect} is null")
    if decisions is None and forward is not None:
        notes["expected"] = "no decision log: no prediction to check"
    if digest is not None and not digest:
        notes["digest"] = "file is empty: no kept digest line yet"
    if watch is not None and not watch:
        notes["bar-watch"] = "file is empty: no limb counts and no limb 4 distance yet"
    out["notes"] = notes
    out["note"] = "Information only: it changes no rule, no limit and no threshold of the bar."
    return out


def summary(rb):
    """Three lines for the day's page: the decisions with the predictions checked, the bar watch, and the
    post-mortem with the kept digest."""
    d, n, w, p = rb["decisions"], rb["not_run"], rb["limbs"], rb["limb4"]
    a = ("decisions: not known (no decision log)" if d is None else
         f"decisions: {d['days']} logged days, {d['kept']} kept, {d['changed']} changed; "
         f"{'not known' if n is None else n['count']} sessions with no line"
         + ("" if rb["rules_tried"] is None or rb["rules_tried"]["attempt_count"] is None
            else f"; {rb['rules_tried']['attempt_count']} rules tried"))
    x = rb["expected"]
    a += ("; predictions: not known" if x is None else
          f"; predictions: {x['checked']} checked, {x['met']} met, {x['missed']} missed, {x['not_yet']} not yet, "
          f"{x['not_known']} not known"
          + "".join(f"; missed {m['date']} {m['claim']} at {m['confidence']}%" for m in x["missed_list"]))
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
         f"post-mortem: {pm['label']} on {pm['date']}: {pm['episodes']} drawdown episode(s), deepest {pm['deepest']:.1%}"
         + f", regime today {pm['regime_today'] or 'not known'}"
         + "; worst days by regime: "
         + (", ".join(f"{t} {k}" for t, k in pm["worst_days_by_regime"].items() if k) or "none")
         + "; episodes by regime: "
         + (", ".join(f"{t} {k}" for t, k in pm["episodes_by_regime"].items() if k) or "none"))
    g = rb["digest"]
    if g is None:
        c += "; digest: not known (no digest file)"
    elif g["last"] is None:
        c += "; digest: no lines yet"
    else:
        f, l = g["first"], g["last"]
        c += (f"; digest: {g['window']} lines {f['date']} to {l['date']}, forward days {f['forward_days']} to "
              f"{l['forward_days']}, rules tried {f['rules_tried']} to {l['rules_tried']}, months needed "
              f"{f['months_needed']} to {l['months_needed']}, gap per year {f['gap_per_year']} to {l['gap_per_year']}; "
              + ("lines missing: not known" if g["missing"] is None else f"{g['missing']['count']} lines missing"))
    return [a, b, c]


def _arg(a, name):
    return getattr(a, name.replace("-", "_"))


def main(argv=None, now=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--decisions", required=True, help="log/decisions.jsonl")
    ap.add_argument("--trials", required=True, help="log/trials.jsonl")
    ap.add_argument("--postmortem", required=True, help="log/postmortem.json")
    ap.add_argument("--bar-watch", required=True, help="log/bar-watch.jsonl")
    ap.add_argument("--forward", help="the newest forward JSON: the predictions are checked against it (31.7)")
    ap.add_argument("--digest", help="log/scorecard.jsonl, the kept digest (31.7)")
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
        forward = None
        if a.forward and os.path.exists(a.forward):
            try:
                with open(a.forward, encoding="utf-8") as f:
                    forward = json.load(f)
            except (OSError, ValueError) as e:
                raise ReadbackError(f"forward: {e}") from None
            if not isinstance(forward, dict):
                raise ReadbackError("forward: not a JSON object")
        digest = _lines(a.digest, "digest") if a.digest else None
        given = tuple(n for n, v in (("forward", a.forward), ("digest", a.digest)) if v)
        rb = build(decisions, registry, pm, watch, day, forward, digest, given)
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
