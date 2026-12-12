"""The AI paper trader's decision file (plan/12, chunks 12.1 and 12.2): check one, read a folder
of them, and replay them as a strategy (`Replay`).

One file per session, `ai_trader/YYYY-MM-DD.json`, named for the session it is for:

    {"session": "2026-12-07", "written_at": "2026-12-07T14:29:00Z",
     "targets": {"QQQ": 0.6, "SPY": 0.3}, "reason": "one line"}

`targets` is symbol to share of the account: each share above 0 and at most 1, the sum at most 1,
`{}` is all cash. `written_at` must be before the session's XNYS open.

Paper only. This module reads the files it is given and nothing else: no market data, no outside
call of any kind, and it places no order. The file is written by `scripts/ai_decision.py`, never
by hand. Contract: docs/specs/ai-trader.md.
"""
import json
import math
import re
from datetime import date, datetime, timezone
from functools import lru_cache
from pathlib import Path

from engine.governor import ALWAYS_BLOCKED

FIELDS = ("session", "written_at", "targets", "reason")
BENCHMARK = "SPY"
FIRST_SESSION = date(2026, 12, 3)     # the first day after the sealed holdout; no decision is for an earlier one
SUM_SLACK = 1e-9                      # 0.1 + 0.2 + 0.7 is 1.0000000000000002 in floats: that is 1
INSTANT = "%Y-%m-%dT%H:%M:%SZ"
_INSTANT = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
_FILE = re.compile(r"^\d{4}-\d{2}-\d{2}\.json$")


class AITraderError(ValueError):
    """A refused decision. `field` is the field at fault, `file` the file's name when there is one.

    The message is "<field>: <what>", or "<file>: <field>: <what>".
    """

    def __init__(self, field, what, file=None):
        self.field, self.what, self.file = field, what, file
        super().__init__(f"{file}: {field}: {what}" if file else f"{field}: {what}")


class _Twice(ValueError):
    pass


def _pairs(pairs):
    seen = {}
    for k, v in pairs:
        if k in seen:
            raise _Twice(k)
        seen[k] = v
    return seen


def loads(text):
    """JSON text to an object. A key given twice raises AITraderError("decision", ...)."""
    try:
        return json.loads(text, object_pairs_hook=_pairs)
    except _Twice as e:
        raise AITraderError("decision", f"{str(e)!r} is given twice") from None


def parse_session(s):
    """`YYYY-MM-DD`, exactly, to a date."""
    try:
        if isinstance(s, str) and date.fromisoformat(s).isoformat() == s:
            return date.fromisoformat(s)
    except ValueError:
        pass
    raise AITraderError("session", f"must be a date as a string, YYYY-MM-DD, not {s!r}")


def parse_instant(s, field="written_at"):
    """`YYYY-MM-DDTHH:MM:SSZ`, exactly, to an aware UTC datetime."""
    try:
        if isinstance(s, str) and _INSTANT.match(s):
            return datetime.strptime(s, INSTANT).replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    raise AITraderError(field, f"must be a UTC instant, YYYY-MM-DDTHH:MM:SSZ, not {s!r}")


def format_instant(t):
    """An aware datetime as `YYYY-MM-DDTHH:MM:SSZ`, cut to the whole second."""
    return t.astimezone(timezone.utc).strftime(INSTANT)


@lru_cache(maxsize=8)
def _calendar(year):
    import exchange_calendars as xcals
    import pandas as pd
    return xcals.get_calendar("XNYS", start=pd.Timestamp(year - 1, 12, 20), end=pd.Timestamp(year + 1, 1, 10)), pd


def session_open(day):
    """The XNYS open of session `day` as a UTC datetime. Not a session, or no calendar: refused."""
    try:
        cal, pd = _calendar(day.year)
        ts = pd.Timestamp(day)
        is_session = bool(cal.is_session(ts))
        opened = cal.session_open(ts).to_pydatetime().astimezone(timezone.utc) if is_session else None
    except ImportError:
        raise AITraderError("session", "exchange_calendars is not installed, so the open cannot be found") from None
    except Exception as e:  # a date outside the calendar's range etc.: fail closed
        raise AITraderError("session", f"calendar lookup failed for {day}: {e}") from None
    if not is_session:
        raise AITraderError("session", f"{day} is not an XNYS session")
    return opened


def allowed_symbols(rule, candidates):
    """The symbols a decision may name: SPY, the rule in use, each candidate. Never a blocked one.

    `rule` is a rules mapping (config/paper_rules.yaml) or None; `candidates` a list of them.
    """
    syms = {BENCHMARK}
    for r in ([rule] if rule else []) + list(candidates or []):
        syms.add(r["symbol"])
    return frozenset(syms - ALWAYS_BLOCKED)


def _check_targets(t, symbols):
    if not isinstance(t, dict):
        raise AITraderError("targets", "must be an object, symbol to share of the account ({} is all cash)")
    for sym, share in t.items():
        if not isinstance(sym, str) or not sym.isascii() or not sym.isalpha() or not sym.isupper() or len(sym) > 5:
            raise AITraderError("targets", f"{sym!r}: a symbol is one US equity ticker, capitals only, at most 5")
        if sym in ALWAYS_BLOCKED:
            raise AITraderError("targets", f"{sym}: always blocked (governor.ALWAYS_BLOCKED)")
        try:
            finite = not isinstance(share, (int, float)) or math.isfinite(share)
        except OverflowError:                   # a whole number too big for a float
            raise AITraderError("targets", f"{sym}: the share is too large to be a number of the account") from None
        if isinstance(share, bool) or not isinstance(share, (int, float)) or not finite:
            raise AITraderError("targets", f"{sym}: the share must be a number, not {share!r}")
        if not 0 < share <= 1:
            raise AITraderError("targets", f"{sym}: the share must be above 0 and at most 1, not {share!r}")
    total = math.fsum(t.values())
    if total > 1 + SUM_SLACK:
        raise AITraderError("targets", f"the shares sum to {total:.6g}; the sum must be at most 1")
    if symbols is not None:
        for sym in t:
            if sym not in symbols:
                raise AITraderError("targets", f"{sym}: not SPY, the rule in use or a candidate "
                                               f"(allowed: {', '.join(sorted(symbols))})")


def check(decision, symbols=None, name=None):
    """Return `decision` if it is a valid decision file's object, else raise AITraderError.

    `symbols`: the allowed set (`allowed_symbols`); None skips that one check (a symbol in
    governor.ALWAYS_BLOCKED, empty since ADR-0061, is refused either way). `name`: the file's name; when given, `session` must match it.
    """
    d = decision
    if not isinstance(d, dict):
        raise AITraderError("decision", "must be one JSON object")
    extra = sorted(str(k) for k in d if k not in FIELDS)
    if extra:
        raise AITraderError("decision", f"unknown field(s): {', '.join(extra)}")
    for k in FIELDS:
        if k not in d:
            raise AITraderError(k, "missing")
    day = parse_session(d["session"])
    if day < FIRST_SESSION:
        raise AITraderError("session", f"{day} is before {FIRST_SESSION}, the first day after the holdout")
    if name is not None and name != f"{d['session']}.json":
        raise AITraderError("session", f"{d['session']} is not the session the file is named for ({name})")
    opened = session_open(day)
    written = parse_instant(d["written_at"])
    if written >= opened:
        raise AITraderError("written_at", f"{d['written_at']} is at or after the session's open "
                                          f"({format_instant(opened)}); a decision is written before the open")
    _check_targets(d["targets"], symbols)
    r = d["reason"]
    if not isinstance(r, str) or not r.strip() or "\n" in r or "\r" in r:
        raise AITraderError("reason", "must be one line of text, not empty")
    try:
        r.encode("utf-8")
    except UnicodeEncodeError:
        raise AITraderError("reason", "must be text that UTF-8 can hold") from None
    return d


def load_dir(path, symbols=None):
    """Every decision file in folder `path`, checked, oldest session first.

    An empty folder is []. A folder that does not exist, an entry that is not a file named
    `YYYY-MM-DD.json`, a file that cannot be read and a decision `check` refuses all raise
    AITraderError; for a file, `.file` is its name and the message starts with it.
    """
    folder = Path(path)
    if not folder.is_dir():
        raise AITraderError("dir", f"{folder} is not a folder")
    out = []
    for p in sorted(folder.iterdir(), key=lambda p: p.name):
        name = p.name
        try:
            if not _FILE.match(name) or not p.is_file():
                raise AITraderError("file", "every entry must be a file named YYYY-MM-DD.json")
            try:
                d = loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                if isinstance(e, AITraderError):
                    raise
                raise AITraderError("file", f"cannot be read as JSON ({e})") from None
            out.append(check(d, symbols, name))
        except AITraderError as e:
            raise AITraderError(e.field, e.what, name) from None
    return sorted(out, key=lambda d: d["session"])


class Replay:
    """A decision log as a strategy: `target_weights(bars, ctx)`, for `engine.backtest.run_multi`.

    `decisions`: decision objects (from `load_dir`, or any list). `sessions`: the run's session
    dates, oldest first, as `datetime.date`: the dates of the first feed handed to `run_multi`.

    At the close of day `d` the answer is the targets of the file whose `session` is the next
    date after `d` in `sessions`. No such file: the answer of the day before (hold). None yet:
    `{}` (cash). A file with `targets` `{}` is cash. The answer for `d` never rests on a file for
    a session on or before `d`.

    A decision is used only if `check` passes it (so one whose `written_at` is at or after its
    session's open is not), its session is in `sessions` with a close before it, and no other
    decision is for the same session. Anything else is left out, exactly as if the file were
    missing, and listed in `unused` as (session, why). `used` is the sessions replayed, oldest
    first.

    It only answers target weights. Orders are made from them by the runner and go to the
    simulated broker, which asks the governor about each one, as for any rule.
    The answer is worked out once, from `decisions` and `sessions` alone: asking twice, or in
    another order, gives the same answer.
    """

    def __init__(self, decisions, sessions):
        try:
            days = list(sessions)
        except TypeError:
            raise AITraderError("sessions", "must be a list of dates, oldest first") from None
        if not days or not all(type(d) is date for d in days):
            raise AITraderError("sessions", "must be a list of dates, oldest first, at least one")
        if any(b <= a for a, b in zip(days, days[1:])):
            raise AITraderError("sessions", "must be oldest first, each date once")
        has_close_before = {d.isoformat() for d in days[1:]}

        unused, by_session, twice = [], {}, set()
        for d in list(decisions or []):
            try:
                check(d)
            except AITraderError as e:
                unused.append((d.get("session") if isinstance(d, dict) else None, str(e)))
                continue
            s = d["session"]
            if s not in has_close_before:
                unused.append((s, "session: not a session of the run with a close before it"))
            elif s in by_session or s in twice:
                twice.add(s)
                unused.append((s, "session: more than one decision for it"))
            else:
                by_session[s] = {sym: share for sym, share in d["targets"].items()}
        for s in twice:
            if s in by_session:
                del by_session[s]
                unused.append((s, "session: more than one decision for it"))

        self._at_close, held = {}, {}
        for d, nxt in zip(days, days[1:] + [None]):
            if nxt is not None and nxt.isoformat() in by_session:
                held = by_session[nxt.isoformat()]
            self._at_close[d] = held
        self.used = tuple(sorted(by_session))
        self.unused = tuple(sorted(unused, key=lambda u: (u[0] is None, str(u[0]))))

    def target_weights(self, bars, ctx):
        if not bars:
            raise AITraderError("sessions", "no bar is visible, so the day is unknown")
        day = max(b.date for b in bars)
        if day not in self._at_close:
            raise AITraderError("sessions", f"{day} is not one of the sessions the replay was given")
        return dict(self._at_close[day])
