"""Count the finding rows of analysis-engine-audit-2026-12-08.md by tier and by group.

A row is a line of a table whose header starts "| Id | Tier |". Run from the repo root:
    python3 docs/experiments/analysis-engine-audit-2026-12-08/proofs/count_rows.py
"""
import collections
import pathlib
import re

DOC = pathlib.Path(__file__).resolve().parents[1].with_suffix(".md")


def group(rid):
    head = rid.split("-")[0]
    if re.fullmatch(r"S\d", head):
        return "S"
    if re.fullmatch(r"P\d", head):
        return "P"
    if re.fullmatch(r"U\d", head):
        return "U"
    return head  # SIM, SIM2, CR, PL, X, MU, BD


rows = []
in_table = False
for line in DOC.read_text(encoding="utf-8").splitlines():
    if line.startswith("| Id | Tier |"):
        in_table = True
        continue
    if in_table and line.startswith("|---"):
        continue
    if in_table and line.startswith("| "):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        rows.append((cells[0], int(cells[1])))
        continue
    in_table = False

ids = [r for r, _ in rows]
dupes = [i for i, n in collections.Counter(ids).items() if n > 1]
by_tier = collections.Counter(t for _, t in rows)
by_group = collections.defaultdict(collections.Counter)
for rid, t in rows:
    by_group[group(rid)][t] += 1

print("rows", len(rows), "duplicate ids", dupes)
print("by tier", dict(sorted(by_tier.items())))
for g in ("S", "P", "SIM", "CR", "PL", "X", "MU", "SIM2", "U", "BD"):
    c = by_group.get(g, collections.Counter())
    print(g, sum(c.values()), dict(sorted(c.items())))
