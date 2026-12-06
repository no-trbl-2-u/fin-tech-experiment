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


def seal_file(csv_path, sealed_path=SEALED_FILE, source=None):
    """Move the rows of `csv_path` dated after TUNING_END into `sealed_path`. Returns rows moved.

    Each moved row is written as `<source>,<row>` under SEALED_HEADER, appended, so one sealed file holds
    every series. The tuning CSV is rewritten with the rows it keeps. Nothing is printed."""
    csv_path, sealed_path = Path(csv_path), Path(sealed_path)
    with open(csv_path, encoding="utf-8", newline="") as f:
        lines = f.read().splitlines()
    kept, moved = split_rows(lines)
    if not moved:
        return 0
    source = source or csv_path.as_posix()
    sealed_path.parent.mkdir(parents=True, exist_ok=True)
    new = not sealed_path.exists() or sealed_path.stat().st_size == 0
    with open(sealed_path, "a", encoding="utf-8", newline="") as f:
        if new:
            f.write(SEALED_HEADER + "\n")
        for line in moved:
            f.write(f"{source},{line}\n")
    with open(csv_path, "w", encoding="utf-8", newline="") as f:      # "\n" line endings, as committed
        f.write("\n".join(kept) + "\n")
    return len(moved)

