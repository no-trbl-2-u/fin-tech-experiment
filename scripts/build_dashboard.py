"""Build a check-in dashboard from registered grid results, always from the same template.

  python3 scripts/build_dashboard.py --checkin 2 --date 2026-12-04 \\
      0006:docs/checkins/2026-12-04d-grid.yaml 0008:docs/checkins/2026-12-04e-grid.yaml ...

Writes docs/checkins/<date>-checkin<N>-dashboard.html and <date>-checkin<N>-curves.json.
- Rows come from results/grid-<EXP>.json (every cost multiplier).
- Weekly curves are a reproduction of each cost-1x combination, checked against the stored
  result (scripts/export_curves.py); this adds no tuning attempts.
- Layout comes only from docs/checkins/template/dashboard.html. The headline is derived from
  the data by fixed rules (headline()), unless --headline is given.
Same inputs give the same files.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from export_curves import CurveMismatch, export  # noqa: E402

TEMPLATE = ROOT / "docs" / "checkins" / "template" / "dashboard.html"
SLOTS = ("__TITLE__", "__HEADLINE__", "__LEAD__", "__FOOTER__", "__DATA__")


def rows_for(exp, results_dir):
    r = json.loads((Path(results_dir) / f"grid-{exp}.json").read_text())
    out = []
    for x in r["results"]:
        c, m = x["combo"], x["metrics"]
        st, n = c["strategy"], c.get("months") or c.get("weeks")
        s = "bh" if st == "buyhold" else (f"w{n}" if st == "trend_weekly" else f"m{n}")
        mc = x.get("montecarlo")
        out.append({"sym": c["symbol"].replace("/USD", ""), "s": s, "out": c.get("out", "cash"),
                    "cm": c.get("cost_multiplier", 1), "exp": exp,
                    "ret": round(m["total_return"], 5), "cagr": round(m["cagr"], 5),
                    "dd": round(m["max_drawdown"], 5), "ddr": round(m["dd_ratio"], 4),
                    "se": m["start_equity"], "ee": round(m["end_equity"], 2), "rp": round(m["realised_pnl"], 2),
                    "tr": m["trades"], "ref": m["refusals"], "bret": round(m["benchmark_total_return"], 5),
                    "bdd": round(m["benchmark_max_drawdown"], 5), "start": m["start"], "end": m["end"],
                    "mc": None if not mc else round(mc["gate_pass_rate"], 3)})
    return out


def label(r):
    sig = "buy and hold" if r["s"] == "bh" else ("the " + ("monthly " if r["s"][0] == "m" else "weekly ")
                                                 + r["s"][1:] + " rule")
    tail = f", {r['out']} when out" if r["out"] != "cash" else ""
    return f"{r['sym']} with {sig}{tail}"


def passes(r):
    return r["ret"] >= r["bret"] and r["ddr"] <= 0.75


def after_tax(r, rate):
    return (r["ee"] - rate * max(0.0, r["rp"])) / r["se"] - 1


def headline(rows, rate):
    """Fixed rules, cost 1x rows only. Returns (headline, selected row)."""
    one = [r for r in rows if r["cm"] == 1]
    gate = sorted([r for r in one if passes(r)], key=lambda r: -r["ret"])
    taxed = [r for r in gate if after_tax(r, rate) >= r["bret"]]
    if taxed:
        n = len(taxed)
        return (f"{n} setting{'s' if n > 1 else ''} beat SPY after tax. Best: {label(taxed[0])}.", taxed[0])
    if gate:
        n = len(gate)
        lead = "One setting" if n == 1 else f"{n} settings"
        return (f"{lead} beat SPY before tax: {label(gate[0])}. After tax it loses to SPY."
                if n == 1 else f"{lead} beat SPY before tax; none after tax. Best: {label(gate[0])}.", gate[0])
    trend = [r for r in one if not (r["sym"] == "SPY" and r["s"] == "bh")]
    best = max(trend, key=lambda r: (r["ret"] - r["bret"], -r["ddr"]))
    gap = round((best["ret"] - best["bret"]) * 100)
    return (f"No setting beat SPY yet. Closest: {label(best)} ({gap:+d} points).", best)


def statuses(exps, experiments_dir):
    out = {}
    for e in exps:
        f = next(Path(experiments_dir).glob(f"{e}-*.md"), None)
        m = re.search(r"^- status:\s*(\w+)", f.read_text(), re.M) if f else None
        out[e] = m.group(1) if m else "unknown"
    return out


def build(checkin, date, runs, out_dir, results_dir, experiments_dir, headline_text=None, tax=0.24):
    rows = [r for exp, _ in runs for r in rows_for(exp, results_dir)]
    if not rows:
        raise ValueError("no rows")
    auto, sel = headline(rows, tax)
    st = statuses([e for e, _ in runs], experiments_dir)
    years = (min(r["start"] for r in rows)[:4], max(r["end"] for r in rows)[:4])
    groups = {}
    for e, s in st.items():
        groups.setdefault(s, []).append(e)
    runs_txt = "; ".join(f"{s.capitalize()} runs {', '.join(es)}" for s, es in sorted(groups.items()))
    stem = f"{date}-checkin{checkin}"
    curves_name = f"{stem}-curves.json"
    data = {"rows": rows, "tax": tax, "curves": curves_name,
            "sel": {"sym": sel["sym"], "s": sel["s"], "out": sel["out"]}}
    fill = {"__TITLE__": f"Check-in {checkin} Simulator",
            "__HEADLINE__": headline_text or auto,
            "__LEAD__": f"Tuning years {years[0]}–{years[1]} only. Newest 2 years still hidden.",
            "__FOOTER__": f"{runs_txt}. Costs: spread measured, slippage assumed. "
                          f"Sources: results/grid-*.json, docs/experiments/.",
            "__DATA__": json.dumps(data, separators=(",", ":"))}
    html = TEMPLATE.read_text()
    for k in SLOTS:
        if html.count(k) != 1:
            raise ValueError(f"template must contain {k} exactly once")
        v = fill[k] if k == "__DATA__" else (fill[k].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
        html = html.replace(k, v)
    curves = export(runs)
    out_dir = Path(out_dir)
    (out_dir / f"{stem}-dashboard.html").write_text(html)
    (out_dir / curves_name).write_text(json.dumps(curves, separators=(",", ":")))
    return out_dir / f"{stem}-dashboard.html", out_dir / curves_name, fill["__HEADLINE__"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--checkin", type=int, required=True)
    ap.add_argument("--date", required=True, help="YYYY-MM-DD of the check-in")
    ap.add_argument("--headline", help="override the rule-based headline")
    ap.add_argument("--out-dir", default=str(ROOT / "docs" / "checkins"))
    ap.add_argument("--results-dir", default=str(ROOT / "results"))
    ap.add_argument("--experiments-dir", default=str(ROOT / "docs" / "experiments"))
    ap.add_argument("runs", nargs="+", help="EXP:SPEC pairs (registered grids)")
    a = ap.parse_args(argv)
    try:
        page, curves, head = build(a.checkin, a.date, [tuple(x.split(":", 1)) for x in a.runs], a.out_dir,
                                   a.results_dir, a.experiments_dir, a.headline)
    except (CurveMismatch, ValueError, FileNotFoundError) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 1
    print(f"wrote {page}\nwrote {curves}\nheadline: {head}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
