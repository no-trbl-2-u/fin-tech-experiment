"""Say whether a session records pull request holds every file its session must land (ADR-0071).

  python3 scripts/session_pr_check.py N [--expect-head SHA]

Run by .github/workflows/automerge.yml, from a checkout of `main`, before it switches auto-merge on.
It only reads GitHub, through `gh api`; it checks nothing out and runs none of the pull request's code.
Spec: docs/specs/session-pr-check.md.

Stdout is one word:
  exit 0, `skip`         the pull request adds no session record
  exit 0, `ok`           every file is there and readable
  exit 0, `incomplete`   something is missing or broken; one line for each on stderr
  exit 1, nothing        no answer could be had; the reason is on stderr

A session is known by the files the pull request ADDS, never by its title. Each file it must hold is
read at the head commit, so a later pull request that adds one forgotten file passes too.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pr_review_input as pri  # noqa: E402

# results folder -> (notes folder, the separate closing task's folder, the files that task must land)
TRACKS = {
    "daytrade": ("daytrade-sessions", "flatten", ("calls/flatten/{d}.jsonl", "flatten/{d}.json", "flatten/{d}.md")),
    "cryptotrade": ("crypto-sessions", "flatten", ("calls/flatten/{d}.jsonl",)),
    "spreadtrade": ("spread-sessions", "guard", ("calls/guard/{d}.jsonl",)),
}
REPORT = ("{d}.json", "{d}.md")
# record -> (its file, the words a session note calls it by). A gap here may be explained in the note.
RECORDS = {
    "analytics": ("analytics/{d}.json", r"analytics"),
    "calls": ("calls/{d}.jsonl", r"calls?|call[ -]logs?"),
    "candidates": ("candidates/{d}.jsonl", r"candidates?"),
    "stamp": ("stamps/{d}.json", r"stamps?"),
    "trace": ("traces/{d}.json", r"traces?"),
}
NOT_IN_A_DRY_SESSION = {"analytics", "stamp", "trace"}  # the trader skills: a dry session writes none of them

_DAY = r"(?P<d>\d{4}-\d{2}-\d{2})"
_NOTE = re.compile(rf"docs/experiments/(?P<dir>[a-z]+-sessions)/{_DAY}(?P<tag>-[\w-]+)?\.md")
_RESULT = re.compile(rf"results/(?P<track>[a-z]+)/(?P<sub>(?:[a-z]+/)*){_DAY}\.(?:jsonl?|md)")
_SESSION_SUBS = {"", "analytics/", "calls/", "candidates/", "departures/", "stamps/", "traces/"}


def find_sessions(added):
    """{(track, day, "session" or "closing"): [note paths]} for the paths a pull request adds."""
    found = {}
    by_notes = {v[0]: k for k, v in TRACKS.items()}
    for path in added:
        if (m := _NOTE.fullmatch(path)) and m["dir"] in by_notes:
            found.setdefault((by_notes[m["dir"]], m["d"], "session"), []).append(path)
        elif (m := _RESULT.fullmatch(path)) and m["track"] in TRACKS:
            closing = TRACKS[m["track"]][1]
            if m["sub"] in _SESSION_SUBS:
                found.setdefault((m["track"], m["d"], "session"), [])
            elif m["sub"] in (f"{closing}/", f"calls/{closing}/"):
                found.setdefault((m["track"], m["d"], "closing"), [])
    return found


def explained(note, words):
    """True when one sentence of the note says the record was not written: "Not written: candidates",
    "the trace was not written", "no stamp today"."""
    for part in re.split(r"[.;](?:\s|$)|\n", note):
        if re.search(rf"\bno (?:{words})(?: (?:record|file))? today\b", part, re.I):
            return True
        if re.search(r"\bnot written\b", part, re.I) and re.search(rf"\b(?:{words})\b", part, re.I):
            return True
    return False


def fault(path, text, day):
    """What is wrong with a file that is there, or None."""
    if not text.strip():
        return "is empty"
    try:
        if path.endswith(".jsonl"):
            if not all(isinstance(json.loads(x), dict) for x in text.splitlines() if x.strip()):
                return "has a line that is not a JSON object"
        elif path.endswith(".json"):
            data = json.loads(text)
            if not isinstance(data, dict):
                return "is not a JSON object"
            for key in ("session_date", "date", "day"):
                if isinstance(data.get(key), str) and data[key] != day:
                    return f"is for {data[key]}, not {day}"
    except ValueError:
        return "is not valid JSON"
    return None


def check(added, read):
    """(`skip`, `ok` or `incomplete`, problems). `read(path)` gives a file's text at the head, or None."""
    sessions, problems = find_sessions(added), []
    for (track, day, kind), notes in sorted(sessions.items()):
        base = f"results/{track}/"

        def need(path, note=None, words=None):
            text = read(path)
            if text is None:
                if not (words and note and explained(note, words)):
                    hint = " and the session note does not say it was not written" if words else ""
                    problems.append(f"{path} is missing{hint}")
            elif (bad := fault(path, text, day)):
                problems.append(f"{path} {bad}")

        if kind == "closing":
            for name in TRACKS[track][2]:
                need(base + name.format(d=day))
            continue
        folder = f"docs/experiments/{TRACKS[track][0]}/"
        paths = notes or [folder + f"{day}.md", folder + f"{day}-dry.md"]
        texts = {p: t for p in paths if (t := read(p)) is not None}
        if not any(t.strip() for t in texts.values()):
            problems.append(f"{folder}{day}.md is missing or empty")
        dry = bool(texts) and all(p.endswith("-dry.md") for p in texts)
        for name in REPORT:
            need(base + name.format(d=day))
        for record, (name, words) in RECORDS.items():
            if not (dry and record in NOT_IN_A_DRY_SESSION):
                need(base + name.format(d=day), "\n".join(texts.values()), words)
    return ("skip" if not sessions else "incomplete" if problems else "ok"), problems


def answer(number, run=pri.run_gh, expect_head=None):
    """(word, problems) for pull request `number`. GhError or ValueError when GitHub gives no answer."""
    items = pri.hold_input(number, run, expect_head)  # every page, and the head did not move
    head = expect_head or pri._pull_head(number, run)[0]

    def read(path):
        try:
            raw = run(["api", f"{pri.REPO}/contents/{path}?ref={head}", "-H", "Accept: application/vnd.github.raw"])
        except pri.GhError as e:
            if "HTTP 404" in str(e):
                return None
            raise
        return raw.decode("utf-8", "replace")

    return check([i["path"] for i in items if i["status"] == "added"], read)


def main(argv=None, run=pri.run_gh):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("number", type=int, help="the pull request's number")
    ap.add_argument("--expect-head", metavar="SHA", help="fail if this is no longer the newest commit")
    args = ap.parse_args(argv)
    try:
        word, problems = answer(args.number, run, args.expect_head)
    except (pri.GhError, ValueError) as e:
        print(f"session_pr_check: no answer: {e}", file=sys.stderr)
        return 1
    print(word)
    for p in problems:
        print(p, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
