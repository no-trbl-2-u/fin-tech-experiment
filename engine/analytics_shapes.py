"""The shapes of the trading-analytics records, and the closed list of reason codes (plan spec 40, chunk 40.1, A1).

One module holds every record a track leaves beside its trades, so a writer and the weekly reader agree on the fields:

  stamp           what ran: commit, skill and config hashes, model, task, start, end (built by engine.runstamp).
  call            one line of the call log: a track script run, its times, exit code and outcome word.
  candidate       a symbol the session looked at and what became of it: taken, skipped (with a reason code) or refused.
  helper          one helper's answer about a symbol, and whether the trader's own re-read agreed.
  trace           the session trace: counts and times only, never a message, a tool input or a tool output.
  trade           one trade's analytics after the close.
  passed_over     what the same entry, stop and target rule would have made for a candidate left alone. Always marked
                  hypothetical; it feeds no gate, no rule and no count of attempts.
  day             the day's figures: the benchmark over the session window beside the pot's.

Rules the validator enforces:

  - A record carries exactly the fields of its shape: a field outside the shape is refused, and so is a missing one.
    The one exception: a passed_over record may also carry the four keys of PASSED_OVER_OPTIONAL (outcome, reason,
    refusal_code, seen_utc), or none of them. A key left out is fine; a key put in must fit.
  - Types are checked (a bool is not a number). A field marked optional may be None.
  - A skipped candidate needs a reason code from SKIP_REASONS; an unknown code is refused. A refused candidate needs the
    order script's code. A taken candidate carries no reason.
  - A call line's `args` hold argument NAMES only. A name that looks like name=value, or holds a space or a quote, is
    refused, so a value that could be secret cannot ride in.
  - A passed-over record must say hypothetical: true.

Pure code: no file is read or written, no network, nothing is sent anywhere. Times are UTC ISO strings ("...Z").
"""
import copy
import re

SKIP_REASONS = ("halt", "offering", "deal", "legal", "earnings_to_come", "spread", "no_setup",
                "helper_unreadable", "cap", "time")
OUTCOMES = ("taken", "skipped", "refused")
EXIT_KINDS = ("stop", "target", "flatten", "other")
HELPER_VERDICTS = ("go", "no_go", "unclear")

# A name that may sit in a call line's args: a flag or a word, never a value.
ARG_NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.:-]*$|^--?[A-Za-z0-9][A-Za-z0-9_.-]*$")
UTC_TIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")


class ShapeError(ValueError):
    """A record does not fit its shape."""


# Field kinds: "str", "int", "num", "bool", "utc" (a UTC time string), "sha" (hex sha256 or "unknown"),
# "strs" (list of str), "args" (list of argument names), "counts" (dict of str to int), "any_dict" (dict of
# str to a dict of numbers), a tuple of allowed words, or "list_of:<kind>". A trailing "?" makes the field optional
# (it may be None). Every field must still be present.
STAMP = {"commit": "str", "skill_sha256": "sha", "config_sha256": "sha", "model": "str", "task": "str",
         "started_utc": "utc?", "ended_utc": "utc?"}

CALL = {"command": "str", "args": "args", "start_utc": "utc", "end_utc": "utc", "ms": "int", "exit": "int",
        "outcome": "str?", "fetched_at": "utc?"}

CANDIDATE = {"symbol": "str", "seen_utc": "utc", "scan_rank": "int?", "outcome": OUTCOMES, "reason": "str?",
             "refusal_code": "str?"}

HELPER = {"symbol": "str", "verdict": HELPER_VERDICTS, "model": "str", "seconds": "num", "reread_agreed": "bool?"}

TRACE = {"status": ("ok", "no_record"), "reason": "str?", "wall_seconds": "num?",
         "tool_calls": "counts", "tool_times": "tool_times", "model_wait": "wait?",
         "longest_idle_seconds": "num?", "tokens": "tokens", "helpers": "list_of:helper_use",
         "failed_calls": "int", "compactions": "int"}

TRADE = {"symbol": "str", "client_order_id": "str", "seconds_in_trade": "num?", "exit_kind": EXIT_KINDS + ("open",),
         "mfe_r": "num?", "mae_r": "num?", "quote_age_seconds": "num?", "decision_to_order_seconds": "num?",
         "order_to_fill_seconds": "num?", "spread_at_entry": "num?"}

PASSED_OVER = {"symbol": "str", "hypothetical": "bool", "exit_kind": EXIT_KINDS + ("open",), "result_r": "num?",
               "result_pct": "num?"}

# Keys a passed-over record MAY carry: what its candidate line said. A key may be absent (a day file written before them
# has none); when present it is checked like any other field. Kept out of PASSED_OVER so that stays the required set.
PASSED_OVER_OPTIONAL = {"outcome": ("skipped", "refused"), "reason": "str?", "refusal_code": "str?", "seen_utc": "utc"}

DAY = {"date": "str", "window_start_utc": "utc", "window_end_utc": "utc", "benchmark_symbol": "str",
       "benchmark_return_pct": "num?", "pot_return_pct": "num?", "trades": "int"}

SHAPES = {"stamp": STAMP, "call": CALL, "candidate": CANDIDATE, "helper": HELPER, "trace": TRACE, "trade": TRADE,
          "passed_over": PASSED_OVER, "day": DAY}

# One fixture of each shape. No real text, no secret, no price from the sealed window.
FIXTURES = {
    "stamp": {"commit": "0123456789abcdef0123456789abcdef01234567", "skill_sha256": "a" * 64,
              "config_sha256": "b" * 64, "model": "model-x", "task": "session-task",
              "started_utc": "2026-12-11T14:00:00Z", "ended_utc": "2026-12-11T20:30:00Z"},
    "call": {"command": "order", "args": ["--symbol", "--qty", "dry"], "start_utc": "2026-12-11T15:00:00Z",
             "end_utc": "2026-12-11T15:00:02Z", "ms": 2000, "exit": 0, "outcome": "sent",
             "fetched_at": "2026-12-11T14:59:58Z"},
    "candidate": {"symbol": "AAA", "seen_utc": "2026-12-11T14:45:00Z", "scan_rank": 3, "outcome": "skipped",
                  "reason": "spread", "refusal_code": None},
    "helper": {"symbol": "AAA", "verdict": "no_go", "model": "model-x", "seconds": 41.5, "reread_agreed": True},
    "trace": {"status": "ok", "reason": None, "wall_seconds": 3600.0,
              "tool_calls": {"Bash": 12, "Read": 4},
              "tool_times": {"Bash": {"count": 12, "total_seconds": 30.0, "longest_seconds": 9.0}},
              "model_wait": {"count": 16, "median_seconds": 4.0, "longest_seconds": 20.0},
              "longest_idle_seconds": 120.0,
              "tokens": {"model-x": {"in": 1000, "out": 500, "cache_read": 4000, "cache_written": 800}},
              "helpers": [{"model": "model-y", "in": 200, "out": 100}],
              "failed_calls": 1, "compactions": 0},
    "trade": {"symbol": "AAA", "client_order_id": "id-1", "seconds_in_trade": 1800.0, "exit_kind": "target",
              "mfe_r": 1.6, "mae_r": -0.4, "quote_age_seconds": 1.2, "decision_to_order_seconds": 15.0,
              "order_to_fill_seconds": 0.8, "spread_at_entry": 0.02},
    "passed_over": {"symbol": "BBB", "hypothetical": True, "exit_kind": "stop", "result_r": -1.0,
                    "result_pct": -0.5},
    "day": {"date": "2026-12-11", "window_start_utc": "2026-12-11T14:35:00Z",
            "window_end_utc": "2026-12-11T20:45:00Z", "benchmark_symbol": "SPY", "benchmark_return_pct": 0.3,
            "pot_return_pct": 0.1, "trades": 2},
}


def candidate_said(c):
    """The four optional passed_over keys, copied from a validated candidate record."""
    return {k: c[k] for k in PASSED_OVER_OPTIONAL}


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _check(kind, v, where):
    """Raise ShapeError unless v fits kind (kind has no trailing '?')."""
    if isinstance(kind, tuple):
        if v not in kind:
            raise ShapeError(f"{where}: {v!r} is not one of {list(kind)}")
    elif kind == "str":
        if not isinstance(v, str) or not v:
            raise ShapeError(f"{where}: must be a non-empty string")
    elif kind == "int":
        if not _is_int(v) or v < 0:
            raise ShapeError(f"{where}: must be a whole number, not negative")
    elif kind == "num":
        if not _is_num(v):
            raise ShapeError(f"{where}: must be a number")
    elif kind == "bool":
        if not isinstance(v, bool):
            raise ShapeError(f"{where}: must be true or false")
    elif kind == "utc":
        if not isinstance(v, str) or not UTC_TIME.match(v):
            raise ShapeError(f"{where}: must be a UTC time like 2026-12-11T14:00:00Z")
    elif kind == "sha":
        if v != "unknown" and not (isinstance(v, str) and SHA256.match(v)):
            raise ShapeError(f"{where}: must be a sha256 hex string or 'unknown'")
    elif kind == "args":
        if not isinstance(v, list):
            raise ShapeError(f"{where}: must be a list of argument names")
        for a in v:
            if not isinstance(a, str) or not ARG_NAME.match(a):
                raise ShapeError(f"{where}: {a!r} is not an argument name (names only, never a value)")
    elif kind == "counts":
        if not isinstance(v, dict):
            raise ShapeError(f"{where}: must be a dict of counts")
        for k, n in v.items():
            if not isinstance(k, str) or not _is_int(n) or n < 0:
                raise ShapeError(f"{where}: {k!r} must map to a whole number")
    elif kind == "tool_times":
        _check_nested(v, {"count": "int", "total_seconds": "num", "longest_seconds": "num"}, where)
    elif kind == "wait":
        _check_fields(v, {"count": "int", "median_seconds": "num", "longest_seconds": "num"}, where)
    elif kind == "tokens":
        _check_nested(v, {"in": "int", "out": "int", "cache_read": "int", "cache_written": "int"}, where)
    elif kind == "helper_use":
        _check_fields(v, {"model": "str", "in": "int", "out": "int"}, where)
    elif kind.startswith("list_of:"):
        if not isinstance(v, list):
            raise ShapeError(f"{where}: must be a list")
        for i, item in enumerate(v):
            _check(kind[len("list_of:"):], item, f"{where}[{i}]")
    else:  # a shape bug, not a record bug
        raise ShapeError(f"{where}: unknown field kind {kind!r}")


def _check_fields(v, fields, where, optional=None):
    if not isinstance(v, dict):
        raise ShapeError(f"{where}: must be an object")
    optional = optional or {}
    extra = sorted(set(v) - set(fields) - set(optional))
    if extra:
        raise ShapeError(f"{where}: field outside the shape: {extra}")
    for name, kind in fields.items():
        if name not in v:
            raise ShapeError(f"{where}.{name}: missing")
        _check_field(kind, v[name], f"{where}.{name}")
    for name, kind in optional.items():
        if name in v:
            _check_field(kind, v[name], f"{where}.{name}")


def _check_nested(v, fields, where):
    if not isinstance(v, dict):
        raise ShapeError(f"{where}: must be an object")
    for k, inner in v.items():
        if not isinstance(k, str) or not k:
            raise ShapeError(f"{where}: keys must be non-empty strings")
        _check_fields(inner, fields, f"{where}.{k}")


def _check_field(kind, v, where):
    if isinstance(kind, str) and kind.endswith("?"):
        if v is None:
            return
        kind = kind[:-1]
    _check(kind, v, where)


def validate(kind, record):
    """Return the record (a copy) if it fits the shape named `kind`; raise ShapeError otherwise."""
    if kind not in SHAPES:
        raise ShapeError(f"unknown record kind {kind!r}; known: {sorted(SHAPES)}")
    if not isinstance(record, dict):
        raise ShapeError(f"{kind}: a record is an object")
    _check_fields(record, SHAPES[kind], kind, PASSED_OVER_OPTIONAL if kind == "passed_over" else None)
    _check_rules(kind, record)
    return copy.deepcopy(record)


def _check_rules(kind, r):
    if kind == "candidate":
        if r["outcome"] == "skipped":
            if r["reason"] not in SKIP_REASONS:
                raise ShapeError(f"candidate.reason: {r['reason']!r} is not a reason code; known: {list(SKIP_REASONS)}")
            if r["refusal_code"] is not None:
                raise ShapeError("candidate.refusal_code: only a refused candidate has one")
        elif r["outcome"] == "refused":
            if not r["refusal_code"]:
                raise ShapeError("candidate.refusal_code: a refused candidate needs the order script's code")
            if r["reason"] is not None:
                raise ShapeError("candidate.reason: only a skipped candidate has one")
        else:
            if r["reason"] is not None or r["refusal_code"] is not None:
                raise ShapeError("candidate: a taken candidate has no reason and no refusal code")
    elif kind == "passed_over":
        if r["hypothetical"] is not True:
            raise ShapeError("passed_over.hypothetical: must be true")
        if r.get("reason") is not None and r["reason"] not in SKIP_REASONS:
            raise ShapeError(f"passed_over.reason: {r['reason']!r} is not a reason code; known: {list(SKIP_REASONS)}")
    elif kind == "trace":
        if r["status"] == "no_record" and not r["reason"]:
            raise ShapeError("trace.reason: a no_record trace says why")
    elif kind == "call":
        if r["end_utc"] < r["start_utc"]:
            raise ShapeError("call.end_utc: ends before it starts")


def kinds():
    return tuple(SHAPES)
