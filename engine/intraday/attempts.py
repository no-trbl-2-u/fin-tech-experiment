"""The intraday attempt list (spec 29, chunk 29.7, D124; ADR-0047).

One append-only file, `results/intraday/attempts.jsonl`: one line per version per run, with the fields of a
daily registry line (`engine.trials.FIELDS`) and `source: "intraday"`. `engine.trials.check` refuses that
source, so a line here can never enter `log/trials.jsonl`; this module never touches that file and
`engine/trials.py` is not edited. The count of lines is the N of the Deflated Sharpe.

A result says whether it is an attempt (`attempt`, a bool, no default). The 0.25% risk runs are reported
beside the gate and are not attempts: they write no line. There is no function here that rewrites or
removes a line; a second line for the same run and version is refused, and a file that does not read back
clean (a missing newline, a changed field) stops the writer.
"""
import json
import math
import os
from datetime import date

from engine import holdout, trials

SOURCE = "intraday"
RUN = "I-0001"
PARTS = ("results", "intraday", "attempts.jsonl")


class AttemptsError(ValueError):
    """A bad attempt line or file, or a write this list refuses. Nothing is written."""


def _guard_path(path):
    parts = os.path.normpath(os.fspath(path)).split(os.sep)
    if tuple(parts[-3:]) != PARTS:
        raise AttemptsError(f"path: the attempt list is {'/'.join(PARTS)}, not {os.fspath(path)}")


def _plain(v):
    if isinstance(v, float):
        return math.isfinite(v)
    if isinstance(v, dict):
        return all(isinstance(k, str) and _plain(x) for k, x in v.items())
    if isinstance(v, list):
        return all(_plain(x) for x in v)
    return v is None or isinstance(v, (str, int, bool))


def check(d):
    """Return `d` if it is a valid attempt line; else raise AttemptsError naming the field."""
    if not isinstance(d, dict):
        raise AttemptsError("an attempt line must be a JSON object")
    extra = sorted(set(d) - set(trials.FIELDS), key=str)
    if extra:
        raise AttemptsError(f"{extra[0]}: unknown field")
    for f in trials.FIELDS:
        if f not in d:
            raise AttemptsError(f"{f}: missing")
    if not trials._iso(d["recorded"]):
        raise AttemptsError("recorded: must be a date as a string, YYYY-MM-DD")
    if d["source"] != SOURCE:
        raise AttemptsError(f"source: must be {SOURCE!r}")
    if not isinstance(d["run"], str) or not d["run"]:
        raise AttemptsError("run: must be a non-empty word")
    if not isinstance(d["key"], str) or not d["key"].strip():
        raise AttemptsError("key: must be the version's name")
    if not isinstance(d["rule"], dict) or not d["rule"] or not _plain(d["rule"]):
        raise AttemptsError("rule: must be a non-empty object of the version's dials and the cost multiplier")
    w = d["window"]
    if not isinstance(w, dict) or set(w) != {"start", "end"} or not trials._iso(w["start"]) \
            or not trials._iso(w["end"]) or w["end"] < w["start"]:
        raise AttemptsError("window: must be {start, end}, two dates, start first")
    if w["end"] > holdout.TUNING_END.isoformat():
        raise AttemptsError(f"window: ends {w['end']}, after the last tuning day {holdout.TUNING_END.isoformat()}")
    r = d["returns"]
    if r is not None:
        if not isinstance(r, list):
            raise AttemptsError("returns: must be a list of [date, return] pairs or null")
        prev = None
        for p in r:
            if not isinstance(p, list) or len(p) != 2 or not trials._iso(p[0]) or isinstance(p[1], bool) \
                    or not isinstance(p[1], (int, float)) or not math.isfinite(p[1]):
                raise AttemptsError("returns: must be a list of [date, return] pairs or null")
            if prev is not None and p[0] <= prev:
                raise AttemptsError("returns: dates must go forward")
            prev = p[0]
    if d["returns_sha256"] != trials.series_hash(r):
        raise AttemptsError("returns_sha256: is not the hash of returns")
    for f in ("costs", "gate"):
        if d[f] is not None and (not isinstance(d[f], dict) or not _plain(d[f])):
            raise AttemptsError(f"{f}: must be an object or null")
    return d


def line(result, run=RUN, recorded=None):
    """The attempt line of one result: `version`, `rule`, `window`, `returns`, `costs`, `gate`, `attempt`."""
    if not isinstance(result, dict) or not isinstance(result.get("attempt"), bool):
        raise AttemptsError("attempt: a result must say true or false")
    ret = result.get("returns")
    return check({"recorded": recorded or date.today().isoformat(), "source": SOURCE, "run": run,
                  "rule": result.get("rule"), "key": result.get("version"), "window": result.get("window"),
                  "returns_sha256": trials.series_hash(ret), "returns": ret, "costs": result.get("costs"),
                  "gate": result.get("gate")})


def read(path):
    """Every line, checked, oldest first. No file: []. A bad line raises AttemptsError with its number."""
    if not os.path.exists(path):
        return []
    with open(path, "rb") as f:
        raw = f.read()
    parts = raw.split(b"\n")
    if parts[-1] == b"":
        parts.pop()
    elif parts != [b""]:
        raise AttemptsError("the file's last line does not end in a newline; fix the file first")
    out = []
    for n, part in enumerate(parts, 1):
        try:
            out.append(check(json.loads(part.decode("utf-8"))))
        except (ValueError, UnicodeDecodeError) as e:
            raise AttemptsError(f"line {n}: {e}") from None
    return out


def count(path):
    """The number of attempts on the list: the N of the Deflated Sharpe."""
    return len(read(path))


def append_run(path, results, run=RUN, recorded=None):
    """Append one line for each result that is an attempt; a result with `attempt: false` writes nothing.

    Every result is checked before the file is touched. A version already on the list for `run`, or named
    twice, is refused: a line is never rewritten. Returns the lines written (possibly none; then no file
    is made)."""
    _guard_path(path)
    try:
        results = list(results)                       # a generator is one-shot: read it once, then zip below
    except TypeError:
        raise AttemptsError("results: must be an iterable of results") from None
    fresh = [line(r, run=run, recorded=recorded) for r in results]
    fresh = [d for d, r in zip(fresh, results) if r["attempt"]]
    if not fresh:
        return []
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    lock, token = trials._take_lock(path)             # the same exclusive-create lock the daily registry uses
    try:
        seen = {(d["run"], d["key"]) for d in read(path)}
        for d in fresh:
            k = (d["run"], d["key"])
            if k in seen:
                raise AttemptsError(f"key: {d['key']!r} is already on the list for run {d['run']}; "
                                    f"a line is never rewritten, and a version is named once per run")
            seen.add(k)
        text = "".join(json.dumps(d, ensure_ascii=False, allow_nan=False) + "\n" for d in fresh)
        with open(path, "ab") as f:
            f.write(text.encode("utf-8"))
            f.flush()
            os.fsync(f.fileno())
        return fresh
    finally:
        trials._release_lock(lock, token)
