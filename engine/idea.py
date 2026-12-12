"""Idea record of the daily loop (plan/11, chunk 11.1): a new kind of rule, proposed as a candidate.

When the loop sees a pattern the allowed strategy types cannot express, it writes one idea. This
module checks it. An idea is a candidate for the build queue, never a rule: nothing here touches
`config/` or anything the paper bot reads. Spec: docs/specs/idea-record.md.

    {"date": "2026-12-07", "title": "Hold QQQ only while its 20-day range is narrow",
     "strategy_name": "range_filter", "rule": "one sentence", "evidence": "why, citing numbers",
     "source": null, "test": "how it would be tested", "test_window_end": "2024-12-02",
     "symbols": ["QQQ"]}

Contract:
- `check(idea)` returns the idea or raises IdeaError whose message starts with the field's name
  (`e.field`). All nine fields are required and no other field is allowed.
- Refused beside a malformed record: a `strategy_name` already in `paper_rules.STRATEGIES`, a
  `test_window_end` after the tuning window, a symbol in `governor.ALWAYS_BLOCKED`, and any string
  field that names a limit, the governor or the holdout (`phrases()`, a word screen: it stops an
  honest mistake, not a determined rewording).
- The text of an idea is data. It is never run, never used as a format string, and never repeated
  in an error message.
- `dumps(idea)` is the one stored form (fields in order, one line); `loads(text)` reads it back.
  Strings in, strings out: this module opens no file, reads no git or network, calls no model.
"""
import json
import re
import unicodedata
from datetime import date

from engine import governor, paper_rules

FIELDS = ("date", "title", "strategy_name", "rule", "evidence", "source", "test", "test_window_end", "symbols")
MAX_LEN = {"title": 100, "strategy_name": 40, "rule": 300, "evidence": 600, "source": 300, "test": 600}
MAX_SYMBOLS = 10
TUNING_WINDOW_END = "2024-12-02"      # the last day before the sealed holdout (ADR-0019, ADR-0030)
SCREENED = ("title", "strategy_name", "rule", "evidence", "source", "test")
ANYWHERE = (("a limit", "limits.yaml"), ("a limit", "stop flag"), ("a limit", "kill switch"),
            ("the governor", "governor"), ("the holdout", "holdout"))
_NAME = re.compile(r"[a-z][a-z0-9_]*")
_NOT_ONE_LINE = ("Cc", "Cf", "Zl", "Zp")   # control, invisible format, line and paragraph separators


class IdeaError(ValueError):
    def __init__(self, message, field=None, phrase=None):
        super().__init__(message)
        self.field = field
        self.phrase = phrase


def _bad(field, why, phrase=None):
    return IdeaError(f"{field}: {why}", field=field, phrase=phrase)


def phrases():
    """Every (group, phrase) the word screen looks for, in the order it looks.

    The limit keys are the governor's own tuples, read now and never copied here.
    """
    keys = tuple(governor.REQUIRED) + tuple(governor.DAILY_STOP_KEYS) + tuple(governor.ORDER_CAP_KEYS)
    return [g for g in ANYWHERE if g[0] == "a limit"] + [("a limit", k) for k in keys] + [
        g for g in ANYWHERE if g[0] != "a limit"]


def _pattern(phrase, whole_word):
    body = r"[\s_-]*".join(re.escape(w) for w in re.split(r"[_ ]+", phrase) if w)
    if whole_word:
        body = rf"(?<![a-z0-9]){body}(?![a-z0-9])"
    return re.compile(body, re.IGNORECASE)


def _screen(field, text):
    fixed = {p for _, p in ANYWHERE}
    for group, phrase in phrases():
        if _pattern(phrase, phrase not in fixed).search(text):
            raise _bad(field, f"names {group} ({phrase!r}); an idea never proposes a change to a limit, "
                              "the governor or the holdout", phrase=phrase)


def _check_date(d, field):
    day = d[field]
    try:
        ok = isinstance(day, str) and date.fromisoformat(day).isoformat() == day
    except ValueError:
        ok = False
    if not ok:
        raise _bad(field, "must be a date as a string, YYYY-MM-DD")
    return day


def _check_text(d, field):
    s = d[field]
    if not isinstance(s, str) or not s.strip():
        raise _bad(field, "must be one line of text, not empty")
    try:
        s.encode("utf-8")
    except UnicodeEncodeError:
        raise _bad(field, "must be text that UTF-8 can hold") from None
    if any(unicodedata.category(c) in _NOT_ONE_LINE for c in s):
        raise _bad(field, "must be one line of text, with no line break, tab, control or invisible character")
    if s != s.strip():
        raise _bad(field, "must not start or end with a space")
    if len(s) > MAX_LEN[field]:
        raise _bad(field, f"must be {MAX_LEN[field]} characters or fewer, has {len(s)}")
    _screen(field, s)


def _check_name(d):
    name = d["strategy_name"]
    if not isinstance(name, str) or not _NAME.fullmatch(name) or len(name) > MAX_LEN["strategy_name"]:
        raise _bad("strategy_name", "must be lower-case letters, digits and _, starting with a letter, "
                                    f"{MAX_LEN['strategy_name']} characters or fewer")
    if name in paper_rules.STRATEGIES:
        raise _bad("strategy_name", "is already a strategy type in paper_rules.STRATEGIES; "
                                    "what the allowed rules can express is not a new idea")
    _screen("strategy_name", name)


def _check_symbols(d):
    syms = d["symbols"]
    if not isinstance(syms, list) or not 1 <= len(syms) <= MAX_SYMBOLS:
        raise _bad("symbols", f"must be a list of 1 to {MAX_SYMBOLS} tickers")
    probe = {"strategy": sorted(paper_rules.STRATEGIES)[0], "set_on": date.min, "reason": "-"}
    seen = set()
    for n, s in enumerate(syms, 1):
        try:
            paper_rules.check({**probe, "symbol": s})        # the shape the paper bot takes, not a copy of it
            paper_rules.refuse_crypto(s)                     # an idea is for the paper bot: crypto is simulate only
        except paper_rules.RulesError:
            raise _bad("symbols", f"item {n} must be one US equity ticker, capitals only") from None
        if s in governor.ALWAYS_BLOCKED:
            raise _bad("symbols", f"item {n} is a blocked symbol (governor.ALWAYS_BLOCKED)")
        if s in seen:
            raise _bad("symbols", f"item {n} repeats an earlier ticker")
        seen.add(s)


def check(d):
    """Return `d` if it is a valid idea record; raise IdeaError naming the first field at fault."""
    if not isinstance(d, dict):
        raise IdeaError("an idea must be a JSON object")
    extra = sorted((k for k in d if k not in FIELDS), key=str)
    if extra:
        shown = [str(k)[:40] for k in extra]
        raise IdeaError(f"unknown fields: {shown}", field=extra[0] if isinstance(extra[0], str) else str(extra[0]))
    for f in FIELDS:
        if f not in d:
            raise _bad(f, "missing")
    _check_date(d, "date")
    _check_text(d, "title")
    _check_name(d)
    _check_text(d, "rule")
    _check_text(d, "evidence")
    if not any(c in "0123456789" for c in d["evidence"]):
        raise _bad("evidence", "must cite a number: it holds no digit")
    if d["source"] is not None:
        _check_text(d, "source")
    _check_text(d, "test")
    if _check_date(d, "test_window_end") > TUNING_WINDOW_END:        # ISO dates sort as text
        raise _bad("test_window_end", f"must be on or before {TUNING_WINDOW_END}: "
                                      "an idea is tested on the tuning window only")
    _check_symbols(d)
    return d


def dumps(idea):
    """The checked idea as one JSON line: fields in order, UTF-8 text, one LF. The same idea, the same string."""
    check(idea)
    rec = {f: (list(idea[f]) if f == "symbols" else idea[f]) for f in FIELDS}
    return json.dumps(rec, ensure_ascii=False, allow_nan=False) + "\n"


def _pairs(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise _bad(k, "given twice") if k in FIELDS else IdeaError("a field is given twice")
        out[k] = v
    return out


def loads(text):
    """Read one idea from a string or bytes holding one JSON object, and check it."""
    if isinstance(text, (bytes, bytearray)):
        try:
            text = bytes(text).decode("utf-8")
        except UnicodeDecodeError:
            raise IdeaError("not UTF-8 text") from None
    if not isinstance(text, str):
        raise IdeaError("an idea is read from a string holding one JSON object")
    try:
        d = json.loads(text, object_pairs_hook=_pairs)
    except IdeaError:
        raise
    except (ValueError, RecursionError) as e:
        raise IdeaError(f"not JSON ({type(e).__name__})") from None
    return check(d)
