"""scripts/sizing_drift.py (25.3, finding P4-A, D55): fixed $2,000 sizing against the simulator's compounding
slice, on seeded synthetic bars only. A measurement; it chooses nothing and changes nothing the paper run trades."""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import sizing_drift as sd  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def small(**kw):
    kw.setdefault("paths", 3)
    kw.setdefault("days", 60)
    kw.setdefault("warmup", 250)
    return sd.measure(seed=7, **kw)


def test_same_seed_prints_the_same_numbers():
    assert sd.render(small()) == sd.render(small())


def test_another_seed_prints_other_numbers():
    assert sd.render(sd.measure(seed=8, paths=3, days=60, warmup=250)) != sd.render(small())


def test_paths_are_seeded_and_the_crash_set_has_three_crashes():
    a, b = sd.make_path(1, 0, 250, 250, crashes=0), sd.make_path(1, 0, 250, 250, crashes=0)
    assert [x.close for x in a] == [x.close for x in b]
    assert len(a) == 500
    c = sd.make_path(1, 0, 250, 250, crashes=3)
    drops = [i for i in range(1, len(c)) if c[i].close / c[i - 1].close < 0.75]
    assert len(drops) == 3 and all(i >= 250 for i in drops)       # in the scored part
    assert all(0 < x.low <= x.open <= x.high and x.low <= x.close <= x.high for x in c)


def test_buyhold_trades_once_when_compounding_and_often_when_fixed():
    r = small()
    bh = [row for row in r["rows"] if row["set"] == "base" and row["rule"] == "buyhold"][0]
    assert bh["compounding"]["days_with_order"] == 1.0
    assert bh["fixed"]["days_with_order"] > 5.0                 # trims gains and tops up losses
    assert bh["fixed"]["dollars_traded"] > bh["compounding"]["dollars_traded"]


def test_every_table_has_the_asked_columns_for_both_rules_and_both_sets():
    r = small()
    assert {(x["set"], x["rule"]) for x in r["rows"]} == {(s, k) for s in ("base", "crash")
                                                          for k in ("buyhold", "trend10")}
    for row in r["rows"]:
        for side in ("fixed", "compounding"):
            assert set(row[side]) == {"days_with_order", "dollars_traded", "final_slice_value", "max_drawdown"}
        assert "drawdown_gap_pp" in row
        assert abs(row["drawdown_gap_pp"] - 100 * (row["fixed"]["max_drawdown"]
                                                   - row["compounding"]["max_drawdown"])) < 1e-9
    out = sd.render(r)
    for word in ("days with an order", "dollars traded", "final slice value", "drawdown gap", "buyhold", "trend10"):
        assert word in out


def test_defaults_are_twenty_paths_of_two_hundred_fifty_days():
    assert (sd.PATHS, sd.DAYS) == (20, 250)
    p = sd.build_parser().parse_args([])
    assert (p.paths, p.days, p.seed) == (20, 250, sd.SEED)


def test_script_reads_no_data_file_and_names_no_holdout():
    src = open(os.path.join(ROOT, "scripts", "sizing_drift.py")).read()
    assert "load_bars_csv" not in src and "holdout" not in src.lower() and not re.search(r"['\"/]data/", src)

