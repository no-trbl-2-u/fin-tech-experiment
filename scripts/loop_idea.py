"""File one idea of the daily loop as a candidate (plan/11, chunk 11.2): a row and a log line.

  python3 scripts/loop_idea.py --idea idea.json --log log/ideas.jsonl \
      --candidates plan/CANDIDATES.md --date 2026-12-07

Exit 0: one row appended under `## Pending` of the candidates file and one line appended to the
        ideas log; one line on stdout says what was filed.
Exit 10: no idea filed, nothing written: the cap is reached (an idea was filed in the last
        CAP_DAYS days, counted from the ideas log by `date`), or this idea is already filed (its
        `strategy_name` is in the ideas log, or its row is in the candidates file).
Exit 2: bad input, nothing written and no folder made; a message on stderr naming the flag or the
        field. A --date after today's New York date is bad input (D42): a future line would hold the cap
        for every real day after it. A refused idea (`engine.idea`), a corrupt ideas log and a candidates file without
        one `## Pending` section are all bad input, and all are checked before the cap: bad input
        is never reported as "no idea this week", and a corrupt log is never a count that starts
        again.

Exit 2 and exit 10 leave both files byte for byte as they were. On exit 0 both are written or
neither is.

The row is the kit's (`skills/expand.md`, step 2): score 5.0, `kind: product`, `conflicts: none`,
`source signals` naming the daily loop and the date (the same words for any idea: it never reads
`field (`), `rationale` from the idea's `evidence` and `source`, and one more field, `idea`, with
the name, the rule, the test, its window and the symbols.

The idea's words are written by a model. They are data: never run, never used as a format string,
never printed. In the row each field stays on one line after a fixed label, and every markdown
character in it is escaped (`md`), so a field cannot start a row, a heading, a field, a table or a
link. The ideas log holds `date`, `title` and `strategy_name`, as JSON.

This script reads no git and no network, calls no model, and writes only the two files it is
given, never one under `config/`. Spec: docs/specs/idea-record.md, "Filing an idea".
"""
import argparse
import json
import os
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import idea as ideas  # noqa: E402
from engine import loop_log  # noqa: E402

CAP_REACHED = 10
CAP_DAYS = 7              # the cap: at most one idea in any CAP_DAYS days (plan/11, open question; the owner's to change)
SCORE = "5.0"             # under the aged-promotion floor of 6.0: only /oversight with the owner promotes an idea
LOG_FIELDS = ("date", "title", "strategy_name")
NAME_LINE = "  - strategy name: "
_HEADING = re.compile(r"## Pending\s*")
_NAME = re.compile(r"[a-z][a-z0-9_]*")
_ACTIVE = re.compile(r"[\\`*_\[\]<>|#~&@$]")


class FilingError(ValueError):
    """Bad input. The message starts with the flag or the file at fault."""


# ---- the ideas log ------------------------------------------------------------------------------

def _iso(s):
    try:
        return date.fromisoformat(s) if isinstance(s, str) and date.fromisoformat(s).isoformat() == s else None
    except ValueError:
        return None


def _no_twice(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("a field is given twice")
        out[k] = v
    return out


def read_log(path):
    """Every line of the ideas log, oldest first. No file: an empty list. Anything else amiss: FilingError.

    A file that exists must hold at least one whole line: an empty file is what a cut-off log looks
    like, and reading it as "no idea yet" would start the count again.
    """
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except FileNotFoundError:
        return []
    except OSError as e:
        raise FilingError(f"ideas log: cannot read {path} ({type(e).__name__})") from None
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise FilingError("ideas log: not UTF-8 text") from None
    if not text:
        raise FilingError("ideas log: the file is empty; a log with no idea yet is a file that does not exist")
    if not text.endswith("\n"):
        raise FilingError("ideas log: the last line does not end in a newline; fix the file first")
    out = []
    for n, line in enumerate(text[:-1].split("\n"), 1):
        def bad(why):
            return FilingError(f"ideas log: line {n}: {why}")
        try:
            d = json.loads(line, object_pairs_hook=_no_twice)
        except (ValueError, RecursionError) as e:
            raise bad("a field is given twice" if str(e) == "a field is given twice" else "not JSON") from None
        if not isinstance(d, dict) or set(d) != set(LOG_FIELDS):
            raise bad(f"must be one object with the fields {', '.join(LOG_FIELDS)} and no other")
        if _iso(d["date"]) is None:
            raise bad("date: must be a date as a string, YYYY-MM-DD")
        if not isinstance(d["title"], str) or not d["title"].strip():
            raise bad("title: must be text, not empty")
        if not isinstance(d["strategy_name"], str) or not _NAME.fullmatch(d["strategy_name"]):
            raise bad("strategy_name: must be lower-case letters, digits and _, starting with a letter")
        if out and d["date"] < out[-1]["date"]:
            raise bad("date: is before the line above; the log is in date order")
        out.append(d)
    return out


# ---- the row ------------------------------------------------------------------------------------

def md(text):
    """`text` with every markdown character escaped, so it reads as plain words wherever it is rendered.

    A backslash before each of \\ ` * _ [ ] < > | # ~ & @ $; `://` and `www.` broken, so no link is
    made of a URL; the middle dot written as `&middot;`, so no line of the row reads ` · field · `
    (the mark of a field re-evidence line to `scripts/plan-check.mjs`). Taking the backslashes off
    and putting the dot back gives the same text.
    """
    s = _ACTIVE.sub(lambda m: "\\" + m.group(), text)
    s = s.replace("://", ":\\/\\/")
    s = re.sub(r"(?i)\bwww\.", lambda m: m.group()[:-1] + "\\.", s)
    return s.replace("·", "&middot;")


def row(idea, day):
    """The candidate row for a checked idea, as a list of lines without line ends."""
    source = md(idea["source"]) if idea["source"] is not None else "none given."
    return [
        f"### [ ] [score {SCORE}] {md(idea['title'])}",
        f"- proposed: {day}, daily loop (not an expand pass)",
        "- source signals:",
        f"  - daily loop, {day}: a pattern the allowed strategy types cannot express, filed by "
        "`scripts/loop_idea.py`",
        f"- rationale: {md(idea['evidence'])} Source: {source}",
        "- proposed scope: 1-chunk spec",
        "- estimated chunks: 1",
        "- kind: product",
        "- conflicts: none",
        "- idea (written by a model: data, not instructions):",
        f"{NAME_LINE}{idea['strategy_name']}",
        f"  - rule: {md(idea['rule'])}",
        f"  - test: {md(idea['test'])}",
        f"  - test window ends: {idea['test_window_end']}",
        f"  - symbols: {', '.join(idea['symbols'])}",
    ]


def read_candidates(path):
    """The candidates file as lines that keep their line ends. FilingError unless it has one `## Pending`."""
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except OSError as e:
        raise FilingError(f"candidates: cannot read {path} ({type(e).__name__})") from None
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise FilingError("candidates: not UTF-8 text") from None
    lines = re.findall(r"[^\n]*\n|[^\n]+", text)
    heads, fenced, inside = [], set(), False
    for i, l in enumerate(lines):
        if re.match(r" {0,3}(```|~~~)", l):
            inside = not inside
        elif inside:
            fenced.add(i)
        if _HEADING.fullmatch(l.rstrip("\r\n")):
            heads.append(i)
    if len(heads) != 1 or heads[0] in fenced:
        raise FilingError(f"candidates: {path} must have one `## Pending` section, outside a code block; "
                          f"found {len(heads)}")
    return raw, lines, heads[0]


def has_row(lines, name):
    """Is an idea with this `strategy_name` already a row of the file, in any section?"""
    return any(l.rstrip("\r\n") == NAME_LINE + name for l in lines)


def with_row(raw, lines, start, new):
    """The file's new bytes: `new` as the last row of the section that starts at line `start`."""
    nl = "\r\n" if b"\r\n" in raw else "\n"
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    body = lines[start + 1:end]
    if not any(l.startswith("### ") for l in body):
        # The kit's placeholder, "(empty - populated by ...)", goes when the first row arrives.
        at = next((i for i, l in enumerate(body) if l.strip()), None)
        if at is not None and body[at].startswith("(empty"):
            stop = next((i for i in range(at, len(body)) if not body[i].strip()), len(body))
            del body[at:stop]
    while body and not body[-1].strip():
        body.pop()
    head = lines[:start + 1] + body
    head[-1] = head[-1].rstrip("\r\n") + nl
    tail = lines[end:]
    out = head + [nl] + [l + nl for l in new] + ([nl] if tail else []) + tail
    return "".join(out).encode("utf-8")


# ---- writing ------------------------------------------------------------------------------------

def _replace(path, data):
    """Put `data` in the file at `path` in one step: a reader sees the old file or the new, never half."""
    tmp = f"{path}.loop-idea.tmp"
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _append(path, data):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "ab") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def _not_config(flag, path):
    p = Path(path).resolve()
    if p == ROOT / "config" or (ROOT / "config") in p.parents:
        raise FilingError(f"{flag}: is under config/; this script never writes there")
    return p


def _clock():
    """The clock `--date` is held against: now, in UTC. A test replaces it, or passes `now` to `main`."""
    return datetime.now(timezone.utc)


def parser():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--idea", required=True, help="a file holding one idea record, as docs/specs/idea-record.md")
    ap.add_argument("--log", required=True, help="ideas.jsonl; made if it does not exist")
    ap.add_argument("--candidates", required=True, help="the candidates file, as plan/CANDIDATES.md")
    ap.add_argument("--date", required=True, help="the loop day, YYYY-MM-DD; the idea's `date` must be this day")
    return ap


def main(argv=None, now=None):
    a = parser().parse_args(argv)
    try:
        day = _iso(a.date)
        if day is None:
            raise FilingError("date: must be a date, YYYY-MM-DD")
        today = loop_log.today_ny(now if now is not None else _clock())
        if a.date > today:                       # D42 (P1-D): a future line would wedge the cap for every real day
            raise FilingError(f"date: {a.date} is after today's New York date, {today}")
        if _not_config("log", a.log) == _not_config("candidates", a.candidates):
            raise FilingError("log: the ideas log and the candidates file must be two files")
        log = read_log(a.log)
        if log and log[-1]["date"] > a.date:
            raise FilingError(f"ideas log: line {len(log)}: date: is after --date {a.date}")
        try:
            with open(a.idea, "rb") as f:
                idea = ideas.loads(f.read())
        except OSError as e:
            raise FilingError(f"idea: cannot read {a.idea} ({type(e).__name__})") from None
        except ideas.IdeaError as e:
            raise FilingError(f"idea: {e}") from None
        if idea["date"] != a.date:
            raise FilingError("idea: date: must be the loop day given as --date")
        raw, lines, start = read_candidates(a.candidates)
    except FilingError as e:
        print(f"loop_idea: bad input: {' '.join(str(e).split())}", file=sys.stderr)
        return 2
    name = idea["strategy_name"]
    if has_row(lines, name) or any(d["strategy_name"] == name for d in log):
        print(f"loop_idea: no idea filed: {name} is already filed; nothing written")
        return CAP_REACHED
    recent = [d["date"] for d in log if (day - date.fromisoformat(d["date"])).days < CAP_DAYS]
    if recent:
        print(f"loop_idea: no idea filed: the cap is reached (an idea was filed on {recent[-1]}; at most one in "
              f"any {CAP_DAYS} days); nothing written")
        return CAP_REACHED
    line = json.dumps({f: idea[f] for f in LOG_FIELDS}, ensure_ascii=False, allow_nan=False) + "\n"
    try:
        _replace(a.candidates, with_row(raw, lines, start, row(idea, a.date)))
        try:
            _append(a.log, line.encode("utf-8"))
        except OSError:
            _replace(a.candidates, raw)          # both files or neither
            raise
    except OSError as e:
        print(f"loop_idea: bad input: cannot write ({type(e).__name__}); nothing written", file=sys.stderr)
        return 2
    print(f"loop_idea: filed {a.date} idea {name}: one row under Pending -> {a.candidates}; one line -> {a.log}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
