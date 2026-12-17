"""Check the option price model on real two-strike spreads (plan 44.3, Design item 4, acceptance A3).

  python scripts/spread_model_check.py --mode flat --pass-usd X --pass-share Y [--json FILE]
  python scripts/spread_model_check.py --mode fit  --pass-usd X --pass-share Y [--json FILE]
      [--pairs-dir data/options/pairs] [--raw-dir data/options/raw] [--rate FILE|0]
      [--options-config config/options.yaml]

The pass mark is the cost the test charges (plan 44.6). It has two numbers and both are required, in dollars a
share of the spread and as a share of the strike width; the script refuses to run without them, and it never
makes one up.

What is compared. A pair-day is a day on which both legs of a pair of strikes (same right, same expiry, width in
the fetch's list) have a bar with volume above zero. The traded spread is the gap between the two legs' closes,
the dearer leg first (low strike for a call pair, high strike for a put pair). The model spread is the same gap
priced by engine.options at the underlying's raw close that day, with a volatility from the closes before it.
The error of a pair-day is |traded - model|, in dollars a share (times 100 for a contract) and as a share of the
width.

Modes.
  flat  the model as it stands (config/options.yaml: one volatility for every strike). Pair-days dated on or
        before 2024-06-30 are the fit months and are only reported apart; the verdict reads the check months,
        2024-07-01 on (Design item 4: read on July to November).
  fit   volatility becomes a straight line in moneyness, vol = base + intercept + slope * ln(strike / spot),
        where base is the model's own volatility (realised plus the config's premium). The two numbers are
        fitted on fit-month pair-days only (smallest median absolute error in dollars); the errors reported and
        the verdict are on the check months only. No fit month is scored.

Verdict (Design item 4). PASS when, on the check months, the median absolute error in dollars is at most
--pass-usd and the median error as a share of width is at most --pass-share. Otherwise MISS. A flat MISS says
"change the model: fit the line (mode fit)". A fit MISS says "model-priced, not evidence": the run goes ahead
under that label and cannot pass.

The holdout (ADR-0039): any row dated after 2024-12-02, in a pairs file or a raw file, stops the run with a
refusal before anything is computed. Nothing is written except the path given to --json. This script changes no
file under engine/ or config/. Read-only: no network, no keys.
"""
import argparse
import csv
import json
import math
import statistics
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import options as opt  # noqa: E402
from engine.data import DataError, load_rate_csv  # noqa: E402
from engine.holdout import TUNING_END  # noqa: E402

PAIR_WIDTHS = (1, 2, 3, 4, 5, 7, 10)          # as scripts/fetch_option_bars.py PAIR_WIDTHS
FIT_END = date(2024, 6, 30)                   # fit months: pair-days on or before this; check months after it
MONEYNESS_EDGES = (-0.03, -0.01, 0.01, 0.03)  # of the pair's mid strike over spot, minus 1
DTE_EDGES = (35, 45, 55)                      # calendar days to expiry
VOL_FLOOR = 0.01                              # the line never prices below one volatility point
DEFAULT_PAIRS = ROOT / "data" / "options" / "pairs"
DEFAULT_RAW = ROOT / "data" / "options" / "raw"
DEFAULT_RATE = ROOT / "data" / "long" / "rf_daily.csv"
DEFAULT_CONFIG = ROOT / "config" / "options.yaml"
FIT_GRID = {"intercept": (-0.06, 0.06), "slope": (-1.5, 1.5)}   # coarse search box, then refined


class CheckError(Exception):
    pass


# -- reading ---------------------------------------------------------------------------------------------------
def _read_dated(path, needed):
    """Rows of a CSV as dicts. Refuses a missing column, an unparseable row, or any date after TUNING_END."""
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        miss = [c for c in needed if c not in (reader.fieldnames or [])]
        if miss:
            raise CheckError(f"{path}: missing column(s) {miss}")
        for n, r in enumerate(reader, start=2):
            try:
                d = date.fromisoformat(r["date"].strip())
            except ValueError:
                raise CheckError(f"{path} line {n}: unparseable date")
            if d > TUNING_END:
                raise CheckError(f"{path} line {n}: a row dated {d} is after {TUNING_END} (the holdout is sealed); "
                                 "refused")
            r["_date"] = d
            rows.append(r)
    return rows


def load_raw(raw_dir):
    """{ETF: {date: raw close}} from <etf>_daily.csv; each meta must say adjustment raw."""
    raw_dir = Path(raw_dir)
    out = {}
    files = sorted(raw_dir.glob("*_daily.csv"))
    if not files:
        raise CheckError(f"no *_daily.csv in {raw_dir}")
    for p in files:
        mp = p.with_name(p.stem + ".meta.json")
        try:
            meta = json.loads(mp.read_text(encoding="utf-8"))
            opt.require_unadjusted(meta)
        except (OSError, ValueError, opt.OptionsError) as e:
            raise CheckError(f"{p.name}: {e}")
        rows = _read_dated(p, ("date", "close"))
        out[p.stem.split("_")[0].upper()] = {r["_date"]: float(r["close"]) for r in rows}
    return out


def load_pair_days(pairs_dir):
    """[dict] one for each day both legs of a pair have a bar with volume above zero."""
    pairs_dir = Path(pairs_dir)
    files = sorted(p for p in pairs_dir.glob("*.csv"))
    if not files:
        raise CheckError(f"no pairs CSV in {pairs_dir}")
    res = []
    for p in files:
        rows = _read_dated(p, ("date", "symbol", "right", "strike", "close", "volume"))
        by_day = {}
        for r in rows:
            if float(r["volume"]) > 0:
                by_day.setdefault(r["_date"], []).append(r)
        for d, legs in sorted(by_day.items()):
            for a in legs:
                for b in legs:
                    if a["right"] != b["right"]:
                        continue
                    ka, kb = float(a["strike"]), float(b["strike"])
                    if ka < kb and any(abs((kb - ka) - w) < 1e-9 for w in PAIR_WIDTHS):
                        ca, cb = opt.parse_occ(a["symbol"]), opt.parse_occ(b["symbol"])
                        if ca.expiry != cb.expiry or ca.root != cb.root:
                            continue
                        res.append({"date": d, "etf": ca.root, "expiry": ca.expiry, "right": a["right"],
                                    "k_low": ka, "k_high": kb, "c_low": float(a["close"]),
                                    "c_high": float(b["close"])})
    return res


# -- the model -------------------------------------------------------------------------------------------------
def _rate_on(rate, d):
    if not rate:
        return 0.0
    known = [x for x in rate if x <= d]
    return opt.annual_rate(rate[max(known)]) if known else 0.0


def prepare(pair_days, raw, window, premium, kind, rate):
    """Attach spot, years, rate and base volatility to each pair-day; drop (and count) those the model cannot
    price (no raw close that day, or fewer than window + 1 closes before it)."""
    dates = {etf: sorted(c) for etf, c in raw.items()}
    obs, dropped = [], 0
    for p in pair_days:
        closes = raw.get(p["etf"])
        if closes is None or p["date"] not in closes:
            dropped += 1
            continue
        hist = [closes[x] for x in dates[p["etf"]] if x < p["date"]]
        try:
            base = opt.premium_vol(opt.realised_vol(hist, window), premium, kind)
        except opt.OptionsError:
            dropped += 1
            continue
        o = dict(p)
        o.update(spot=closes[p["date"]], years=opt.years_to_expiry(p["date"], p["expiry"]),
                 rate=_rate_on(rate, p["date"]), base=base, width=p["k_high"] - p["k_low"],
                 dte=(p["expiry"] - p["date"]).days)
        obs.append(o)
    return obs, dropped


def _leg(o, strike, intercept, slope):
    vol = o["base"]
    if slope is not None:
        vol = max(VOL_FLOOR, o["base"] + intercept + slope * math.log(strike / o["spot"]))
    return opt.bs_price(o["right"], o["spot"], strike, o["years"], o["rate"], vol)


def model_spread(o, intercept=0.0, slope=None):
    """The dearer leg's price minus the cheaper's, per share. slope None is the flat model."""
    lo, hi = _leg(o, o["k_low"], intercept, slope), _leg(o, o["k_high"], intercept, slope)
    return lo - hi if o["right"] == "C" else hi - lo


def traded_spread(o):
    return o["c_low"] - o["c_high"] if o["right"] == "C" else o["c_high"] - o["c_low"]


def errors(obs, intercept=0.0, slope=None):
    """[(abs error $, signed error $ traded - model, abs error / width)] for each pair-day."""
    res = []
    for o in obs:
        e = traded_spread(o) - model_spread(o, intercept, slope)
        res.append((abs(e), e, abs(e) / o["width"]))
    return res


def fit_line(fit_obs):
    """(intercept, slope) with the smallest median absolute dollar error on `fit_obs` only: a coarse grid, then
    three rounds of a finer grid around the best point. Ties go to the smaller |intercept|, then |slope|."""
    if not fit_obs:
        raise CheckError("no fit-month pair-days to fit the line on")

    def cost(a, b):
        return statistics.median(abs(traded_spread(o) - model_spread(o, a, b)) for o in fit_obs)

    (a0, a1), (b0, b1) = FIT_GRID["intercept"], FIT_GRID["slope"]
    n = 8
    best = None
    for _ in range(4):
        pts = [(a0 + (a1 - a0) * i / n, b0 + (b1 - b0) * j / n) for i in range(n + 1) for j in range(n + 1)]
        best = min(pts, key=lambda p: (cost(*p), abs(p[0]), abs(p[1])))
        da, db = (a1 - a0) / n, (b1 - b0) / n
        a0, a1, b0, b1 = best[0] - da, best[0] + da, best[1] - db, best[1] + db
    return best


# -- the report ------------------------------------------------------------------------------------------------
def _q(xs, q):
    xs = sorted(xs)
    i = (len(xs) - 1) * q
    lo, hi = int(i), min(int(i) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def stats(errs):
    """Median, 75th and 90th percentile of the absolute error, in dollars and as a share of width; count."""
    if not errs:
        return {"count": 0}
    usd, share = [e[0] for e in errs], [e[2] for e in errs]
    return {"count": len(errs),
            "usd": {"median": statistics.median(usd), "p75": _q(usd, 0.75), "p90": _q(usd, 0.90)},
            "share_of_width": {"median": statistics.median(share), "p75": _q(share, 0.75), "p90": _q(share, 0.90)},
            "median_signed_usd": statistics.median(e[1] for e in errs)}


def _bucket(x, edges, fmt):
    i = sum(x >= e for e in edges)
    lo = "" if i == 0 else fmt(edges[i - 1])
    hi = "" if i == len(edges) else fmt(edges[i])
    return f"[{lo},{hi})"


def _mon(o):
    return (o["k_low"] + o["k_high"]) / 2.0 / o["spot"] - 1.0


def breakdown(obs, errs):
    """stats overall and by ETF, right, width, moneyness (mid strike / spot - 1) and days to expiry."""
    keys = {"etf": lambda o: o["etf"], "right": lambda o: o["right"], "width": lambda o: f"{o['width']:g}",
            "moneyness": lambda o: _bucket(_mon(o), MONEYNESS_EDGES, lambda e: f"{e:+.0%}"),
            "days_to_expiry": lambda o: _bucket(o["dte"], DTE_EDGES, lambda e: f"{e:d}")}
    res = {"overall": stats(errs)}
    for name, f in keys.items():
        groups = {}
        for o, e in zip(obs, errs):
            groups.setdefault(f(o), []).append(e)
        res[f"by_{name}"] = {k: stats(v) for k, v in sorted(groups.items())}
    return res


def verdict(st, pass_usd, pass_share, mode):
    if not st.get("count"):
        raise CheckError("no check-month pair-days: nothing to read")
    mu, ms = st["usd"]["median"], st["share_of_width"]["median"]
    ok = mu <= pass_usd and ms <= pass_share
    if ok:
        label, action = "PASS", "none: the model stands"
    elif mode == "flat":
        label, action = "MISS", "change the model: fit the moneyness line on the fit months (mode fit)"
    else:
        label, action = "MISS", 'label the run "model-priced, not evidence"; it cannot pass'
    return {"result": label, "action": action, "median_usd": mu, "median_share_of_width": ms,
            "pass_usd": pass_usd, "pass_share_of_width": pass_share,
            "rule": "PASS when median abs error in dollars <= pass_usd and median share of width <= "
                    "pass_share, on the check months (after 2024-06-30)"}


def run(pairs_dir, raw_dir, pass_usd, pass_share, mode="flat", rate_path=None, options_config=DEFAULT_CONFIG):
    for name, x in (("pass_usd", pass_usd), ("pass_share", pass_share)):
        if x is None:
            raise CheckError(f"the pass mark is required: {name} is missing (it comes from plan 44.6)")
        if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or x <= 0:
            raise CheckError(f"{name} must be a finite number above 0")
    if mode not in ("flat", "fit"):
        raise CheckError("mode must be flat or fit")
    cfg = opt.load_options_config(options_config)
    rate = load_rate_csv(rate_path) if rate_path else None
    raw = load_raw(raw_dir)
    days = load_pair_days(pairs_dir)
    obs, dropped = prepare(days, raw, cfg["vol_window_days"], cfg["vol_premium"], cfg["vol_premium_kind"], rate)
    fit_obs = [o for o in obs if o["date"] <= FIT_END]
    chk = [o for o in obs if o["date"] > FIT_END]
    res = {"mode": mode, "pair_days": len(obs), "dropped_unpriceable": dropped, "fit_month_pair_days": len(fit_obs),
           "check_month_pair_days": len(chk), "last_allowed_date": TUNING_END.isoformat(),
           "units": "dollars a share of the spread (x100 a contract); share is of the strike width",
           "model": {"vol_window_days": cfg["vol_window_days"], "vol_premium": cfg["vol_premium"],
                     "vol_premium_kind": cfg["vol_premium_kind"], "rate": "daily T-bill" if rate else "0"}}
    if mode == "flat":
        res["fit_months_flat_reported_apart"] = stats(errors(fit_obs)) if fit_obs else {"count": 0}
        errs = errors(chk)
    else:
        a, b = fit_line(fit_obs)
        res["line"] = {"intercept": a, "slope": b, "form": "vol = base + intercept + slope * ln(strike / spot)",
                       "fitted_on": f"pair-days on or before {FIT_END}", "fit_pair_days": len(fit_obs)}
        errs = errors(chk, a, b)
    res["scored"] = f"check months only (pair-days after {FIT_END})"
    res["errors"] = breakdown(chk, errs)
    res["verdict"] = verdict(res["errors"]["overall"], pass_usd, pass_share, mode)
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--mode", choices=("flat", "fit"), default="flat")
    ap.add_argument("--pass-usd", type=float, default=None, help="the cost in dollars a share of the spread")
    ap.add_argument("--pass-share", type=float, default=None, help="the cost as a share of the width")
    ap.add_argument("--pairs-dir", default=str(DEFAULT_PAIRS))
    ap.add_argument("--raw-dir", default=str(DEFAULT_RAW))
    ap.add_argument("--rate", default=str(DEFAULT_RATE), help="a date,rf file; 0 for rate 0")
    ap.add_argument("--options-config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--json", default=None, help="write the result here (the only file written)")
    a = ap.parse_args(argv)
    try:
        if a.json:
            top = Path(a.json).resolve()
            for forbidden in ("engine", "config"):
                if (ROOT / forbidden) in top.parents:
                    raise CheckError(f"will not write under {forbidden}/")
        res = run(a.pairs_dir, a.raw_dir, a.pass_usd, a.pass_share, a.mode,
                  None if a.rate in ("0", "none") else a.rate, a.options_config)
        text = json.dumps(res, indent=2)
        print(text)
        if a.json:
            Path(a.json).write_text(text + "\n", encoding="utf-8")
        return 0
    except (CheckError, DataError, opt.OptionsError, OSError, ValueError, KeyError) as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
