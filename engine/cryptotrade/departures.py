"""The day's departures file: one line each time the session did something other than the skill says
(plan spec 40, chunk 40.?crypto-departures; the crypto copy of the stock track's log, plan 35 chunk 35.22).

A pure local file append, like the candidates file. This module builds no broker, reads no key, reads and writes no
ledger, no pot, no latch and no limit, and uses no network. It writes to results/cryptotrade/departures/<DATE>.jsonl.

A line is {"did": ..., "step": ..., "time": "YYYY-MM-DDTHH:MM:SSZ", "why": ...}. The three text fields are stored as
given (nothing is trimmed or rewritten) and must not be empty or blank. Each record is one json.dumps with ASCII escapes,
so a newline, a tab, a quote or a Unicode line separator in the text cannot start a second line. A record with an empty
field, a field that is not text, a field longer than MAX_CHARS or a time that is not a UTC time is refused, and nothing
is written. Logging a departure is not permission for it: the hard limits stay as they are.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DEPARTURES_DIR = ROOT / "results" / "cryptotrade" / "departures"
FIELDS = ("time", "step", "did", "why")
TEXT_FIELDS = ("step", "did", "why")
MAX_CHARS = 2000
UTC_TIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


class DepartureError(ValueError):
    """A departure record that is not fit to write."""


def build(time, step, did, why):
    """The validated record. Raises DepartureError naming the first bad field."""
    if not isinstance(time, str) or not UTC_TIME.match(time):
        raise DepartureError("time: must be a UTC time like 2026-12-11T14:45:00Z")
    rec = {"time": time}
    for name, value in (("step", step), ("did", did), ("why", why)):
        if not isinstance(value, str) or not value.strip():
            raise DepartureError(f"{name}: must not be empty")
        if len(value) > MAX_CHARS:
            raise DepartureError(f"{name}: longer than {MAX_CHARS} characters")
        rec[name] = value
    return rec


def check_line(obj):
    """True when a parsed line has exactly the record's shape (used by the readers)."""
    if not isinstance(obj, dict) or set(obj) != set(FIELDS):
        return False
    try:
        build(obj["time"], obj["step"], obj["did"], obj["why"])
    except DepartureError:
        return False
    return True


def append(record, departures_dir, date):
    """Append the record as one line to <departures_dir>/<date>.jsonl in one write. Returns the path."""
    text = json.dumps(record, sort_keys=True, allow_nan=False, ensure_ascii=True) + "\n"
    d = Path(departures_dir)
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{date}.jsonl"
    with open(path, "a", encoding="utf-8") as f:
        f.write(text)
    return path
