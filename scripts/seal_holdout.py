"""Move every bar dated after 2024-12-02 out of the tuning CSVs into the one sealed file (ADR-0039).

  python3 scripts/seal_holdout.py                      # data/verified/*.csv and data/long/*.csv
  python3 scripts/seal_holdout.py --rev e292feb        # rebuild the sealed file from a git revision

Rows are moved by the date text alone: no price is parsed and nothing is scored. The sealed file is
`data/sealed/holdout.csv` (ignored by git, kept on the owner's PC), one row per moved bar, its first column
the file it came from. Only the owner-armed holdout script (`scripts/run_holdout.py`, not written yet)
reads it. Each tuning CSV keeps its rows to 2024-12-02, and its meta JSON gains `holdout_split` (fields
added, none renamed). Prints counts only.

With --rev, the tuning CSVs are left alone: the rows dated after 2024-12-02 in each file as it was at that
revision are appended to the sealed file. Use it once, in the owner's checkout, after the split has merged
(the sealed file of the checkout that made the split is not in git).
Contract: docs/specs/data-clock-gate.md, "Sealed holdout".
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import holdout  # noqa: E402

DEFAULT_GLOBS = ("data/verified/*.csv", "data/long/*.csv")


def _meta(csv_path):
    p = Path(str(csv_path)[:-4] + ".meta.json")
    return p if p.exists() else None


def seal(paths, sealed, root=ROOT):
    total = 0
    for p in paths:
        rel = Path(p).resolve().relative_to(Path(root).resolve()).as_posix()
        n = holdout.seal_file(p, sealed, source=rel)
        total += n
        print(f"{rel}: {n} rows sealed")
        mp = _meta(p)
        if n and mp:
            meta = json.loads(mp.read_text(encoding="utf-8"))
            kept = Path(p).read_text(encoding="utf-8").splitlines()
            meta["holdout_split"] = {
                "adr": "ADR-0039", "rows_sealed": n, "sealed_file": "data/sealed/holdout.csv",
                "last_date_kept": kept[-1].split(",", 1)[0] if len(kept) > 1 else None,
                "rows_kept": len(kept) - 1,
                "note": "rows dated after 2024-12-02 moved to the sealed file; first_date, last_date and "
                        "row_count above describe the fetch, not this file"}
            raw = mp.read_text(encoding="utf-8")
            indent = 2 if "\n  \"" in raw else None
            with open(mp, "w", encoding="utf-8", newline="") as f:     # "\n" endings, as committed
                f.write(json.dumps(meta, indent=indent, ensure_ascii=False) + "\n")
    return total


def seal_from_rev(rev, rels, sealed, root=ROOT):
    total = 0
    for rel in rels:
        text = subprocess.run(["git", "show", f"{rev}:{rel}"], cwd=root, capture_output=True, text=True,
                              check=True).stdout
        _, moved = holdout.split_rows(text.splitlines())
        if moved:
            Path(sealed).parent.mkdir(parents=True, exist_ok=True)
            new = not Path(sealed).exists() or Path(sealed).stat().st_size == 0
            with open(sealed, "a", encoding="utf-8", newline="") as f:
                if new:
                    f.write(holdout.SEALED_HEADER + "\n")
                for line in moved:
                    f.write(f"{rel},{line}\n")
        total += len(moved)
        print(f"{rel}@{rev}: {len(moved)} rows sealed")
    return total


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("files", nargs="*", help="tuning CSVs (default: data/verified/*.csv data/long/*.csv)")
    ap.add_argument("--sealed", default=str(holdout.SEALED_FILE))
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--rev", help="read the files as they were at this git revision; leave them alone")
    a = ap.parse_args(argv)
    root = Path(a.root)
    if a.rev:
        rels = a.files or sorted(p.relative_to(root).as_posix() for g in DEFAULT_GLOBS for p in root.glob(g))
        n = seal_from_rev(a.rev, rels, a.sealed, root)
    else:
        files = [Path(f) for f in a.files] or sorted(p for g in DEFAULT_GLOBS for p in root.glob(g))
        n = seal(files, a.sealed, root)
    print(f"{n} rows in {a.sealed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
