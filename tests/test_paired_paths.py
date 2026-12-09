"""scripts/paired_paths.py (plan/21, chunk 21.2): the two no-edge recipes (grw, block_shuffle) re-implemented on the
clamped tuning loader, and the candidates' returns on a synthetic path, tuning window only.

Made-up bar files in tmp_path stand in for the tuning window; one test reads data/verified/ through the same loader.
No bar after 2024-12-02 reaches a generator (ADR-0039)."""
import math
import random
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import paired_paths as pp  # noqa: E402

from engine import holdout, paper_rules  # noqa: E402
from engine.data import DataError, SessionClock, validate_bars  # noqa: E402
from engine.governor import load_limits  # noqa: E402
from engine.broker import load_costs  # noqa: E402

CUT = holdout.TUNING_END


def _weekdays(first, n):
    """The next n XNYS sessions on or after `first` (so the loader's calendar accepts them)."""
    return SessionClock(first, first + timedelta(days=int(n * 1.6) + 15)).sessions(
        first, first + timedelta(days=int(n * 1.6) + 15))[:n]


def _write(path, dates, rets, p0=100.0):
    rows, c = ["date,open,high,low,close,volume"], p0
    for d, r in zip(dates, rets):
        o, c = c, c * (1 + r)
        rows.append(f"{d.isoformat()},{o:.4f},{max(o, c):.4f},{min(o, c):.4f},{c:.4f},1000000")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("\n".join(rows) + "\n", encoding="utf-8")


def _files(tmp_path, n_before=300, n_after=40, seed=3):
    """SPY and QQQ files: n_before bars ending on or before the cut, n_after bars after it (holdout dates)."""
    rng = random.Random(seed)
    last = CUT
    while last.weekday() >= 5:
        last -= timedelta(days=1)
    before = [d for d in _weekdays(last - timedelta(days=int(n_before * 1.6) + 30), n_before + 40) if d <= last][-n_before:]
    after = _weekdays(CUT + timedelta(days=3), n_after)
    dates = before + after
    spy = [rng.gauss(0.0005, 0.010) for _ in dates]
    qqq = [0.8 * s + rng.gauss(0.0003, 0.006) for s in spy]
    _write(tmp_path / "spy.csv", dates, spy)
    _write(tmp_path / "qqq.csv", dates, qqq)
    return tmp_path / "spy.csv", tmp_path / "qqq.csv", before


def test_params_drop_every_bar_after_the_cut(tmp_path):
    spy, qqq, before = _files(tmp_path)
    p = pp.tuning_params(spy, qqq)
    assert max(p["dates"]) <= CUT and p["dates"][-1] == before[-1]
    assert len(p["rs"]) == len(p["rq"]) == len(before) - 1 == len(p["dates"]) - 1
    # the same numbers as from the same files cut by hand at the last tuning row
    for f in (spy, qqq):
        rows = f.read_text(encoding="utf-8").splitlines()
        f.write_text("\n".join(r for r in rows if r.startswith("date") or r[:10] <= CUT.isoformat()) + "\n", encoding="utf-8")
    q = pp.tuning_params(spy, qqq)
    assert p["rs"] == q["rs"] and p["rq"] == q["rq"] and p["dates"] == q["dates"]


def test_sealed_and_forward_files_are_refused(tmp_path):
    spy, qqq, _ = _files(tmp_path)
    sealed = tmp_path / "data" / "sealed" / "holdout.csv"
    sealed.parent.mkdir(parents=True)
    sealed.write_text(spy.read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(DataError):
        pp.tuning_params(sealed, qqq)
    fwd = tmp_path / "data" / "forward" / "SPY.csv"
    fwd.parent.mkdir(parents=True)
    fwd.write_text(spy.read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(DataError):
        pp.tuning_params(spy, fwd)


def test_params_fail_closed_when_the_two_files_disagree_on_dates(tmp_path):
    spy, qqq, _ = _files(tmp_path)
    lines = qqq.read_text(encoding="utf-8").splitlines()
    del lines[5]
    qqq.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(DataError):
        pp.tuning_params(spy, qqq)


def _stats(x):
    n = len(x)
    m = sum(x) / n
    return m, math.sqrt(sum((v - m) ** 2 for v in x) / (n - 1))


def _corr(a, b):
    ma, sa = _stats(a)
    mb, sb = _stats(b)
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (len(a) - 1) / (sa * sb)


def test_grw_matches_the_windows_moments_and_gives_qqq_spys_mean(tmp_path):
    spy, qqq, _ = _files(tmp_path, n_before=400)
    p = pp.tuning_params(spy, qqq)
    ms, ss = _stats(p["rs"])
    _, sq = _stats(p["rq"])
    rho = _corr(p["rs"], p["rq"])
    a, b = pp.grw(p, 60000, random.Random(5))
    assert len(a) == len(b) == 60000 and min(a + b) > -1
    ma, sa = _stats(a)
    mb, sb = _stats(b)
    assert ma == pytest.approx(ms, abs=4 * ss / math.sqrt(60000))
    assert mb == pytest.approx(ms, abs=4 * sq / math.sqrt(60000))      # QQQ given SPY's mean
    assert sa == pytest.approx(ss, rel=0.02) and sb == pytest.approx(sq, rel=0.02)
    assert _corr(a, b) == pytest.approx(rho, abs=0.02)


def test_grw_is_seeded(tmp_path):
    spy, qqq, _ = _files(tmp_path)
    p = pp.tuning_params(spy, qqq)
    assert pp.grw(p, 50, random.Random(9)) == pp.grw(p, 50, random.Random(9))
    assert pp.grw(p, 50, random.Random(9)) != pp.grw(p, 50, random.Random(10))


def test_block_shuffle_permutes_whole_21_day_blocks_of_the_joint_returns(tmp_path):
    spy, qqq, _ = _files(tmp_path, n_before=316)       # 315 returns: 15 whole blocks
    p = pp.tuning_params(spy, qqq)
    m = len(p["rs"])
    a, b = pp.block_shuffle(p, m, random.Random(1))
    assert len(a) == len(b) == m
    assert sorted(a) == sorted(p["rs"])                                # a permutation, nothing invented
    shift = sum(p["rq"]) / m - sum(p["rs"]) / m                        # QQQ demeaned to SPY's mean
    assert sum(b) / m == pytest.approx(sum(p["rs"]) / m, abs=1e-12)
    pair = {x: y - shift for x, y in zip(p["rs"], p["rq"])}
    assert all(pair[x] == pytest.approx(y, abs=1e-12) for x, y in zip(a, b))          # the pairs stay joint
    # blocks stay whole: every aligned 21-day run of the output is a consecutive run of the input
    pos = {x: i for i, x in enumerate(p["rs"])}
    for i in range(0, m - 21, 21):
        idx = [pos[x] for x in a[i:i + 21]]
        assert idx == list(range(idx[0], idx[0] + 21)) and idx[0] % 21 == 0
    assert pp.block_shuffle(p, m, random.Random(1)) == (a, b)
    assert pp.block_shuffle(p, m, random.Random(2))[0] != a


def test_block_shuffle_lengths_beyond_and_below_the_window(tmp_path):
    spy, qqq, _ = _files(tmp_path, n_before=100)
    p = pp.tuning_params(spy, qqq)
    m = len(p["rs"])
    a, b = pp.block_shuffle(p, m + 200, random.Random(4))
    assert len(a) == len(b) == m + 200
    assert sorted(a[:m]) == sorted(p["rs"])                            # the first pass is one whole permutation
    a2, b2 = pp.block_shuffle(p, 30, random.Random(4))
    assert len(a2) == len(b2) == 30


def test_make_bars_are_valid_and_reproduce_the_returns():
    rs = [0.01, -0.02, 0.005, 0.0, 0.03]
    rq = [0.02, -0.01, 0.0, 0.01, -0.03]
    bars = pp.make_bars(rs, rq)
    assert set(bars) == {"SPY", "QQQ"} and len(bars["SPY"]) == len(bars["QQQ"]) == 6
    validate_bars(list(bars["QQQ"]))
    assert [b.date for b in bars["SPY"]] == [b.date for b in bars["QQQ"]]
    assert all(b.date.weekday() < 5 for b in bars["SPY"]) and bars["SPY"][-1].date < CUT
    c = [b.close for b in bars["QQQ"]]
    assert [c[i + 1] / c[i] - 1 for i in range(5)] == pytest.approx(rq, abs=1e-12)
    assert all(b.open == bars["SPY"][i - 1].close for i, b in enumerate(bars["SPY"]) if i)


RULES = [
    {"symbol": "QQQ", "strategy": "buyhold"},
    {"symbol": "SPY", "strategy": "buyhold"},
    {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15},
    {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 26},
    {"symbol": "QQQ", "strategy": "tsmom", "months": 12},
]


@pytest.fixture(scope="module")
def cfg():
    return load_limits(ROOT / "config" / "limits.yaml"), load_costs(ROOT / "config" / "costs.yaml")


def test_candidate_returns_on_a_made_up_path(cfg):
    limits, costs = cfg
    rng = random.Random(11)
    n_hist, h = 300, 80
    rs = [rng.gauss(0.0004, 0.01) for _ in range(n_hist + h)]
    rq = [0.9 * s + rng.gauss(0.0002, 0.007) for s in rs]
    bars = pp.make_bars(rs, rq)
    rets = pp.candidate_returns(RULES, bars, n_hist, h, limits, costs)
    assert len(rets) == len(RULES) and all(len(r) == h - 1 for r in rets)      # H sessions: H - 1 returns, as the forward file
    assert all(math.isfinite(x) for r in rets for x in r)
    qh, sh = rets[0], rets[1]
    # session 1 is the cash day of the curve (no return); return i is forward session i + 2's, close to close
    assert qh == pytest.approx(rq[n_hist + 1:n_hist + h], abs=2e-3)
    assert sh == pytest.approx(rs[n_hist + 1:n_hist + h], abs=2e-3)


def test_candidate_returns_equal_the_forward_simulators_curve(cfg):
    """Same engine path as scripts/forward_sim.py: fresh CAPITAL at the first forward session, rule built by paper_rules."""
    limits, costs = cfg
    rng = random.Random(12)
    n_hist, h = 260, 40
    rs = [rng.gauss(0.0004, 0.01) for _ in range(n_hist + h)]
    rq = [0.9 * s + rng.gauss(0.0002, 0.007) for s in rs]
    bars = pp.make_bars(rs, rq)
    import tempfile
    from engine.backtest import run
    from engine.broker import SimBroker
    from engine.ledger import Ledger
    rule = RULES[3]
    with tempfile.TemporaryDirectory() as tmp:
        led = Ledger(Path(tmp) / "l.jsonl")
        br = SimBroker(pp.CAPITAL, limits, costs, led)
        curve = run(paper_rules.build({**rule, "set_on": pp.SYNTH_SET_ON, "reason": "-"}), bars["QQQ"], br, led,
                    bars["QQQ"][n_hist + 1].date, bars["QQQ"][-1].date)
    want = [b.equity / a.equity - 1 for a, b in zip(curve, curve[1:])]
    got = pp.candidate_returns([rule], bars, n_hist, h, limits, costs)[0]
    assert got == want and len(curve) == h


def test_simulate_path_is_seeded_and_both_recipes_run(tmp_path, cfg):
    limits, costs = cfg
    spy, qqq, _ = _files(tmp_path, n_before=260)
    p = pp.tuning_params(spy, qqq)
    for recipe in pp.RECIPES:
        a = pp.simulate_path(recipe, p, 30, random.Random(3), RULES[:2], limits, costs)
        b = pp.simulate_path(recipe, p, 30, random.Random(3), RULES[:2], limits, costs)
        assert a == b and len(a) == 2 and all(len(r) == 29 for r in a)
    with pytest.raises(ValueError):
        pp.simulate_path("nope", p, 30, random.Random(3), RULES[:2], limits, costs)


def test_load_candidates_reads_and_checks_the_file(tmp_path):
    f = tmp_path / "c.yaml"
    f.write_text("- {symbol: SPY, strategy: buyhold}\n- {symbol: QQQ, strategy: trend_weekly, weeks: 26}\n", encoding="utf-8")
    assert pp.load_candidates(f) == [{"symbol": "SPY", "strategy": "buyhold"},
                                     {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 26}]
    f.write_text("- {symbol: SPY, strategy: nonsense}\n", encoding="utf-8")
    with pytest.raises(paper_rules.RulesError):
        pp.load_candidates(f)
    real = pp.load_candidates(ROOT / "config" / "candidates.yaml")
    assert len(real) >= 1 and all(r["symbol"] in ("SPY", "QQQ") for r in real)


def test_load_candidates_refuses_a_symbol_make_bars_does_not_build(tmp_path):
    f = tmp_path / "c.yaml"
    f.write_text("- {symbol: SPY, strategy: buyhold}\n- {symbol: IWM, strategy: buyhold}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="IWM"):
        pp.load_candidates(f)


def test_real_tuning_files_load_through_the_clamped_loader():
    p = pp.tuning_params()
    assert max(p["dates"]) <= CUT and len(p["rs"]) > 2000 and len(p["rs"]) == len(p["rq"])


def test_eight_candidates_on_one_path_of_the_real_tuning_window(cfg):
    limits, costs = cfg
    p = pp.tuning_params()
    rules = pp.load_candidates()
    out = pp.simulate_path("block_shuffle", p, 60, random.Random(20261208), rules, limits, costs)
    assert len(out) == len(rules) and all(len(r) == 59 for r in out)
    assert all(math.isfinite(x) and abs(x) < 0.5 for r in out for x in r)
