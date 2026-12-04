"""Luck panel of the scorecard (plan/08, chunk 08.5, acceptance A6 and A7; docs/specs/loop-log.md "Luck panel").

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
"""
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
from test_loop_scorecard import QQQ, TREND, WEEKLY, days, files, forward, line  # noqa: E402

SKILL = (ROOT / ".claude" / "skills" / "daily-loop" / "SKILL.md").read_text(encoding="utf-8")
KEYS = ["rule", "label", "forward_days", "rules_tried", "rules_tried_note", "forward_return",
        "forward_return_per_year", "backtest_return_per_year", "backtest_window", "backtest_note", "backtest_label",
        "gap_per_year", "lead_days", "mean_daily_lead", "daily_lead_stdev", "alpha", "critical_value", "t_statistic",
        "verdict", "days_needed", "months_needed", "sentence"]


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


# ---- shape ------------------------------------------------------------------------------------

def test_luck_is_a_new_top_level_section_and_the_schema_stays_two():
    out = sc.score(tried(25), fwd(LEAD))
    assert list(out) == ["schema", "forward", "totals", "luck", "changes"]
    assert out["schema"] == 2
    assert list(out["luck"]) == KEYS


def test_every_key_is_there_whatever_the_verdict():
    for f, n in ((fwd(LEAD), 25), (fwd(LEAD, adjustment="raw"), 25), (fwd(LEAD[:5]), 25), (fwd(LEAD), None),
                 (forward([], []), 25)):
        assert list(luck(f, n)) == KEYS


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
    assert lk["months_needed"] is None and lk["days_needed"] is None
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
    assert one["forward_return"] == 0.0 and one["verdict"] == "too early to tell"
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
    days  = smallest N with mean / (s / sqrt(N)) at z = ceil((z * s / mean)^2) = ceil(9.5115^2) = ceil(90.47) = 91
    more  = 91 - 20 = 71 trading days = ceil(71 / 21) = 4 months
    """
    lk = luck(fwd(LEAD), n=25)
    mean, n = 0.001, 20
    s = math.sqrt(20 * 0.003 ** 2 / 19)
    z = statistics.NormalDist().inv_cdf(1 - 0.05 / (2 * 25))
    need = math.ceil((z * s / mean) ** 2)
    assert (need, math.ceil((need - n) / 21)) == (91, 4)
    assert lk["lead_days"] == 20
    assert lk["mean_daily_lead"] == pytest.approx(mean, abs=1e-8)
    assert lk["daily_lead_stdev"] == pytest.approx(s, abs=1e-8)
    assert lk["alpha"] == 0.05
    assert lk["critical_value"] == pytest.approx(z, abs=1e-4)
    assert lk["t_statistic"] == pytest.approx(mean / (s / math.sqrt(n)), abs=1e-4) == pytest.approx(1.453, abs=1e-3)
    assert lk["verdict"] == "more months needed"
    assert lk["days_needed"] == 91 and lk["months_needed"] == 4
    assert lk["sentence"] == ("At this lead it would take about 4 more months before luck is an unlikely "
                              "explanation, counting the 25 rules tried.")


def test_more_rules_tried_means_more_months():
    got = [luck(fwd(LEAD), n=n)["months_needed"] for n in (1, 25, 160, 5000)]
    assert got[0] == 1 and got[1] == 4                      # 1 rule: ceil((1.96 * 3.0779)^2) = 37 days, 17 more
    assert got == sorted(got) and got[3] > got[2] > got[1]


def test_the_lead_is_the_rule_minus_the_benchmark_day_by_day():
    bench = alternating(21, 0.001, 0.001)                   # the benchmark gains 0.1% every day
    rule = alternating(21, 0.005, -0.001)                   # so the leads are +0.4%, -0.2%, as in LEAD
    a, b = luck(fwd(rule, bench)), luck(fwd(LEAD))
    for k in ("mean_daily_lead", "daily_lead_stdev", "t_statistic", "months_needed", "verdict"):
        assert a[k] == pytest.approx(b[k], abs=1e-7), k


def test_a_long_wait_is_also_said_in_years():
    lk = luck(fwd(alternating(21, 0.0201, -0.0199)), n=160)
    assert lk["months_needed"] >= 24
    assert re.search(r"about [\d,]+ more months \(about [\d,]+ years\)", lk["sentence"])


# ---- already significant, no lead, zero variance ----------------------------------------------

def test_a_lead_already_significant():
    # +0.3%, -0.1%: mean 0.001, s = sqrt(20 * 0.002^2 / 19) = 0.0020520, T = 2.179 > 1.960 with one rule tried.
    lk = luck(fwd(STEADY), n=1)
    assert lk["t_statistic"] == pytest.approx(2.179, abs=1e-3)
    assert lk["verdict"] == "luck is an unlikely explanation"
    assert lk["months_needed"] is None and lk["days_needed"] is None
    assert lk["sentence"].startswith("Luck is an unlikely explanation for this lead over SPY after 21 forward days, "
                                     "counting the 1 rule tried.")


def test_the_same_lead_is_not_significant_once_160_rules_were_tried():
    lk = luck(fwd(STEADY), n=160)
    assert lk["verdict"] == "more months needed" and lk["months_needed"] >= 1
    assert "counting the 160 rules tried" in lk["sentence"]


def test_zero_lead_is_no_lead_and_no_months_figure():
    lk = luck(fwd(alternating(21, 0.01, -0.005), alternating(21, 0.01, -0.005)))
    assert lk["mean_daily_lead"] == 0.0 and lk["verdict"] == "no lead"
    assert lk["months_needed"] is None and lk["days_needed"] is None
    assert "no number of months" in lk["sentence"]


def test_negative_lead_is_no_lead():
    lk = luck(fwd(alternating(21, -0.004, 0.002)))
    assert lk["mean_daily_lead"] < 0 and lk["verdict"] == "no lead" and lk["months_needed"] is None


def test_zero_variance_runs_no_test():
    lk = luck(fwd(alternating(21, 0.001, 0.001)))           # the same lead every day
    assert lk["mean_daily_lead"] == pytest.approx(0.001, abs=1e-8) and lk["daily_lead_stdev"] == 0.0
    assert lk["verdict"] is None and lk["t_statistic"] is None and lk["months_needed"] is None
    assert "same" in lk["sentence"]


# ---- benchmark without dividends, or unknown ---------------------------------------------------

@pytest.mark.parametrize("adjustment, word", [("raw", "without dividends"), ("split", "without dividends"),
                                              (None, "price series unknown"), ("old", "price series unknown")])
def test_no_lead_figures_unless_the_benchmark_has_dividends(adjustment, word):
    lk = luck(fwd(LEAD, adjustment=adjustment))
    for k in ("lead_days", "mean_daily_lead", "daily_lead_stdev", "critical_value", "t_statistic", "verdict",
              "days_needed", "months_needed"):
        assert lk[k] is None, k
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
    assert isinstance(lk["months_needed"], int) and isinstance(lk["days_needed"], int)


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
    assert "loop_scorecard: luck: At this lead it would take about 4 more months" in capsys.readouterr().out


def test_cli_without_the_flag_still_writes_the_luck_section(tmp_path, capsys):
    dec, f, out = files(tmp_path, tried(25), fwd(LEAD[:5]))
    assert cli(dec, f, out) == 0
    lk = json.loads(out.read_text(encoding="utf-8"))["luck"]
    assert lk["verdict"] == "too early to tell" and lk["backtest_return_per_year"] is None
    assert "loop_scorecard: luck: Too early to tell: 5 forward days." in capsys.readouterr().out


def test_cli_output_is_byte_identical_for_the_same_inputs(tmp_path):
    dec, f, out = files(tmp_path, tried(160), fwd(LEAD))
    bt = tmp_path / "grid.json"
    bt.write_text(json.dumps(BT), encoding="utf-8")
    assert cli(dec, f, out, bt) == 0
    first = out.read_bytes()
    assert cli(dec, f, out, bt) == 0
    assert out.read_bytes() == first and b"\r" not in first and first.endswith(b"}\n")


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
