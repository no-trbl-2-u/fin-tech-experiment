"""Write a session's stamp from the command line (plan spec 40, chunk 40.8, A12).

  python3 scripts/session_stamp.py --skill .claude/skills/daily-loop/SKILL.md --config paper_rules.yaml \\
      --model MODEL_ID --task TASK_NAME --started-utc 2026-12-11T23:30:00Z --ended-utc 2026-12-11T23:55:00Z \\
      --out log/2026-12-11.stamp.json

A thin wrapper over `engine.runstamp.stamp`: the record has the fields of the "stamp" shape (commit, sha256 of the
skill and of the config, model, task, start, end), "unknown" where a value is missing or a file cannot be read, and a
time left out stays null. Without --out the record is printed. It reads two files and the git commit of the checkout and
writes only what --out names; no network. It always exits 0: a stamp is a record, and a missing record never stops a
session (a failed write or a time that is not a UTC time is said on stderr and the record is still printed or the
time left null). It names no track's folder: the caller says where the file goes.
"""
import argparse
import json
import os
import re
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from engine.runstamp import stamp  # noqa: E402

_UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def _time(text, flag):
    if text is None:
        return None
    if _UTC.match(text):
        return text
    print("session_stamp: %s is not a UTC time like 2026-12-11T20:00:00Z; left null" % flag, file=sys.stderr)
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description="write a session's stamp")
    ap.add_argument("--skill", help="the session's skill file")
    ap.add_argument("--config", help="the track's config file")
    ap.add_argument("--model", help="the model id the session reports; default: unknown")
    ap.add_argument("--task", help="the scheduled task's name; default: unknown")
    ap.add_argument("--started-utc", help="session start, like 2026-12-11T20:00:00Z; default: null")
    ap.add_argument("--ended-utc", help="session end, like 2026-12-11T20:30:00Z; default: null")
    ap.add_argument("--out", help="write the record here instead of printing it")
    args = ap.parse_args(argv)
    try:
        record = stamp(args.skill or "", args.config or "", args.model, args.task,
                       _time(args.started_utc, "--started-utc"), _time(args.ended_utc, "--ended-utc"))
    except Exception as exc:  # a stamp never stops a session
        print("session_stamp: no stamp (%s)" % type(exc).__name__, file=sys.stderr)
        return 0
    text = json.dumps(record, sort_keys=True) + "\n"
    if args.out:
        try:
            os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
            with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        except OSError as exc:
            print("session_stamp: could not write the file (%s)" % type(exc).__name__, file=sys.stderr)
        return 0
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
