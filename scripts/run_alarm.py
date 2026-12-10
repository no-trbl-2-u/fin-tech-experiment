"""Build a GitHub-issue alert (title + body) for a scheduled run that did not go well (spec 31, chunk 31.3).

  python3 scripts/run_alarm.py failed --workflow daily-sim --jobs sim=failure,persist=skipped \
      --run-url URL --title-out title.txt --body-out body.txt

Exit 0: alert files written (a job result is `failure` or `cancelled`). Exit 10: every result is `success`
or `skipped`, nothing is written. Exit 2: bad input (a result word other than success, failure, cancelled,
skipped; a workflow or job name with characters outside letters, digits, `-` and `_`; a missing flag).
Also writes has_alert=true|false and alert_key=... to $GITHUB_OUTPUT when that is set.

The title is `run alarm [ak-<8 hex>]: <workflow> failed` (or `cancelled`). The key hashes the workflow and
that word only, never a run id or a date, so the same failure on the next day is found by the workflow's
`gh issue list` step and commented on instead of opening a new issue (ADR-0022 T7). The body lists the job
results and the run link, scrubbed and bounded with scripts/alerts.py's own `scrub`.
Report only: it reads no ledger, no key, calls no network and changes no order.
"""
import argparse
import hashlib
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from alerts import scrub  # noqa: E402

NO_ALERT = 10
TITLE_PREFIX = "run alarm"
RESULTS = ("success", "failure", "cancelled", "skipped")
BAD = ("failure", "cancelled")
NAME = re.compile(r"[A-Za-z0-9_-]+")
# The run's own link has a long run id that scrub would read as an account number; a link of exactly this
# shape holds nothing secret, so it is kept whole. Any other text goes through scrub.
RUN_LINK = re.compile(r"https://[A-Za-z0-9.-]+/[A-Za-z0-9._-]+/[A-Za-z0-9._-]+/actions/runs/\d+")


class BadInput(ValueError):
    pass


def parse_jobs(text):
    out = []
    for part in str(text).split(","):
        name, eq, result = part.partition("=")
        if not eq or not NAME.fullmatch(name):
            raise BadInput("each job is name=result, the name of letters, digits, - and _")
        if result not in RESULTS:
            raise BadInput("a job result is success, failure, cancelled or skipped")
        out.append((name, result))
    return out


def alert_key(workflow, word):
    return "ak-" + hashlib.sha256(f"{workflow}|{word}".encode()).hexdigest()[:8]


def build(workflow, jobs, run_url=None):
    """Return (title, body, key), or None when every job succeeded or was skipped."""
    results = {r for _, r in jobs}
    if not results & set(BAD):
        return None
    word = "failed" if "failure" in results else "cancelled"
    key = alert_key(workflow, word)
    shown = scrub(workflow, 60)     # the key hashes the real name; only what is shown is scrubbed and bounded
    title = f"{TITLE_PREFIX} [{key}]: {shown} {word}"
    lines = [f"Alert key: `{key}` (same key on a later run adds a comment, not a new issue).",
             f"Workflow: {shown}"]
    if run_url:
        link = run_url if RUN_LINK.fullmatch(run_url) else scrub(run_url, 300)
        lines.append(f"Run: {link}")
    lines += ["", "## Job results"]
    lines += [f"- {scrub(name, 60)}: {result}" for name, result in jobs]
    lines += ["", "- See the run log for details (not copied here)."]
    return title, "\n".join(lines) + "\n", key


def _gh_output(**kv):
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            for k, v in kv.items():
                f.write(f"{k}={v}\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    f = sub.add_parser("failed", help="alert when a job of a workflow failed or was cancelled")
    f.add_argument("--workflow", required=True)
    f.add_argument("--jobs", required=True, help="name=result,name=result")
    f.add_argument("--run-url", required=True)
    f.add_argument("--title-out", required=True)
    f.add_argument("--body-out", required=True)
    a = ap.parse_args(argv)     # a missing flag or command exits 2
    try:
        if not NAME.fullmatch(a.workflow):
            raise BadInput("workflow name: letters, digits, - and _ only")
        jobs = parse_jobs(a.jobs)
    except BadInput as e:
        print(f"run_alarm: bad input: {e}", file=sys.stderr)
        return 2
    built = build(a.workflow, jobs, a.run_url)
    if built is None:
        print("run_alarm: nothing to report")
        _gh_output(has_alert="false")
        return NO_ALERT
    title, body, key = built
    for path, text in ((a.title_out, title), (a.body_out, body)):
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    print(f"run_alarm: {title}")
    _gh_output(has_alert="true", alert_key=key)
    return 0


if __name__ == "__main__":
    sys.exit(main())
