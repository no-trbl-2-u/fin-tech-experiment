"""The spread model check (plan 44.3, built ahead): made-up pairs and bars with hand-worked numbers.
Nothing here reads data/options/."""
import csv
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import spread_model_check as smc  # noqa: E402
from engine import options as opt  # noqa: E402

EXP = date(2024, 9, 20)
HEAD = ["date", "symbol", "right", "strike", "open", "high", "low", "close", "volume"]


def write_raw(d, etf="SPY", closes=None, start=date(2024, 5, 1), end=date(2024, 12, 2), adjustment="raw"):
    d.mkdir(parents=True, exist_ok=True)
    with open(d / f"{etf.lower()}_daily.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "open", "high", "low", "close", "volume"])
        day = start
        while day <= end:
            c = (closes or {}).get(day, 100.0)
            w.writerow([day.isoformat(), c, c, c, c, 1000])
            day += timedelta(days=1)
    (d / f"{etf.lower()}_daily.meta.json").write_text(json.dumps({"adjustment": adjustment}))


def occ(root, expiry, right, strike):
    return f"{root}{expiry:%y%m%d}{right}{int(round(strike * 1000)):08d}"


def write_pairs(d, rows, name="spy_2024-09-20.csv"):
    d.mkdir(parents=True, exist_ok=True)
    with open(d / name, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(HEAD)
        for day, root, expiry, right, strike, close, vol in rows:
            w.writerow([day.isoformat(), occ(root, expiry, right, strike), right, strike, close, close, close,
                        close, vol])


def cfg(tmp, vol_premium=0.2):
    c = yaml.safe_load((ROOT / "config" / "options.yaml").read_text())
    c.update(vol_window_days=2, vol_premium_kind="add", vol_premium=vol_premium)
    p = tmp / "options.yaml"
    p.write_text(yaml.safe_dump(c))
    return p


def call_pair(day, lo_close, hi_close, k_lo=95, k_hi=105, expiry=EXP, vol=10, root="SPY"):
    return [(day, root, expiry, "C", k_lo, lo_close, vol), (day, root, expiry, "C", k_hi, hi_close, vol)]


def go(tmp, rows, mode="flat", usd=0.10, share=0.05, name="spy_2024-09-20.csv"):
    write_raw(tmp / "raw")
    write_pairs(tmp / "pairs", rows, name)
    return smc.run(tmp / "pairs", tmp / "raw", usd, share, mode, None, cfg(tmp))


def test_exact_spread_has_zero_error_and_passes(tmp_path):
    # on expiry day the model is intrinsic: 95 call = 5, 105 call = 0, spread 5.00; traded 5.00
    res = go(tmp_path, call_pair(EXP, 5.0, 0.0))
    o = res["errors"]["overall"]
    assert o["count"] == 1 and o["usd"]["median"] == 0 and o["share_of_width"]["p90"] == 0
    assert res["verdict"]["result"] == "PASS"


def test_known_miss_error_and_share(tmp_path):
    # traded 4.40 against model 5.00: error 0.60 dollars, 0.06 of the width 10
    res = go(tmp_path, call_pair(EXP, 4.4, 0.0))
    o = res["errors"]["overall"]
    assert o["usd"]["median"] == pytest.approx(0.6) and o["share_of_width"]["median"] == pytest.approx(0.06)
    assert o["median_signed_usd"] == pytest.approx(-0.6)
    v = res["verdict"]
    assert v["result"] == "MISS" and "fit the moneyness line" in v["action"]


def test_put_pair_orientation(tmp_path):
    # spot 100, puts 95/105: 105 put = 5, 95 put = 0; the spread is high minus low = 5
    rows = [(EXP, "SPY", EXP, "P", 95, 0.0, 10), (EXP, "SPY", EXP, "P", 105, 5.0, 10)]
    res = go(tmp_path, rows)
    assert res["errors"]["overall"]["usd"]["median"] == 0


def test_pass_needs_both_numbers(tmp_path):
    rows = call_pair(EXP, 4.9, 0.0)             # 0.10 dollars, 0.01 share
    assert go(tmp_path, rows, usd=0.10 + 1e-9, share=0.02)["verdict"]["result"] == "PASS"
    assert go(tmp_path, rows, usd=0.05, share=0.02)["verdict"]["result"] == "MISS"
    assert go(tmp_path, rows, usd=0.2, share=0.005)["verdict"]["result"] == "MISS"


def test_flat_model_priced_off_the_config(tmp_path):
    # a day with time left: traded = the model's own price from engine.options, so zero error
    day = date(2024, 8, 1)
    years = opt.years_to_expiry(day, EXP)
    lo = opt.bs_price("C", 100.0, 95.0, years, 0.0, 0.2)
    hi = opt.bs_price("C", 100.0, 105.0, years, 0.0, 0.2)
    res = go(tmp_path, call_pair(day, lo, hi))
    assert res["errors"]["overall"]["usd"]["median"] == pytest.approx(0, abs=1e-9)
    assert res["errors"]["by_days_to_expiry"]["[45,55)"]["count"] == 1


def test_breakdowns_and_counts(tmp_path):
    d2 = date(2024, 9, 19)
    rows = (call_pair(EXP, 5.0, 0.0) + call_pair(d2, 4.0, 0.0, k_lo=96, k_hi=100, vol=3)
            + [(d2, "SPY", EXP, "C", 99, 1.0, 0)])          # a zero-volume leg makes no pair
    res = go(tmp_path, rows)
    e = res["errors"]
    assert e["overall"]["count"] == 2
    assert e["by_etf"]["SPY"]["count"] == 2
    assert e["by_width"]["10"]["count"] == 1 and e["by_width"]["4"]["count"] == 1
    assert e["by_right"]["C"]["count"] == 2
    assert sum(v["count"] for v in e["by_moneyness"].values()) == 2
    assert sum(v["count"] for v in e["by_days_to_expiry"].values()) == 2


def test_flat_scores_check_months_and_reports_fit_apart(tmp_path):
    june = date(2024, 6, 20)
    rows = call_pair(EXP, 5.0, 0.0) + call_pair(june, 50.0, 0.0, expiry=june)   # june row is wildly off
    res = go(tmp_path, rows, name="a.csv")
    assert res["check_month_pair_days"] == 1 and res["fit_month_pair_days"] == 1
    assert res["errors"]["overall"]["usd"]["median"] == 0
    assert res["fit_months_flat_reported_apart"]["usd"]["median"] == pytest.approx(45.0)


def test_fit_is_scored_only_on_check_months(tmp_path):
    june = date(2024, 6, 20)
    chk = call_pair(EXP, 4.4, 0.0)                  # intrinsic on expiry day: line cannot move it; error 0.6
    base = go(tmp_path / "a", chk + call_pair(june, 3.0, 1.0, expiry=date(2024, 7, 19)), mode="fit")
    other = go(tmp_path / "b", chk + call_pair(june, 40.0, 1.0, expiry=date(2024, 7, 19)), mode="fit")
    for r in (base, other):
        assert r["errors"]["overall"]["count"] == 1
        assert r["errors"]["overall"]["usd"]["median"] == pytest.approx(0.6)
        assert r["fit_month_pair_days"] == 1 and r["line"]["fit_pair_days"] == 1
    assert base["verdict"]["result"] == "MISS" and "model-priced, not evidence" in base["verdict"]["action"]
    assert "fit_months_flat_reported_apart" not in base


def test_fit_line_recovers_a_known_line():
    # pair-days priced exactly from vol = base + 0.03 - 0.5 ln(K/S): the fit should find that line
    days = [date(2024, 6, 3) + timedelta(days=i) for i in range(10)]
    obs = []
    for i, d in enumerate(days):
        for k_lo in (90.0, 97.0, 104.0):
            o = {"date": d, "etf": "SPY", "expiry": date(2024, 7, 19), "right": "C", "k_low": k_lo,
                 "k_high": k_lo + 2.0, "width": 2.0, "spot": 100.0, "years": 40 / 365, "rate": 0.0,
                 "base": 0.15 + 0.005 * i, "dte": 40, "c_low": 0, "c_high": 0}
            o["c_low"] = smc._leg(o, k_lo, 0.03, -0.5)
            o["c_high"] = smc._leg(o, k_lo + 2.0, 0.03, -0.5)
            obs.append(o)
    a, b = smc.fit_line(obs)
    err = max(abs(x[0]) for x in smc.errors(obs, a, b))
    assert err < 0.02
    assert abs(a - 0.03) < 0.01 and abs(b + 0.5) < 0.1
    assert max(abs(x[0]) for x in smc.errors(obs, 0.0, 0.0)) > 0.02    # the flat model alone misses


def test_refuses_row_after_the_cut_in_pairs(tmp_path):
    late = date(2024, 12, 3)
    with pytest.raises(smc.CheckError, match="after 2024-12-02"):
        go(tmp_path, call_pair(EXP, 5.0, 0.0) + call_pair(late, 5.0, 0.0))


def test_refuses_row_after_the_cut_in_raw(tmp_path):
    write_raw(tmp_path / "raw", end=date(2024, 12, 3))
    write_pairs(tmp_path / "pairs", call_pair(EXP, 5.0, 0.0))
    with pytest.raises(smc.CheckError, match="holdout is sealed"):
        smc.run(tmp_path / "pairs", tmp_path / "raw", 0.1, 0.05, "flat", None, cfg(tmp_path))


def test_refuses_adjusted_raw(tmp_path):
    write_raw(tmp_path / "raw", adjustment="all")
    write_pairs(tmp_path / "pairs", call_pair(EXP, 5.0, 0.0))
    with pytest.raises(smc.CheckError, match="unadjusted"):
        smc.run(tmp_path / "pairs", tmp_path / "raw", 0.1, 0.05, "flat", None, cfg(tmp_path))


@pytest.mark.parametrize("usd,share", [(None, 0.05), (0.1, None), (None, None), (0, 0.05), (0.1, -1), (float("nan"), 0.1)])
def test_refuses_missing_or_bad_pass_mark(tmp_path, usd, share):
    write_raw(tmp_path / "raw")
    write_pairs(tmp_path / "pairs", call_pair(EXP, 5.0, 0.0))
    with pytest.raises(smc.CheckError, match="pass"):
        smc.run(tmp_path / "pairs", tmp_path / "raw", usd, share, "flat", None, cfg(tmp_path))


def test_main_refuses_without_pass_mark_and_writes_nothing(tmp_path, capsys):
    write_raw(tmp_path / "raw")
    write_pairs(tmp_path / "pairs", call_pair(EXP, 5.0, 0.0))
    out = tmp_path / "res.json"
    base = ["--pairs-dir", str(tmp_path / "pairs"), "--raw-dir", str(tmp_path / "raw"), "--rate", "0",
            "--options-config", str(cfg(tmp_path)), "--json", str(out)]
    assert smc.main(base) == 2 and not out.exists()
    assert "refused" in capsys.readouterr().err
    assert smc.main(base + ["--pass-usd", "0.1", "--pass-share", "0.05"]) == 0
    assert json.loads(out.read_text())["verdict"]["result"] == "PASS"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["options.yaml", "pairs", "raw", "res.json"]


def test_main_will_not_write_under_engine_or_config(tmp_path, capsys):
    assert smc.main(["--pass-usd", "1", "--pass-share", "1", "--json", str(ROOT / "config" / "x.json")]) == 2
    assert not (ROOT / "config" / "x.json").exists()
    assert "will not write" in capsys.readouterr().err


def test_unpriceable_days_are_dropped_and_counted(tmp_path):
    # no raw close that day for QQQ: dropped, counted
    rows = call_pair(EXP, 5.0, 0.0) + call_pair(EXP, 5.0, 0.0, root="QQQ")
    res = go(tmp_path, rows)
    assert res["dropped_unpriceable"] == 1 and res["pair_days"] == 1
