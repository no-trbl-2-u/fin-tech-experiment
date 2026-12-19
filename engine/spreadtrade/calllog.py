"""The options spread pot's call log: each run of a pot script adds one line (plan spec 40, chunk 40.?osp-calls).

The options pot's own copy of the wrapper the other tracks have (shape and contract the same); it shares only
engine.analytics_shapes with them and imports nothing of any other track.

    @logged("spread_order", subcommands=("status", "open", "close", "cancel", "refresh", "candidates", "hold"))
    def main(argv=None, ...): ...

The wrapper runs the script's `main` exactly as it was called and returns what it returned (an exit code), or lets
the exception it raised (a SystemExit from argparse, for one) go on its way. After main has finished, it appends one
line to results/spreadtrade/calls/<DATE>.jsonl (the options pot's own results folder, written locally only; this
module pushes nothing) that passes engine.analytics_shapes.validate("call", ...):

  command      the script's name (for example "spread_order")
  args         argument NAMES only: the flags (`--decision`, never what follows one) and the subcommand word, if the
               script has subcommands. A value, a symbol, a price or a path never reaches the line. A flag is kept
               only when it is a lowercase long flag or one letter after one dash; anything else is dropped.
  start_utc, end_utc, ms   the run's times from the injected clock
  exit         the exit code (a SystemExit's code; 1 for an uncaught error)
  outcome      the "outcome" word of the JSON the script printed, "error" when it printed an error, else None
  fetched_at   the script's own `fetched_at` stamp when it printed one, else None

What it must not do, and the tests pin each:
  - change a script's behaviour, output or exit code. The script's `out` stream is wrapped in a pass-through that
    forwards every write unchanged and remembers the last line, so the outcome word can be read.
  - stop or delay anything. The line is written after main has returned; a failure to write it (any Exception) is
    swallowed.
  - touch the network.

The folder: SPREADTRADE_CALLS_DIR, when the environment has it and it is not empty, names the folder in place of the
default. It is read once, at import, so a child process inherits it. Nothing in the repo sets it but the tests
(tests/conftest.py), which keep every run, in the test process or in one it starts, out of the real folder.

`subdir`: a script that runs in its own scheduled session (spread_guard) writes to a sub-folder of the same folder
(calls/guard/<DATE>.jsonl) so its day file never meets the trading session's. The sub-folder is resolved at call time
from CALLS_DIR, so the test redirect covers it. `calls_dir` (when given) names the whole folder and wins.
"""
import functools
import inspect
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from engine import analytics_shapes

ROOT = Path(__file__).resolve().parent.parent.parent
CALLS_DIR_ENV = "SPREADTRADE_CALLS_DIR"
DEFAULT_CALLS_DIR = ROOT / "results" / "spreadtrade" / "calls"
CALLS_DIR = Path(os.environ.get(CALLS_DIR_ENV) or DEFAULT_CALLS_DIR)

_FLAG = re.compile(r"^(?:--[a-z][a-z0-9-]*|-[a-z])$")
_WORD = re.compile(r"^[a-z][a-z0-9_]{0,39}$")


def _utcnow():
    return datetime.now(timezone.utc)


def _iso(ts):
    return ts.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def arg_names(argv, subcommands=()):
    """The argument names of an argv: flags with no value, plus the subcommand word if it is a known one."""
    names = []
    for tok in argv or ():
        if not isinstance(tok, str):
            continue
        if tok.startswith("-"):
            name = tok.split("=", 1)[0]
            if _FLAG.match(name):
                names.append(name)
        elif tok in subcommands and tok not in names:
            names.append(tok)
    return list(dict.fromkeys(names))


class _Tee:
    """Forwards everything to the real stream; keeps the text written so the last line can be read."""

    def __init__(self, real):
        self._real = real
        self.text = []

    def write(self, s):
        self.text.append(s if isinstance(s, str) else "")
        return self._real.write(s)

    def __getattr__(self, name):
        return getattr(self._real, name)


def _printed(tee):
    """(outcome, fetched_at) from the last JSON line the script printed; (None, None) when there is none."""
    try:
        lines = [x for x in "".join(tee.text).splitlines() if x.strip()]
        obj = json.loads(lines[-1])
        if not isinstance(obj, dict):
            return None, None
        outcome = obj.get("outcome")
        if not (isinstance(outcome, str) and _WORD.match(outcome)):
            outcome = "error" if "error" in obj else None
        fetched = obj.get("fetched_at")
        if not (isinstance(fetched, str) and analytics_shapes.UTC_TIME.match(fetched)):
            fetched = None
        return outcome, fetched
    except Exception:
        return None, None


def _code(exc):
    c = exc.code
    return c if isinstance(c, int) and not isinstance(c, bool) and c >= 0 else (0 if c is None else 1)


def write_line(record, calls_dir, date):
    """Append one validated call line to <calls_dir>/<date>.jsonl."""
    rec = analytics_shapes.validate("call", record)
    d = Path(calls_dir)
    d.mkdir(parents=True, exist_ok=True)
    with open(d / f"{date}.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, sort_keys=True) + "\n")


def logged(command, subcommands=(), clock=None, calls_dir=None, subdir=None):
    """Wrap a script's `main` so each run leaves one call-log line. `clock` and `calls_dir` default to the module's;
    `subdir` puts the line in a sub-folder of the default folder."""

    def deco(main):
        sig = inspect.signature(main)

        @functools.wraps(main)
        def wrapper(*args, **kwargs):
            now = clock or _utcnow
            start, argv, tee = None, None, None
            try:
                start = now()
                bound = sig.bind_partial(*args, **kwargs)
                argv = bound.arguments.get("argv")
                if argv is None:
                    argv = sys.argv[1:]
                if "out" in sig.parameters:
                    real = bound.arguments.get("out") or sys.stdout
                    tee = _Tee(real)
                    bound.arguments["out"] = tee
                    args, kwargs = bound.args, bound.kwargs
            except Exception:           # never let the log change the call
                tee = None
            code, raised = 0, None
            try:
                result = main(*args, **kwargs)
                code = result if isinstance(result, int) and not isinstance(result, bool) else 0
                return result
            except SystemExit as e:
                code, raised = _code(e), e
                raise
            except BaseException as e:
                code, raised = 1, e
                raise
            finally:
                try:
                    if start is not None:
                        end = now()
                        outcome, fetched = _printed(tee) if tee is not None else (None, None)
                        start_s, end_s = _iso(start), _iso(end)
                        write_line({"command": command, "args": arg_names(argv, subcommands), "start_utc": start_s,
                                    "end_utc": end_s, "ms": max(0, int((end - start).total_seconds() * 1000)),
                                    "exit": code, "outcome": outcome, "fetched_at": fetched},
                                   calls_dir or (Path(CALLS_DIR) / subdir if subdir else CALLS_DIR), start_s[:10])
                except Exception:       # a missing record never stops a session
                    pass

        wrapper.__calllog__ = command
        return wrapper

    return deco
