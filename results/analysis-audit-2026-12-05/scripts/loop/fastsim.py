"""Fast vectorised reimplementation of the repo's backtest for the allowed rule space
(engine/strategies.py: buyhold, TrendSMA, TrendSMAWeekly, TSMOM, VolTarget; engine/backtest.py timing;
engine/grid.py verdict). Validated vs the engine in validate.py. SEALED HOLDOUT: loader cuts at 2024-12-02."""
import csv, math
from datetime import date
import numpy as np

CUT = date(2024, 12, 2)
START = date(2016, 1, 4)
CAP = 2000.0
ADJ = 1.5e-4          # half_spread 0.5bps + slippage 1.0bps
BUF = 0.005 + ADJ

def load_real(path):
    d, o, c = [], [], []
    with open(path) as f:
        for r in csv.DictReader(f):
            dt = date.fromisoformat(r["date"])
            if dt > CUT or dt < START:      # never read a bar after the cut into memory
                continue
            d.append(dt); o.append(float(r["open"])); c.append(float(r["close"]))
    return d, np.array(o), np.array(c)

class Cal:
    def __init__(self, dates):
        n = len(dates); self.n = n
        iso = [d.isocalendar()[:2] for d in dates]
        ym = [(d.year, d.month) for d in dates]
        self.we = np.zeros(n, bool); self.me = np.zeros(n, bool)
        for i in range(n - 1):
            self.we[i] = iso[i + 1] != iso[i]; self.me[i] = ym[i + 1] != ym[i]
        # L[t]: last bar index of the last completed week as of t (t itself if week end)
        L = np.full(n, -1); last_prev = -1; cur = None; start = 0
        for i in range(n):
            if cur != iso[i]:
                cur = iso[i]; start = i
            L[i] = i if self.we[i] else start - 1
        self.L = L
        self.WE = np.nonzero(self.we)[0]; self.ME = np.nonzero(self.me)[0]

def _fill(sig_at_ends, ends, n):
    w = np.zeros(n)
    idx = ends
    for j in range(len(idx)):
        hi = idx[j + 1] if j + 1 < len(idx) else n
        w[idx[j]:hi] = sig_at_ends[j]
    return w

def signal(close, cal, strategy, k):
    n = cal.n
    if strategy == "buyhold":
        return np.ones(n)
    ends = cal.WE if strategy == "trend_weekly" else cal.ME
    c = close[ends]
    s = np.zeros(len(ends))
    if strategy in ("trend", "trend_weekly"):
        cs = np.concatenate([[0], np.cumsum(c)])
        for j in range(len(ends)):
            if j + 1 >= k:
                s[j] = 1.0 if c[j] > (cs[j + 1] - cs[j + 1 - k]) / k else 0.0
    else:  # tsmom
        for j in range(len(ends)):
            if j + 1 >= k + 1:
                s[j] = 1.0 if c[j] > c[j - k] else 0.0
    return _fill(s, ends, n)   # before first end: 0

def rolling_vol(close, lb=21):
    n = len(close); r = close[1:] / close[:-1] - 1
    rv = np.full(n, np.nan)
    for i in range(lb, n):
        w = r[i - lb:i]
        rv[i] = w.std(ddof=1) * math.sqrt(252)
    return rv

def vol_scale(rv, cal, target, step=0.25):
    L = cal.L
    out = np.zeros(cal.n)
    ok = L >= 21
    v = np.where(ok, rv[np.clip(L, 0, None)], np.nan)
    raw = np.where(v <= 0, 1.0, np.minimum(1.0, target / np.where(v > 0, v, 1)))
    sc = np.floor(raw / step + 1e-9) * step
    return np.where(ok & ~np.isnan(v), sc, 0.0)

def simulate(close, w):
    """close: array; w: target weight decided at close t, filled at open t+1 (= close t in synthetic data
    with no overnight gap; for real data pass open array via simulate_o)."""
    return simulate_o(close, np.concatenate([[close[0]], close[:-1]]), w)

def simulate_o(close, opn, w):
    n = len(close)
    chg = np.nonzero(np.concatenate([[True], w[1:] != w[:-1]]))[0]
    cash, sh = CAP, 0.0
    eq = np.empty(n); prev = 0
    for t in chg:
        # equity from prev..t at constant (cash, sh); fills of previous event happen at open of day prev (already applied)
        eq[prev:t + 1] = cash + sh * close[prev:t + 1]
        prev = t + 1
        E = cash + sh * close[t]
        want = math.floor(w[t] * E / (close[t] * (1 + BUF)) * 1e6 + 1e-6) / 1e6
        if w[t] == 0 and sh > 0:
            delta = -sh
        else:
            diff = want - sh
            delta = math.floor(abs(diff) * 1e6 + 1e-6) / 1e6 * (1 if diff > 0 else -1)
        if delta == 0 or t + 1 >= n:
            continue
        if abs(delta) * close[t] < 1.0:
            continue
        px = opn[t + 1] * (1 + ADJ if delta > 0 else 1 - ADJ)
        cash -= delta * px; sh += delta
        # new state applies from day t+1 (fill at open t+1)
    eq[prev:] = cash + sh * close[prev:]
    # fix: day t+1 equity must reflect the fill; since eq[prev:t+1] written before the fill and prev=t+1 next loop
    return eq

def maxdd(e):
    pk = np.maximum.accumulate(e)
    return float(((pk - e) / pk).max())

def metrics(eq, bench):
    tr = eq[-1] / eq[0] - 1; btr = bench[-1] / bench[0] - 1
    dd, bdd = maxdd(eq), maxdd(bench)
    ratio = dd / bdd if bdd > 0 else None
    ret_ok = tr >= btr; dd_ok = ratio is not None and ratio <= 0.75
    return dict(tr=tr, btr=btr, dd=dd, bdd=bdd, ratio=ratio, ret_ok=ret_ok, dd_ok=dd_ok, gate=bool(ret_ok and dd_ok), diff=tr - btr)

# rule space (mirrors engine/paper_rules.py; size ~ the 154 attempts the repo has counted)
def rule_space():
    rules = []
    strat = [("buyhold", None)] + [("trend", m) for m in (3, 4, 6, 8, 10, 12)] + \
            [("trend_weekly", w) for w in (4, 8, 13, 20, 26, 40, 52)] + [("tsmom", m) for m in (3, 6, 9, 12)]
    for sym in ("SPY", "QQQ"):
        for s, k in strat:
            for vt in (None, 0.10, 0.15, 0.20):
                rules.append((sym, s, k, vt))
    return rules

def run_rules(closes, opens, cal, rules, bench_close):
    """closes/opens: {sym: array}. Returns list of (rule, metrics)."""
    bench = CAP * bench_close / bench_close[0]
    sig_cache, rv_cache, out = {}, {}, []
    for (sym, s, k, vt) in rules:
        key = (sym, s, k)
        if key not in sig_cache:
            sig_cache[key] = signal(closes[sym], cal, s, k)
        w = sig_cache[key]
        if vt is not None:
            if sym not in rv_cache:
                rv_cache[sym] = rolling_vol(closes[sym])
            w = w * vol_scale(rv_cache[sym], cal, vt)
        eq = simulate_o(closes[sym], opens[sym], w)
        out.append(((sym, s, k, vt), metrics(eq, bench), eq))
    return out
