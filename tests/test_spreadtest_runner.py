"""The runner of the spread past-data test (plan 44, chunk 44.10, A10): made-up bars, a temp results folder, a fake config.

Nothing here reads a price file or the real results folder."""
import copy
import json
from datetime import date

import pytest

from engine.spreadtest import attempts, rule, runner
from spreadtest_helpers import DAYS, base_limits, bars, closes, options_cfg, pot, series
from synth import make_bars, weekdays


@pytest.fixture
def results(tmp_path):
    return tmp_path / "results" / "spreadtest"


def go(results, **kw):
    args = dict(results_dir=results, bars=bars(), spy_bars=bars()["SPY"], options_cfg=options_cfg(), base_limits=base_limits(),
                pot=pot(), guard_path=results / runner.GUARD_NAME, recorded="2026-12-20")
    args.update(kw)
    return runner.run_experiment(**args)


def rp(tmp_path, v="C", mult=1, b=None, **kw):
    return runner.replay(v, b or bars(), options_cfg(), base_limits(), pot(), mult, tmp_path / f"{v}{mult}.jsonl", **kw)


# ---------------------------------------------------------------- replay
@pytest.mark.parametrize("v", "CD")
def test_replay_builds_a_daily_curve_from_the_pot_and_opens_spreads(tmp_path, v):
    r = rp(tmp_path, v)
    first = rule.params_from_options(v, options_cfg()).min_closes
    assert r["baseline"] == DAYS[first - 1] and r["curve"][0] == (r["baseline"], 2000.0)
    assert [d for d, _ in r["curve"][1:]] == r["dates"] and len(r["curve"]) == len(DAYS) - first + 1
    assert r["trades"] and all(t["underlying"] in runner.ETFS and t["kind"] == rule.KIND[v] for t in r["trades"])
    assert all(t["reason"] in ("target", "stop", "time", "settled", "open_at_end") for t in r["trades"])
    assert r["rule"]["version"] == v and r["rule"]["cost_multiplier"] == 1 and r["rule"]["pot_usd"] == 2000
    # opens are on the first session after a week's last session; closes after the signal
    for t in r["trades"]:
        o = date.fromisoformat(t["open_date"])
        assert DAYS[DAYS.index(o) - 1].isocalendar()[:2] != o.isocalendar()[:2]
        assert t["close_date"] > t["open_date"]


def test_replay_is_the_same_twice(tmp_path):
    a = rp(tmp_path, "D")
    b = runner.replay("D", bars(), options_cfg(), base_limits(), pot(), 1, tmp_path / "second.jsonl")
    assert a["curve"] == b["curve"] and a["trades"] == b["trades"] and a["skips"] == b["skips"]


def test_one_spread_an_etf_and_only_on_week_ends(tmp_path):
    r = rp(tmp_path, "D")
    by = {}
    for t in r["trades"]:
        by.setdefault(t["underlying"], []).append((t["open_date"], t["close_date"]))
    for spans in by.values():
        spans.sort()
        assert all(a[1] <= b[0] for a, b in zip(spans, spans[1:]))     # none opens while the last is open


def test_the_replay_reads_nothing_after_a_day(tmp_path):
    """Change every bar after a cut: the curve up to the cut is the same, and what follows is not."""
    cut = 70
    ser = series()
    wild = {s: c[:cut + 1] + [c[cut] * (3 if i % 2 else 0.4) for i in range(len(c) - cut - 1)] for s, c in ser.items()}
    a = runner.replay("D", bars(), options_cfg(), base_limits(), pot(), 1, tmp_path / "a.jsonl")
    b = runner.replay("D", bars(ser=wild), options_cfg(), base_limits(), pot(), 1, tmp_path / "b.jsonl")
    assert any(t["open_date"] > DAYS[cut].isoformat() for t in a["trades"])
    upto = [(d, e) for d, e in a["curve"] if d <= DAYS[cut]]
    assert upto == [(d, e) for d, e in b["curve"] if d <= DAYS[cut]] and len(upto) > 5
    assert a["curve"] != b["curve"]


def test_sizing_is_the_most_contracts_that_fit_the_three_rooms():
    f = runner._contracts
    lim = {"spread_max_loss_pct": 5, "spread_open_risk_pct": 75}
    assert f(40, 2000, 0, 2000, lim, 1.0) == 2                           # 5% of 2000 = 100: two at 40, not three
    assert f(50, 2000, 0, 2000, lim, 1.0) == 2                           # an exact fit counts
    assert f(101, 2000, 0, 2000, lim, 1.0) == 0                          # not even one: zero_qty
    assert f(40, 2000, 0, 2000, lim, 0.5) == 1                           # de-risk halves the room
    assert f(40, 2000, 1450, 2000, lim, 1.0) == 1                        # 75% room left: 1500 - 1450 = 50
    assert f(40, 2000, 0, 60, lim, 1.0) == 1                             # free cash
    assert f(0, 2000, 0, 2000, lim, 1.0) == 0 and f(40, 0, 0, 2000, lim, 1.0) == 0


def test_a_bigger_pot_trades_more_contracts_inside_the_rooms(tmp_path):
    r = runner.replay("D", bars(), options_cfg(), base_limits(), pot(pot_usd=100000), 1, tmp_path / "big.jsonl")
    assert any(t["contracts"] > 1 for t in r["trades"])
    for t in r["trades"]:
        assert t["contracts"] * t["entry_net"] * 100 <= 100000 * 0.05 * 1.2        # at the entry fill, near the 5% room


def test_a_tiny_room_means_no_trade_and_a_flat_curve(tmp_path):
    r = runner.replay("C", bars(), options_cfg(), base_limits(), pot(), 1, tmp_path / "flat.jsonl", spread_max_loss_pct=0.01)
    assert r["trades"] == [] and {e for _, e in r["curve"]} == {2000.0}
    assert r["skips"].get("no_decision", 0) > 0


def test_the_day_stop_and_halt_come_from_the_pot_and_the_governor(tmp_path):
    r = runner.replay("C", bars(), options_cfg(), base_limits(), pot(), 1, tmp_path / "x.jsonl")
    assert r["halt_date"] is None or r["halt_date"] >= r["baseline"].isoformat()
    lim = runner.build_limits(base_limits(), pot())
    assert (lim["spread_max_loss_pct"], lim["spread_open_risk_pct"], lim["daily_loss_stop_pct"]) == (5, 75, 10)
    assert "daily_loss_stop_usd" not in lim
    assert runner.build_limits(base_limits(), pot(), spread_max_loss_pct=10)["spread_max_loss_pct"] == 10
    assert base_limits().get("spread_max_loss_pct") is None                   # config/limits.yaml is not touched


def test_costs_are_scaled_and_the_volatility_is_not():
    cfg = options_cfg()
    two = runner.scaled_options(cfg, 2)
    assert two["half_spread"] == cfg["half_spread"] * 2 and two["spread"]["leg_half_width_usd"] == cfg["spread"]["leg_half_width_usd"] * 2
    assert two["fees"]["orf_per_contract"] == cfg["fees"]["orf_per_contract"] * 2
    assert two["vol_premium"] == cfg["vol_premium"] and cfg["half_spread"] == options_cfg()["half_spread"]
    for bad in (0, -1, True, float("nan")):
        with pytest.raises(runner.RunRefused):
            runner.scaled_options(cfg, bad)


@pytest.mark.parametrize("v", "CD")
def test_two_x_costs_make_the_same_first_fill_worse(tmp_path, v):
    """The first decision is the same at 1x and 2x and fills worse at 2x: a debit pays more, a credit receives less, and
    the fees a contract are higher. The end of the curve is not compared: dearer fills change the sizes and the later
    trades, and fewer trades on a losing path can end higher (seen when the net-price fill of 44.7 came in)."""
    one, two = rp(tmp_path, v, 1)["trades"][0], rp(tmp_path, v, 2)["trades"][0]
    same = ("underlying", "kind", "right", "width", "open_date", "expiry")
    assert [one[k] for k in same] == [two[k] for k in same]
    if one["kind"] == "debit":
        assert two["entry_net"] > one["entry_net"]
    else:
        assert two["entry_net"] < one["entry_net"]
    assert two["fees_usd"] / two["contracts"] > one["fees_usd"] / one["contracts"]


# ---------------------------------------------------------------- refusals
def test_a_bar_after_the_last_tuning_day_is_refused(tmp_path):
    late = weekdays(date(2024, 10, 1), 80)
    assert late[-1] > date(2024, 12, 2)
    b = bars(days=late)
    with pytest.raises(runner.RunRefused, match="after the last tuning day"):
        rp(tmp_path, "C", b=b)


def test_too_few_bars_is_refused(tmp_path):
    with pytest.raises(runner.RunRefused, match="bars before the window"):
        rp(tmp_path, "C", b=bars(days=DAYS[:40]))


def test_bars_of_another_symbol_or_out_of_order_are_refused(tmp_path):
    b = bars()
    b["SPY"] = make_bars(DAYS, series()["SPY"], symbol="QQQ")
    with pytest.raises(runner.RunRefused, match="a bar of QQQ"):
        rp(tmp_path, "C", b=b)
    b = bars()
    b["SPY"] = tuple(reversed(b["SPY"]))
    with pytest.raises(runner.RunRefused, match="ascend"):
        rp(tmp_path, "C", b=b)


def test_the_measured_costs_must_be_present():
    runner.require_measured_costs(options_cfg())
    for bad in (None, {"leg_half_width_usd": 0.02}, {"leg_half_width_usd": 0.02, "leg_half_width_frac": 0},
                {"leg_half_width_usd": "x", "leg_half_width_frac": 0.03}, {"leg_half_width_usd": 0.02, "leg_half_width_frac": True}):
        with pytest.raises(runner.RunRefused, match="spread"):
            runner.require_measured_costs(options_cfg(spread=bad))


def test_the_pot_file_is_read_as_text_and_refused_when_off(tmp_path):
    p = tmp_path / "pot.yaml"
    p.write_text("pot_usd: 2000\nspread_max_loss_pct: 5\nspread_open_risk_pct: 75\ndaily_loss_stop_pct: 10\n")
    assert runner.load_pot(p) == {"pot_usd": 2000, "spread_max_loss_pct": 5, "spread_open_risk_pct": 75, "daily_loss_stop_pct": 10}
    p.write_text("pot_usd: 2000\nspread_max_loss_pct: 500\nspread_open_risk_pct: 75\ndaily_loss_stop_pct: 10\n")
    with pytest.raises(runner.RunRefused, match="percentage"):
        runner.load_pot(p)
    p.write_text("pot_usd: 2000\n")
    with pytest.raises(runner.RunRefused, match="spread_max_loss_pct"):
        runner.load_pot(p)


def test_load_bars_takes_raw_files_only(tmp_path):
    from spreadtest_helpers import write_raw
    write_raw(tmp_path / "raw")
    got = runner.load_bars(tmp_path / "raw")
    assert set(got) == set(runner.ETFS) and got["SPY"][0].date == DAYS[0] and got["SPY"][0].symbol == "SPY"
    write_raw(tmp_path / "adj", adjustment="dividend")
    with pytest.raises(runner.RunRefused, match="unadjusted"):
        runner.load_bars(tmp_path / "adj")
    write_raw(tmp_path / "late", last_date=date(2024, 12, 3))
    with pytest.raises(runner.RunRefused, match="after"):
        runner.load_bars(tmp_path / "late")
    (tmp_path / "raw" / "iwm_daily.meta.json").unlink()
    with pytest.raises(runner.RunRefused, match="meta"):
        runner.load_bars(tmp_path / "raw")


# ---------------------------------------------------------------- the experiment
def test_the_experiment_writes_attempts_first_and_the_guard_last(results, monkeypatch):
    seen = []
    real = runner.replay

    def spy(*a, **k):
        seen.append((attempts.count(results / "attempts.jsonl"), sorted(p.name for p in results.iterdir() if p.is_file())))
        return real(*a, **k)

    monkeypatch.setattr(runner, "replay", spy)
    out = go(results)
    assert seen and all(n == 2 and files == ["attempts.jsonl"] for n, files in seen)      # two lines before any replay
    assert sorted(p.name for p in results.iterdir() if p.is_file()) == sorted(
        ["attempts.jsonl", runner.GUARD_NAME, runner.REPORT_NAME, runner.TABLE_NAME])
    assert out["result"]["n_attempts"] == 2 and set(out["result"]["versions"]) == {"C", "D"}
    rep = json.loads((results / runner.REPORT_NAME).read_text())
    assert rep["experiment"] == "O-0001" and set(rep["versions"]) == {"C", "D"} and rep["versions"]["C"]["gate"]["1x"]["present"]
    lines = attempts.read(results / "attempts.jsonl")
    assert [d["key"] for d in lines] == ["C", "D"] and all(d["window"]["end"] == DAYS[-1].isoformat() for d in lines)
    tab = json.loads((results / runner.TABLE_NAME).read_text())
    assert tab["gates"] is False and "hypothetical" in tab["label"] and len(tab["rows"]) == 2 * 7
    assert all(r["hypothetical"] for r in tab["rows"])
    key = lambda r: (r["limits"]["spread_max_loss_pct"], r["limits"]["spread_open_risk_pct"], r["limits"]["daily_loss_stop_pct"])  # noqa: E731
    assert {key(r) for r in tab["rows"] if r["version"] == "C"} == {(5, 75, 10), (2.5, 75, 10), (10, 75, 10),
                                                                                         (5, 50, 10), (5, 90, 10), (5, 75, 3), (5, 75, 6)}


def test_a_second_run_is_refused_and_nothing_changes(results):
    go(results)
    before = {p: p.read_bytes() for p in results.rglob("*") if p.is_file() and p.suffix in (".json", ".jsonl", ".done")}
    with pytest.raises(runner.RunRefused, match="run once"):
        go(results)
    assert before == {p: p.read_bytes() for p in results.rglob("*") if p.is_file() and p.suffix in (".json", ".jsonl", ".done")}
    assert attempts.count(results / "attempts.jsonl") == 2


def test_a_run_without_its_guard_path_is_refused(results, tmp_path):
    with pytest.raises(runner.RunRefused, match="guard file path"):
        go(results, guard_path=None)
    with pytest.raises(runner.RunRefused, match="the guard file is"):
        go(results, guard_path=tmp_path / "elsewhere.done")
    assert not results.exists()


def test_a_run_when_the_list_already_holds_the_run_is_refused_even_without_a_guard(results):
    attempts.append_run(results / "attempts.jsonl", [attempts.line("C", {"v": 1}, {"start": "2023-01-03", "end": "2023-02-01"},
                                                                    None, recorded="2026-12-20")])
    with pytest.raises(runner.RunRefused, match="already holds lines"):
        go(results)
    assert attempts.count(results / "attempts.jsonl") == 1


def test_a_third_attempt_is_refused_before_any_replay(results, monkeypatch):
    attempts.append_run(results / "attempts.jsonl", [attempts.line("C", {"v": 1}, {"start": "2023-01-03", "end": "2023-02-01"},
                                                                    None, run="O-0000", recorded="2026-12-20")])
    monkeypatch.setattr(runner, "replay", lambda *a, **k: pytest.fail("replayed after a refused attempt"))
    with pytest.raises(attempts.AttemptsError, match="no third"):
        go(results)
    assert attempts.count(results / "attempts.jsonl") == 1 and not (results / runner.GUARD_NAME).exists()


def test_refusals_before_the_run_make_no_folder(results):
    with pytest.raises(runner.RunRefused, match="spread"):
        go(results, options_cfg=options_cfg(spread=None))
    late = bars(days=weekdays(date(2024, 10, 1), 80))
    with pytest.raises(runner.RunRefused, match="after the last tuning day"):
        go(results, bars=late)
    with pytest.raises(runner.RunRefused, match="after the last tuning day"):
        go(results, spy_bars=late["SPY"])
    with pytest.raises(runner.RunRefused, match="results/spreadtest"):
        go(results.parent / "elsewhere", guard_path=results.parent / "elsewhere" / runner.GUARD_NAME)
    assert not results.exists() and not (results.parent / "elsewhere").exists()


def test_the_run_writes_only_under_its_own_folder(results, tmp_path):
    go(results)
    inside = {p for p in results.rglob("*")}
    assert {p for p in tmp_path.rglob("*")} == inside | {tmp_path / "results", results}
    assert all(results in p.parents or p == results for p in inside)


def test_a_model_priced_label_is_carried_and_cannot_pass(results):
    out = go(results, label=runner.MODEL_PRICED)
    assert out["result"]["label"] == runner.MODEL_PRICED and out["result"]["experiment_pass"] is False


def test_the_limit_variants_are_each_dial_moved_alone():
    v = runner.limit_variants(pot())
    assert v[0] == {"spread_max_loss_pct": 5, "spread_open_risk_pct": 75, "daily_loss_stop_pct": 10} and len(v) == 7
    assert all(sum(1 for k in x if x[k] != v[0][k]) <= 1 for x in v)


def test_the_options_config_given_is_not_changed_by_a_run(results):
    cfg = options_cfg()
    before = copy.deepcopy(cfg)
    go(results, options_cfg=cfg)
    assert cfg == before
