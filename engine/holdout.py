"""The sealed holdout, in code (ADR-0039, ADR-0025; plan spec 18, chunk 18.5).

The holdout is 2024-12-03 to 2026-12-02. Its bars live in ONE sealed file, `data/sealed/holdout.csv`
(ignored by git, kept on the owner's PC). Only the owner-armed holdout script, `scripts/run_holdout.py`
(not written yet; the owner arms it, once), reads that file. Nothing else does.

- Tuning and backtest loaders clamp at TUNING_END (2024-12-02): `clamp` drops every later bar, and
  `engine.data.load_tuning_bars` is the loader a backtest, a grid or an analysis uses. It also refuses the
  sealed file and the forward bars folder outright.
- The forward path is NOT clamped: `scripts/fetch_bars.py` and `scripts/forward_sim.py` read bars after
  2026-12-02, and read holdout-dated bars as look-back for a signal only. No day before FORWARD_START is
  ever scored there (`scripts/forward_sim.py` checks it).
- `split_rows` / `seal_file` move bar rows from a tuning CSV to the sealed file by comparing the date text
  only: no price is parsed, nothing is scored (`scripts/seal_holdout.py`).
"""
import json
import os
from datetime import date
from pathlib import Path

HOLDOUT_START = date(2024, 12, 3)
HOLDOUT_END = date(2026, 12, 2)
TUNING_END = date(2024, 12, 2)          # the last day a tuning or backtest loader may return
FORWARD_START = date(2026, 12, 3)       # the first day the forward simulation may score

ROOT = Path(__file__).resolve().parent.parent
SEALED_DIR = ROOT / "data" / "sealed"
SEALED_FILE = SEALED_DIR / "holdout.csv"
SEALED_READER = "scripts/run_holdout.py"   # the one reader (owner-armed; not written yet)
FORWARD_DIR = ROOT / "data" / "forward"
USED_FILE = ROOT / "data" / "holdout-used.json"   # the record of the one use (chunk 24.17; not read or written yet)
SEALED_HEADER = "source,date,open,high,low,close,volume"


class HoldoutError(Exception):
    pass


def in_holdout(d):
    return HOLDOUT_START <= d <= HOLDOUT_END


def clamp(bars):
    """The bars dated on or before TUNING_END, as a tuple. Anything later is dropped."""
    return tuple(b for b in bars if b.date <= TUNING_END)


def _inside(path, folder):
    try:
        Path(path).resolve().relative_to(Path(folder).resolve())
        return True
    except ValueError:
        return False


def is_sealed_path(path):
    """True for the sealed folder or anything in it (any checkout: matched on the folder name too)."""
    p = Path(path).resolve()
    return _inside(p, SEALED_DIR) or any(a.name == "sealed" and a.parent.name == "data" for a in p.parents)


def is_forward_path(path):
    p = Path(path).resolve()
    return _inside(p, FORWARD_DIR) or any(a.name == "forward" and a.parent.name == "data" for a in p.parents)


def refuse_sealed(path):
    if is_sealed_path(path):
        raise HoldoutError(f"{path} is the sealed holdout: only {SEALED_READER} (owner-armed) reads it")


def split_rows(lines):
    """Split CSV lines (header first) into (kept, moved) by the date text of each row.

    A row dated after TUNING_END moves. Rows are compared as text (ISO dates sort as text) and are never
    parsed into prices. The header stays in `kept`; `moved` holds the moved data lines as they were."""
    if not lines:
        return [], []
    head, kept, moved = lines[0], [lines[0]], []
    if not head.lower().startswith("date,"):
        raise HoldoutError("a bar CSV starts with a date column")
    cut = TUNING_END.isoformat()
    for line in lines[1:]:
        if not line.strip():
            continue
        d = line.split(",", 1)[0].strip()
        if len(d) != 10 or d[4] != "-" or d[7] != "-":
            raise HoldoutError(f"not an ISO date: {d!r}")
        (moved if d > cut else kept).append(line)
    return kept, moved


def append_sealed(sealed_path, source, moved):
    """Append `moved` rows as `<source>,<row>` to `sealed_path`, skipping any line already in it.

    Returns the rows written. A row is the same row when its whole sealed line matches, so sealing a file
    twice, or again after a failure between the two writes of `seal_file`, leaves each sealed row once.
    The sealed file is only read to compare lines, and only the path given is touched."""
    sealed_path = Path(sealed_path)
    sealed_path.parent.mkdir(parents=True, exist_ok=True)
    new = not sealed_path.exists() or sealed_path.stat().st_size == 0
    have = set()
    open_line = False
    if not new:
        with open(sealed_path, encoding="utf-8", newline="") as f:
            text = f.read()
        have = set(text.splitlines())
        open_line = not text.endswith("\n")
    fresh = []
    for line in moved:
        row = f"{source},{line}"
        if row not in have:
            have.add(row)
            fresh.append(row)
    if new or fresh:
        with open(sealed_path, "a", encoding="utf-8", newline="") as f:
            if new:
                f.write(SEALED_HEADER + "\n")
            elif open_line:
                f.write("\n")
            for row in fresh:
                f.write(row + "\n")
    return len(fresh)


def seal_file(csv_path, sealed_path=SEALED_FILE, source=None):
    """Move the rows of `csv_path` dated after TUNING_END into `sealed_path`. Returns rows moved.

    Each moved row is written as `<source>,<row>` under SEALED_HEADER, appended unless already there, so one
    sealed file holds every series once. The tuning CSV is then rewritten with the rows it keeps, through a
    temporary file and a rename, so a failure leaves it whole and a re-run finishes the move."""
    csv_path, sealed_path = Path(csv_path), Path(sealed_path)
    with open(csv_path, encoding="utf-8", newline="") as f:
        lines = f.read().splitlines()
    kept, moved = split_rows(lines)
    if not moved:
        return 0
    source = source or csv_path.as_posix()
    append_sealed(sealed_path, source, moved)
    tmp = csv_path.with_name(csv_path.name + ".tmp")
    try:
        with open(tmp, "w", encoding="utf-8", newline="") as f:      # "\n" line endings, as committed
            f.write("\n".join(kept) + "\n")
        os.replace(tmp, csv_path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return len(moved)


# ---- "used once" guard (chunk 24.17, A33) -------------------------------------------------------------------
# Pure: it touches only the record file it is given, never the sealed file. Nothing calls it yet; the owner
# arms the reader, and the reader would call `use_once` before it opens the sealed file (ADR-0039).

def first_use(record_path=USED_FILE):
    """The record of the first use as a dict, or None when the holdout has not been used.

    Anything at the path that cannot be read as a record (a dangling link, a directory, bytes that are not
    UTF-8 JSON, an OS error) counts as a use that cannot be named: it raises, never None."""
    if not os.path.lexists(record_path):
        return None
    try:
        rec = json.loads(Path(record_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):                  # UnicodeDecodeError is a ValueError
        rec = None
    if not isinstance(rec, dict):
        raise HoldoutError(f"{record_path} exists but is not a readable record: the holdout counts as used")
    return rec


def use_once(record_path=USED_FILE, *, by, when, note=""):
    """Write the record of the first use and return it; refuse a second use, naming the first.

    The record is created exclusively (`x`), so two callers cannot both win. `by` and `when` are required
    non-empty text (who opened it, an ISO time the caller reads from its own clock)."""
    if not (isinstance(by, str) and by.strip() and isinstance(when, str) and when.strip()):
        raise HoldoutError("a use of the holdout records who and when, as non-empty text")
    record_path = Path(record_path)
    rec = {"by": by, "when": when, "note": str(note)}
    record_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(record_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    except FileExistsError:
        first = first_use(record_path)
        if first is None:
            raise HoldoutError(f"{record_path} exists but is not a readable record: the holdout counts as used") from None
        raise HoldoutError(f"the holdout was already used once: by {first.get('by')} at {first.get('when')} "
                           f"({first.get('note') or 'no note'}); it is used once, never twice") from None
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
        f.write(json.dumps(rec, sort_keys=True) + "\n")
    return rec


# ---- result files (chunk 18.6, acceptance A6) ---------------------------------------------------------------

EXPOSED_RESULTS = ("0001-buyhold.json", "0002-trend.json")    # ran to 2026-12-02 before the seal; noted in
                                                              # docs/experiments/0001-* and 0002-* (ADR-0039)
END_KEYS = ("end", "last_date", "tuning_end", "end_date")
START_KEYS = ("start", "first_date", "window_start", "start_date")


def _iso(x):
    if isinstance(x, str) and len(x) >= 10:
        try:
            return date.fromisoformat(x[:10])
        except ValueError:
            return None
    return None


def _vals(v):
    if isinstance(v, dict):
        return list(v.values())
    return [v]


def _list_dates(item):
    """The date an item of a list carries: an ISO date string, a `[date, value]` pair, or an object with `date`."""
    if isinstance(item, (list, tuple)) and item:
        item = item[0]
    elif isinstance(item, dict):
        item = item.get("date")
    d = _iso(item)
    return [d] if d else []


def holdout_hits(obj):
    """Why a result file (parsed JSON) touches the holdout: a list of short reasons, empty when it does not.

    A file touches it when an end date it records (`end`, `last_date`, `tuning_end`, `end_date`, or the last
    item of a `window` list) or a start date it records (`start`, `first_date`, `window_start`, `start_date`,
    or the first item of a `window` list) falls in 2024-12-03..2026-12-02, when one object records a start
    and an end whose span overlaps those dates, or when a date inside them is held in a list (as a date, a
    `[date, value]` pair or an object with `date`: a curve, a return list) or as a key of a date-keyed
    mapping. A record that starts after 2026-12-02 (forward) is not flagged. Any key, at any depth (A32)."""
    hits = []

    def walk(o, where):
        if isinstance(o, dict):
            ends = [d for k in END_KEYS if k in o for d in map(_iso, _vals(o[k])) if d]
            w = o.get("window")
            if isinstance(w, list) and w:
                ends += [d for d in [_iso(w[-1])] if d]
                starts = [d for d in [_iso(w[0])] if d]
            else:
                starts = []
            starts += [d for k in START_KEYS if k in o for d in map(_iso, _vals(o[k])) if d]
            for d in ends:
                if in_holdout(d):
                    hits.append(f"{where or '/'}: ends {d}")
            for d in starts:
                if in_holdout(d):
                    hits.append(f"{where or '/'}: starts {d}")
            for k, v in o.items():                     # a date held as the key of a date-keyed mapping
                d = _iso(k)
                if d and in_holdout(d):
                    hits.append(f"{where}/{k}: dated {d}")
            if starts and ends and min(starts) < HOLDOUT_START and max(ends) > HOLDOUT_END:
                hits.append(f"{where or '/'}: spans {min(starts)}..{max(ends)}")
            for k, v in o.items():
                walk(v, f"{where}/{k}")
        elif isinstance(o, list):
            for i, v in enumerate(o):
                for d in _list_dates(v):               # a curve or return list holding a date
                    if in_holdout(d):
                        hits.append(f"{where}[{i}]: dated {d}")
                walk(v, f"{where}[{i}]")

    walk(obj, "")
    return hits
