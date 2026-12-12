"""Build a GitHub-issue alert (title + body) for a failed day-trading flatten (spec 35, chunk 35.26).

  python3 scripts/daytrade_alerts.py --ledger data/daytrade/ledger.jsonl --baseline data/daytrade/remote-ledger.jsonl \
      [--failed] [--reason run-failed|run-cancelled|ledger-not-saved ...] [--experiment DT-0001] [--run-url URL] \
      --title-out title.txt --body-out body.txt

Exit 0: alert files written. Exit 10: nothing to alert on (no files written). Exit 2: bad input.
Also writes has_alert=true|false and alert_key=... to $GITHUB_OUTPUT when that is set.

The one kind is `flatten-failed`: a `flatten_alert` note that scripts/daytrade_flatten.py wrote on a non-zero exit
(new since the baseline ledger), or --failed / a --reason word for a run that died before it could write one. The key
is the same on every day (the kind and the experiment only), so the next failure adds a comment to the open issue.
The body gives the fixed words of the record (outcome, codes, counts), never text from a log. Report only: it
reads a ledger file, calls no network and changes no order. The scrubbing, the record reader and the reason words
are the generic ones of scripts/alerts.py.
"""
import argparse
import hashlib
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from alerts import MAX_ITEMS, NO_ALERT, REASONS, read_records, scrub  # noqa: E402
from engine.daytrade.calllog import logged  # noqa: E402

KIND = "flatten-failed"
TITLE_PREFIX = "daytrade flatten alert"
FLATTEN_WORDS = ("left_open", "left_after_close", "stop_flag", "ledger_unreadable", "config_unreadable",
                 "clock_unreadable", "clock_wrong_day", "unknown_close", "market_not_open", "broker_unavailable",
                 "read_failed", "unexpected_error")      # the codes of scripts/daytrade_flatten.py; no other word is copied


def summarize(records, baseline_records=(), failed=False, experiment=None, run_url=None, reasons=()):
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
    return {"flatten_alerts": notes, "reasons": reasons, "run_failed": bool(failed) or bool(reasons),
            "experiment": experiment, "run_url": run_url}


def kinds(s):
    return [KIND] if (s.get("flatten_alerts") or s.get("run_failed")) else []


def alert_key(s):
    return "ak-" + hashlib.sha256("|".join(kinds(s) + ["exp:" + str(s.get("experiment"))]).encode()).hexdigest()[:8]


def build(s):
    """Return (title, body, key), or None when there is nothing to alert on."""
    if not kinds(s):
        return None
    key = alert_key(s)
    title = f"{TITLE_PREFIX} [{key}]: {KIND}"
    lines = [f"Alert key: `{key}` (same key on a later run adds a comment, not a new issue).",
             f"Experiment: {scrub(s.get('experiment') or 'unknown', 40)}"]
    if s.get("run_url"):
        lines.append(f"Run: {scrub(s['run_url'], 300)}")
    lines += ["", "## The day-trading flatten failed",
              "- Look for open `dt-` orders and positions in the paper account; a second run does nothing when the pot is flat."]
    notes = s.get("flatten_alerts") or []
    for n in notes[:MAX_ITEMS]:
        lines.append(f"- {n['date']}: outcome {n['outcome']}, codes {', '.join(n['codes']) or 'none'}, "
                     f"orders left {n['left_orders']}, positions left {n['left_positions']}")
    if not notes:
        lines.append("- The run ended without writing its alert record (the job failed or was cancelled); "
                     "the run log says why (not copied here).")
    lines += ["", "Paper account only. No credentials or account numbers appear in this issue."]
    return title, "\n".join(lines) + "\n", key


def _gh_output(**kv):
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            for k, v in kv.items():
                f.write(f"{k}={v}\n")


@logged("daytrade_alerts", subcommands=())
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ledger")
    ap.add_argument("--baseline")
    ap.add_argument("--failed", action="store_true", help="the flatten job failed")
    ap.add_argument("--reason", action="append", choices=REASONS, default=[], help="fixed reason word; may repeat")
    ap.add_argument("--experiment")
    ap.add_argument("--run-url")
    ap.add_argument("--title-out", required=True)
    ap.add_argument("--body-out", required=True)
    a = ap.parse_args(argv)
    try:
        s = summarize(read_records(a.ledger), read_records(a.baseline), failed=a.failed, experiment=a.experiment,
                      run_url=a.run_url, reasons=a.reason)
    except (OSError, ValueError) as e:
        print(f"daytrade_alerts: bad input: {type(e).__name__}", file=sys.stderr)
        return 2
    built = build(s)
    if built is None:
        print("daytrade_alerts: nothing to report")
        _gh_output(has_alert="false")
        return NO_ALERT
    title, body, key = built
    for path, text in ((a.title_out, title), (a.body_out, body)):
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    print(f"daytrade_alerts: {title}")
    _gh_output(has_alert="true", alert_key=key)
    return 0


if __name__ == "__main__":
    sys.exit(main())
