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

  python3 scripts/run_alarm.py stale --what "daily-sim run" --last 2026-12-04T21:30:00Z --now 2026-12-08T14:47:00Z \
      --max-days 4 --title-out title.txt --body-out body.txt        (chunk 31.4)

`stale`: exit 10 and nothing written when the last time is within --max-days of --now (exactly the limit counts as
fresh); exit 0 and files written when it is older, or when --last is empty ("no record"); exit 2 when --last is after
--now, when a time cannot be read, or on bad input (a --what with characters outside letters, digits, space, `-`, `_`
and `.`; a --max-days that is not a positive number). A bare date is the end of that day, 23:59:59 UTC. The title is
`run alarm [ak-<8 hex>]: no <what>` (the key hashes the text only, so a later stale day is commented on, not a new
issue, and the title holds no day count); the body gives the last time, the age and the limit.
Report only: it reads no ledger, no key, calls no network and changes no order.
"""
import argparse
import datetime as dt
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


WHAT = re.compile(r"[A-Za-z0-9_. -]+")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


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


def parse_time(text, name):
    """A UTC datetime from an ISO time (Z or an offset; no zone means UTC) or a bare date (end of that day)."""
    text = str(text).strip()
    try:
        if DATE.fullmatch(text):
            return dt.datetime.fromisoformat(text).replace(hour=23, minute=59, second=59, tzinfo=dt.timezone.utc)
        t = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        raise BadInput(f"{name}: cannot read the time {text[:40]!r}") from None
    return t.replace(tzinfo=dt.timezone.utc) if t.tzinfo is None else t.astimezone(dt.timezone.utc)


def stale_key(what):
    return "ak-" + hashlib.sha256(f"stale|{what}".encode()).hexdigest()[:8]


def build_stale(what, last, now, max_days):
    """Return (title, body, key), or None when the last time is within max_days of now. `last` is text or empty."""
    if not WHAT.fullmatch(what):
        raise BadInput("what: letters, digits, space, - _ and . only")
    if not max_days > 0:
        raise BadInput("max-days must be a positive number")
    now_t = parse_time(now, "now")
    last_t = None
    if str(last).strip():
        last_t = parse_time(last, "last")
        if last_t > now_t:
            raise BadInput("last is after now")
        if now_t - last_t <= dt.timedelta(days=max_days):
            return None
    key = stale_key(what)
    limit = f"{max_days:g} days"
    lines = [f"Alert key: `{key}` (same key on a later run adds a comment, not a new issue).", f"What: {what}"]
    if last_t is None:
        lines.append("Last: no record")
    else:
        age = (now_t - last_t).total_seconds() / 86400
        lines += [f"Last: {last_t.strftime('%Y-%m-%dT%H:%M:%SZ')}", f"Age: {age:.1f} days"]
    lines += [f"Limit: {limit}", "", "- See the workflow run and the branch for details."]
    return f"{TITLE_PREFIX} [{key}]: no {what}", "\n".join(lines) + "\n", key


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
    st = sub.add_parser("stale", help="alert when a last-seen time is older than a limit (or there is none)")
    st.add_argument("--what", required=True)
    st.add_argument("--last", required=True, help="ISO time, a date, or empty for no record")
    st.add_argument("--now", required=True)
    st.add_argument("--max-days", required=True, type=float)
    st.add_argument("--title-out", required=True)
    st.add_argument("--body-out", required=True)
    a = ap.parse_args(argv)     # a missing flag or command exits 2
    if a.command == "stale":
        try:
            built = build_stale(a.what, a.last, a.now, a.max_days)
        except BadInput as e:
            print(f"run_alarm: bad input: {e}", file=sys.stderr)
            return 2
        return _emit(built, a)
    try:
        if not NAME.fullmatch(a.workflow):
            raise BadInput("workflow name: letters, digits, - and _ only")
        jobs = parse_jobs(a.jobs)
    except BadInput as e:
        print(f"run_alarm: bad input: {e}", file=sys.stderr)
        return 2
    return _emit(build(a.workflow, jobs, a.run_url), a)


def _emit(built, a):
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
