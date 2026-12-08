"""Builders for the objects the REAL scripts/loop_decision.py functions expect (synthetic only)."""
import datetime as dt
import numpy as np

INC = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}


def cand_rule(i):
    return {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 10 + i}


def dates(n, start=dt.date(2030, 1, 1)):
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += dt.timedelta(days=1)
    return out


def curve_from_returns(ds, r):
    """n points from n-1 returns: first point 1.0 (all forward curves start on day one)."""
    eq = np.concatenate([[1.0], np.cumprod(1 + np.asarray(r))])
    return [[d, float(e)] for d, e in zip(ds, eq)]


def fdoc_for(Rpath, n, fragile=False, shadow_from=0, rules_idx=None):
    """Forward file after n curve points. Rpath (T,M): series 0 = incumbent (rule in force, also the never-change
    shadow), 1.. = candidates. results = incumbent + candidates (no AI trader)."""
    ds = dates(n)
    M = Rpath.shape[1]
    res = []
    for j in range(M):
        rule = INC if j == 0 else cand_rule(j - 1)
        res.append({"rule": rule, "curve": curve_from_returns(ds, Rpath[:n - 1, j]), "fragile": fragile})
    sh = curve_from_returns(ds, Rpath[:n - 1, shadow_from])
    return {"results": res, "benchmark_curve": [[d, 1.0] for d in ds], "shadow": {"curve": sh}}
