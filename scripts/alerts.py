"""Build a GitHub-issue alert (title + body) from one paper-run (ADR-0022 T7).

  python3 scripts/alerts.py --ledger results/paper/ledger.jsonl \
      --baseline results/paper/remote-ledger.jsonl --stop-path config/STOP [--failed] \
      --experiment 0001 --run-url URL --title-out title.txt --body-out body.txt \
      [--reason run-cancelled|ledger-not-saved ...] [--expect-ledger]
  python3 scripts/alerts.py --flatten --ledger data/daytrade/ledger.jsonl --baseline data/daytrade/remote-ledger.jsonl \
      [--failed] [--reason ...] --title-out ... --body-out ...        (the day-trading flatten, spec 35, chunk 35.26)
  python3 scripts/alerts.py --summary summary.json --title-out ... --body-out ...

Exit 0: alert files written. Exit 10: nothing to alert on (no files written). Exit 2: bad input.
Also writes has_alert=true|false and alert_key=... to $GITHUB_OUTPUT when that is set.

daily_paper_run.py writes no summary JSON, so the summary is derived from the ledger: the
records appended by this run are those after the last record of --baseline (the ledger as it
was loaded from the paper-ledger branch). The workflow posts the files with `gh issue create`.

Fixed reason words (D58, chunk 25.20), never free text from a log: run-failed (same as --failed),
run-cancelled, ledger-not-saved (persist-ledger failed or was cancelled), ledger-missing. --expect-ledger
says the run reported ran=true: a --ledger file that is not there then raises ledger-missing.

--flatten: only the flatten's own alert counts. The one kind is `flatten-failed`: a `flatten_alert` note that
scripts/daytrade_flatten.py wrote on a non-zero exit (new since the baseline), or --failed / a --reason word for a run
that died before it could write one. The key is the same on every day (the kind only), so the next failure adds a
comment to the open issue. The body gives the fixed words of the record (outcome, codes, counts), never a log.

Alerts: job failure, run cancelled, ledger not saved, ledger missing, governor/adapter refusals, reconciliation mismatches, orders that end rejected, expired or cancelled, STOP flag present.
The flag is read through engine.stop.is_stopped, as the adapter reads it: a --stop-path that
cannot be checked (permission error, missing parent directory, an empty path "") is reported
as set. Without --stop-path the flag is not checked.
The title carries a stable key (hash of alert categories, not counts or dates), so the same alert
on consecutive runs is found by the workflow and commented on instead of opening a new issue.
Bodies list only whitelisted fields and are scrubbed of key- and account-number-like strings.
"""
import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine.stop import is_stopped  # noqa: E402

NO_ALERT = 10
REASONS = ("run-failed", "run-cancelled", "ledger-not-saved", "ledger-missing")   # D58: fixed words only
TITLE_PREFIX = "paper-run alert"
MAX_ITEMS = 10
MAX_TEXT = 200
ENDED_BAD = ("rejected", "expired", "canceled", "cancelled")   # an order_final status that is an alert

_SECRETS = [
    re.compile(r"(?<![A-Za-z0-9])(?:PK|AK|CK)[A-Z0-9]{14,}(?![A-Za-z0-9])"),                 # Alpaca key ids
    re.compile(r"\b(?:gh[pousr]_|github_pat_)[A-Za-z0-9_]{20,}\b"),  # GitHub tokens
    re.compile(r"(?<![A-Za-z0-9+/_=-])[A-Za-z0-9+/_=-]{32,}(?![A-Za-z0-9+/_=-])"),  # long opaque tokens, a trailing == too
    re.compile(r"(?<![A-Za-z0-9])(?=[A-Za-z0-9]*\d)(?=[A-Za-z0-9]*[A-Za-z])[A-Za-z0-9]{8,}(?![A-Za-z0-9])"),    # account numbers with letters
    re.compile(r"(?<![A-Za-z0-9])\d{7,}(?![A-Za-z0-9])"),                                    # account-number-like digit runs
]


def scrub(text, limit=MAX_TEXT):
    s = " ".join(str(text).split())
    for rx in _SECRETS:
        s = rx.sub("[redacted]", s)
    return s if len(s) <= limit else s[:limit - 3] + "..."


def read_records(path):
    if not path or not os.path.exists(path):
        return []
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
    return out


FLATTEN_WORDS = ("left_open", "left_after_close", "stop_flag", "ledger_unreadable", "config_unreadable", "clock_unreadable",
                 "clock_wrong_day", "unknown_close", "market_not_open", "broker_unavailable", "read_failed",
                 "unexpected_error")           # the codes of scripts/daytrade_flatten.py; any other word is not copied


def _flatten_summary(records, baseline_records, failed, experiment, run_url, reasons, stop_flag=False):
    last = max((r.get("seq", 0) for r in baseline_records), default=0)
    notes = []
    for r in records:
        p = r.get("payload") or {}
        if r.get("seq", 0) > last and r.get("kind") == "note" and p.get("msg") == "flatten_alert":
            notes.append({"date": scrub(p.get("date"), 12), "outcome": scrub(p.get("outcome"), 24),
                          "codes": [c for c in (p.get("codes") or []) if c in FLATTEN_WORDS],
                          "left_orders": p.get("left_orders") if isinstance(p.get("left_orders"), int) else None,
                          "left_positions": p.get("left_positions") if isinstance(p.get("left_positions"), int) else None})
    reasons = [r for r in REASONS if r in set(reasons)]
    return {"flatten": True, "flatten_alerts": notes, "failed": False, "reasons": reasons, "failures": [], "refusals": [],
            "reconcile": [], "unknown_sends": [], "not_received": [], "order_ended": [], "stop_flag": False,
            "run_failed": bool(failed) or bool(reasons), "experiment": experiment, "run_url": run_url,
            "new_records": len(notes)}


def summarize_ledger(records, baseline_records=(), stop_flag=False, failed=False,
                     experiment=None, run_url=None, reasons=(), flatten=False):
    """Summary dict from ledger records new since baseline_records (by seq). flatten=True: only the day-trading
    flatten's alert counts (see --flatten)."""
    if flatten:
        return _flatten_summary(records, baseline_records, failed, experiment, run_url, reasons)
    last = max((r.get("seq", 0) for r in baseline_records), default=0)
    new = [r for r in records if r.get("seq", 0) > last]
    refusals, recs, unknown, notrec, ended = [], [], [], [], []
    symbols = {}
    for r in records:
        p = r.get("payload") or {}
        if r.get("kind") == "order" and p.get("client_order_id"):
            symbols[p["client_order_id"]] = (p.get("order") or {}).get("symbol")
    for r in new:
        p = r.get("payload") or {}
        if r.get("kind") == "refusal":
            refusals.append({"source": p.get("source"), "reasons": list(p.get("reasons") or [])})
        elif r.get("kind") == "note" and p.get("msg") == "submit outcome unknown":
            unknown.append({"client_order_id": p.get("client_order_id"), "error": p.get("error")})
        elif r.get("kind") == "note" and p.get("msg") == "order_final" and p.get("status") == "not_received":
            notrec.append({"client_order_id": p.get("client_order_id")})
        elif r.get("kind") == "note" and p.get("msg") == "order_final" and p.get("status") in ENDED_BAD:
            ended.append({"client_order_id": p.get("client_order_id"), "status": p.get("status"),
                          "symbol": symbols.get(p.get("client_order_id")) or "unknown"})
        elif r.get("kind") == "reconcile" and p.get("ok") is False:
            recs.extend({k: d.get(k) for k in ("item", "ledger", "broker", "diff")}
                        for d in (p.get("differences") or []))
    reasons = [r for r in REASONS if r in set(reasons)]
    return {"failed": bool(failed) or "run-failed" in reasons, "reasons": reasons, "failures": [], "refusals": refusals, "reconcile": recs,
            "unknown_sends": unknown, "not_received": notrec, "order_ended": ended,
            "stop_flag": bool(stop_flag), "experiment": experiment, "run_url": run_url,
            "new_records": len(new)}


def alert_kinds(s):
    if s.get("flatten"):
        return ["flatten-failed"] if (s.get("flatten_alerts") or s.get("run_failed")) else []
    kinds = []
    if s.get("failed") or s.get("failures"):
        kinds.append("failure")
    reasons = set(s.get("reasons") or [])
    for word in ("run-cancelled", "ledger-not-saved", "ledger-missing"):
        if word in reasons:
            kinds.append(word)
    if s.get("refusals"):
        kinds.append("refusal")
    if s.get("reconcile"):
        kinds.append("reconcile-mismatch")
    if s.get("unknown_sends"):
        kinds.append("outcome-unknown")
    if s.get("not_received"):
        kinds.append("not-received")
    if s.get("order_ended"):
        kinds.append("order-ended")
    if s.get("stop_flag"):
        kinds.append("stop-flag")
    return kinds


def alert_key(s):
    """Stable across runs: categories, refusal sources and reconcile items; no counts or dates."""
    parts = list(alert_kinds(s))
    if s.get("flatten"):
        return "ak-" + hashlib.sha256("|".join(parts + ["exp:" + str(s.get("experiment"))]).encode()).hexdigest()[:8]
    parts += sorted({"src:" + str(r.get("source")) for r in s.get("refusals") or []})
    parts += sorted({"item:" + str(d.get("item")) for d in s.get("reconcile") or []})
    parts += sorted({"end:" + str(d.get("status")).replace("cancelled", "canceled") for d in s.get("order_ended") or []})
    parts.append("exp:" + str(s.get("experiment")))
    return "ak-" + hashlib.sha256("|".join(parts).encode()).hexdigest()[:8]


def build(summary):
    """Return (title, body, key), or None when there is nothing to alert on."""
    kinds = alert_kinds(summary)
    if not kinds:
        return None
    key = alert_key(summary)
    title = f"{'daytrade flatten alert' if summary.get('flatten') else TITLE_PREFIX} [{key}]: {', '.join(kinds)}"
    exp = scrub(summary.get("experiment") or "unknown", 40)
    lines = [f"Alert key: `{key}` (same key on a later run adds a comment, not a new issue).",
             f"Experiment: {exp}"]
    if summary.get("run_url"):
        lines.append(f"Run: {scrub(summary['run_url'], 300)}")
    lines.append("")
    if "flatten-failed" in kinds:
        notes = summary.get("flatten_alerts") or []
        lines.append("## The day-trading flatten failed")
        lines.append("- Look for open `dt-` orders and positions in the paper account; a second run does nothing when the pot is flat.")
        for n in notes[:MAX_ITEMS]:
            lines.append(f"- {n['date']}: outcome {n['outcome']}, codes {', '.join(n['codes']) or 'none'}, "
                         f"orders left {n['left_orders']}, positions left {n['left_positions']}")
        if not notes:
            lines.append("- The run ended without writing its alert record (the job failed or was cancelled); the run log says why (not copied here).")
        lines.append("")
    if "failure" in kinds:
        lines.append("## Run failed")
        for f in (summary.get("failures") or [])[:MAX_ITEMS]:
            lines.append(f"- {scrub(f)}")
        lines.append("- See the run log for details (not copied here).")
        lines.append("")
    if "run-cancelled" in kinds:
        lines.append("## Run cancelled")
        lines.append("- The run job was cancelled; the paper session may not have finished.")
        lines.append("")
    if "ledger-not-saved" in kinds:
        lines.append("## Ledger not saved")
        lines.append("- The `persist-ledger` job failed or was cancelled; the `paper-ledger` branch does not hold this run's records.")
        lines.append("")
    if "ledger-missing" in kinds:
        lines.append("## Ledger missing")
        lines.append("- The run reported it ran, but the `paper-ledger` artifact did not arrive in the alert job.")
        lines.append("")
    if "refusal" in kinds:
        refs = summary["refusals"]
        lines.append(f"## Refusals ({len(refs)})")
        for r in refs[:MAX_ITEMS]:
            reasons = "; ".join(scrub(x, 120) for x in r.get("reasons") or [])
            lines.append(f"- {scrub(r.get('source') or 'unknown', 40)}: {reasons}")
        if len(refs) > MAX_ITEMS:
            lines.append(f"- ... and {len(refs) - MAX_ITEMS} more")
        lines.append("")
    if "reconcile-mismatch" in kinds:
        diffs = summary["reconcile"]
        lines.append(f"## Reconciliation mismatches ({len(diffs)})")
        for d in diffs[:MAX_ITEMS]:
            lines.append(f"- {scrub(d.get('item'), 60)}: ledger {scrub(d.get('ledger'), 40)}, "
                         f"broker {scrub(d.get('broker'), 40)}, diff {scrub(d.get('diff'), 80)}")
        lines.append("")
    if "outcome-unknown" in kinds:
        items = summary["unknown_sends"]
        lines.append(f"## Order sends with unknown outcome ({len(items)})")
        for d in items[:MAX_ITEMS]:
            lines.append(f"- order {scrub(d.get('client_order_id'), 60)}: send raised {scrub(d.get('error'), 40)}; "
                         "Alpaca may hold it")
        lines.append("")
    if "not-received" in kinds:
        items = summary["not_received"]
        lines.append(f"## Orders closed as not received ({len(items)})")
        for d in items[:MAX_ITEMS]:
            lines.append(f"- order {scrub(d.get('client_order_id'), 60)}: Alpaca has no such order")
        lines.append("")
    if "order-ended" in kinds:
        items = summary["order_ended"]
        lines.append(f"## Orders that ended without filling ({len(items)})")
        for d in items[:MAX_ITEMS]:
            lines.append(f"- order {scrub(d.get('client_order_id'), 60)}: {scrub(d.get('status'), 20)}, "
                         f"{scrub(d.get('symbol') or 'unknown', 20)}")
        if len(items) > MAX_ITEMS:
            lines.append(f"- ... and {len(items) - MAX_ITEMS} more")
        lines.append("")
    if "stop-flag" in kinds:
        lines.append("## STOP flag is present")
        lines.append("New orders are refused while `config/STOP` exists or cannot be checked. "
                     "Open paper orders and positions stay at the broker.")
        lines.append("")
    lines.append("Paper account only. No credentials or account numbers appear in this issue.")
    return title, "\n".join(lines) + "\n", key


def _gh_output(**kv):
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            for k, v in kv.items():
                f.write(f"{k}={v}\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--summary", help="run summary JSON (keys: failed, failures, refusals, reconcile, stop_flag)")
    ap.add_argument("--ledger", help="ledger after the run (used when --summary is absent)")
    ap.add_argument("--baseline", help="ledger as loaded before the run")
    ap.add_argument("--stop-path", help="STOP flag file; alert if it exists or cannot be checked")
    ap.add_argument("--failed", action="store_true", help="the run job failed")
    ap.add_argument("--reason", action="append", choices=REASONS, default=[],
                    help="fixed reason word; may repeat (run-failed is the same as --failed)")
    ap.add_argument("--expect-ledger", action="store_true",
                    help="the run reported ran=true: a missing --ledger file is the alert ledger-missing")
    ap.add_argument("--flatten", action="store_true", help="the day-trading flatten's alert only (kind flatten-failed)")
    ap.add_argument("--experiment")
    ap.add_argument("--run-url")
    ap.add_argument("--title-out", required=True)
    ap.add_argument("--body-out", required=True)
    a = ap.parse_args(argv)
    # Only an omitted --stop-path (None) skips the check. An empty one ("") cannot be checked,
    # and is_stopped answers True for it: reported as set.
    stop_flag = a.stop_path is not None and is_stopped(a.stop_path)
    reasons = list(a.reason)
    if a.failed:
        reasons.append("run-failed")
    if a.expect_ledger and not (a.ledger and os.path.exists(a.ledger)):
        reasons.append("ledger-missing")
    try:
        if a.summary:
            with open(a.summary, encoding="utf-8") as f:
                s = json.load(f)
            if not isinstance(s, dict):
                raise ValueError("summary must be a JSON object")
            s.setdefault("experiment", a.experiment)
            s.setdefault("run_url", a.run_url)
            if a.failed or "run-failed" in reasons:
                s["failed"] = True
            s["reasons"] = [r for r in REASONS if r in set(reasons) | set(s.get("reasons") or [])]
            if stop_flag:
                s["stop_flag"] = True
        elif a.flatten:
            s = summarize_ledger(read_records(a.ledger) if a.ledger and os.path.exists(a.ledger) else [],
                                 read_records(a.baseline) if a.baseline and os.path.exists(a.baseline) else [],
                                 failed=a.failed, experiment=a.experiment, run_url=a.run_url, reasons=reasons,
                                 flatten=True)
        else:
            s = summarize_ledger(read_records(a.ledger), read_records(a.baseline),
                                 stop_flag=stop_flag,
                                 failed=a.failed, experiment=a.experiment, run_url=a.run_url,
                                 reasons=reasons)
    except (OSError, ValueError) as e:
        print(f"alerts: bad input: {type(e).__name__}", file=sys.stderr)
        return 2
    built = build(s)
    if built is None:
        print("alerts: nothing to report")
        _gh_output(has_alert="false")
        return NO_ALERT
    title, body, key = built
    for path, text in ((a.title_out, title), (a.body_out, body)):
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    print(f"alerts: {title}")
    _gh_output(has_alert="true", alert_key=key)
    return 0


if __name__ == "__main__":
    sys.exit(main())
