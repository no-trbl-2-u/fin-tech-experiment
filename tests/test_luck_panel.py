"""Luck panel of the scorecard (plan/08, chunk 08.5, acceptance A6 and A7; plan/16, chunks 16.1 to 16.3,
acceptance A1 to A3; docs/specs/loop-log.md "Luck panel").

Made-up curves, decision lines and backtest files built here: no network, no market data, nothing
dated inside the holdout (2024-12-03 to 2026-12-02).

A6, part by part:
- forward days:        test_a6_forward_days_are_reported
- rules tried:         test_a6_rules_tried_is_the_last_decision_lines_count
- backtest-to-forward: test_a6_gap_is_backtest_minus_forward_each_per_year
- the sentence:        test_a6_too_early_sentence_under_twenty_days,
                       test_a6_months_needed_matches_a_hand_computation
A7 (the skill's text):  test_a7_dashboard_shows_the_luck_panel_beside_every_result,
                       test_a7_dashboard_labels_backtests_not_evidence
Plan 16, A1 ("months needed" allows for a 9 in 10 chance to pass, the sentence says so, a hand computation):
                       test_a6_months_needed_matches_a_hand_computation,
                       test_the_floor_is_what_the_panel_gave_before_the_allowance,
                       test_days_to_pass_is_the_handbooks_sample_size_formula,
                       test_the_sentence_says_for_a_9_in_10_chance
Plan 16, A2 (under 60 forward days the panel never says luck is an unlikely explanation):
                       test_a2_a_passing_lead_gets_the_verdict_only_from_sixty_forward_days,
                       test_a2_under_sixty_days_the_sentence_says_the_test_is_not_trusted_yet,
                       test_a2_no_curve_of_under_sixty_days_ever_reads_unlikely
Plan 16, A3 (on a day the rule changes, the panel is about the new rule, or says it has no curve for it):
                       test_a3_change_on_the_last_forward_day_makes_the_panel_about_the_new_rule,
                       test_a3_change_to_a_rule_the_forward_file_does_not_track_says_no_curve,
                       test_a3_change_dated_before_the_last_forward_day_leaves_the_forward_files_mark,
                       test_a3_a_kept_line_leaves_the_forward_files_mark,
                       test_a3_no_decision_lines_leave_the_forward_files_mark,
                       test_a3_the_same_rule_written_two_ways_is_not_a_change,
                       test_a3_changes_totals_and_forward_are_byte_for_byte_what_they_were
"""
import hashlib
import json
import math
import re
import statistics
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import loop_scorecard as sc  # noqa: E402
from test_loop_scorecard import MOM, QQQ, TREND, WEEKLY, days, files, forward, line  # noqa: E402

SKILL = (ROOT / ".claude" / "skills" / "daily-loop" / "SKILL.md").read_text(encoding="utf-8")
KEYS = ["rule", "label", "rule_note", "forward_days", "rules_tried", "rules_tried_note", "forward_return",
        "forward_return_per_year", "backtest_return_per_year", "backtest_window", "backtest_note", "backtest_label",
        "gap_per_year", "lead_days", "mean_daily_lead", "daily_lead_stdev", "alpha", "power",
        "critical_value", "t_statistic", "verdict", "days_needed", "months_needed",
        "days_needed_floor", "months_needed_floor", "sentence"]
NEEDED = ("days_needed", "months_needed", "days_needed_floor", "months_needed_floor")


def curve(returns, start=2000.0):
    """Equities for len(returns) + 1 days: each day's close is the one before times (1 + return)."""
    out = [start]
    for r in returns:
        out.append(out[-1] * (1 + r))
    return out


def alternating(n_days, up, down):
    """A curve of n_days whose daily returns alternate up, down, up, ... (n_days - 1 returns)."""
    return curve([up if i % 2 == 0 else down for i in range(n_days - 1)])


def flat(n_days):
    return [2000.0] * n_days


def fwd(rule_curve, bench=None, adjustment="all", others=()):
    """A forward file whose rule in use (QQQ hold) has `rule_curve`; the benchmark is flat unless given."""
    return forward([(QQQ, rule_curve), *others], bench or flat(len(rule_curve)), adjustment=adjustment)


def tried(n):
    """A decision record whose last line says n rules were ever tried."""
    return [line("2026-12-03", QQQ, QQQ, n)]


def luck(f, n=25, backtest=None):
    return sc.score(tried(n) if n is not None else [], f, backtest)["luck"]


def grid(*rows):
    """A backtest file in the shape scripts/run_grid.py writes: results[].combo and results[].metrics."""
    return {"meta": {"experiment": "9999"},
            "results": [{"combo": c, "metrics": {"cagr": g, "start": a, "end": b, "total_return": 9.99}}
                        for c, g, a, b in rows]}


# 21 days, so 20 daily leads over a flat benchmark: +0.4%, -0.2%, +0.4%, ... The mean is 0.1% a day.
LEAD = alternating(21, 0.004, -0.002)
# The same with +0.3%, -0.1%: the same mean, less spread.
STEADY = alternating(21, 0.003, -0.001)
# STEADY's pattern over 61 days, so 60 daily leads: enough days for a passed test to be trusted (16.2).
STEADY_61 = alternating(61, 0.003, -0.001)


def strong(n_days):
    """+0.3%, +0.1%, +0.3%, ... over a flat benchmark: a lead that passes the test on any 20 days or more,
    with one rule tried and with 160. On 19 leads: mean 0.0021, s 0.0010, T about 8.9 against z 3.605."""
    return alternating(n_days, 0.003, 0.001)


# ---- shape ------------------------------------------------------------------------------------

def test_luck_is_a_top_level_section_and_the_schema_is_three():
    out = sc.score(tried(25), fwd(LEAD))
    assert list(out) == ["schema", "forward", "totals", "luck", "changes", "baselines", "ai_trader"]
    assert out["schema"] == 3            # 3 since 16.1: `days_needed` and `months_needed` changed meaning
    assert list(out["luck"]) == KEYS


def test_the_new_keys_sit_where_the_plan_fixes_them():
    keys = list(luck(fwd(LEAD)))
    assert keys[keys.index("alpha") + 1] == "power"
    assert keys[keys.index("months_needed") + 1:keys.index("months_needed") + 3] == ["days_needed_floor",
                                                                                     "months_needed_floor"]
    assert keys[keys.index("days_needed") + 1] == "months_needed"       # the two old keys did not move apart


def test_every_key_is_there_whatever_the_verdict():
    seen = set()
    for f, n in ((fwd(LEAD), 25), (fwd(LEAD, adjustment="raw"), 25), (fwd(LEAD[:5]), 25), (fwd(LEAD), None),
                 (forward([], []), 25), (fwd(STEADY), 1), (fwd(STEADY_61), 1), (fwd(flat(21)), 25),
                 (fwd(alternating(21, 0.001, 0.001)), 25)):
        lk = luck(f, n)
        assert list(lk) == KEYS
        assert lk["power"] == 0.9 and lk["alpha"] == 0.05            # the two settings are said on every run
        seen.add(lk["verdict"])
    assert seen == {None, "too early to tell", "no lead", "luck is an unlikely explanation", "more months needed"}


def test_the_rule_in_use_is_the_result_marked_current():
    lk = luck(fwd(LEAD, others=[(WEEKLY, flat(21))]))
    assert lk["rule"] == QQQ and lk["label"] == "QQQ hold"


# ---- A6: forward days, rules tried ------------------------------------------------------------

def test_a6_forward_days_are_reported():
    assert luck(fwd(LEAD))["forward_days"] == 21
    assert luck(fwd(LEAD[:5]))["forward_days"] == 5


def test_a6_rules_tried_is_the_last_decision_lines_count():
    lines = [line("2026-12-03", QQQ, QQQ, 154), line("2026-12-04", QQQ, WEEKLY, 160)]
    lk = sc.score(lines, fwd(LEAD, others=[(WEEKLY, flat(21))]))["luck"]
    assert lk["rules_tried"] == 160 and lk["rules_tried_note"] is None


def test_no_decision_lines_means_rules_tried_is_unknown_and_no_test_is_run():
    lk = luck(fwd(LEAD), n=None)
    assert lk["rules_tried"] is None and "no decision lines" in lk["rules_tried_note"]
    assert lk["verdict"] is None and lk["months_needed"] is None and lk["critical_value"] is None
    assert all(lk[k] is None for k in NEEDED)
    assert "not known" in lk["sentence"]
    assert lk["mean_daily_lead"] == pytest.approx(0.001, abs=1e-8)      # the lead itself is still shown


def test_no_decision_lines_still_says_too_early_or_no_lead():
    assert luck(fwd(LEAD[:5]), n=None)["verdict"] == "too early to tell"
    assert luck(fwd(flat(21)), n=None)["verdict"] == "no lead"


# ---- A6: the sentence, under 20 days ----------------------------------------------------------

def test_a6_too_early_sentence_under_twenty_days():
    lk = luck(fwd(LEAD[:5]))
    assert lk["verdict"] == "too early to tell"
    assert lk["sentence"] == "Too early to tell: 5 forward days. Under 20 days the numbers are mostly noise."
    assert all(lk[k] is None for k in NEEDED)
    assert lk["forward_return_per_year"] is None                  # a few days are not annualised


@pytest.mark.parametrize("n, verdict", [(1, "too early to tell"), (19, "too early to tell"),
                                        (20, "more months needed"), (21, "more months needed")])
def test_twenty_forward_days_is_where_too_early_ends(n, verdict):
    lk = luck(fwd(LEAD[:n]))
    assert lk["forward_days"] == n and lk["verdict"] == verdict
    assert (lk["forward_return_per_year"] is None) == (n < 20)


def test_one_day_and_no_days_divide_by_nothing():
    one = luck(fwd([2000.0]))
    assert one["lead_days"] == 0 and one["mean_daily_lead"] is None and one["daily_lead_stdev"] is None
    assert one["forward_return"] is None and one["verdict"] == "too early to tell"     # null, not 0.0 (25.28, A46)
    two = luck(fwd([2000.0, 2010.0]))
    assert two["lead_days"] == 1 and two["mean_daily_lead"] == 0.005 and two["daily_lead_stdev"] is None
    none = luck(forward([], []))
    assert none["forward_days"] == 0 and none["rule"] is None and none["verdict"] is None


# ---- A6: months needed, against a hand computation --------------------------------------------

def test_critical_value_comes_from_the_normal_distribution_and_rises_with_rules_tried():
    # NIST/SEMATECH e-Handbook 1.3.6.7.2, t table, row "infinity": 1.960 at 0.975 and 3.090 at 0.999.
    assert sc.critical_value(1) == pytest.approx(1.960, abs=5e-4)       # 1 - 0.05 / (2 * 1) = 0.975
    assert sc.critical_value(25) == pytest.approx(3.090, abs=5e-4)      # 1 - 0.05 / (2 * 25) = 0.999
    assert sc.critical_value(160) > sc.critical_value(25) > sc.critical_value(1)
    assert sc.critical_value(0) == sc.critical_value(1)                 # never divided by zero


def test_a6_months_needed_matches_a_hand_computation():
    """The documented formula, written out. 20 daily leads, alternately +0.004 and -0.002.

    mean  = 0.001
    s     = sqrt(sum of squared distances from the mean / (n - 1)) = sqrt(20 * 0.003^2 / 19) = 0.0030779
    z     = normal quantile at 1 - 0.05 / (2 * 25) = 0.999 -> 3.0902 (25 rules tried)
    T     = mean / (s / sqrt(20)) = 1.453, not above z: not significant yet

    For a 9 in 10 chance to pass (plan/16, A1). NIST/SEMATECH e-Handbook 7.2.2.2, two-sided test:
    N = (z_{1-alpha/2} + z_{1-beta})^2 * (sigma / delta)^2, with sigma = s, delta = mean, alpha = 0.05 / 25,
    beta = 0.10:
    zp    = normal quantile at 1 - 0.10 = 0.90 -> 1.2816
    days  = ceil(((z + zp) * s / mean)^2) = ceil((4.3718 * 3.0779)^2) = ceil(13.456^2) = ceil(181.07) = 182
    more  = 182 - 20 = 162 trading days = ceil(162 / 21) = 8 months

    The floor, with no allowance (zp left out): the day the same mean and spread would just reach z.
    days  = ceil((z * s / mean)^2) = ceil(9.5115^2) = ceil(90.47) = 91
    more  = 91 - 20 = 71 trading days = ceil(71 / 21) = 4 months
    """
    lk = luck(fwd(LEAD), n=25)
    mean, n = 0.001, 20
    s = math.sqrt(20 * 0.003 ** 2 / 19)
    z = statistics.NormalDist().inv_cdf(1 - 0.05 / (2 * 25))
    zp = statistics.NormalDist().inv_cdf(1 - 0.10)
    assert (z, zp, s / mean) == (pytest.approx(3.0902, abs=5e-5), pytest.approx(1.2816, abs=5e-5),
                                 pytest.approx(3.0779, abs=5e-5))
    need = math.ceil(((z + zp) * s / mean) ** 2)
    floor = math.ceil((z * s / mean) ** 2)
    assert (need, math.ceil((need - n) / 21)) == (182, 8)
    assert (floor, math.ceil((floor - n) / 21)) == (91, 4)
    assert lk["lead_days"] == 20
    assert lk["mean_daily_lead"] == pytest.approx(mean, abs=1e-8)
    assert lk["daily_lead_stdev"] == pytest.approx(s, abs=1e-8)
    assert lk["alpha"] == 0.05 and lk["power"] == 0.9
    assert lk["critical_value"] == pytest.approx(z, abs=1e-4)
    assert lk["t_statistic"] == pytest.approx(mean / (s / math.sqrt(n)), abs=1e-4) == pytest.approx(1.453, abs=1e-3)
    assert lk["verdict"] == "more months needed"
    assert lk["days_needed"] == 182 and lk["months_needed"] == 8
    assert lk["days_needed_floor"] == 91 and lk["months_needed_floor"] == 4
    assert lk["sentence"] == ("At this lead it would take about 8 more months for a 9 in 10 chance that luck is "
                              "then an unlikely explanation, counting the 25 rules tried.")


# What `days_needed` and `months_needed` were before plan/16 (schema 2), read off the panel as 08.5 built it:
# curve, rules tried -> (days, months). 91 and 4 are the 08.5 hand computation; 124 and 5 the 08.5 spec example.
BEFORE_16 = [(LEAD, 1, 37, 1), (LEAD, 25, 91, 4), (LEAD, 160, 124, 5), (LEAD, 5000, 185, 8),
             (STEADY, 25, 41, 1), (STEADY, 160, 55, 2), (STEADY, 5000, 83, 3)]


@pytest.mark.parametrize("eq, m, days_before, months_before", BEFORE_16)
def test_the_floor_is_what_the_panel_gave_before_the_allowance(eq, m, days_before, months_before):
    lk = luck(fwd(eq), n=m)
    assert lk["verdict"] == "more months needed"
    assert (lk["days_needed_floor"], lk["months_needed_floor"]) == (days_before, months_before)
    assert lk["days_needed"] > days_before                  # the allowance always asks for more days


def test_the_allowance_comes_from_the_normal_distribution_never_a_typed_in_number():
    assert sc.POWER == 0.9
    assert sc.power_value() == statistics.NormalDist().inv_cdf(0.9)
    assert sc.power_value() == pytest.approx(1.282, abs=5e-4)           # NIST 7.2.2.2 prints 1.282 for beta 0.10


def test_days_to_pass_is_the_handbooks_sample_size_formula():
    """NIST/SEMATECH e-Handbook 7.2.2.2, read 2026-12-04: N = (z_{1-alpha/2} + z_{1-beta})^2 (sigma / delta)^2.

    Its worked example (one-sided, alpha 0.05, beta 0.10, a shift of one standard deviation):
    (1.645 + 1.282)^2 = 8.567, so 9. Its table, two-sided, alpha 0.05, beta 0.10: 43, 11 and 5 for a shift of
    0.5, 1.0 and 1.5 standard deviations; beta 0.50 (no allowance, the floor): 16 for 0.5.
    """
    q = statistics.NormalDist().inv_cdf
    assert sc.days_to_pass(q(0.95) + q(0.90), 1.0, 1.0) == 9
    assert [sc.days_to_pass(q(0.975) + q(0.90), 1.0, d) for d in (0.5, 1.0, 1.5)] == [43, 11, 5]
    assert sc.days_to_pass(q(0.975) + q(0.50), 1.0, 0.5) == sc.days_to_pass(q(0.975), 1.0, 0.5) == 16
    assert sc.days_to_pass(sc.critical_value(1) + sc.power_value(), 2.0, 1.0) == 43      # sigma / delta is a ratio


def test_more_rules_tried_means_more_months():
    got = [luck(fwd(LEAD), n=n) for n in (1, 25, 160, 5000)]
    # 1 rule: floor ceil((1.96 * 3.0779)^2) = 37 days, 17 more; with the allowance ceil((3.2415 * 3.0779)^2) = 100.
    assert [g["months_needed"] for g in got] == [4, 8, 10, 14]
    assert [g["months_needed_floor"] for g in got] == [1, 4, 5, 8]
    for key in NEEDED:
        col = [g[key] for g in got]
        assert col == sorted(col), key
    assert all(b["days_needed"] > a["days_needed"] and b["days_needed_floor"] > a["days_needed_floor"]
               for a, b in zip(got, got[1:]))


@pytest.mark.parametrize("eq", [LEAD, STEADY, alternating(21, 0.0201, -0.0199), alternating(40, 0.004, -0.002),
                                alternating(120, 0.011, -0.01), curve([0.02, -0.01, 0.0, 0.003, -0.004] * 6)])
def test_months_for_a_9_in_10_chance_are_never_under_the_floor_and_never_fall_with_rules_tried(eq):
    last = None
    for m in (1, 2, 7, 25, 160, 1000, 5000, 10 ** 6):
        lk = luck(fwd(eq), n=m)
        if lk["verdict"] != "more months needed":
            assert all(lk[k] is None for k in NEEDED)
            continue
        assert lk["days_needed"] >= lk["days_needed_floor"] >= lk["lead_days"]
        assert lk["months_needed"] >= lk["months_needed_floor"] >= 1
        now = [lk[k] for k in NEEDED]
        assert last is None or all(b >= a for a, b in zip(last, now)), m
        last = now
    assert last is not None                                  # each curve needs more months for some count


def test_the_sentence_says_for_a_9_in_10_chance():
    for eq, m in ((LEAD, 1), (LEAD, 160), (STEADY, 160), (alternating(21, 0.0201, -0.0199), 160)):
        lk = luck(fwd(eq), n=m)
        assert lk["verdict"] == "more months needed"
        assert re.fullmatch(r"At this lead it would take about ([\d,]+) more months?( \(about [\d,]+ years\))? for a "
                            r"9 in 10 chance that luck is then an unlikely explanation, counting the [\d,]+ rules? "
                            r"tried\.", lk["sentence"]), lk["sentence"]
        said = int(re.search(r"about ([\d,]+) more month", lk["sentence"]).group(1).replace(",", ""))
        assert said == lk["months_needed"] != lk["months_needed_floor"]     # the figure said is never the floor
    for f, m in ((fwd(STEADY), 1), (fwd(LEAD[:5]), 25), (fwd(flat(21)), 25), (fwd(LEAD, adjustment="raw"), 25)):
        assert "9 in 10" not in luck(f, m)["sentence"]       # only a months figure carries the chance


def test_the_lead_is_the_rule_minus_the_benchmark_day_by_day():
    bench = alternating(21, 0.001, 0.001)                   # the benchmark gains 0.1% every day
    rule = alternating(21, 0.005, -0.001)                   # so the leads are +0.4%, -0.2%, as in LEAD
    a, b = luck(fwd(rule, bench)), luck(fwd(LEAD))
    for k in ("mean_daily_lead", "daily_lead_stdev", "t_statistic", "months_needed", "months_needed_floor", "verdict"):
        assert a[k] == pytest.approx(b[k], abs=1e-7), k


def test_a_long_wait_is_also_said_in_years():
    lk = luck(fwd(alternating(21, 0.0201, -0.0199)), n=160)
    assert lk["months_needed"] >= 24
    assert re.search(r"about [\d,]+ more months \(about [\d,]+ years\)", lk["sentence"])


# ---- already significant, no lead, zero variance ----------------------------------------------

def test_a_lead_already_significant():
    # 60 leads of +0.3%, -0.1%: mean 0.001, s = sqrt(60 * 0.002^2 / 59) = 0.0020169, T = 3.841 > 1.960 with one
    # rule tried. 61 forward days: from 60 the passed test is said (16.2).
    lk = luck(fwd(STEADY_61), n=1)
    assert lk["t_statistic"] == pytest.approx(3.841, abs=1e-3)
    assert lk["verdict"] == "luck is an unlikely explanation"
    assert all(lk[k] is None for k in NEEDED)
    assert lk["sentence"] == ("Luck is an unlikely explanation for this lead over SPY after 61 forward days, "
                              "counting the 1 rule tried. The test is rough: it treats every day as independent of "
                              "the others.")


def test_the_same_pass_on_21_days_is_not_called():
    # +0.3%, -0.1% on 20 leads: s = sqrt(20 * 0.002^2 / 19) = 0.0020520, T = 2.179 > 1.960 with one rule tried.
    # Until 16.2 this read "luck is an unlikely explanation".
    lk = luck(fwd(STEADY), n=1)
    assert lk["t_statistic"] == pytest.approx(2.179, abs=1e-3) and lk["critical_value"] == pytest.approx(1.96, abs=1e-4)
    assert lk["verdict"] is None and all(lk[k] is None for k in NEEDED)
    assert "not trusted yet" in lk["sentence"]


# ---- plan 16, A2: under 60 forward days a passed test is not trusted ---------------------------

def test_the_two_day_counts_are_named_constants():
    assert sc.TRUSTED_DAYS == 60 and sc.MIN_DAYS == 20


@pytest.mark.parametrize("m", [1, 160])
@pytest.mark.parametrize("n", [20, 59, 60, 61])
def test_a2_a_passing_lead_gets_the_verdict_only_from_sixty_forward_days(n, m):
    lk = luck(fwd(strong(n)), n=m)
    assert lk["forward_days"] == n and lk["lead_days"] == n - 1 and lk["rules_tried"] == m
    assert lk["t_statistic"] > lk["critical_value"]              # the lead passes the test at every one of them
    assert lk["critical_value"] == pytest.approx(sc.critical_value(m), abs=1e-4)
    assert all(lk[k] is None for k in NEEDED)                    # a months figure goes with "more months needed" only
    assert list(lk) == KEYS
    if n < 60:
        assert lk["verdict"] is None
        assert "unlikely" not in lk["sentence"].lower() and "not trusted yet" in lk["sentence"]
    else:
        assert lk["verdict"] == "luck is an unlikely explanation"
        assert lk["sentence"] == (f"Luck is an unlikely explanation for this lead over SPY after {n} forward days, "
                                  f"counting the {m} rule{'' if m == 1 else 's'} tried. The test is rough: it treats "
                                  f"every day as independent of the others.")


def test_a2_under_sixty_days_the_sentence_says_the_test_is_not_trusted_yet():
    lk = luck(fwd(strong(59)), n=160)
    assert lk["sentence"] == ("The lead over SPY passes the rough test after 59 forward days, counting the 160 rules "
                              "tried, but that is not trusted yet: under 60 forward days the test's bar is too low "
                              "for so few days, and 60 is 1 more day away.")
    lk = luck(fwd(strong(20)), n=1)
    assert lk["sentence"] == ("The lead over SPY passes the rough test after 20 forward days, counting the 1 rule "
                              "tried, but that is not trusted yet: under 60 forward days the test's bar is too low "
                              "for so few days, and 60 is 40 more days away.")
    assert "9 in 10" not in lk["sentence"] and "month" not in lk["sentence"]


@pytest.mark.parametrize("eq", [strong(59), STEADY, alternating(59, 0.003, -0.001), alternating(40, 0.02, 0.019),
                                alternating(59, 0.004, -0.002), curve([0.02, 0.01, 0.0, 0.013, 0.004] * 8)])
def test_a2_no_curve_of_under_sixty_days_ever_reads_unlikely(eq):
    passed = 0
    for days_ in range(1, len(eq) + 1):
        for m in (1, 2, 25, 160, 5000):
            lk = luck(fwd(eq[:days_]), n=m)
            assert lk["verdict"] != "luck is an unlikely explanation", (days_, m)
            assert "Luck is an unlikely explanation" not in lk["sentence"], (days_, m)
            if lk["t_statistic"] is not None and lk["t_statistic"] > lk["critical_value"]:
                passed += 1
                assert lk["verdict"] is None and days_ >= 20
    assert passed                                            # each curve passes the test somewhere under 60 days


def test_sixty_is_counted_in_forward_days_not_in_daily_leads():
    lk = luck(fwd(strong(60)), n=160)                       # 60 forward days are 59 daily leads
    assert (lk["forward_days"], lk["lead_days"]) == (60, 59) and lk["verdict"] == "luck is an unlikely explanation"


def test_under_sixty_days_a_lead_that_does_not_pass_still_needs_more_months():
    # 58 leads of +0.4%, -0.2%: mean 0.001, s = sqrt(58 * 0.003^2 / 57) = 0.0030262, T = 2.517, under z = 3.0902.
    lk = luck(fwd(alternating(59, 0.004, -0.002)), n=25)
    assert lk["t_statistic"] == pytest.approx(2.517, abs=1e-3)
    assert lk["verdict"] == "more months needed"
    s, z, zp = math.sqrt(58 * 0.003 ** 2 / 57), sc.critical_value(25), sc.power_value()
    assert lk["days_needed"] == math.ceil(((z + zp) * s / 0.001) ** 2) == 176
    assert lk["days_needed_floor"] == math.ceil((z * s / 0.001) ** 2) == 88
    assert (lk["months_needed"], lk["months_needed_floor"]) == (6, 2)       # ceil(118 / 21), ceil(30 / 21)
    assert lk["sentence"] == ("At this lead it would take about 6 more months for a 9 in 10 chance that luck is "
                              "then an unlikely explanation, counting the 25 rules tried.")


def test_under_sixty_days_the_other_verdicts_are_as_before():
    early = luck(fwd(strong(19)), n=1)                      # a lead that would pass, on 19 days
    assert early["verdict"] == "too early to tell" and early["critical_value"] is None
    assert early["sentence"] == "Too early to tell: 19 forward days. Under 20 days the numbers are mostly noise."
    assert luck(fwd(flat(40)))["verdict"] == "no lead"
    assert luck(fwd(alternating(40, -0.004, 0.002)))["verdict"] == "no lead"
    unknown = luck(fwd(strong(40)), n=None)                 # no decision lines: the test is not run at all
    assert unknown["verdict"] is None and unknown["critical_value"] is None and "not known" in unknown["sentence"]
    same = luck(fwd(alternating(40, 0.001, 0.001)))
    assert same["verdict"] is None and same["t_statistic"] is None and "same" in same["sentence"]
    raw = luck(fwd(strong(40), adjustment="raw"), n=1)
    assert raw["verdict"] is None and raw["sentence"].startswith("No lead over the benchmark is claimed")


def test_a_passed_test_under_sixty_days_still_shows_the_figures_it_rests_on():
    lk, late = luck(fwd(strong(59)), n=160, backtest=BT), luck(fwd(strong(60)), n=160, backtest=BT)
    for k in ("forward_return", "forward_return_per_year", "backtest_return_per_year", "gap_per_year",
              "mean_daily_lead", "daily_lead_stdev", "critical_value", "t_statistic"):
        assert lk[k] is not None and late[k] is not None, k
    assert lk["critical_value"] == late["critical_value"] == 3.6047


def test_the_same_lead_is_not_significant_once_160_rules_were_tried():
    lk = luck(fwd(STEADY), n=160)
    assert lk["verdict"] == "more months needed" and lk["months_needed"] >= lk["months_needed_floor"] >= 1
    assert "counting the 160 rules tried" in lk["sentence"]


def test_zero_lead_is_no_lead_and_no_months_figure():
    lk = luck(fwd(alternating(21, 0.01, -0.005), alternating(21, 0.01, -0.005)))
    assert lk["mean_daily_lead"] == 0.0 and lk["verdict"] == "no lead"
    assert all(lk[k] is None for k in NEEDED)
    assert "no number of months" in lk["sentence"]


def test_negative_lead_is_no_lead():
    lk = luck(fwd(alternating(21, -0.004, 0.002)))
    assert lk["mean_daily_lead"] < 0 and lk["verdict"] == "no lead" and all(lk[k] is None for k in NEEDED)


def test_zero_variance_runs_no_test():
    lk = luck(fwd(alternating(21, 0.001, 0.001)))           # the same lead every day
    assert lk["mean_daily_lead"] == pytest.approx(0.001, abs=1e-8) and lk["daily_lead_stdev"] == 0.0
    assert lk["verdict"] is None and lk["t_statistic"] is None and all(lk[k] is None for k in NEEDED)
    assert "same" in lk["sentence"]


# ---- benchmark without dividends, or unknown ---------------------------------------------------

@pytest.mark.parametrize("adjustment, word", [("raw", "without dividends"), ("split", "without dividends"),
                                              (None, "price series unknown"), ("old", "price series unknown")])
def test_no_lead_figures_unless_the_benchmark_has_dividends(adjustment, word):
    lk = luck(fwd(LEAD, adjustment=adjustment))
    for k in ("lead_days", "mean_daily_lead", "daily_lead_stdev", "critical_value", "t_statistic", "verdict",
              "days_needed", "months_needed", "days_needed_floor", "months_needed_floor"):
        assert lk[k] is None, k
    assert lk["power"] == 0.9                                              # a setting, not a result
    assert lk["sentence"].startswith("No lead over the benchmark is claimed") and word in lk["sentence"]
    assert "months" not in lk["sentence"]
    assert lk["forward_days"] == 21 and lk["rules_tried"] == 25           # these are not about the benchmark
    assert lk["forward_return"] == luck(fwd(LEAD))["forward_return"]


def test_no_lead_is_claimed_without_dividends_even_under_twenty_days():
    lk = luck(fwd(LEAD[:5], adjustment="raw"))
    assert lk["verdict"] is None and lk["sentence"].startswith("No lead over the benchmark is claimed")


# ---- no rule in use, or several ----------------------------------------------------------------

def test_no_current_rule_says_so_and_nothing_else():
    f = fwd(LEAD)
    f["results"][0]["current"] = False
    lk = sc.score(tried(25), f)["luck"]
    assert lk["rule"] is None and lk["label"] is None and lk["verdict"] is None and lk["forward_return"] is None
    assert all(lk[k] is None for k in NEEDED)
    assert lk["forward_days"] == 21 and lk["rules_tried"] == 25
    assert "No rule is marked as the one in use" in lk["sentence"]
    del f["results"][0]["current"]                           # a file with no such field at all
    assert sc.score(tried(25), f)["luck"]["rule"] is None


def test_several_current_rules_say_so_and_nothing_else():
    f = fwd(LEAD, others=[(WEEKLY, flat(21))])
    f["results"][1]["current"] = True
    lk = sc.score(tried(25), f)["luck"]
    assert lk["rule"] is None and lk["verdict"] is None and "2 rules are marked" in lk["sentence"]


def test_the_same_rule_marked_current_twice_is_one_rule():
    f = fwd(LEAD, others=[({"symbol": "QQQ", "strategy": "buyhold", "months": 3}, LEAD)])   # hold reads no months
    f["results"][1]["current"] = True
    assert sc.score(tried(25), f)["luck"]["verdict"] == "more months needed"


# ---- A6: the backtest-to-forward gap -----------------------------------------------------------

BT = grid(({"symbol": "QQQ", "strategy": "buyhold", "cost_multiplier": 1}, 0.12, "1999-03-10", "2015-12-31"),
          ({"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 26, "cost_multiplier": 1}, 0.5, "1999-03-10",
           "2015-12-31"))


def test_a6_gap_is_backtest_minus_forward_each_per_year():
    lk = luck(fwd(LEAD), backtest=BT)
    ds = days(21)
    span = (sc.date.fromisoformat(ds[-1]) - sc.date.fromisoformat(ds[0])).days
    per_year = (LEAD[-1] / LEAD[0]) ** (365.25 / span) - 1                # the repo's CAGR (engine/metrics.py)
    assert lk["forward_return"] == pytest.approx(LEAD[-1] / LEAD[0] - 1, abs=1e-6)
    assert lk["forward_return_per_year"] == pytest.approx(per_year, abs=1e-6)
    assert lk["backtest_return_per_year"] == 0.12 and lk["backtest_window"] == "1999-03-10 to 2015-12-31"
    assert lk["backtest_note"] is None
    assert lk["gap_per_year"] == pytest.approx(0.12 - per_year, abs=1e-6)


def test_backtest_label_is_always_not_evidence():
    for bt in (None, BT):
        assert luck(fwd(LEAD), backtest=bt)["backtest_label"] == "not evidence: only forward days count"
    assert luck(forward([], []))["backtest_label"] == "not evidence: only forward days count"


def test_backtest_absent_leaves_the_gap_null():
    lk = luck(fwd(LEAD))
    assert lk["backtest_return_per_year"] is None and lk["gap_per_year"] is None
    assert lk["backtest_note"] == "no backtest file was given"
    assert lk["forward_return_per_year"] is not None


def test_backtest_for_another_rule_leaves_the_gap_null():
    bt = grid(({"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 26}, 0.5, "1999-03-10", "2015-12-31"))
    lk = luck(fwd(LEAD), backtest=bt)
    assert lk["backtest_return_per_year"] is None and lk["gap_per_year"] is None
    assert "no result for this rule" in lk["backtest_note"]


def test_backtest_is_matched_with_rule_key_not_by_comparing_dicts():
    f = forward([(TREND, LEAD)], flat(21))                                     # SPY trend, 10 months by default
    bt = grid(({"strategy": "trend", "months": 10, "symbol": "SPY", "cost_multiplier": 1.0}, 0.07, "2016-01-04",
               "2024-12-02"))
    assert sc.score(tried(25), f, bt)["luck"]["backtest_return_per_year"] == 0.07


def test_backtest_rows_that_are_not_the_plain_rule_are_passed_over():
    rows = [({"symbol": "QQQ", "strategy": "buyhold", "cost_multiplier": 2}, 0.01, "1999-03-10", "2015-12-31"),
            ({"symbol": "QQQ", "strategy": "buyhold", "out": "TLT"}, 0.02, "1999-03-10", "2015-12-31"),
            ({"symbol": "QQQ", "strategy": "buyhold", "max_order_pct": 0.5}, 0.03, "1999-03-10", "2015-12-31"),
            ({"symbol": "BTC/USD", "strategy": "buyhold"}, 0.04, "1999-03-10", "2015-12-31")]
    assert "no result for this rule" in luck(fwd(LEAD), backtest=grid(*rows))["backtest_note"]
    lk = luck(fwd(LEAD), backtest=grid(*rows, ({"symbol": "QQQ", "strategy": "buyhold"}, 0.12, "1999-03-10",
                                               "2015-12-31")))
    assert lk["backtest_return_per_year"] == 0.12


def test_two_different_backtests_of_the_rule_give_no_figure():
    same = grid(({"symbol": "QQQ", "strategy": "buyhold"}, 0.12, "1999-03-10", "2015-12-31"),
                ({"symbol": "QQQ", "strategy": "buyhold", "cost_multiplier": 1}, 0.12, "1999-03-10", "2015-12-31"))
    assert luck(fwd(LEAD), backtest=same)["backtest_return_per_year"] == 0.12
    differ = grid(({"symbol": "QQQ", "strategy": "buyhold"}, 0.12, "1999-03-10", "2015-12-31"),
                  ({"symbol": "QQQ", "strategy": "buyhold"}, 0.10, "1986-01-02", "2015-12-31"))
    lk = luck(fwd(LEAD), backtest=differ)
    assert lk["backtest_return_per_year"] is None and "2 different results" in lk["backtest_note"]


def test_a_backtest_that_reaches_the_holdout_is_not_shown():
    ok = grid(({"symbol": "QQQ", "strategy": "buyhold"}, 0.12, "2016-01-04", "2024-12-02"))
    assert luck(fwd(LEAD), backtest=ok)["backtest_return_per_year"] == 0.12
    late = grid(({"symbol": "QQQ", "strategy": "buyhold"}, 0.12, "2016-01-04", "2027-01-04"))
    lk = luck(fwd(LEAD), backtest=late)
    assert lk["backtest_return_per_year"] is None and lk["gap_per_year"] is None
    assert "holdout" in lk["backtest_note"]


def test_under_twenty_days_there_is_a_backtest_figure_but_no_gap():
    lk = luck(fwd(LEAD[:5]), backtest=BT)
    assert lk["backtest_return_per_year"] == 0.12 and lk["gap_per_year"] is None


@pytest.mark.parametrize("field, bt", [
    ("backtest file", []),
    ("backtest results", {"meta": {}}),
    ("backtest results[0]", {"results": [5]}),
    ("backtest results[0].combo", {"results": [{"metrics": {}}]}),
    ("backtest results[0].metrics", {"results": [{"combo": dict(QQQ)}]}),
    ("backtest results[0].metrics.cagr", grid((dict(QQQ), None, "1999-03-10", "2015-12-31"))),
    ("backtest results[0].metrics.cagr", grid((dict(QQQ), True, "1999-03-10", "2015-12-31"))),
    ("backtest results[0].metrics.end", grid((dict(QQQ), 0.1, "1999-03-10", "2015"))),
    ("backtest results[0].metrics.start", grid((dict(QQQ), 0.1, 19990310, "2015-12-31"))),
])
def test_bad_backtest_file_is_refused_by_field_name(field, bt):
    with pytest.raises(sc.ScorecardError) as e:
        sc.score(tried(25), fwd(LEAD), bt)
    assert str(e.value).startswith(field + ":")


# ---- determinism, rounding, inputs -------------------------------------------------------------

def test_numbers_are_rounded():
    lk = luck(fwd(LEAD), backtest=BT)
    for k, places in (("forward_return", 6), ("forward_return_per_year", 6), ("gap_per_year", 6),
                      ("mean_daily_lead", 8), ("daily_lead_stdev", 8), ("critical_value", 4), ("t_statistic", 4)):
        assert lk[k] == round(lk[k], places), k
    assert all(isinstance(lk[k], int) and not isinstance(lk[k], bool) for k in NEEDED)


def test_luck_leaves_its_inputs_alone():
    lines, f, bt = tried(25), fwd(LEAD), json.loads(json.dumps(BT))
    before = json.dumps([lines, f, bt])
    sc.score(lines, f, bt)
    assert json.dumps([lines, f, bt]) == before


def test_the_other_sections_do_not_depend_on_the_backtest():
    lines, f = [line("2026-12-04", QQQ, WEEKLY)], fwd(LEAD, others=[(WEEKLY, flat(21))])
    a, b = sc.score(lines, f), sc.score(lines, f, BT)
    assert all(a[k] == b[k] for k in ("schema", "forward", "totals", "changes"))


# ---- command line ------------------------------------------------------------------------------

def cli(dec, fwd_, out, bt=None):
    return sc.main(["--decisions", str(dec), "--forward", str(fwd_), "--out", str(out)]
                   + (["--backtest", str(bt)] if bt else []))


def test_cli_backtest_flag(tmp_path, capsys):
    dec, f, out = files(tmp_path, tried(25), fwd(LEAD))
    bt = tmp_path / "grid.json"
    bt.write_text(json.dumps(BT), encoding="utf-8")
    assert cli(dec, f, out, bt) == 0
    got = json.loads(out.read_text(encoding="utf-8"))
    assert got == sc.score(tried(25), fwd(LEAD), BT)
    assert got["luck"]["backtest_return_per_year"] == 0.12 and got["luck"]["gap_per_year"] is not None
    assert got["schema"] == 3
    assert ("loop_scorecard: luck: At this lead it would take about 8 more months for a 9 in 10 chance"
            in capsys.readouterr().out)


def test_cli_without_the_flag_still_writes_the_luck_section(tmp_path, capsys):
    dec, f, out = files(tmp_path, tried(25), fwd(LEAD[:5]))
    assert cli(dec, f, out) == 0
    lk = json.loads(out.read_text(encoding="utf-8"))["luck"]
    assert lk["verdict"] == "too early to tell" and lk["backtest_return_per_year"] is None
    assert "loop_scorecard: luck: Too early to tell: 5 forward days." in capsys.readouterr().out


def test_cli_output_is_byte_identical_under_sixty_days_with_a_passed_test(tmp_path, capsys):
    dec, f, out = files(tmp_path, tried(160), fwd(strong(59)))
    assert cli(dec, f, out) == 0                              # information, not a gate: exit 0
    first = out.read_bytes()
    assert cli(dec, f, out) == 0
    assert out.read_bytes() == first == sc.dumps(sc.score(tried(160), fwd(strong(59)))).encode("utf-8")
    got = json.loads(first)
    assert got["schema"] == 3 and list(got["luck"]) == KEYS
    assert '  "verdict": null,' in first.decode("utf-8").split("\n")
    said = capsys.readouterr().out
    assert "loop_scorecard: luck: The lead over SPY passes the rough test after 59 forward days" in said


def test_cli_output_is_byte_identical_for_the_same_inputs(tmp_path):
    dec, f, out = files(tmp_path, tried(160), fwd(LEAD))
    bt = tmp_path / "grid.json"
    bt.write_text(json.dumps(BT), encoding="utf-8")
    assert cli(dec, f, out, bt) == 0
    first = out.read_bytes()
    assert cli(dec, f, out, bt) == 0
    assert out.read_bytes() == first and b"\r" not in first and first.endswith(b"}\n")
    assert first == sc.dumps(sc.score(tried(160), fwd(LEAD), BT)).encode("utf-8")
    lines = first.decode("utf-8").split("\n")
    at = lines.index('  "months_needed": 10,')                # one key per line, in the order the spec fixes
    assert lines[at - 1:at + 3] == ['  "days_needed": 227,', '  "months_needed": 10,', '  "days_needed_floor": 124,',
                                    '  "months_needed_floor": 5,']
    assert '  "power": 0.9,' == lines[lines.index('  "alpha": 0.05,') + 1]


@pytest.mark.parametrize("text, word", [("{not json", "backtest file"), (None, "backtest file"),
                                        ('{"results": 5}', "backtest results")])
def test_cli_bad_backtest_file_exits_two_and_leaves_the_old_output(tmp_path, capsys, text, word):
    dec, f, out = files(tmp_path, tried(25), fwd(LEAD))
    bt = tmp_path / "grid.json"
    if text is not None:
        bt.write_text(text, encoding="utf-8")
    out.parent.mkdir(parents=True)
    out.write_text("old", encoding="utf-8")
    assert cli(dec, f, out, bt) == 2
    err = capsys.readouterr().err
    assert err.startswith("loop_scorecard: bad input: ") and word in err
    assert out.read_text(encoding="utf-8") == "old"
    assert [p.name for p in out.parent.iterdir()] == ["scorecard.json"]


def test_reads_a_grid_file_the_repo_already_has():
    """results/grid-0016.json is a real run_grid.py output on a window that ends in 2015: the shape is the real one."""
    bt = json.loads((ROOT / "results" / "grid-0016.json").read_text(encoding="utf-8"))
    rule = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}
    lk = sc.score(tried(160), forward([(rule, LEAD)], flat(21)), bt)["luck"]
    assert lk["label"] == "QQQ hold + vol target 15%"
    assert lk["backtest_return_per_year"] == pytest.approx(0.104102, abs=1e-6)
    assert lk["backtest_window"] == "1986-01-02 to 2015-12-31" and lk["gap_per_year"] is not None


# ---- plan 16, A3: on a day the rule changes, the panel is about the new rule (16.3) -------------

LAST, DAY_BEFORE = days(21)[-1], days(21)[-2]                # 2026-12-31 and 2026-12-30
# The forward file marks QQQ hold as in use (LEAD) and also tracks QQQ weekly 26 (a lead that passes the test).
CHANGE_DAY = forward([(QQQ, LEAD), (WEEKLY, strong(21))], flat(21))
FORWARD_FIGURES = ("forward_return", "forward_return_per_year", "gap_per_year", "lead_days", "mean_daily_lead",
                   "daily_lead_stdev", "critical_value", "t_statistic", "verdict", *NEEDED)


def record(day, before, after, n=160):
    """Two decision lines: a kept line on the first forward day, then one on `day`."""
    return [line("2026-12-03", before, before, 154), line(day, before, after, n)]


def test_a3_change_on_the_last_forward_day_makes_the_panel_about_the_new_rule():
    lk = sc.score(record(LAST, QQQ, WEEKLY), CHANGE_DAY)["luck"]
    assert lk["rule"] == WEEKLY and lk["label"] == "QQQ weekly 26"
    assert lk["rule_note"] == ("The rule changed on 2026-12-31 from QQQ hold to QQQ weekly 26, and this panel is "
                               "about the new rule.")
    assert list(lk) == KEYS
    # Every figure is the new rule's curve's, exactly what the panel says when the forward file marks that rule.
    marked = forward([(WEEKLY, strong(21)), (QQQ, LEAD)], flat(21))
    want = sc.score(record(LAST, QQQ, WEEKLY), marked)["luck"]
    assert want["rule_note"] is None and want["rule"] == WEEKLY
    assert {k: v for k, v in lk.items() if k != "rule_note"} == {k: v for k, v in want.items() if k != "rule_note"}
    assert lk["forward_return"] == pytest.approx(strong(21)[-1] / 2000.0 - 1, abs=1e-6)
    assert lk["forward_return"] != sc.score(record(LAST, QQQ, QQQ), CHANGE_DAY)["luck"]["forward_return"]
    assert lk["forward_days"] == 21 and lk["rules_tried"] == 160


def test_a3_a_new_rules_curve_of_under_sixty_days_falls_under_the_sixty_day_rule():
    lk = sc.score(record(LAST, QQQ, WEEKLY), CHANGE_DAY)["luck"]
    assert lk["t_statistic"] > lk["critical_value"] and lk["verdict"] is None
    assert "not trusted yet" in lk["sentence"] and "21 forward days" in lk["sentence"]
    early = forward([(QQQ, LEAD[:5]), (WEEKLY, strong(5))], flat(5))
    lk = sc.score(record(days(5)[-1], QQQ, WEEKLY), early)["luck"]
    assert lk["rule"] == WEEKLY and lk["rule_note"] is not None and lk["verdict"] == "too early to tell"


def test_a3_change_to_a_rule_the_forward_file_does_not_track_says_no_curve():
    lk = sc.score(record(LAST, QQQ, MOM), CHANGE_DAY, BT)["luck"]
    assert lk["rule"] == MOM and lk["label"] == "QQQ momentum 12m"
    assert lk["rule_note"] == ("The rule changed on 2026-12-31 from QQQ hold to QQQ momentum 12m, and this panel is "
                               "about the new rule.")
    for k in FORWARD_FIGURES:
        assert lk[k] is None, k
    assert lk["sentence"] == ("The forward file has no curve yet for the rule in use, QQQ momentum 12m, so there is "
                              "no forward return and no luck test for it today.")
    assert list(lk) == KEYS
    assert lk["forward_days"] == 21 and lk["rules_tried"] == 160 and lk["rules_tried_note"] is None
    assert lk["alpha"] == 0.05 and lk["power"] == 0.9
    assert lk["backtest_return_per_year"] is None                # BT holds the replaced rule, not this one
    assert "no result for this rule" in lk["backtest_note"]


@pytest.mark.parametrize("adjustment, n", [("raw", 21), ("all", 5), (None, 21)])
def test_a3_no_curve_is_said_before_anything_else_is_tested(adjustment, n):
    f = forward([(QQQ, LEAD[:n]), (WEEKLY, strong(n))], flat(n), adjustment=adjustment)
    lk = sc.score(record(days(n)[-1], QQQ, MOM), f)["luck"]
    assert lk["rule"] == MOM and lk["verdict"] is None and lk["sentence"].startswith("The forward file has no curve")
    assert all(lk[k] is None for k in FORWARD_FIGURES)


def test_a3_change_dated_before_the_last_forward_day_leaves_the_forward_files_mark():
    lk = sc.score(record(DAY_BEFORE, QQQ, WEEKLY), CHANGE_DAY)["luck"]
    assert lk["rule"] == QQQ and lk["label"] == "QQQ hold" and lk["rule_note"] is None
    assert lk == sc.score(record(DAY_BEFORE, QQQ, QQQ), CHANGE_DAY)["luck"]
    assert sc.score(record(DAY_BEFORE, QQQ, MOM), CHANGE_DAY)["luck"]["rule"] == QQQ     # untracked: still the mark


def test_a3_change_dated_after_the_last_forward_day_also_counts():
    lk = sc.score(record("2027-01-04", QQQ, WEEKLY), CHANGE_DAY)["luck"]
    assert lk["rule"] == WEEKLY and lk["rule_note"].startswith("The rule changed on 2027-01-04 from QQQ hold")


def test_a3_a_kept_line_leaves_the_forward_files_mark():
    lk = sc.score(record(LAST, QQQ, QQQ), CHANGE_DAY)["luck"]
    assert lk["rule"] == QQQ and lk["rule_note"] is None and lk["verdict"] == "more months needed"


def test_a3_no_decision_lines_leave_the_forward_files_mark():
    lk = sc.score([], CHANGE_DAY)["luck"]
    assert lk["rule"] == QQQ and lk["rule_note"] is None and lk["rules_tried"] is None


def test_a3_the_same_rule_written_two_ways_is_not_a_change():
    f = forward([(TREND, LEAD), (WEEKLY, strong(21))], flat(21))               # SPY trend, 10 months by default
    spelled = {"months": 10, "strategy": "trend", "symbol": "SPY"}             # the default written out, other order
    lines = record(LAST, TREND, spelled)
    assert lines[-1]["action"] == "kept" and lines[-1]["rule_after"] != f["results"][0]["rule"]
    lk = sc.score(lines, f)["luck"]
    assert lk["rule"] == TREND and lk["rule_note"] is None                     # the forward file's own spelling
    assert lk == sc.score(record(LAST, TREND, TREND), f)["luck"]
    # And a new rule is found among the curves by rule_key, not by comparing dicts.
    lk = sc.score(record(LAST, QQQ, spelled), forward([(QQQ, LEAD), (TREND, strong(21))], flat(21)))["luck"]
    assert lk["label"] == "SPY trend 10m" and lk["forward_return"] is not None and lk["rule_note"] is not None


def test_a3_a_kept_line_after_the_change_still_names_the_day_the_rule_changed():
    # The rule changed on 12-30; the forward file to 12-31 still marks the old rule; 12-31's line kept the new one.
    lines = [line("2026-12-03", QQQ, QQQ, 154), line(DAY_BEFORE, QQQ, WEEKLY, 160), line(LAST, WEEKLY, WEEKLY, 160)]
    lk = sc.score(lines, CHANGE_DAY)["luck"]
    assert lk["rule"] == WEEKLY
    assert lk["rule_note"] == ("The rule changed on 2026-12-30 from QQQ hold to QQQ weekly 26, and this panel is "
                               "about the new rule.")
    # No changed line in the record explains the difference: the note says what the record says, and no date.
    lk = sc.score([line(LAST, WEEKLY, WEEKLY, 160)], CHANGE_DAY)["luck"]
    assert lk["rule"] == WEEKLY
    assert lk["rule_note"] == ("The decision record's last line (2026-12-31) has QQQ weekly 26 as the rule in use, "
                               "not QQQ hold as the forward file marks, and this panel is about QQQ weekly 26.")


def test_a3_with_no_single_marked_rule_the_panel_still_does_not_guess():
    f = forward([(QQQ, LEAD), (WEEKLY, strong(21))], flat(21))
    f["results"][0]["current"] = False
    lk = sc.score(record(LAST, QQQ, WEEKLY), f)["luck"]
    assert lk["rule"] is None and lk["rule_note"] is None and "No rule is marked" in lk["sentence"]
    lk = sc.score(record(LAST, QQQ, WEEKLY), forward([], []))["luck"]         # a forward file with no days
    assert lk["rule"] is None and lk["rule_note"] is None


def test_a3_the_backtest_figure_follows_the_rule_the_panel_is_about():
    lk = sc.score(record(LAST, QQQ, WEEKLY), CHANGE_DAY, BT)["luck"]          # BT holds both rules
    assert lk["backtest_return_per_year"] == 0.5 and lk["gap_per_year"] is not None
    old_only = grid(({"symbol": "QQQ", "strategy": "buyhold"}, 0.12, "1999-03-10", "2015-12-31"))
    lk = sc.score(record(LAST, QQQ, WEEKLY), CHANGE_DAY, old_only)["luck"]    # the replaced rule's file
    assert lk["backtest_return_per_year"] is None and lk["gap_per_year"] is None
    assert lk["backtest_note"] == "the backtest file has no result for this rule"
    mom = grid(({"symbol": "QQQ", "strategy": "tsmom"}, 0.09, "1999-03-10", "2015-12-31"))
    lk = sc.score(record(LAST, QQQ, MOM), CHANGE_DAY, mom)["luck"]            # no curve, but a backtest row
    assert lk["backtest_return_per_year"] == 0.09 and lk["gap_per_year"] is None and lk["forward_return"] is None


# `forward`, `totals` and `changes` for these inputs, as the scorecard wrote them before 16.3: the SHA-256 of
# `dumps` of the three sections, taken from the code at 81f02e1.
BEFORE_16_3 = [
    ("tracked", lambda: record(LAST, QQQ, WEEKLY), "30120907ed7847cc200f8349574df4a076a3b2c04188d7e636d2438eb4a02915"),
    ("untracked", lambda: record(LAST, QQQ, MOM), "b6b6bcf6e0bfd06d6753adda5ac771d1f6f6758a202cc4449d4a496df3301f71"),
    ("earlier", lambda: record(DAY_BEFORE, QQQ, WEEKLY),
     "1b19fd0addb7138712e200f1b4f327f3683124df2aaae6c8164324f0e2a3a174"),
    ("kept", lambda: record(LAST, QQQ, QQQ), "0e2adea40f40978bad3b6e729c91d06e0f1e3320696e9cde3c8f7bd38c584996"),
    ("none", lambda: [], "971220bded920653bcda361180bec5ef9734a6d34ca342c60b1eef89114eb1bf"),
]


@pytest.mark.parametrize("name, lines, sha", BEFORE_16_3, ids=[b[0] for b in BEFORE_16_3])
def test_a3_changes_totals_and_forward_are_byte_for_byte_what_they_were(name, lines, sha):
    out = sc.score(lines(), CHANGE_DAY)
    view = {k: out[k] for k in ("forward", "totals", "changes")}
    view["changes"] = [{k: v for k, v in c.items() if k != "helped_note"} for c in out["changes"]]   # 25.28 key
    text = sc.dumps(view)
    assert hashlib.sha256(text.encode("utf-8")).hexdigest() == sha
    assert out["schema"] == 3
    assert list(out) == ["schema", "forward", "totals", "luck", "changes", "baselines", "ai_trader"]


def test_a3_rule_note_sits_right_after_label_in_the_written_file(tmp_path, capsys):
    dec, f, out = files(tmp_path, record(LAST, QQQ, MOM), CHANGE_DAY)
    assert cli(dec, f, out) == 0                              # no curve is information, not an error
    first = out.read_bytes()
    assert cli(dec, f, out) == 0 and out.read_bytes() == first
    rows = first.decode("utf-8").split("\n")
    at = rows.index('  "label": "QQQ momentum 12m",')
    assert rows[at + 1].startswith('  "rule_note": "The rule changed on 2026-12-31 from QQQ hold')
    assert rows[at + 2] == '  "forward_days": 21,'
    assert "loop_scorecard: luck: The forward file has no curve yet for the rule in use" in capsys.readouterr().out
    keys = list(json.loads(first)["luck"])
    assert keys == KEYS and keys[keys.index("label") + 1] == "rule_note"


# ---- A7: the skill's text ----------------------------------------------------------------------

def _step(word):
    for m in re.finditer(r"^(\d+)\. \*\*(.*?)\*\*(.*?)(?=^\d+\. \*\*|\Z)", SKILL, re.M | re.S):
        if word.lower() in m.group(2).lower():
            return " ".join(m.group(3).split())
    raise AssertionError(f"no step titled {word!r}")


def test_a7_dashboard_shows_the_luck_panel_beside_every_result():
    text = _step("Dashboard")
    assert re.search(r"luck panel beside every result", text)
    for word in ("`luck.sentence`", "forward days", "rules tried", "gap"):
        assert word in text, word


def test_a7_dashboard_labels_backtests_not_evidence():
    text = _step("Dashboard")
    assert re.search(r"every backtest number.{0,80}not evidence", text)
    assert "not evidence: only forward days count" in text
