"""Check BIL's daily bars against the T-bill rate file (plan 23, chunk 23.1, A1). Read-only.

  python3 scripts/bil_rate_check.py [--bars data/verified/bil_daily.csv] [--rates data/long/rf_daily.csv]
      [--start 2016-01-04] [--end 2024-12-02] [--tolerance 0.30]

Compounds BIL's close-to-close return and the rate file's daily rates over the same trading dates
(the rate on each date after the first bar's date, up to the last), prints both as % a year and the
difference (BIL minus rate file) in points a year. Exit 0 inside the tolerance (points a year, absolute),
1 outside it, 2 when the files cannot be compared (unreadable, a window not covered, or a BIL date with no
rate). The rate file is read through engine.data.load_rate_csv, so nothing after 2024-12-02 is read.
"""
import argparse
import csv
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import data as edata  # noqa: E402

DEFAULT_BARS = ROOT / "data" / "verified" / "bil_daily.csv"
DEFAULT_RATES = ROOT / "data" / "long" / "rf_daily.csv"
START, END = date(2016, 1, 4), date(2024, 12, 2)


class CheckError(Exception):
    pass


def read_closes(path, start, end):
    out = {}
    try:
        with open(path, newline="", encoding="utf-8") as f:
            for n, r in enumerate(csv.DictReader(f), start=2):
                try:
                    d, c = date.fromisoformat(r["date"].strip()), float(r["close"])
                except (ValueError, TypeError, KeyError, AttributeError) as e:
                    raise CheckError(f"{path} line {n}: unparseable row ({e})")
                if not c > 0:
                    raise CheckError(f"{path} line {n}: non-positive close")
                if start <= d <= end:
                    out[d] = c
    except OSError as e:
        raise CheckError(f"cannot read {path}: {e}")
    return out


def compare(bars_path, rates_path, start=START, end=END):
    """Return {first, last, bil_pct, rate_pct, diff_pts, days}; raise CheckError if not comparable."""
    closes = read_closes(bars_path, start, end)
    if len(closes) < 2:
        raise CheckError("fewer than two BIL bars in the window")
    dates = sorted(closes)
    if dates[0] != start or dates[-1] != end:
        raise CheckError(f"BIL bars run {dates[0]}..{dates[-1]}, not {start}..{end}")
    try:
        rates = edata.load_rate_csv(rates_path)
    except edata.DataError as e:
        raise CheckError(str(e))
    missing = [d for d in dates[1:] if d not in rates]
    if missing:
        raise CheckError(f"{len(missing)} BIL dates have no rate (first {missing[0]}); trading dates do not line up")
    bil_total = closes[dates[-1]] / closes[dates[0]]
    rate_total = 1.0
    for d in dates[1:]:
        rate_total *= 1.0 + rates[d]
    years = (dates[-1] - dates[0]).days / 365.25

    def ann(t):
        return (t ** (1.0 / years) - 1.0) * 100.0

    b, r = ann(bil_total), ann(rate_total)
    return {"first": dates[0], "last": dates[-1], "days": len(dates) - 1, "years": years,
            "bil_pct": b, "rate_pct": r, "diff_pts": b - r}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bars", default=str(DEFAULT_BARS))
    ap.add_argument("--rates", default=str(DEFAULT_RATES))
    ap.add_argument("--start", type=date.fromisoformat, default=START)
    ap.add_argument("--end", type=date.fromisoformat, default=END)
    ap.add_argument("--tolerance", type=float, default=0.30, help="points a year, absolute (default 0.30)")
    a = ap.parse_args(argv)
    try:
        res = compare(a.bars, a.rates, a.start, a.end)
    except CheckError as e:
        print(f"CANNOT COMPARE: {e}", file=sys.stderr)
        return 2
    ok = abs(res["diff_pts"]) <= a.tolerance
    print(f"window {res['first']}..{res['last']} ({res['days']} returns, {res['years']:.2f} years)")
    print(f"BIL close-to-close (dividends counted): {res['bil_pct']:.3f} % a year")
    print(f"rate file compounded:                   {res['rate_pct']:.3f} % a year")
    print(f"difference (BIL minus rate file):       {res['diff_pts']:+.3f} points a year")
    print(f"{'INSIDE' if ok else 'OUTSIDE'} the tolerance of {a.tolerance:.2f} points a year")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
