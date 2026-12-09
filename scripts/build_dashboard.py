"""Build a check-in dashboard from registered grid results, always from the same template.

  python3 scripts/build_dashboard.py --checkin 2 --date 2026-12-04 \\
      0006:docs/checkins/2026-12-04d-grid.yaml 0008:docs/checkins/2026-12-04e-grid.yaml ...

Writes docs/checkins/<date>-checkin<N>-dashboard.html and <date>-checkin<N>-curves.json, and the same page
with the curves inside it at docs/dashboard/index.html (--static-out, --no-static), which opens from disk.
Contract: docs/specs/dashboard.md.
- Rows come from results/grid-<EXP>.json (every cost multiplier).
- Weekly curves are a reproduction of each cost-1x combination, checked against the stored
  result (scripts/export_curves.py); this adds no tuning attempts. With --curves-from FILE the curves come
  from a stored curves file instead: no grid is re-run, no bar file is read, and a run may be EXP alone.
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
from engine.holdout import TUNING_END  # noqa: E402
from engine.metrics import after_tax_return  # noqa: E402
from export_curves import CurveMismatch, export  # noqa: E402

TEMPLATE = ROOT / "docs" / "checkins" / "template" / "dashboard.html"
STATIC_OUT = ROOT / "docs" / "dashboard" / "index.html"
SLOTS = ("__TITLE__", "__HEADLINE__", "__LEAD__", "__FOOTER__", "__DATA__")


_PLAIN = {"symbol", "strategy", "months", "weeks", "out", "cost_multiplier", "regimes"}


def _norm(v):
    """Integral floats as ints, so the text is the same in Python and in the page's JavaScript."""
    if isinstance(v, float) and v == int(v):
        return int(v)
    if isinstance(v, list):
        return [_norm(x) for x in v]
    return v


def canon(combo):
    """The row's key (D75): the whole combination without cost_multiplier, keys sorted, no spaces."""
    return json.dumps({k: _norm(v) for k, v in combo.items() if k != "cost_multiplier"}, sort_keys=True,
                      separators=(",", ":"), ensure_ascii=False)


def _num(v):
    v = _norm(v)
    return str(v)


def _dial(k, v):
    """A dial other than symbol, rule length and out: (code, short text, long text)."""
    if k == "vol_target":
        return f"vt{_num(v)}", f"vol target {_num(round(v * 100, 6))}%", f"vol target {_num(round(v * 100, 6))}%"
    name = k.replace("vol_", "vol ").replace("_pct", "").replace("_", " ")
    pct = "%" if k.endswith("_pct") else ""
    return f"{k}={_num(v)}", f"{name} {_num(v)}{pct}", f"{name} {_num(v)}{pct}"


def signal(c):
    """(code, short, long, long label) of a combination's rule and dials, symbol and out apart. The code is the
    old one (bh, m6, w26) for a plain rule and carries every other dial after `~`, so it tells rows apart."""
    st = c["strategy"]
    n = c.get("months") or c.get("weeks")
    if st == "buyhold":
        code, sh, ln, ll = "bh", "Hold", "hold", "buy and hold"
    elif st == "trend_weekly":
        code, sh, ln, ll = f"w{n}", f"Wk {n}", f"weekly {n}", f"the weekly {n} rule"
    elif st == "tsmom":
        code, sh, ln, ll = f"t{n}", f"TS {n}", f"tsmom {n}", f"the {n}-month tsmom rule"
    elif st == "regime":
        tags = " + ".join(", ".join(s) if isinstance(s, list) else s for s in c.get("regimes", []))
        code = "r" + "+".join("/".join(s) if isinstance(s, list) else s for s in c.get("regimes", []))
        sh, ln, ll = f"Regime {tags}", f"regime {tags}", f"the regime rule ({tags})"
    else:
        code, sh, ln, ll = f"m{n}", f"Mo {n}", f"monthly {n}", f"the monthly {n} rule"
    extra = [_dial(k, c[k]) for k in sorted(c) if k not in _PLAIN]
    if extra:
        code += "~" + "~".join(e[0] for e in extra)
        sh += " " + " ".join(e[1] for e in extra)
        ln += ", " + ", ".join(e[2] for e in extra)
        ll += ", " + ", ".join(e[2] for e in extra)
    return code, sh, ln, ll


def rows_for(exp, results_dir):
    r = json.loads((Path(results_dir) / f"grid-{exp}.json").read_text(encoding="utf-8"))
    out = []
    for x in r["results"]:
        c, m = x["combo"], x["metrics"]
        s, sl, ln, ll = signal(c)
        mc = x.get("montecarlo")
        out.append({"sym": c["symbol"].replace("/USD", ""), "s": s, "out": c.get("out", "cash"),
                    "cm": c.get("cost_multiplier", 1), "exp": exp,
                    "k": canon(c), "sl": sl, "ln": ln, "ll": ll, "gp": m.get("gate_pass"),
                    "ret": round(m["total_return"], 5), "cagr": round(m["cagr"], 5),
                    "dd": round(m["max_drawdown"], 5), "ddr": None if m["dd_ratio"] is None else round(m["dd_ratio"], 4),
                    "se": m["start_equity"], "ee": round(m["end_equity"], 2),
                    "rp": round(m["realised_pnl"] + (m.get("cash_interest") or 0.0), 2),
                    "tr": m["trades"], "ref": m["refusals"], "bret": round(m["benchmark_total_return"], 5),
                    "bdd": round(m["benchmark_max_drawdown"], 5), "start": m["start"], "end": m["end"],
                    "mc": None if not mc else round(mc["gate_pass_rate"], 3)})
        lb = x.get("loss_basket")
        if lb:                                     # ADR-0035 (18.3): a result file from before it has none
            out[-1].update(loss_row(lb))
        if m.get("cvar_ratio") is not None or "cvar_ok" in m:     # ADR-0035 limb (18.4): newer grids only
            out[-1]["cvr"] = None if m.get("cvar_ratio") is None else round(m["cvar_ratio"], 4)
    return out


def collapse(rows):
    """One row per setting and cost across runs (the page's own rule): the last run wins, in the first one's place."""
    seen = {}
    for r in rows:
        seen[(r["k"], r["cm"])] = r
    return list(seen.values())


def _r(v, n=5):
    return None if v is None else round(v, n)


def loss_row(lb):
    """The loss basket of one result as the page's short keys: cv/bcv CVaR95 of the rule and SPY, cvi its
    interval, c21 rolling-21d CVaR95, ul Ulcer, w21 worst 21 days, tuw longest time under water (sessions),
    cal Calmar, lr the mean rank over the six (1 = best)."""
    s, b, ci = lb["strategy"], lb["benchmark"], lb["intervals"]["strategy"]
    return {"cv": _r(s["cvar95"]), "bcv": _r(b["cvar95"]),
            "cvi": None if not ci.get("cvar95") else [_r(v) for v in ci["cvar95"]],
            "c21": _r(s["cvar95_21d"]), "ul": _r(s["ulcer"]), "w21": _r(s["worst_21d"]),
            "tuw": s["time_under_water"], "cal": _r(s["calmar"], 3), "lr": _r(lb.get("rank"), 2)}


def label(r):
    sig = r.get("ll") or ("buy and hold" if r["s"] == "bh" else ("the " + ("monthly " if r["s"][0] == "m" else "weekly ")
                                                                 + r["s"][1:] + " rule"))
    tail = f", {r['out']} when out" if r["out"] != "cash" else ""
    return f"{r['sym']} with {sig}{tail}"


def passes(r):
    """The gate on one row: the grid's own verdict (`gp`, the stored gate_pass, D76) when the result has one, so a
    ratio the page rounds cannot flip it. A row without it is read under the formula: a row from a grid since
    18.4 carries `cvr` and needs CVaR95 <= 0.75x SPY's too (ADR-0035; None there fails); an older row has no
    `cvr` and is read under the gate it ran with."""
    if r.get("gp") is not None:
        return bool(r["gp"])
    if "cvr" in r and (r["cvr"] is None or r["cvr"] > 0.75):
        return False
    return r["ddr"] is not None and r["ret"] >= r["bret"] and r["ddr"] <= 0.75


def after_tax(r, rate):
    """The grid's own figure (D77): engine.metrics.after_tax_return on the row's taxable profit, which is
    realised profit plus cash interest, as engine.grid computes `after_tax_total_return`. Reported only (ADR-0025).
    The page's `atax` is the same formula on the same `rp`."""
    return after_tax_return(r["se"], r["ee"], r["rp"], rate)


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
    best = max(trend, key=lambda r: (r["ret"] - r["bret"], -(float("inf") if r["ddr"] is None else r["ddr"])))
    gap = round((best["ret"] - best["bret"]) * 100)
    return (f"No setting beat SPY yet. Closest: {label(best)} ({gap:+d} points).", best)


def statuses(exps, experiments_dir):
    out = {}
    for e in exps:
        f = next(Path(experiments_dir).glob(f"{e}-*.md"), None)
        m = re.search(r"^[ \t]*[-*][ \t]+[*_]*status[*_]*[ \t]*:[ \t*_`]*(\w+)", f.read_text(encoding="utf-8"),
                      re.M | re.I) if f else None
        out[e] = m.group(1).lower() if m else "unknown"
    return out


def script_json(obj):
    """JSON that is safe inside a <script> block: `<`, `>` and `&` are written as their six-character JSON
    escapes, so no text in the data can end the script or open a comment. They read back as the same characters
    in JavaScript and in JSON. Non-ASCII is already escaped by json.dumps."""
    s = json.dumps(obj, separators=(",", ":"))
    for ch in "<>&":
        s = s.replace(ch, "\\u%04x" % ord(ch))
    return s


def parse_runs(args, need_spec=True):
    """["EXP:SPEC", ...] -> [(exp, spec)]. `EXP` alone gives (exp,) and is allowed only when no grid is re-run."""
    runs = [tuple(x.split(":", 1)) for x in args]
    for r in runs:
        if not r[0] or (need_spec and (len(r) < 2 or not r[1])):
            raise ValueError(f"run {':'.join(r)!r} must be EXP:SPEC (EXP alone needs --curves-from)")
    return runs


def load_curves(path, exps):
    """A stored curves file (the <date>-checkin<N>-curves.json of an earlier build). No grid is re-run and no
    bar file is read, so the curves are not checked against the stored results again; they must at least belong
    to the runs named."""
    curves = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(curves, list) or not all(isinstance(c, dict) and {"exp", "combo", "curve"} <= set(c)
                                               for c in curves):
        raise ValueError(f"{path}: not a curves file (a list of {{exp, combo, curve}})")
    other = sorted({str(c["exp"]) for c in curves} - set(exps))
    if other:
        raise ValueError(f"{path}: has curves of runs not named here: {', '.join(other)}")
    return curves


def write(path, text):
    """UTF-8, unix line ends, on every OS: same inputs, same bytes."""
    Path(path).write_bytes(text.encode("utf-8"))


def build(checkin, date, runs, out_dir, results_dir, experiments_dir, headline_text=None, tax=0.24,
          static_out=None, curves_from=None):
    """Fill the template once; write the check-in page and its curves file, and, when static_out is given, the
    same page with the curves inside its data (`curvesData`), which opens from disk with no server."""
    exps = [r[0] for r in runs]
    got = [(exp, r) for exp in exps for r in rows_for(exp, results_dir)]
    for exp, r in got:                                    # D77, A22: the holdout is never shown, whatever file holds it
        if r["end"] > TUNING_END.isoformat():            # ISO dates sort as text
            raise ValueError(f"experiment {exp}: a row ends {r['end']}, after the tuning window's last day "
                             f"{TUNING_END.isoformat()}; the holdout is not shown")
    rows = collapse([r for _, r in got])
    if not rows:
        raise ValueError("no rows")
    auto, sel = headline(rows, tax)
    st = statuses(exps, experiments_dir)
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
                          f"Sources: results/grid-*.json, docs/experiments/."}
    html = TEMPLATE.read_text(encoding="utf-8")
    for k in SLOTS:
        if html.count(k) != 1:
            raise ValueError(f"template must contain {k} exactly once")
        if k != "__DATA__":
            html = html.replace(k, fill[k].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
    if curves_from:
        curves = load_curves(curves_from, exps)
    else:
        if any(len(r) < 2 for r in runs):
            raise ValueError("a run without a spec needs curves_from")
        curves = export(runs)
    out_dir = Path(out_dir)
    page = out_dir / f"{stem}-dashboard.html"
    write(page, html.replace("__DATA__", script_json(data)))
    write(out_dir / curves_name, json.dumps(curves, separators=(",", ":")))
    if static_out:
        Path(static_out).parent.mkdir(parents=True, exist_ok=True)
        write(static_out, html.replace("__DATA__", script_json({**data, "curvesData": curves})))
    return page, out_dir / curves_name, fill["__HEADLINE__"]


def parser():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--checkin", type=int, required=True)
    ap.add_argument("--date", required=True, help="YYYY-MM-DD of the check-in")
    ap.add_argument("--headline", help="override the rule-based headline")
    ap.add_argument("--out-dir", default=str(ROOT / "docs" / "checkins"))
    ap.add_argument("--results-dir", default=str(ROOT / "results"))
    ap.add_argument("--experiments-dir", default=str(ROOT / "docs" / "experiments"))
    ap.add_argument("--static-out", default=str(STATIC_OUT),
                    help="the page that opens from the repo, curves inside (default docs/dashboard/index.html)")
    ap.add_argument("--no-static", action="store_true", help="do not write the static page")
    ap.add_argument("--curves-from", metavar="FILE",
                    help="take the curves from a stored curves file; no grid is re-run, a run may be EXP alone")
    ap.add_argument("runs", nargs="+", help="EXP:SPEC pairs (registered grids)")
    return ap


def main(argv=None):
    a = parser().parse_args(argv)
    static = None if a.no_static else Path(a.static_out)
    try:
        page, curves, head = build(a.checkin, a.date, parse_runs(a.runs, need_spec=not a.curves_from), a.out_dir,
                                   a.results_dir, a.experiments_dir, a.headline, static_out=static,
                                   curves_from=a.curves_from)
    except (CurveMismatch, ValueError, FileNotFoundError) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 1
    print(f"wrote {page}\nwrote {curves}" + (f"\nwrote {static}" if static else "") + f"\nheadline: {head}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
