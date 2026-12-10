"""Reads the three per-recipe JSON files of the 21.4 run (grw.json, block_shuffle.json, grw_ar1.json), merges them
and prints the tables of the analysis (docs/experiments/analysis-paired-test-2026-12-10.md) as markdown.
Usage: python make_tables.py [dir] > tables.md
The three files are one run of scripts/paired_measure.py split by recipe (a path's seed depends on the recipe and the
path only, so the split changes no number); this file only formats."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import paired_measure as pm  # noqa: E402

D = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent
SIZE_KEYS = ("horizon", "m", "alpha", "walks", "crossed", "share", "tolerance", "within", "seed")
FILES = ["grw.json", "block_shuffle.json", "grw_ar1.json"]
docs = {f: json.loads((D / f).read_text()) for f in FILES if (D / f).exists()}
cells = [c for d in docs.values() for c in d["cells"]]
base = docs["grw.json"]
K = base["K"]
H = base["horizons"]
RECIPES = [r for r in ("grw", "block_shuffle", "grw_ar1") if any(c["recipe"] == r for c in cells)]
NAMES = [b["bar"] for b in cells[0]["bars"]]


def fmt(x):
    return "n/a" if x is None else f"{x:.3f}"


def rate(r):
    lo, hi = r["wilson95"]
    return f"{r['rate']:.3f} ({lo:.3f}-{hi:.3f})"


def find(recipe, h, kind, v):
    for c in cells:
        if c["recipe"] == recipe and c["horizon"] == h and c["kind"] == kind and \
                (c["edge_ann"] if kind in ("noedge", "edge") else c["sharpe_lead"]) == v:
            return c
    return None


def bar(c, name):
    return next((b for b in c["bars"] if b["bar"] == name), None)


def table_rate(title, recipe, kind, v, key="any_change"):
    out = [f"**{title}**", "", "| bar | " + " | ".join(f"H={h}" for h in H) + " |", "|---|" + "---|" * len(H)]
    for nm in NAMES:
        row = []
        for h in H:
            c = find(recipe, h, kind, v)
            b = bar(c, nm) if c else None
            row.append(rate(b[key]) if b and key in b else "n/a")
        out.append(f"| {nm} | " + " | ".join(row) + " |")
    n = {h: (find(recipe, h, kind, v) or {}).get("paths") for h in H}
    out += ["", f"Paths a cell: {n[H[0]]}.", ""]
    return out


def main():
    o = []
    o += ["## Tables", ""]
    o += ["### False-pass rate on no-edge data (share of paths with any change by H)", ""]
    for r in RECIPES:
        o += table_rate(f"{r}, no edge", r, "noedge", 0.0)
    o += ["### Power on known-edge data (share of paths on which the edge challenger is adopted at some change by H)", ""]
    for r in [x for x in RECIPES if x != "grw_ar1"]:
        for e in base["edges"]:
            o += table_rate(f"{r}, edge {e:.0%} a year", r, "edge", e, "power")
    o += ["### Lead sweep: power by yearly Sharpe lead", ""]
    for r in [x for x in RECIPES if x != "grw_ar1"]:
        for h in H:
            leads = base["leads"]
            o += [f"**{r}, H={h}**", "", "| bar | " + " | ".join(f"{l}" for l in leads) + " |", "|---|" + "---|" * len(leads)]
            for nm in NAMES:
                row = []
                for l in leads:
                    c = find(r, h, "lead", l)
                    b = bar(c, nm) if c else None
                    row.append(rate(b["power"]) if b else "n/a")
                o.append(f"| {nm} | " + " | ".join(row) + " |")
            o += ["", f"Paths a cell: {(find(r, h, 'lead', leads[0]) or {}).get('paths')}.", ""]
    o += ["### Smallest yearly Sharpe lead with 80% power, beside the one-look floor", "",
          "| recipe | H | bar | smallest lead | one-look floor |", "|---|---|---|---|---|"]
    for d in docs.values():
        for s in d["sweep"]:
            f = s.get("one_look_floor")
            o.append(f"| {s['recipe']} | {s['horizon']} | {s['bar']} | {s['smallest_lead_80_text']} | "
                     f"{'-' if not f else format(f['floor_ann'], '.3f')} |")
    o += ["", "### Where spec 21's edges fall (count of readings below the smallest lead)", ""]
    for d in docs.values():
        o += [d["edge_reach_note"], ""]
    o += ["### Worse rule (0.2 Sharpe below its no-edge self) against a clone", "",
          "| recipe | H | bar | worse | clone | ratio |", "|---|---|---|---|---|---|"]
    for d in docs.values():
        for w in d["worse_rule"]:
            o.append(f"| {w['recipe']} | {w['horizon']} | {w['bar']} | {fmt(w['worse_rate'])} | {fmt(w['clone_rate'])} | {fmt(w['ratio'])} |")
    o += ["", "### Boundary size check (Gaussian walks)", "",
          "| H | m | alpha | walks | crossed | share | tolerance | within | seed |", "|---|---|---|---|---|---|---|---|---|"]
    for s in base["size_check"]:
        o.append("| " + " | ".join(str(s.get(k)) for k in SIZE_KEYS) + " |")
    o.append("")
    rates = {pm.MEMMEL: {}, pm.SCALED: {}}
    rec = [r for r in RECIPES if r != "grw_ar1"]
    for c in cells:
        if c["kind"] == "noedge" and c["recipe"] in rec:
            by = {x["bar"]: x["any_change"]["rate"] for x in c["bars"]}
            rates[pm.MEMMEL][(c["recipe"], c["horizon"])] = by[f"paired_m{K}_corr"]
            rates[pm.SCALED][(c["recipe"], c["horizon"])] = by[f"scaled_m{K}_corr"]
    keys = [(r, h) for r in rec for h in H]
    o += [f"### The absolute check (m = K = {K}, corrected, d = 0, point estimate at most {pm.MAX_NOEDGE_RATE})", "",
          "| statistic | " + " | ".join(f"{r}/{h}" for r, h in keys) + " | passes |", "|---|" + "---|" * (len(keys) + 1)]
    for nm in (pm.MEMMEL, pm.SCALED):
        ok = all(rates[nm].get(k) is not None and rates[nm][k] <= pm.MAX_NOEDGE_RATE for k in keys)
        o.append(f"| {nm} | " + " | ".join(fmt(rates[nm].get(k)) for k in keys) + f" | {ok} |")
    o += ["", f"Picked default: **{pm.pick_default(rates, cells=keys)}**", ""]
    o += ["### Autocorrelations (lags 1 to 21)", ""]
    t = (base["autocorrelation"] or {}).get("tuning")
    o += [f"Tuning window: `{json.dumps(t)[:1500]}`", ""]
    for d in docs.values():
        a = d.get("autocorrelation")
        if a:
            for x in a["differences"]:
                o += [f"Rule differences, {x['recipe']} ({x['paths']} paths, {x['series']} series, band "
                      f"{1.96 / (x['n_returns'] ** 0.5):.3f}): median lag 1-21: " +
                      ", ".join(f"{v:.3f}" for v in x["median"]), ""]
    o += ["### Bootstrap check (m = K, d = 0, looks every 20 sessions)", "",
          "| recipe | H | paths | " + " | ".join(["bootstrap", "bootstrap_corr", f"paired_m{K}_looks", f"paired_m{K}_looks_corr"]) +
          " | block length (n, min, median, max) |", "|---|---|---|---|---|---|---|---|"]
    for d in docs.values():
        bc = d.get("bootstrap_check")
        if not bc:
            continue
        for c in bc["cells"]:
            bl = c["block_length"]
            o.append(f"| {c['recipe']} | {c['horizon']} | {c['paths']} | " +
                     " | ".join(rate(b["any_change"]) for b in c["bars"]) +
                     f" | {bl['n']}, {bl['min']}, {bl['median']}, {bl['max']} |")
    print("\n".join(o))


main()
