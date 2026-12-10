"""engine/overfit.py (plan/18, chunk 18.2, acceptance A2): DSR, PBO and CSCV, moved from
scripts/analyze_checkin.py with the same numbers.

Made-up series, and check-in 2's stored inputs from results/analysis-checkin2.json (no bars are read).
"""
import json
import math
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import analyze_checkin as ac  # noqa: E402

from engine import overfit  # noqa: E402

STORED = json.loads((ROOT / "results" / "analysis-checkin2.json").read_text(encoding="utf-8"))["part2"]


def test_check_in_2_dsr_numbers_from_its_stored_inputs():
    """DSR 0.90 at N=143 and 0.96 at N=29 (check-in 2), from the inputs the analysis stored."""
    sr = STORED["best_sharpe_ann"] / math.sqrt(252)
    args = (STORED["var_trial_sharpes_daily"], STORED["T_days"], STORED["best_skew"], STORED["best_kurtosis"])
    for n, want in ((143, 0.90), (29, 0.96)):
        got = overfit.dsr(sr, args[0], n, *args[1:])
        assert got == pytest.approx(STORED["dsr"][f"N={n}"]["dsr"], abs=1e-9)
        assert round(got, 2) == want
        e = overfit.expected_max_sharpe(args[0], n) * math.sqrt(252)
        assert e == pytest.approx(STORED["dsr"][f"N={n}"]["expected_max_sharpe_ann"], abs=1e-9)
    f = STORED["focus"]
    got = overfit.dsr(f["sharpe_ann"] / math.sqrt(252), args[0], 143, args[1], f["skew"], f["kurtosis"])
    assert got == pytest.approx(f["dsr"]["N=143"], abs=1e-9)


def test_check_in_2_pbo_is_the_stored_one():
    """PBO 0.76 (check-in 2): 12870 splits of 16 blocks of 140 days, 3 days dropped."""
    c = STORED["cscv"]
    assert round(c["pbo"], 2) == 0.76
    assert c["n_combos"] == math.comb(16, 8) and c["block_days"] == 140 and c["days_dropped"] == 3


def test_cscv_gives_what_the_analysis_script_gave_before_the_move():
    """A pinned run of the pre-move code (analyze_checkin.cscv at e292feb) on a seeded matrix."""
    rnd = random.Random(7)
    m = [[rnd.gauss(0.0003 * (i % 3), 0.01) for _ in range(330)] for i in range(10)]
    assert overfit.cscv(m, 16) == {"pbo": 0.7275058275058275, "pbo_le_median": 0.7275058275058275,
                                   "median_logit": pytest.approx(-0.5596157879354225, abs=1e-12),
                                   "n_combos": 12870, "block_days": 20, "days_used": 320, "days_dropped": 10}
    r = m[0]
    s, k = overfit.skew_kurt(r)
    assert overfit.sharpe(r) == pytest.approx(0.024405572374431923, abs=1e-15)
    assert overfit.dsr(overfit.sharpe(r), 0.0004, 50, 330, s, k) == pytest.approx(0.351366300460627, abs=1e-12)


def test_the_analysis_script_uses_the_engine():
    for name in ("sharpe", "skew_kurt", "psr", "expected_max_sharpe", "dsr", "cscv", "mean", "sd"):
        assert getattr(ac, name) is getattr(overfit, name)
    assert ac.ND is overfit.ND and ac.EULER == overfit.EULER


def test_dsr_of_falls_with_more_trials_and_needs_enough_to_work_with():
    rnd = random.Random(3)
    trials = [[rnd.gauss(0.001 * (i == 0), 0.01) for _ in range(250)] for i in range(8)]
    hi, lo = overfit.dsr_of(trials[0], trials, 2), overfit.dsr_of(trials[0], trials, 200)
    assert 0 <= lo < hi <= 1
    assert overfit.dsr_of(trials[0], trials[:1], 10) is None          # one trial: no spread of Sharpes
    assert overfit.dsr_of(trials[0][:2], trials, 10) is None          # two returns
    assert overfit.dsr_of([0.01] * 50, trials, 10) is None            # no spread
    assert overfit.dsr_of(trials[0], trials, None) is None


def test_pbo_of_picks_blocks_by_length():
    rnd = random.Random(1)
    noise = [[rnd.gauss(0, 0.01) for _ in range(90)] for _ in range(6)]
    assert overfit.pbo_of(noise)["blocks"] == 16                      # 90 // 16 = 5 days a block
    assert overfit.pbo_of([r[:45] for r in noise])["blocks"] == 8
    assert overfit.pbo_of([r[:20] for r in noise])["blocks"] == 4
    assert overfit.pbo_of([r[:19] for r in noise]) is None
    assert overfit.pbo_of(noise[:1]) is None
    edge = [[x + 0.01 for x in noise[0]]] + noise[1:]
    assert overfit.pbo_of(edge)["pbo"] == 0.0


# ---- the scorecard reports them (A2) --------------------------------------------------------------
import loop_scorecard as sc  # noqa: E402

from engine import loop_log, trials  # noqa: E402

QQQ_VT = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}
RULES = [QQQ_VT, {"symbol": "SPY", "strategy": "buyhold"}, {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 26},
         {"symbol": "QQQ", "strategy": "buyhold"}]


def fwd(n, seed=5):
    from datetime import date, timedelta
    days, d = [], date(2026, 12, 3)
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d.isoformat())
        d += timedelta(days=1)
    rnd = random.Random(seed)

    def curve(drift):
        v, out = 2000.0, []
        for x in days:
            out.append([x, round(v, 2)])
            v *= 1 + rnd.gauss(drift, 0.01)
        return out
    res = [{"rule": r, "label": "x", "current": i == 0, "curve": curve(0.0005 * i)} for i, r in enumerate(RULES)]
    return {"forward_start": days[0], "last_date": days[-1], "days": n, "benchmark": "SPY",
            "benchmark_curve": curve(0.0), "results": res}


def change_line(day):
    return {"date": day, "action": "changed", "rule_before": RULES[1], "rule_after": QQQ_VT, "reason": "x",
            "forward_days": 3, "attempt_count": 160}


def test_scorecard_reports_dsr_at_n_and_effective_n_and_pbo():
    f = fwd(60)
    counted = {"n": 160, "distinct": 40, "effective": 12, "cut": 0.7}
    card = sc.score([change_line(f["results"][0]["curve"][10][0])], f, counted=counted)
    o = card["overfit"]
    assert list(card)[-1] == "overfit"
    assert (o["n"], o["distinct"], o["effective"]) == (160, 40, 12)
    rets = [[b[1] / a[1] - 1 for a, b in zip(r["curve"], r["curve"][1:])] for r in f["results"]]
    first = o["rules"][0]
    assert first["current"] is True and first["label"] == "QQQ hold + vol target 15%"
    assert first["dsr_at_n"] == round(overfit.dsr_of(rets[0], rets, 160), 4)
    assert first["dsr_at_n_effective"] == round(overfit.dsr_of(rets[0], rets, 12), 4)
    assert first["dsr_at_n"] <= first["dsr_at_n_effective"]
    assert o["pbo"] == round(overfit.pbo_of(rets)["pbo"], 4) and o["pbo_blocks"] == 8
    ch = card["changes"][0]["overfit"]
    assert ch == {"dsr_at_n": first["dsr_at_n"], "dsr_at_n_effective": first["dsr_at_n_effective"],
                  "n": 160, "effective": 12, "pbo": o["pbo"]}


def test_scorecard_gives_no_figures_under_twenty_days():
    o = sc.score([], fwd(10), counted={"n": 5, "distinct": 5, "effective": 5, "cut": 0.7})["overfit"]
    assert o["pbo"] is None and all(r["dsr_at_n"] is None for r in o["rules"])
    assert "under 20" in o["note"] and o["pbo_note"] == o["note"]


def test_scorecard_without_trials_is_what_it_was():
    f = fwd(30)
    assert "overfit" not in sc.score([change_line("2026-12-08")], f)
    assert "overfit" not in sc.score([change_line("2026-12-08")], f)["changes"][0]


def test_scorecard_cli_reads_the_registry_and_writes_nothing_to_it(tmp_path, capsys):
    f = fwd(30)
    (tmp_path / "f.json").write_text(json.dumps(f))
    reg = tmp_path / "trials.jsonl"
    # the repo's two shakedown backtests end past the tuning edge (24.23); the live registry already holds
    # them, so seed the stored lines directly: a stored line is never re-checked
    reg.write_text("".join(json.dumps(d) + "\n" for d in trials.from_results_dir(ROOT / "results")))
    before = reg.read_bytes()
    assert sc.main(["--decisions", str(tmp_path / "none.jsonl"), "--forward", str(tmp_path / "f.json"),
                    "--out", str(tmp_path / "card.json"), "--trials", str(reg)]) == 0
    assert reg.read_bytes() == before
    card = json.loads((tmp_path / "card.json").read_text())
    want = loop_log.trial_counts(reg, trials.from_forward(f))
    assert card["overfit"]["n"] == want["n"] == len(trials.read(reg)) + len(RULES)
    assert "overfit:" in capsys.readouterr().out


# --- S3-A (plan/24, chunk 24.29, acceptance A55): the two cases in which the luck test fails today.
# These pin TODAY's answers. They are not a statement that the answers are right. The owner's answer
# to the S3-A question (24.5, options a to d) changes these tests: the fix flips them on purpose.

def test_s3a_near_copies_give_the_plain_probabilistic_sharpe_at_n_1000():
    """S3-A case 1 (port of the proof s3-opus/dsr_var0.py, made-up data): identical or near-identical
    trial series have a Sharpe spread of about 0, so the expected best Sharpe by luck is 0 and the
    'deflated' Sharpe is the plain probabilistic Sharpe, whatever N is. Today: about 0.79 at N=1000.
    Once the owner answers S3-A (a or b), this must change: with a noise spread of 1/T the same series
    scores about 0.008."""
    rng = random.Random(3)
    x = [0.004 + rng.gauss(0, 0.01) for _ in range(60)]
    y = [v * 1.0001 for v in x]
    z = [v + 1e-7 for v in x]
    sk, ku = overfit.skew_kurt(x)
    plain = overfit.psr(overfit.sharpe(x), 0, len(x), sk, ku)
    same = overfit.dsr_of(x, [x, list(x), list(x)], 1000)
    near = overfit.dsr_of(x, [x, y, z], 1000)
    assert same == pytest.approx(plain, abs=1e-9)           # no deflation at all
    assert same == pytest.approx(0.7939, abs=1e-3)
    assert near == pytest.approx(0.7939, abs=1e-3)
    assert overfit.dsr_of(x, [x, list(x), list(x)], 2) == pytest.approx(same, abs=1e-9)   # N does not matter
    # What a spread of 1/T (noise) would give, for contrast: far lower.
    assert overfit.dsr(overfit.sharpe(x), 1 / 60, 1000, 60, sk, ku) == pytest.approx(0.0082, abs=1e-3)


def test_s3a_a_lone_strong_challenger_raises_its_own_bar():
    """S3-A case 2 (made-up data): a strong challenger among weak rules widens the spread of Sharpes
    itself, so with the challenger counted in the spread (as scripts/loop_decision.py does today) its
    DSR is lower than when it is judged against those rules alone. Today: about 0.025 against 0.080
    at N=154. Once the owner answers S3-A (a, b or c), the challenger no longer sets its own bar and
    this must change."""
    rng = random.Random(11)
    rules = [[0.0003 + rng.gauss(0, 0.01) for _ in range(60)] for _ in range(5)]
    ch = [0.004 + rng.gauss(0, 0.01) for _ in range(60)]
    assert overfit.sharpe(ch) > max(overfit.sharpe(r) for r in rules)
    among = overfit.dsr_of(ch, rules + [ch], 154)           # today's call in loop_decision: challenger in
    alone = overfit.dsr_of(ch, rules, 154)                  # judged against the other rules only
    assert among < alone
    assert among == pytest.approx(0.0247, abs=1e-3)
    assert alone == pytest.approx(0.0804, abs=1e-3)


# --- 25.15 (A25): rules alike give no PBO (port of p2-sonnet t9.py and p2-opus t_basic.py)

def test_a25_identical_rules_give_pbo_null_with_a_note_not_zero():
    rnd = random.Random(2)
    r = [rnd.gauss(0.001, 0.01) for _ in range(100)]
    p = overfit.pbo_of([r, list(r)])
    assert p["pbo"] is None and p["pbo_le_median"] is None
    assert p["note"] == "rules alike: not known" and p["blocks"] == 16


def test_a25_partial_ties_and_ordinary_rules_keep_their_numbers():
    rnd = random.Random(2)
    r = [rnd.gauss(0.001, 0.01) for _ in range(100)]
    other = [rnd.gauss(0.0, 0.01) for _ in range(100)]
    p = overfit.pbo_of([r, list(r), other])
    assert p["pbo"] is not None and "note" not in p
    noise = [[rnd.gauss(0, 0.01) for _ in range(100)] for _ in range(4)]
    assert overfit.pbo_of(noise)["pbo"] == overfit.cscv(noise, 16)["pbo"]


def test_a25_the_scorecard_shows_null_and_the_note_for_alike_rules():
    f = fwd(40)
    for res in f["results"][1:]:
        res["curve"] = [list(x) for x in f["results"][0]["curve"]]
    o = sc.score([], f, counted={"n": 5, "distinct": 5, "effective": 5, "cut": 0.7})["overfit"]
    assert o["pbo"] is None and o["pbo_blocks"] is None and o["pbo_note"] == "rules alike: not known"


# --- 25.16 (A26): the two PBOs differ with 3 rules on a seeded null series and agree with 4

def test_a26_pbo_and_pbo_le_median_differ_for_3_rules_and_agree_for_4():
    np = pytest.importorskip("numpy")
    for n, differ in ((3, True), (4, False)):
        m = (np.random.default_rng(0).standard_normal((n, 64)) * 0.01).tolist()
        p = overfit.pbo_of(m)
        assert (p["pbo"] != p["pbo_le_median"]) is differ and p["pbo"] <= p["pbo_le_median"]


# ---- 26.22 (MU-A): dsr_of worked out by hand ------------------------------------------------------------

def _hand_series(seed, n=40, drift=0.001, sd_=0.01):
    rnd = random.Random(seed)
    return [drift + rnd.gauss(0, sd_) for _ in range(n)]


def test_mu_a_dsr_of_is_the_dsr_with_the_sample_variance_of_the_trials_sharpes():
    import statistics
    trials = [_hand_series(s, drift=0.0005 * (s + 1)) for s in range(1, 6)]
    for n in (5, 50, 500):
        for ch in trials[:2]:
            # by hand: per-period Sharpe = mean / sample sd; the trials' Sharpes have a sample variance
            sr = lambda r: statistics.fmean(r) / statistics.stdev(r)    # noqa: E731
            var = statistics.variance([sr(r) for r in trials])
            m, T = statistics.fmean(ch), len(ch)
            m2 = sum((v - m) ** 2 for v in ch) / T
            skew = sum((v - m) ** 3 for v in ch) / T / m2 ** 1.5
            kurt = sum((v - m) ** 4 for v in ch) / T / m2 ** 2
            em = ((1 - overfit.EULER) * overfit.ND.inv_cdf(1 - 1 / n)
                  + overfit.EULER * overfit.ND.inv_cdf(1 - 1 / (n * math.e))) * math.sqrt(var)
            den = 1 - skew * sr(ch) + (kurt - 1) / 4 * sr(ch) ** 2
            want = overfit.ND.cdf((sr(ch) - em) * math.sqrt(T - 1) / math.sqrt(den))
            assert overfit.dsr_of(ch, trials, n) == pytest.approx(want, abs=1e-9)


# ---- 32.1 (table 32.1: overfit#95, #142, #155) ----------------------------------------------------------------

# Four blocks of two days (S = 4, T = 8): the in-sample set is two blocks, six combinations.
FLAT = [0, 0, 0, 0, 0.01, -0.01, 0.01, -0.01]       # never trades in the first half, then +1% / -1%
STEADY = [0.01, 0, 0.01, 0] * 2                      # +1% then 0, each block alike


def test_mu3_overfit_95_a_block_with_no_spread_is_never_best_in_sample():
    # STEADY: every block holds +1% and 0, so every in-sample set (4 days) has mean 0.005, sd sqrt(4 * 0.000025 / 3) =
    # 0.005774, Sharpe 0.866 (under 1). FLAT: in blocks 0-1 every day is 0, so its Sharpe is 0 (not 1); with a
    # block of the second half in the set it is +-1% days, mean 0 -> 0. STEADY is best in sample in all six
    # combinations, and out of sample its 0.866 beats FLAT's 0 (or the 0 of a flat set), so rank 2 of 2 and
    # w = 2 / 3: logit ln 2 in every combination, none below 0.
    r = overfit.cscv([FLAT, STEADY], S=4)
    assert r["n_combos"] == 6
    assert r["pbo"] == 0.0
    assert r["pbo_le_median"] == 0.0
    assert r["median_logit"] == pytest.approx(math.log(2), abs=1e-12)           # 0.6931471805599453


# Three rules over the same eight days; the in-sample best by Sharpe and its rank out of sample, per combination
# (in-sample blocks): Sharpe in sample [rule 0, rule 1, rule 2] -> best -> Sharpe out of sample -> rank, logit
# (0,1): [-0.833, 0.387, 1.162] -> rule 2 -> [0.095, -0.199, -0.5] -> lowest, rank 1, w = 1/4, logit -ln 3
# (0,2): [-0.300, 0.146, 0.707] -> rule 2 -> [-0.121, 0.0, 0.199]  -> highest, rank 3, logit +ln 3
# (0,3): [-0.500, 1.225, 0.439] -> rule 1 -> [0.0, -0.783, 0.5]    -> lowest, rank 1, logit -ln 3
# (1,2): [0.0, -0.783, 0.5]     -> rule 2 -> [-0.5, 1.225, 0.439]  -> middle, rank 2, w = 1/2, logit exactly 0
# (1,3): [-0.121, 0.0, 0.199]   -> rule 2 -> [-0.3, 0.146, 0.707]  -> highest, rank 3, logit +ln 3
# (2,3): [0.095, -0.199, -0.5]  -> rule 0 -> [-0.833, 0.387, 1.162] -> lowest, rank 1, logit -ln 3
# Sorted logits: -ln 3, -ln 3, -ln 3, 0, +ln 3, +ln 3.
SIX = [[-0.02, -0.02, -0.02, 0.01, -0.02, 0.03, -0.02, 0.02],
       [0.02, 0.01, 0.0, -0.01, 0.0, -0.02, 0.0, 0.01],
       [0.03, 0.01, 0.02, 0.0, 0.0, 0.0, -0.01, 0.0]]


def test_mu3_overfit_142_the_median_logit_of_an_even_count_is_the_mean_of_the_two_middle_ones():
    # six logits: the 3rd (-ln 3 = -1.0986) and the 4th (0) are the middle two -> -0.5493061443340549 = -ln(3) / 2
    r = overfit.cscv(SIX, S=4)
    assert r["n_combos"] == 6
    assert r["median_logit"] == pytest.approx(-math.log(3) / 2, abs=1e-12)


def test_mu3_overfit_155_a_logit_of_zero_is_not_counted_as_overfit_but_is_in_the_le_median_figure():
    r = overfit.cscv(SIX, S=4)
    assert r["pbo"] == 3 / 6                      # three logits under 0; the one at exactly 0 is not counted
    assert r["pbo_le_median"] == 4 / 6            # three under and one at 0
