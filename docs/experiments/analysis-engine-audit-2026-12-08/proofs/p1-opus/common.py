"""Synthetic inputs for loop_decision tests. No real data."""
import json, os, tempfile, math
from datetime import date, timedelta

CUR = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}
CH = {"symbol": "SPY", "strategy": "trend", "months": 10}
OTHER = {"symbol": "IWM", "strategy": "buyhold"}

def dates(n, start=date(2026, 12, 3)):
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out

def curve(ds, drift, wiggle, start=2000.0):
    out, e = [], start
    for i, d in enumerate(ds):
        if i:
            e *= 1 + drift + (wiggle if i % 2 else -wiggle)
        out.append([d, round(e, 4)])
    return out

def forward(n=80, ch_fragile=False, include_fragile=True, ch_drift=0.004, shadow_drift=0.0005, ch_curve_n=None):
    ds = dates(n)
    cn = ds if ch_curve_n is None else ds[-ch_curve_n:]
    ch = {"rule": CH, "label": "SPY trend 10m", "current": False, "curve": curve(cn, ch_drift, 0.002)}
    if include_fragile:
        ch["fragile"] = ch_fragile
    res = [
        {"rule": CUR, "label": "QQQ hold vt", "current": True, "curve": curve(ds, shadow_drift, 0.006), "fragile": False},
        ch,
        {"rule": OTHER, "label": "IWM hold", "current": False, "curve": curve(ds, 0.001, 0.009), "fragile": False},
    ]
    return {"forward_start": ds[0], "last_date": ds[-1], "days": n, "benchmark": "SPY",
            "results": res, "benchmark_curve": curve(ds, 0.0006, 0.007),
            "shadow": {"rule": CUR, "status": "ran", "curve": curve(ds, shadow_drift, 0.006)}}, ds

def rules_file(path, rule, reason="r"):
    import yaml
    d = dict(rule); d.update(set_on=date(2026, 12, 4), set_by="claude", reason=reason)
    with open(path, "w") as f:
        yaml.safe_dump(d, f)
    return path

def tmpdir():
    base = "/tmp/engine-audit-proofs/p1-opus/work"
    os.makedirs(base, exist_ok=True)
    return tempfile.mkdtemp(dir=base)
