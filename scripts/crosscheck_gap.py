"""Compare our backtest with the owner's QuantConnect re-run and print PASS or BLOCK (plan spec 06, ADR-0041).

  python scripts/crosscheck_gap.py --ours results/0023-qc-spy-buyhold.json --qc-return 12.9 --qc-drawdown 33.7
  python scripts/crosscheck_gap.py --ours results/0023-qc-spy-buyhold.json --qc-json qc-statistics.json
  python scripts/crosscheck_gap.py --ours ... --qc-json -          (paste QuantConnect's statistics JSON on stdin)

Reads our yearly return (CAGR) and largest drop (max drawdown) from a scripts/run_backtest.py result file, and
QuantConnect's "Compounding Annual Return" and "Drawdown" (percent, as QuantConnect shows them) from the command
line or from its statistics JSON. The two gaps are in percentage points. A gap MORE than the limit in
config/crosscheck.yaml blocks the finalist until explained (ADR-0026, ADR-0041); a gap equal to the limit passes.

Fails closed: a missing or unreadable number, a bad limit, or a result file that touches the sealed holdout
(2024-12-03 to 2026-12-02) is refused, which counts as BLOCK. Exit 0 PASS, 1 BLOCK, 2 refused.
It never calls QuantConnect and opens no network connection. Contract: docs/specs/quantconnect-crosscheck.md.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import holdout  # noqa: E402

LIMIT_KEYS = ("max_return_gap_pts", "max_drawdown_gap_pts")
QC_RETURN_KEY = "Compounding Annual Return"
QC_DRAWDOWN_KEY = "Drawdown"


class CrosscheckError(Exception):
    """Bad input. The caller treats it as BLOCK."""


def _number(x, what):
    if isinstance(x, bool):
        raise CrosscheckError(f"{what}: {x!r} is not a number")
    if isinstance(x, str):
        s = x.strip().rstrip("%").strip().replace(",", "")
        if not s:
            raise CrosscheckError(f"{what}: empty")
        try:
            x = float(s)
        except ValueError:
            raise CrosscheckError(f"{what}: {x!r} is not a number") from None
    if not isinstance(x, (int, float)) or not math.isfinite(x):
        raise CrosscheckError(f"{what}: {x!r} is not a finite number")
    return float(x)


def load_limits(path):
    try:
        d = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        raise CrosscheckError(f"limits file {path}: {e}") from None
    if not isinstance(d, dict):
        raise CrosscheckError(f"limits file {path}: not a mapping")
    out = {}
    for k in LIMIT_KEYS:
        if k not in d:
            raise CrosscheckError(f"limits file {path}: {k} missing")
        v = _number(d[k], k)
        if v <= 0:
            raise CrosscheckError(f"limits file {path}: {k} must be above 0, got {v}")
        out[k] = v
    return out


def ours_from_result(obj):
    """(yearly return %, largest drop %) from a run_backtest result dict. Refuses one that touches the holdout."""
    if not isinstance(obj, dict):
        raise CrosscheckError("our result is not a JSON object")
    hits = holdout.holdout_hits(obj)
    if hits:
        raise CrosscheckError(f"our result touches the sealed holdout (ADR-0039): {hits[:3]}")
    m = obj.get("metrics", {}).get("strategy") if isinstance(obj.get("metrics"), dict) else None
    src = m if isinstance(m, dict) else obj
    if "cagr" not in src or "max_drawdown" not in src:
        raise CrosscheckError("our result has no metrics.strategy.cagr and max_drawdown")
    ret = _number(src["cagr"], "our cagr") * 100.0
    dd = abs(_number(src["max_drawdown"], "our max_drawdown")) * 100.0
    return _sane(ret, dd, "our")


def _find_stats(obj):
    if isinstance(obj, dict):
        if QC_RETURN_KEY in obj and QC_DRAWDOWN_KEY in obj:
            return obj
        for k in ("statistics", "Statistics", "backtest"):
            if k in obj:
                hit = _find_stats(obj[k])
                if hit is not None:
                    return hit
    return None


def qc_from_json(obj):
    """(yearly return %, largest drop %) from QuantConnect's statistics JSON (values like "12.877%")."""
    stats = _find_stats(obj)
    if stats is None:
        raise CrosscheckError(f"QuantConnect JSON has no {QC_RETURN_KEY!r} and {QC_DRAWDOWN_KEY!r} "
                              "(top level, or under 'statistics')")
    return qc_from_numbers(stats[QC_RETURN_KEY], stats[QC_DRAWDOWN_KEY])


def qc_from_numbers(ret, dd):
    return _sane(_number(ret, "QuantConnect return"), abs(_number(dd, "QuantConnect drawdown")), "QuantConnect")


def _sane(ret, dd, who):
    if not -100.0 < ret < 1000.0:
        raise CrosscheckError(f"{who} yearly return {ret}% is out of range (percent expected)")
    if not 0.0 <= dd <= 100.0:
        raise CrosscheckError(f"{who} largest drop {dd}% is out of range (percent expected)")
    return ret, dd


def check(ours, qc, limits):
    """ours, qc: (yearly return %, largest drop %). Returns the verdict dict."""
    rgap = abs(ours[0] - qc[0])
    dgap = abs(ours[1] - qc[1])
    reasons = []
    if rgap > limits["max_return_gap_pts"]:
        reasons.append(f"return gap {rgap:.2f} pts > {limits['max_return_gap_pts']:g}")
    if dgap > limits["max_drawdown_gap_pts"]:
        reasons.append(f"drawdown gap {dgap:.2f} pts > {limits['max_drawdown_gap_pts']:g}")
    return {"verdict": "BLOCK" if reasons else "PASS", "reasons": reasons,
            "ours": {"yearly_return_pct": ours[0], "max_drawdown_pct": ours[1]},
            "quantconnect": {"yearly_return_pct": qc[0], "max_drawdown_pct": qc[1]},
            "return_gap_pts": rgap, "drawdown_gap_pts": dgap, "limits": dict(limits)}


def _read_json(path):
    try:
        text = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")
        return json.loads(text)
    except (OSError, ValueError) as e:
        raise CrosscheckError(f"{path}: {e}") from None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ours", required=True, help="our result file (scripts/run_backtest.py output)")
    ap.add_argument("--qc-return", help="QuantConnect Compounding Annual Return, percent (e.g. 12.9 or 12.9%%)")
    ap.add_argument("--qc-drawdown", help="QuantConnect Drawdown, percent (e.g. 33.7 or 33.7%%)")
    ap.add_argument("--qc-json", help="QuantConnect statistics JSON file, or - for stdin")
    ap.add_argument("--config", default=str(ROOT / "config" / "crosscheck.yaml"))
    a = ap.parse_args(argv)
    try:
        by_hand = a.qc_return is not None or a.qc_drawdown is not None
        if by_hand == (a.qc_json is not None):
            raise CrosscheckError("give either --qc-return and --qc-drawdown, or --qc-json")
        if by_hand and (a.qc_return is None or a.qc_drawdown is None):
            raise CrosscheckError("--qc-return and --qc-drawdown go together")
        limits = load_limits(a.config)
        ours = ours_from_result(_read_json(a.ours))
        qc = qc_from_json(_read_json(a.qc_json)) if a.qc_json is not None else qc_from_numbers(a.qc_return,
                                                                                                a.qc_drawdown)
    except CrosscheckError as e:
        print(f"REFUSED (counts as BLOCK): {e}", file=sys.stderr)
        return 2
    v = check(ours, qc, limits)
    print(f"{'':16}{'ours':>10}{'QuantConnect':>14}{'gap (pts)':>11}{'limit':>8}")
    print(f"{'yearly return':16}{ours[0]:9.2f}%{qc[0]:13.2f}%{v['return_gap_pts']:11.2f}"
          f"{limits['max_return_gap_pts']:8g}")
    print(f"{'largest drop':16}{ours[1]:9.2f}%{qc[1]:13.2f}%{v['drawdown_gap_pts']:11.2f}"
          f"{limits['max_drawdown_gap_pts']:8g}")
    if v["verdict"] == "PASS":
        print("PASS: both gaps within the limits")
        return 0
    print("BLOCK: " + "; ".join(v["reasons"]) + " (blocked until explained, ADR-0026)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
