import numpy as np, math
import fastsim as F

def real_params():
    R = "/home/user/fin-tech-experiment/data/verified"
    ds, so, sc = F.load_real(f"{R}/spy_daily.csv")
    dq, qo, qc = F.load_real(f"{R}/qqq_daily.csv")
    assert ds == dq
    rs = sc[1:] / sc[:-1] - 1; rq = qc[1:] / qc[:-1] - 1
    return dict(dates=ds, rs=rs, rq=rq, sc=sc, qc=qc, so=so, qo=qo)

def to_prices(r, p0=100.0):
    c = p0 * np.concatenate([[1.0], np.cumprod(1 + r)])
    o = np.concatenate([[c[0]], c[:-1]])
    return o, c

def grw(P, n, rng):
    """(a) geometric random walk, matched to the tuning-window mean/vol/corr of SPY and QQQ;
    QQQ given the same expected simple return as SPY (zero edge vs benchmark)."""
    ms, mq = P["rs"].mean(), P["rq"].mean()
    ss, sq = P["rs"].std(ddof=1), P["rq"].std(ddof=1)
    rho = np.corrcoef(P["rs"], P["rq"])[0, 1]
    z1 = rng.standard_normal(n); z2 = rho * z1 + math.sqrt(1 - rho ** 2) * rng.standard_normal(n)
    # lognormal with matching arithmetic mean: log-mean = ln(1+m) - s_log^2/2
    def lr(m, s, z):
        s_l = math.sqrt(math.log(1 + (s / (1 + m)) ** 2)); mu = math.log(1 + m) - s_l ** 2 / 2
        return np.exp(mu + s_l * z) - 1
    return lr(ms, ss, z1), lr(ms, sq, z2)       # both have E[simple return] = SPY's mean

def block_shuffle(P, n, rng, block=21):
    """(b) permute non-overlapping 21-day blocks of the joint (SPY, QQQ) daily returns; QQQ demeaned to SPY's mean."""
    rs, rq = P["rs"], P["rq"] - P["rq"].mean() + P["rs"].mean()
    m = len(rs)
    blocks = [np.arange(i, min(i + block, m)) for i in range(0, m, block)]
    idx = np.concatenate([blocks[i] for i in rng.permutation(len(blocks))])
    return rs[idx], rq[idx]
