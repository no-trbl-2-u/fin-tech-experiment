import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import forward_sim as fs  # noqa: E402

from engine import baselines as bl  # noqa: E402
from engine import paper_rules  # noqa: E402
from engine.fetch import Row, meta_path, write_bars  # noqa: E402

from helpers import costs, relaxed_limits
from synth import weekdays, write_csv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def setup(tmp_path, last_n_forward=10):
    ds = weekdays(date(2025, 6, 2), 400)
    ds = [d for d in ds if d < fs.FORWARD_START][-300:] + [d for d in ds if d >= fs.FORWARD_START][:last_n_forward]
    for sym, k in (("SPY", 1.0), ("QQQ", 1.5)):
        write_csv(tmp_path / f"{sym}.csv", ds, [100 + k * i * 0.1 for i in range(len(ds))])
    (tmp_path / "c.yaml").write_text(yaml.safe_dump([{"symbol": "SPY", "strategy": "buyhold"},
                                                     {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 4}]))
    (tmp_path / "r.yaml").write_text("symbol: QQQ\nstrategy: buyhold\nset_on: 2026-12-04\nreason: x\n")
    (tmp_path / "lim.yaml").write_text(yaml.safe_dump(relaxed_limits()))
    (tmp_path / "cost.yaml").write_text(yaml.safe_dump(costs()))
    return ds


def default_now(tmp_path):
    """00:10 UTC the day after the benchmark file's last day: that session is complete, the file is not stale, and
    a crypto bar of the last day is already known (26.3)."""
    last = (tmp_path / "SPY.csv").read_text().strip().split("\n")[-1].split(",")[0]
    return f"{(date.fromisoformat(last) + timedelta(days=1)).isoformat()}T00:10:00"


def run(tmp_path, *extra, now=None):
    now = now or default_now(tmp_path)
    return fs.main(["--now", now, "--bars-dir", str(tmp_path), "--out", str(tmp_path / "o.json"), "--candidates",
                    str(tmp_path / "c.yaml"), "--rules", str(tmp_path / "r.yaml"), "--limits",
                    str(tmp_path / "lim.yaml"), "--costs", str(tmp_path / "cost.yaml"), *extra])


def test_scores_only_after_holdout(tmp_path):
    import json
    setup(tmp_path)
    assert run(tmp_path) == 0
    r = json.loads((tmp_path / "o.json").read_text())
    assert r["days"] == 10 and r["forward_start"] == "2026-12-03"
    assert [x["label"] for x in r["results"]] == ["QQQ hold", "SPY hold", "QQQ weekly 4"]
    assert r["results"][0]["current"] and not r["results"][1]["current"]
    for x in r["results"]:
        assert x["curve"][0][0] >= "2026-12-03"
    assert r["results"][0]["total_return"] > r["results"][1]["total_return"]
    spy = r["results"][1]                       # SPY hold is the benchmark, run the same way
    assert spy["total_return"] == spy["benchmark_return"]
    assert r["benchmark_curve"][0][0] == "2026-12-03"


def test_incomplete_bar_is_dropped(tmp_path):
    import json
    ds = setup(tmp_path, last_n_forward=3)
    last = ds[-1]
    assert run(tmp_path, now=f"{last.isoformat()}T15:00:00") == 0      # mid-session on the last day
    r = json.loads((tmp_path / "o.json").read_text())
    assert r["days"] == 2 and r["last_date"] == ds[-2].isoformat()


def test_no_forward_days_yet(tmp_path):
    import json
    setup(tmp_path, last_n_forward=0)
    assert run(tmp_path) == 0
    r = json.loads((tmp_path / "o.json").read_text())
    assert r["days"] == 0 and r["results"] == []


def test_repo_candidates_valid():
    c = fs.candidates(os.path.join(ROOT, "config", "candidates.yaml"), os.path.join(ROOT, "config", "paper_rules.yaml"))
    assert c[0][1] is True and len(c) >= 2


# ---- 08.4: which price series the benchmark and each rule's symbol came from --------------------

def fetched(tmp_path, sym, ds, k, feed="iex", adjustment="all"):
    """Replace setup's bare CSV with made-up bars written the way scripts/fetch_bars.py writes them:
    the CSV and its <SYMBOL>.meta.json, through the repo's own write_bars."""
    rows = [Row(d, c, c + 1, c - 1, c, 1000.0) for d, c in ((d, 100 + k * i * 0.1) for i, d in enumerate(ds))]
    write_bars(rows, tmp_path / f"{sym}.csv", sym, feed, adjustment, overwrite=True)


def out(tmp_path):
    return json.loads((tmp_path / "o.json").read_text())


@pytest.mark.parametrize("adjustment", ["all", "dividend"])
def test_bars_fetched_with_dividends_read_dividends_true(tmp_path, adjustment):
    ds = setup(tmp_path)
    fetched(tmp_path, "SPY", ds, 1.0, adjustment=adjustment)
    fetched(tmp_path, "QQQ", ds, 1.5, adjustment=adjustment)
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert r["benchmark_series"] == {"symbol": "SPY", "feed": "iex", "adjustment": adjustment, "dividends": True}
    assert r["series"] == {"SPY": r["benchmark_series"],
                           "QQQ": {"symbol": "QQQ", "feed": "iex", "adjustment": adjustment, "dividends": True}}


@pytest.mark.parametrize("adjustment", ["raw", "split"])
def test_bars_fetched_without_dividends_read_dividends_false(tmp_path, adjustment):
    ds = setup(tmp_path)
    fetched(tmp_path, "SPY", ds, 1.0, feed="sip", adjustment=adjustment)
    assert run(tmp_path) == 0
    assert out(tmp_path)["benchmark_series"] == {"symbol": "SPY", "feed": "sip", "adjustment": adjustment,
                                                 "dividends": False}


UNKNOWN = {"symbol": "SPY", "feed": "unknown", "adjustment": "unknown", "dividends": None}


def test_bars_without_metadata_read_unknown_never_true(tmp_path):
    setup(tmp_path)                                         # bare CSVs: no meta file beside them
    assert not os.path.exists(meta_path(tmp_path / "SPY.csv"))
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert r["benchmark_series"] == UNKNOWN
    assert r["series"]["QQQ"] == {**UNKNOWN, "symbol": "QQQ"}


@pytest.mark.parametrize("meta", [
    "{not json",
    "[1, 2]",
    json.dumps({"symbol": "SPY", "feed": "iex"}),                                   # no adjustment
    json.dumps({"symbol": "SPY", "feed": "iex", "adjustment": "total"}),            # not one fetch_bars takes
    json.dumps({"symbol": "SPY", "feed": "iex", "adjustment": ["all"]}),
    json.dumps({"symbol": "QQQ", "feed": "iex", "adjustment": "all"}),              # describes another symbol
    json.dumps({"symbol": "SPY", "feed": "iex", "adjustment": "all", "asset_class": "crypto"}),  # ignored there
], ids=["not-json", "not-object", "no-adjustment", "bad-adjustment", "list", "other-symbol", "crypto"])
def test_unreadable_metadata_reads_unknown_never_true(tmp_path, meta):
    setup(tmp_path)
    (tmp_path / "SPY.meta.json").write_text(meta)
    assert run(tmp_path) == 0
    assert out(tmp_path)["benchmark_series"] == UNKNOWN


def test_metadata_without_a_feed_keeps_its_adjustment(tmp_path):
    setup(tmp_path)
    (tmp_path / "SPY.meta.json").write_text(json.dumps({"symbol": "SPY", "adjustment": "all"}))
    assert run(tmp_path) == 0
    assert out(tmp_path)["benchmark_series"] == {"symbol": "SPY", "feed": "unknown", "adjustment": "all",
                                                 "dividends": True}


def test_series_lists_every_symbol_loaded_and_records_a_mismatch_as_it_is(tmp_path):
    ds = setup(tmp_path)
    fetched(tmp_path, "SPY", ds, 1.0, adjustment="all")
    fetched(tmp_path, "QQQ", ds, 1.5, adjustment="raw")
    assert run(tmp_path) == 0                               # the simulation records; the scorecard refuses
    r = out(tmp_path)
    assert sorted(r["series"]) == ["QQQ", "SPY"] == sorted({x["rule"]["symbol"] for x in r["results"]} | {"SPY"})
    assert r["series"]["SPY"]["dividends"] is True and r["series"]["QQQ"]["dividends"] is False
    assert r["benchmark_series"] == r["series"][r["benchmark"]]


def test_no_forward_days_still_names_the_benchmark_series(tmp_path):
    ds = setup(tmp_path, last_n_forward=0)
    fetched(tmp_path, "SPY", ds, 1.0)
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert r["days"] == 0 and r["benchmark_series"]["dividends"] is True and r["series"] == {"SPY": r["benchmark_series"]}


def test_series_fields_are_added_and_nothing_else_changes(tmp_path, capsys):
    ds = setup(tmp_path)
    assert run(tmp_path) == 0
    bare = out(tmp_path)
    for sym, k in (("SPY", 1.0), ("QQQ", 1.5)):
        fetched(tmp_path, sym, ds, k)
    assert run(tmp_path) == 0
    full = out(tmp_path)
    assert list(full) == ["forward_start", "last_date", "days", "benchmark", "benchmark_series", "series",
                          "results", "benchmark_curve", "benchmark_result", "costs_used", "cost_model", "opens",
                          "baselines", "last_bars", "shadow"]
    drop = ("benchmark_series", "series")
    assert {k: v for k, v in full.items() if k not in drop} == {k: v for k, v in bare.items() if k not in drop}
    assert "benchmark SPY: feed iex, adjustment all, dividends yes" in capsys.readouterr().out


# ---- 15.1: the fixed baselines, scored beside the candidates and apart from `results` ------------

IDS = ["spy-trend", "spy-vol-target", "dual-momentum", "btc-trend"]
OLD_KEYS = ["forward_start", "last_date", "days", "benchmark", "benchmark_series", "series", "results",
            "benchmark_curve"]
COST_KEYS = ["costs_used", "cost_model"]            # 14.3: after every older field, before `opens`
TAX_KEYS = ["benchmark_result"]                     # 14.5: just after `benchmark_curve`, and only when it is there
RAN_KEYS = ["id", "label", "symbols", "parameters", "status", "total_return", "max_drawdown", "fills", "refusals",
            "curve"]
IDLE_KEYS = ["id", "label", "symbols", "parameters", "status", "reason"]


def keys(b):
    """A baseline row's keys without 20.9's `costs_assumed`, which only the crypto baseline has, last."""
    return [k for k in b if k not in ("costs_assumed", "max_drawdown_all_days")]


def wavy(tmp_path, ds, syms=(("SPY", 1.0), ("QQQ", 1.5))):
    """Replace setup's straight lines with closes that rise and wobble, so rules trade and differ."""
    import math
    for sym, k in syms:
        write_csv(tmp_path / f"{sym}.csv", ds,
                  [round(100 + k * i * 0.1 + 6 * k * math.sin(i / 7.0), 4) for i in range(len(ds))])


def test_baselines_are_listed_apart_from_results_and_marked(tmp_path, capsys):
    setup(tmp_path)
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert [b["id"] for b in r["baselines"]] == IDS
    assert [b["status"] for b in r["baselines"]] == ["ran", "ran", "no bars", "no bars"]   # no IWM, IEF or BTC/USD file
    dates = [d for d, _ in r["benchmark_curve"]]
    for b, entry in zip(r["baselines"], bl.BASELINES):
        assert (b["label"], b["symbols"], b["parameters"]) == (entry.label, list(entry.symbols),
                                                               dict(entry.parameters))
        assert "current" not in b and "rule" not in b           # never the rule in use, never a paper rule
        if b["status"] == "ran":
            assert keys(b) == RAN_KEYS
            assert [d for d, _ in b["curve"]] == dates          # on the benchmark curve's dates
            assert b["curve"][0][1] == 2000.0                   # the candidates' starting capital
            assert isinstance(b["fills"], int) and isinstance(b["refusals"], int)
        else:
            assert keys(b) == IDLE_KEYS and b["reason"]
    assert len(r["results"]) == 3 and all("id" not in x for x in r["results"])
    text = capsys.readouterr().out
    for b in r["baselines"]:
        assert f"baseline {b['label']}: " in text
    assert text.count(": no bars (") == 2 and "not built" not in text


def test_a_baseline_is_scored_with_the_candidates_capital_limits_and_costs(tmp_path):
    """Each SPY baseline, written as a candidate too, gets the candidate's exact numbers."""
    ds = setup(tmp_path, last_n_forward=15)
    wavy(tmp_path, ds)
    twins = {"spy-trend": {"symbol": "SPY", "strategy": "trend", "months": 10},
             "spy-vol-target": {"symbol": "SPY", "strategy": "buyhold", "vol_target": 0.15}}
    (tmp_path / "c.yaml").write_text(yaml.safe_dump(list(twins.values())))
    (tmp_path / "cost.yaml").write_text(yaml.safe_dump(costs(half_spread_bps=2.0, slippage_bps=3.0)))
    (tmp_path / "lim.yaml").write_text(yaml.safe_dump(relaxed_limits(max_order_usd=500)))   # refuses a full buy
    assert run(tmp_path) == 0
    r = out(tmp_path)
    rows = {json.dumps(x["rule"], sort_keys=True): x for x in r["results"]}
    for b in r["baselines"][:2]:
        twin = rows[json.dumps(twins[b["id"]], sort_keys=True)]
        assert b["status"] == "ran"
        for k in ("total_return", "max_drawdown", "fills", "refusals", "curve"):
            assert b[k] == twin[k], (b["id"], k)
    assert sum(b["refusals"] for b in r["baselines"][:2]) > 0   # the limits file really was applied
    (tmp_path / "lim.yaml").write_text(yaml.safe_dump(relaxed_limits()))
    assert run(tmp_path) == 0
    free = out(tmp_path)["baselines"]
    assert all(b["refusals"] == 0 and b["fills"] > 0 for b in free[:2])
    assert free[0]["curve"] != r["baselines"][0]["curve"]


def test_every_existing_field_is_byte_for_byte_the_same_with_and_without_baselines(tmp_path, monkeypatch):
    ds = setup(tmp_path, last_n_forward=15)
    wavy(tmp_path, ds)
    for sym, k in (("SPY", 1.0), ("QQQ", 1.5)):
        (tmp_path / f"{sym}.meta.json").write_text(json.dumps({"symbol": sym, "feed": "iex", "adjustment": "all"}))

    def text_without_baselines():
        full = json.loads((tmp_path / "o.json").read_text())      # dicts keep the file's key order
        assert list(full) == OLD_KEYS + TAX_KEYS + COST_KEYS + ["opens", "baselines", "last_bars", "shadow"]
        return (json.dumps({k: v for k, v in full.items() if k not in ("baselines", "last_bars", "shadow")}, indent=1),
                full["baselines"])

    assert run(tmp_path) == 0
    with_text, with_list = text_without_baselines()
    monkeypatch.setattr(bl, "BASELINES", ())
    assert run(tmp_path) == 0
    without_text, without_list = text_without_baselines()
    assert without_list == [] and len(with_list) == 4
    assert with_text == without_text
    assert (tmp_path / "o.json").read_text().startswith(without_text[:-2])    # the old fields come first, unchanged


@pytest.mark.parametrize("cands, rules", [
    ("[]\n", "symbol: QQQ\nstrategy: buyhold\nset_on: 2026-12-04\nreason: x\n"),
    ("", "symbol: QQQ\nstrategy: tsmom\nmonths: 3\nset_on: 2026-12-04\nreason: x\n"),
    (yaml.safe_dump([{"symbol": "SPY", "strategy": "trend", "months": 10},
                     {"symbol": "SPY", "strategy": "trend", "months": 3},
                     {"symbol": "SPY", "strategy": "buyhold", "vol_target": 0.5}]),
     "symbol: SPY\nstrategy: buyhold\nvol_target: 0.15\nset_on: 2026-12-04\nreason: x\n"),
], ids=["empty-list", "empty-file", "same-settings-as-a-baseline"])
def test_the_baselines_are_the_same_whatever_the_candidates_and_rules_files_hold(tmp_path, cands, rules):
    ds = setup(tmp_path, last_n_forward=15)
    wavy(tmp_path, ds)
    assert run(tmp_path) == 0
    want = out(tmp_path)["baselines"]
    (tmp_path / "c.yaml").write_text(cands)
    (tmp_path / "r.yaml").write_text(rules)
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert r["baselines"] == want and [b["status"] for b in want[:2]] == ["ran", "ran"]
    assert [x["current"] for x in r["results"]].count(True) == 1 and not any("current" in b for b in r["baselines"])


def test_a_candidate_with_a_baseline_key_is_refused(tmp_path):
    setup(tmp_path)
    for value in (True, "spy-trend", False):
        (tmp_path / "c.yaml").write_text(yaml.safe_dump([{"symbol": "SPY", "strategy": "trend", "months": 10,
                                                          "baseline": value}]))
        with pytest.raises(paper_rules.RulesError, match="baseline"):
            run(tmp_path)


def test_a_rules_file_with_a_baseline_key_is_refused(tmp_path):
    setup(tmp_path)
    (tmp_path / "r.yaml").write_text("symbol: SPY\nstrategy: trend\nmonths: 10\nbaseline: spy-trend\n"
                                     "set_on: 2026-12-04\nreason: x\n")
    with pytest.raises(paper_rules.RulesError, match="baseline"):
        run(tmp_path)


def test_no_flag_changes_the_list(tmp_path):
    setup(tmp_path)
    for flag in ("--baselines", "--baseline", "--no-baselines"):
        with pytest.raises(SystemExit) as e:
            run(tmp_path, flag, "spy-trend")
        assert e.value.code == 2


def test_bars_too_short_for_a_baseline_read_no_bars_and_the_run_still_exits_0(tmp_path, capsys):
    ds = weekdays(date(2025, 6, 2), 400)
    ds = [d for d in ds if d < fs.FORWARD_START][-40:] + [d for d in ds if d >= fs.FORWARD_START][:10]
    setup(tmp_path)
    wavy(tmp_path, ds)                                          # about two months of SPY before the first forward day
    assert run(tmp_path) == 0
    r = out(tmp_path)
    trend, vol = r["baselines"][:2]
    assert trend["status"] == "no bars" and keys(trend) == IDLE_KEYS and "SPY" in trend["reason"]
    assert vol["status"] == "ran"                               # 22 closes are enough for the volatility target
    assert len(r["results"]) == 3 and r["days"] == 10           # the candidates are still scored
    assert f"baseline {trend['label']}: no bars" in capsys.readouterr().out


def test_a_missing_bars_file_reads_no_bars_and_the_candidates_are_still_scored(tmp_path):
    ds = setup(tmp_path)
    os.remove(tmp_path / "SPY.csv")
    cands = [({"symbol": "QQQ", "strategy": "buyhold"}, True)]
    r = fs.simulate(cands, tmp_path, relaxed_limits(), costs(), bench="QQQ",
                    now=datetime_utc(2027, 6, 1))
    assert [b["status"] for b in r["baselines"]] == ["no bars"] * 4
    assert all("SPY" in b["reason"] and keys(b) == IDLE_KEYS for b in r["baselines"][:3])     # dual momentum reads SPY first
    assert [b["reason"] for b in r["baselines"]] == ["SPY: no bars file"] * 3 + ["BTC/USD: no bars file"]
    assert len(r["results"]) == 1 and r["results"][0]["curve"][-1][0] == ds[-1].isoformat()
    assert "SPY" not in r["series"]


def test_a_baselines_bars_never_add_to_series(tmp_path):
    setup(tmp_path)
    (tmp_path / "c.yaml").write_text(yaml.safe_dump([{"symbol": "QQQ", "strategy": "buyhold"}]))
    r = fs.simulate(fs.candidates(tmp_path / "c.yaml", None), tmp_path, relaxed_limits(), costs(), bench="QQQ",
                    now=datetime_utc(2027, 6, 1))
    assert list(r["series"]) == ["QQQ"]                         # SPY was loaded for the baselines only
    assert [b["status"] for b in r["baselines"][:2]] == ["ran", "ran"]


def test_no_forward_days_lists_the_baselines_with_nothing_scored(tmp_path):
    setup(tmp_path, last_n_forward=0)
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert list(r) == [k for k in OLD_KEYS if k != "benchmark_curve"] + COST_KEYS + ["opens", "baselines", "last_bars", "shadow"]
    assert [b["status"] for b in r["baselines"]] == ["no bars"] * 4
    assert all(keys(b) == IDLE_KEYS for b in r["baselines"])
    assert all(b["reason"] == "no forward days yet" for b in r["baselines"])


def test_no_baseline_scores_a_day_before_the_first_forward_day(tmp_path):
    setup(tmp_path)
    assert run(tmp_path) == 0
    for b in out(tmp_path)["baselines"][:2]:
        assert b["curve"][0][0] == "2026-12-03" and min(d for d, _ in b["curve"]) >= "2026-12-03"


def datetime_utc(y, m, d):
    from datetime import datetime, timezone
    return datetime(y, m, d, tzinfo=timezone.utc)


def test_an_unreadable_file_or_other_forward_dates_read_no_bars(tmp_path):
    ds = setup(tmp_path)
    cands = [({"symbol": "QQQ", "strategy": "buyhold"}, True)]

    def statuses():
        r = fs.simulate(cands, tmp_path, relaxed_limits(), costs(), bench="QQQ", now=datetime_utc(2027, 6, 1))
        assert len(r["results"]) == 1 and [b["status"] for b in r["baselines"][2:]] == ["no bars", "no bars"]
        return [(b["status"], b["reason"]) for b in r["baselines"][:2]]

    write_csv(tmp_path / "SPY.csv", ds[:-1], [100 + i * 0.1 for i in range(len(ds) - 1)])   # one forward day short
    assert statuses() == [("no bars", "SPY: its forward dates are not the benchmark's")] * 2
    (tmp_path / "SPY.csv").write_text("date,open,high,low,close,volume\n2026-12-03,oops,1,1,1,1\n")
    for status, reason in statuses():
        assert status == "no bars" and reason.startswith("SPY: bars file not readable")


# ---- 14.1: the opens of every symbol loaded, for the gap report (scripts/sim_gap.py) -------------

def test_opens_lists_date_and_open_for_each_forward_day_of_each_symbol_loaded(tmp_path):
    ds = setup(tmp_path)
    for sym, k in (("SPY", 1.0), ("QQQ", 1.5)):                 # opens that are not the closes
        rows = [Row(d, 50 + k * i, 500.0, 1.0, 100 + k * i * 0.1, 1000.0) for i, d in enumerate(ds)]
        write_bars(rows, tmp_path / f"{sym}.csv", sym, "iex", "all", overwrite=True)
    assert run(tmp_path) == 0
    r = out(tmp_path)
    forward = [(i, d) for i, d in enumerate(ds) if d >= fs.FORWARD_START]
    assert len(forward) == 10 == r["days"]
    assert r["opens"] == {"SPY": [[d.isoformat(), 50 + 1.0 * i] for i, d in forward],
                          "QQQ": [[d.isoformat(), 50 + 1.5 * i] for i, d in forward]}
    assert [d for d, _ in r["opens"]["SPY"]] == [d for d, _ in r["benchmark_curve"]]
    for rows in r["opens"].values():
        assert all(isinstance(o, float) for _, o in rows)
        assert min(d for d, _ in rows) == "2026-12-03"          # no day before the first forward day


def test_opens_sits_before_baselines_and_every_existing_field_is_byte_for_byte_the_same(tmp_path, monkeypatch):
    ds = setup(tmp_path, last_n_forward=15)
    wavy(tmp_path, ds)
    for sym, k in (("SPY", 1.0), ("QQQ", 1.5)):
        (tmp_path / f"{sym}.meta.json").write_text(json.dumps({"symbol": sym, "feed": "iex", "adjustment": "all"}))

    def text_without_opens():
        text = (tmp_path / "o.json").read_text()
        full = json.loads(text)                                  # dicts keep the file's key order
        assert list(full) == OLD_KEYS + TAX_KEYS + COST_KEYS + ["opens", "baselines", "last_bars", "shadow"]
        return text, json.dumps({k: v for k, v in full.items() if k != "opens"}, indent=1), full["opens"]

    assert run(tmp_path) == 0
    text, with_text, opens = text_without_opens()
    monkeypatch.setattr(fs, "forward_opens", lambda load: {})    # the file as it was before the field
    assert run(tmp_path) == 0
    _, without_text, none = text_without_opens()
    assert none == {} and sorted(opens) == ["QQQ", "SPY"] and len(opens["SPY"]) == 15
    assert with_text == without_text                             # nothing else depends on `opens`
    old = json.dumps({k: v for k, v in json.loads(text).items() if k in OLD_KEYS}, indent=1)
    assert text.startswith(old[:-2])                             # the old fields come first, unchanged
    tail = {k: json.loads(text)[k] for k in ("baselines", "last_bars", "shadow")}         # `shadow` since 18.8
    assert text.endswith(json.dumps(tail, indent=1)[1:])


def test_opens_has_no_bar_that_is_not_complete_and_is_there_with_no_forward_days(tmp_path):
    ds = setup(tmp_path, last_n_forward=3)
    assert run(tmp_path, now=f"{ds[-1].isoformat()}T15:00:00") == 0     # mid-session on the last day
    r = out(tmp_path)
    assert [d for d, _ in r["opens"]["SPY"]] == [d.isoformat() for d in ds[-3:-1]] and r["days"] == 2
    setup(tmp_path, last_n_forward=0)
    assert run(tmp_path) == 0
    assert out(tmp_path)["opens"] == {"SPY": []}                 # loaded, and no forward day yet


def test_opens_takes_in_a_symbol_loaded_for_a_baseline_only(tmp_path):
    setup(tmp_path)
    cands = [({"symbol": "QQQ", "strategy": "buyhold"}, True)]
    r = fs.simulate(cands, tmp_path, relaxed_limits(), costs(), bench="QQQ", now=datetime_utc(2027, 6, 1))
    assert list(r["series"]) == ["QQQ"] and list(r["opens"]) == ["QQQ", "SPY"]
    assert list(r)[-6:] == COST_KEYS + ["opens", "baselines", "last_bars", "shadow"]
    os.remove(tmp_path / "SPY.csv")                              # a file that cannot be loaded has no opens
    r = fs.simulate(cands, tmp_path, relaxed_limits(), costs(), bench="QQQ", now=datetime_utc(2027, 6, 1))
    assert list(r["opens"]) == ["QQQ"]


# ---- 14.3: each rule at base and doubled costs, and the fragile mark (plan/14, acceptance A2) -----

RESULT_KEYS = ["rule", "label", "current", "total_return", "max_drawdown", "benchmark_return",
               "benchmark_max_drawdown", "beats_return", "drawdown_ok", "fills", "refusals", "curve"]
STRESSED_KEYS = ["cost_multiplier", "total_return", "max_drawdown", "benchmark_return", "beats_return"]
CHOPPY = {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 2}       # trades most weeks
AHEAD = {"symbol": "IWM", "strategy": "buyhold"}
BEHIND = {"symbol": "DIA", "strategy": "buyhold"}
SPY_HOLD = {"symbol": "SPY", "strategy": "buyhold"}
BASE_COSTS = dict(half_spread_bps=20.0, slippage_bps=10.0)               # 30 bps a fill; doubled, 60


def sweep_setup(tmp_path, cost=None, forward=60):
    """Made-up bars: SPY creeps up; QQQ climbs three weeks and falls one, so the weekly rule trades often
    and leads SPY by a little; IWM climbs fast; DIA falls. The rule in use is the choppy one."""
    ds = weekdays(date(2025, 6, 2), 500)
    ds = [d for d in ds if d < fs.FORWARD_START][-300:] + [d for d in ds if d >= fs.FORWARD_START][:forward]
    qqq, p, weeks = [], 100.0, {}
    for d in ds:
        w = weeks.setdefault(tuple(d.isocalendar())[:2], len(weeks))
        p *= 1.004 if w % 4 != 3 else 0.996
        qqq.append(round(p, 4))
    write_csv(tmp_path / "SPY.csv", ds, [100 + 0.01 * i for i in range(len(ds))])
    write_csv(tmp_path / "QQQ.csv", ds, qqq)
    write_csv(tmp_path / "IWM.csv", ds, [100 + 0.2 * i for i in range(len(ds))])
    write_csv(tmp_path / "DIA.csv", ds, [100 - 0.02 * i for i in range(len(ds))])
    (tmp_path / "c.yaml").write_text(yaml.safe_dump([AHEAD, BEHIND, SPY_HOLD]))
    (tmp_path / "r.yaml").write_text("symbol: QQQ\nstrategy: trend_weekly\nweeks: 2\nset_on: 2026-12-04\nreason: x\n")
    (tmp_path / "lim.yaml").write_text(yaml.safe_dump(relaxed_limits()))
    (tmp_path / "cost.yaml").write_text(yaml.safe_dump(costs(**(BASE_COSTS if cost is None else cost))))
    return ds


def by_rule(r):
    return {json.dumps(x["rule"], sort_keys=True): x for x in r["results"]}


def pick(r, rule):
    return by_rule(r)[json.dumps(rule, sort_keys=True)]


def test_a_rule_that_trades_often_and_leads_by_less_than_its_doubled_costs_is_fragile(tmp_path):
    sweep_setup(tmp_path)
    assert run(tmp_path) == 0
    x = pick(out(tmp_path), CHOPPY)
    assert x["fills"] >= 5                                              # it trades often; SPY held fills once
    assert x["beats_return"] is True and x["total_return"] > x["benchmark_return"]
    s = x["stressed"]
    assert list(s) == STRESSED_KEYS and s["cost_multiplier"] == 2
    assert s["beats_return"] is False and s["total_return"] < s["benchmark_return"]
    assert x["fragile"] is True
    # the lead at base costs is smaller than what doubling the costs takes off the rule, net of the benchmark
    lead = x["total_return"] - x["benchmark_return"]
    extra = (x["total_return"] - s["total_return"]) - (x["benchmark_return"] - s["benchmark_return"])
    assert 0 < lead < extra


def test_a_rule_that_leads_at_both_cost_levels_is_not_fragile(tmp_path):
    sweep_setup(tmp_path)
    assert run(tmp_path) == 0
    x = pick(out(tmp_path), AHEAD)
    assert x["beats_return"] is True and x["stressed"]["beats_return"] is True and x["fragile"] is False
    assert x["stressed"]["total_return"] < x["total_return"]            # the doubled costs were paid


def test_a_rule_behind_at_base_costs_has_no_fragile_mark(tmp_path):
    sweep_setup(tmp_path)
    assert run(tmp_path) == 0
    x = pick(out(tmp_path), BEHIND)
    assert x["beats_return"] is False and x["fragile"] is None
    assert list(x["stressed"]) == STRESSED_KEYS and x["stressed"]["beats_return"] is False   # still shown at doubled


def test_spy_held_ties_the_benchmark_at_both_levels_and_is_not_fragile(tmp_path):
    sweep_setup(tmp_path)
    assert run(tmp_path) == 0
    x = pick(out(tmp_path), SPY_HOLD)
    s = x["stressed"]
    assert x["total_return"] == x["benchmark_return"] and s["total_return"] == s["benchmark_return"]
    assert x["beats_return"] is True and s["beats_return"] is True and x["fragile"] is False   # a tie counts, as before
    assert s["benchmark_return"] < x["benchmark_return"]                # the benchmark was run again at doubled costs


def test_stressed_is_the_same_rule_and_benchmark_run_at_doubled_costs(tmp_path):
    """A second file made with a costs file holding twice the numbers gives, as its base figures, the first
    file's `stressed` figures: the rule and SPY held were both run again, through the same engine."""
    sweep_setup(tmp_path)
    assert run(tmp_path) == 0
    first = out(tmp_path)
    sweep_setup(tmp_path, cost={k: 2 * v for k, v in BASE_COSTS.items()})
    assert run(tmp_path) == 0
    twice = by_rule(out(tmp_path))
    assert len(first["results"]) == 4
    for key, x in by_rule(first).items():
        t = twice[key]
        assert x["stressed"] == {"cost_multiplier": 2, "total_return": t["total_return"],
                                 "max_drawdown": t["max_drawdown"], "benchmark_return": t["benchmark_return"],
                                 "beats_return": t["beats_return"]}, key


def test_fragile_follows_the_two_beats_and_nothing_else(tmp_path):
    for cost in (dict(BASE_COSTS), {}, dict(half_spread_bps=40.0, slippage_bps=40.0)):
        sweep_setup(tmp_path, cost=cost)
        assert run(tmp_path) == 0
        for x in out(tmp_path)["results"]:
            want = None if not x["beats_return"] else not x["stressed"]["beats_return"]
            assert x["fragile"] is want, (cost, x["label"])
    # at no cost at all, doubling changes nothing: the stressed figures are the base ones and nothing is fragile
    sweep_setup(tmp_path, cost={})
    assert run(tmp_path) == 0
    for x in out(tmp_path)["results"]:
        assert (x["stressed"]["total_return"], x["stressed"]["max_drawdown"]) == (x["total_return"], x["max_drawdown"])
        assert x["fragile"] is not True


def test_costs_used_and_cost_model_name_the_costs_and_sit_before_opens(tmp_path):
    from engine import broker
    sweep_setup(tmp_path)
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert list(r) == OLD_KEYS + TAX_KEYS + COST_KEYS + ["opens", "baselines", "last_bars", "shadow"]
    assert r["costs_used"] == costs(**BASE_COSTS) == yaml.safe_load((tmp_path / "cost.yaml").read_text())
    assert r["cost_model"] == broker.COST_MODEL == 2 and type(r["cost_model"]) is int
    crypto = {"fee_taker_bps": 25, "fee_maker_bps": 15, "half_spread_bps": 5, "slippage_bps": 5}
    sweep_setup(tmp_path, cost=dict(BASE_COSTS, short_term_tax_rate=0.5, crypto=crypto), forward=0)
    assert run(tmp_path) == 0
    r = out(tmp_path)                                                   # no forward days: still named
    assert list(r) == [k for k in OLD_KEYS if k != "benchmark_curve"] + COST_KEYS + ["opens", "baselines", "last_bars", "shadow"]
    assert r["costs_used"] == costs(**BASE_COSTS, short_term_tax_rate=0.5, crypto=crypto)   # base values, not doubled
    assert r["cost_model"] == 2 and r["results"] == []


def test_the_sweep_adds_keys_and_every_field_that_existed_before_is_unchanged(tmp_path, monkeypatch):
    sweep_setup(tmp_path)
    for sym in ("SPY", "QQQ", "IWM", "DIA"):
        (tmp_path / f"{sym}.meta.json").write_text(json.dumps({"symbol": sym, "feed": "iex", "adjustment": "all"}))

    def without_the_sweep():
        full = json.loads((tmp_path / "o.json").read_text())             # dicts keep the file's key order
        assert list(full) == OLD_KEYS + TAX_KEYS + COST_KEYS + ["opens", "baselines", "last_bars", "shadow"]
        for x in full["results"]:
            assert list(x) == RESULT_KEYS + ["stressed", "fragile",      # the two new keys come last,
                                             "realised_pnl", "start_equity", "end_equity",   # then 14.5's three
                                             "weights"]                                     # then 26.13's
        old = {k: v for k, v in full.items() if k not in COST_KEYS}
        old["results"] = [{k: x[k] for k in RESULT_KEYS} for x in full["results"]]
        return json.dumps(old, indent=1), full

    assert run(tmp_path) == 0
    with_text, full = without_the_sweep()
    costs_in = yaml.safe_load((tmp_path / "cost.yaml").read_text())
    assert full["costs_used"] == costs_in                                # the base run was not given doubled costs
    monkeypatch.setattr(fs, "STRESS_MULTIPLIER", 7)                      # another doubled run entirely
    assert run(tmp_path) == 0
    other_text, other = without_the_sweep()
    assert other["results"][0]["stressed"] != full["results"][0]["stressed"]
    assert other["results"][0]["stressed"]["cost_multiplier"] == 7
    assert with_text == other_text                                       # no older field depends on the second run
    assert other["baselines"] == full["baselines"] and other["opens"] == full["opens"]
    for b in full["baselines"]:                                          # the baselines are not stressed here
        assert "stressed" not in b and "fragile" not in b
    # the older fields, pinned against the engine run directly at the base costs, with no sweep in sight
    from datetime import datetime, timezone
    from engine import paper_rules as pr
    from engine.data import load_bars_csv
    from engine.metrics import compute
    now = datetime(2027, 6, 1, tzinfo=timezone.utc)
    last = date.fromisoformat(full["last_date"])
    for x in full["results"]:
        bars = tuple(b for b in load_bars_csv(str(tmp_path / f"{x['rule']['symbol']}.csv"), symbol=x["rule"]["symbol"])
                     if b.known_at <= now)
        curve, fills, refusals = fs._run(pr.build({**x["rule"], "set_on": fs.FORWARD_START, "reason": "-"}), bars,
                                         last, relaxed_limits(), costs_in)
        m = compute([(p.date, p.equity) for p in curve])
        assert (x["total_return"], x["max_drawdown"], x["fills"], x["refusals"]) == (
            m["total_return"], m["max_drawdown"], fills, refusals)
        assert x["curve"] == [[p.date.isoformat(), round(p.equity, 2)] for p in curve]


def test_the_costs_passed_in_are_not_altered_by_the_doubled_run(tmp_path):
    sweep_setup(tmp_path)
    mine = costs(**BASE_COSTS, crypto={"fee_taker_bps": 25, "fee_maker_bps": 15, "half_spread_bps": 5,
                                       "slippage_bps": 5})
    before = json.dumps(mine)
    r = fs.simulate([(CHOPPY, True)], tmp_path, relaxed_limits(), mine, now=datetime_utc(2027, 6, 1))
    assert json.dumps(mine) == before and r["costs_used"] == mine and r["costs_used"] is not mine
    assert r["results"][0]["fragile"] is True


def test_the_command_line_shows_the_doubled_run_and_the_fragile_mark(tmp_path, capsys):
    sweep_setup(tmp_path)
    assert run(tmp_path) == 0
    r = out(tmp_path)
    x = pick(r, CHOPPY)
    text = next(t for t in capsys.readouterr().out.splitlines() if x["label"] + ":" in t)
    s = x["stressed"]
    assert f"at 2x costs {s['total_return']:+.2%} vs SPY {s['benchmark_return']:+.2%}" in text
    assert text.rstrip().endswith("FRAGILE")
    assert run(tmp_path) == 0
    shown = capsys.readouterr().out
    assert shown.count("FRAGILE") == 1 and shown.count("at 2x costs") == 4


# ---- 15.3: dual momentum over four symbols and the Bitcoin trend rule, as baselines (plan/15, A2) ----

CRYPTO = {"fee_taker_bps": 25, "fee_maker_bps": 15, "half_spread_bps": 5, "slippage_bps": 5}
GROWTH = {"SPY": 0.04, "QQQ": 0.06, "IWM": 0.02}        # over the 15 months before the first forward day
BTC_FILE = "BTC_USD.csv"                                 # the bars file of BTC/USD: `/` written as `_`


def four_setup(tmp_path, forward=30, btc_from=date(2026, 3, 1), btc_after=2):
    """setup's rules, limits and costs (the costs with a crypto section), and made-up bars for every baseline.

    SPY, QQQ, IWM and IEF share their sessions, from September 2025: the three stock funds climb to the first
    forward day, QQQ fastest, then lose 0.5% a session, so dual momentum holds QQQ in December and goes to
    IEF after the December month-end. BTC/USD has a bar on every calendar day from `btc_from` to `btc_after`
    days past the last session, climbing. Returns (sessions, forward sessions, BTC/USD days)."""
    from datetime import timedelta
    setup(tmp_path)
    ds = weekdays(date(2025, 9, 1), 420)
    pre, fwd = [d for d in ds if d < fs.FORWARD_START], [d for d in ds if d >= fs.FORWARD_START][:forward]
    for sym, g in GROWTH.items():
        top = 100 * (1 + g)
        write_csv(tmp_path / f"{sym}.csv", pre + fwd,
                  [round(100 * (1 + g * i / len(pre)), 4) for i in range(len(pre))]
                  + [round(top * 0.995 ** (k + 1), 4) for k in range(len(fwd))])
    write_csv(tmp_path / "IEF.csv", pre + fwd, [round(90 + 0.01 * i, 4) for i in range(len(pre) + len(fwd))])
    last = (fwd[-1] if fwd else pre[-1]) + timedelta(days=btc_after)
    days = [btc_from + timedelta(days=i) for i in range((last - btc_from).days + 1)]
    write_csv(tmp_path / BTC_FILE, days, [50000.0 + 100 * i for i in range(len(days))])
    (tmp_path / "cost.yaml").write_text(yaml.safe_dump(costs(half_spread_bps=2.0, slippage_bps=3.0, crypto=CRYPTO)))
    return pre + fwd, fwd, days


def by_id(r):
    return {b["id"]: b for b in r["baselines"]}


def test_all_four_baselines_run_on_made_up_bars(tmp_path, capsys):
    _, fwd, _ = four_setup(tmp_path)
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert [b["id"] for b in r["baselines"]] == IDS
    assert [b["status"] for b in r["baselines"]] == ["ran"] * 4
    dates = [d for d, _ in r["benchmark_curve"]]
    assert dates == [d.isoformat() for d in fwd] and len(dates) == 30
    for b, entry in zip(r["baselines"], bl.BASELINES):
        assert keys(b) == RAN_KEYS
        assert (b["label"], b["symbols"], b["parameters"]) == (entry.label, list(entry.symbols), dict(entry.parameters))
        assert [d for d, _ in b["curve"]] == dates              # on the benchmark curve's dates, BTC/USD too
        assert b["curve"][0][1] == 2000.0 and b["fills"] > 0 and b["refusals"] == 0
        assert "current" not in b and "rule" not in b and "baseline" not in b["label"]
    assert by_id(r)["dual-momentum"]["parameters"] == {"months": 12}
    assert by_id(r)["btc-trend"]["parameters"] == {"days": 200}
    assert list(r)[-3:] == ["baselines", "last_bars", "shadow"] and len(r["results"]) == 3 and all("id" not in x for x in r["results"])
    text = capsys.readouterr().out
    for b in r["baselines"]:
        assert f"baseline {b['label']}: {b['total_return']:+.2%}, drop {b['max_drawdown']:.2%}" in text


def engine_run(tmp_path, strategy, syms, last, limits, cost, asset_class="us_equity"):
    """The engine called directly, with no forward_sim.score_baselines in sight: (curve, fills, refusals)."""
    from functools import partial
    from engine.backtest import run as run_one, run_multi
    from engine.data import load_bars_csv
    now = datetime_utc(2027, 6, 1)
    feeds = {s: tuple(x for x in load_bars_csv(str(tmp_path / f"{s.replace('/', '_')}.csv"), symbol=s,
                                               asset_class=asset_class) if x.known_at <= now) for s in syms}
    if len(syms) > 1:
        return fs._run(strategy, feeds, last, limits, cost, run_multi)
    return fs._run(strategy, feeds[syms[0]], last, limits, cost, partial(run_one, asset_class=asset_class))


def test_dual_momentum_runs_over_its_four_symbols_through_run_multi(tmp_path):
    from engine.strategies import DualMomentum
    _, fwd, _ = four_setup(tmp_path)
    assert run(tmp_path) == 0
    b = by_id(out(tmp_path))["dual-momentum"]
    cost = yaml.safe_load((tmp_path / "cost.yaml").read_text())
    curve, fills, refusals = engine_run(tmp_path, DualMomentum(("SPY", "QQQ", "IWM"), "IEF"),
                                        ["SPY", "QQQ", "IWM", "IEF"], fwd[-1], relaxed_limits(), cost)
    assert b["curve"] == [[p.date.isoformat(), round(p.equity, 2)] for p in curve]
    assert (b["fills"], b["refusals"]) == (fills, refusals) == (3, 0)        # buys QQQ; sells it and buys IEF in January
    eq = dict(b["curve"])
    january = [d.isoformat() for d in fwd if d.year == 2027]
    assert len(january) >= 5
    # in QQQ through December it loses about 0.5% a session; in IEF from the first January session it does not
    assert eq[fwd[10].isoformat()] / eq[fwd[5].isoformat()] < 0.98
    assert eq[january[-1]] / eq[january[1]] > 0.999


def test_dual_momentum_under_the_real_limits_file_has_no_refusal_for_size(tmp_path):
    """config/limits.yaml as it is, read only: SPY, QQQ, IWM and IEF are exempt from the position cap, so a
    full-weight buy of the winner and the switch to IEF go through. Take the exemption away and they do not."""
    import copy
    from helpers import LIMITS_PATH
    from engine.governor import load_limits
    _, fwd, _ = four_setup(tmp_path)
    before = open(LIMITS_PATH, "rb").read()
    real = load_limits(LIMITS_PATH)
    assert real["max_position_pct"] == 25 and {"SPY", "QQQ", "IWM", "IEF"} <= set(real["index_etf_symbols"])
    cands = fs.candidates(tmp_path / "c.yaml", tmp_path / "r.yaml")
    cost = yaml.safe_load((tmp_path / "cost.yaml").read_text())
    r = fs.simulate(cands, tmp_path, real, cost, now=datetime_utc(2027, 6, 1))
    b = by_id(r)["dual-momentum"]
    assert b["status"] == "ran" and b["refusals"] == 0 and b["fills"] == 3
    assert b["curve"][-1][1] != 2000.0                                      # it was in the market at full weight
    assert by_id(r)["btc-trend"]["status"] == "ran" and by_id(r)["btc-trend"]["refusals"] == 0   # BTC/USD is exempt too
    capped = copy.deepcopy(real)
    capped["index_etf_symbols"] = ["SPY"]                                   # QQQ and IEF now under the 25% cap
    refused = by_id(fs.simulate(cands, tmp_path, capped, cost, now=datetime_utc(2027, 6, 1)))["dual-momentum"]
    assert refused["status"] == "ran" and refused["refusals"] > 0 and refused["fills"] == 0
    assert open(LIMITS_PATH, "rb").read() == before                         # the real file was only read


def test_bitcoin_trend_runs_as_crypto_and_its_curve_is_cut_to_the_benchmarks_dates(tmp_path):
    from engine.strategies import TrendSMADaily
    _, fwd, days = four_setup(tmp_path)
    assert run(tmp_path) == 0
    r = out(tmp_path)
    b = by_id(r)["btc-trend"]
    cost = yaml.safe_load((tmp_path / "cost.yaml").read_text())
    curve, fills, refusals = engine_run(tmp_path, TrendSMADaily("BTC/USD", 200), ["BTC/USD"], fwd[-1], relaxed_limits(),
                                        cost, asset_class="crypto")
    every_day = [p.date for p in curve]
    assert every_day == [d for d in days if fs.FORWARD_START <= d <= fwd[-1]]     # the run steps through weekends
    assert any(d.weekday() >= 5 for d in every_day) and len(every_day) > len(fwd)
    keep = set(fwd)
    assert b["curve"] == [[p.date.isoformat(), round(p.equity, 2)] for p in curve if p.date in keep]
    assert [d for d, _ in b["curve"]] == [d for d, _ in r["benchmark_curve"]]
    assert all(date.fromisoformat(d).weekday() < 5 for d, _ in b["curve"])
    assert (b["fills"], b["refusals"]) == (fills, refusals) == (1, 0)
    assert b["total_return"] == pytest.approx(b["curve"][-1][1] / 2000.0 - 1, abs=1e-5)
    # held over a weekend: Monday's point has the weekend's climb in it
    eq = dict(b["curve"])
    fri, mon = next((a, c) for a, c in zip(fwd[2:], fwd[3:]) if (c - a).days == 3)
    assert eq[mon.isoformat()] > eq[fri.isoformat()]
    # the crypto costs were charged: with none, the same run ends higher
    free = dict(cost, crypto={k: 0 for k in CRYPTO})
    (tmp_path / "cost.yaml").write_text(yaml.safe_dump(free))
    assert run(tmp_path) == 0
    assert by_id(out(tmp_path))["btc-trend"]["curve"][-1][1] > b["curve"][-1][1]


def others_ran(r, idle):
    assert [b["status"] for b in r["baselines"]] == ["no bars" if i == idle else "ran" for i in IDS]
    assert len(r["results"]) == 3 and r["days"] == 30
    row = by_id(r)[idle]
    assert keys(row) == IDLE_KEYS
    return row["reason"]


def test_with_the_crypto_file_missing_bitcoin_trend_reads_no_bars_and_the_others_run(tmp_path, capsys):
    four_setup(tmp_path)
    os.remove(tmp_path / BTC_FILE)
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert others_ran(r, "btc-trend") == "BTC/USD: no bars file"
    assert "BTC/USD" not in r["opens"] and "BTC/USD" not in r["series"]
    assert "baseline BTC/USD 200-day trend: no bars (BTC/USD: no bars file)" in capsys.readouterr().out


def test_with_ief_missing_dual_momentum_reads_no_bars_and_the_others_run(tmp_path, capsys):
    four_setup(tmp_path)
    os.remove(tmp_path / "IEF.csv")
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert others_ran(r, "dual-momentum") == "IEF: no bars file"
    assert "baseline Dual momentum SPY, QQQ, IWM or IEF: no bars (IEF: no bars file)" in capsys.readouterr().out


@pytest.mark.parametrize("sym", ["QQQ", "IWM", "IEF"])
def test_dual_momentum_with_one_symbol_short_of_history_or_of_a_session_reads_no_bars(tmp_path, sym):
    ds, fwd, _ = four_setup(tmp_path)
    closes = [100 + 0.01 * i for i in range(len(ds))]
    recent = [d for d in ds if d >= date(2026, 1, 2)]                       # eleven months before the first forward day
    write_csv(tmp_path / f"{sym}.csv", recent, closes[:len(recent)])
    assert run(tmp_path) == 0
    if sym == "IEF":                                                        # the out symbol needs the latest month only
        assert [b["status"] for b in out(tmp_path)["baselines"]] == ["ran"] * 4
    else:
        reason = others_ran(out(tmp_path), "dual-momentum")
        assert reason.startswith(f"{sym}: bars too short") and "2025-11" in reason

    def spy_only():                                                         # no rule of the loop's on `sym`
        r = fs.simulate([({"symbol": "SPY", "strategy": "buyhold"}, True)], tmp_path, relaxed_limits(),
                        costs(crypto=CRYPTO), now=datetime_utc(2027, 6, 1))
        assert [b["status"] for b in r["baselines"]] == ["ran", "ran", "no bars", "ran"] and len(r["results"]) == 1
        return by_id(r)["dual-momentum"]["reason"]

    write_csv(tmp_path / f"{sym}.csv", ds[:-1], closes[:-1])                # one forward session short
    assert spy_only() == f"{sym}: its forward dates are not the benchmark's"
    (tmp_path / f"{sym}.csv").write_text("date,open,high,low,close,volume\n2026-12-03,oops,1,1,1,1\n")
    assert spy_only().startswith(f"{sym}: bars file not readable")


def test_bitcoin_trend_with_too_few_days_or_a_missing_day_or_no_crypto_costs_reads_no_bars(tmp_path):
    from datetime import timedelta
    _, fwd, _ = four_setup(tmp_path, btc_from=date(2026, 5, 18))            # 199 days before the first forward day
    assert run(tmp_path) == 0
    assert others_ran(out(tmp_path), "btc-trend") == "BTC/USD: bars too short, 199 of 200 daily closes before 2026-12-03"
    four_setup(tmp_path, btc_from=date(2026, 5, 17))                        # 200
    assert run(tmp_path) == 0
    assert [b["status"] for b in out(tmp_path)["baselines"]] == ["ran"] * 4
    _, fwd, days = four_setup(tmp_path)
    gone = fwd[7]                                                           # a session of the benchmark's with no BTC/USD bar
    kept = [d for d in days if d != gone]
    write_csv(tmp_path / BTC_FILE, kept, [50000.0 + 100 * i for i in range(len(kept))])
    assert run(tmp_path) == 0
    assert others_ran(out(tmp_path), "btc-trend") == (f"BTC/USD: no completed bar on {gone.isoformat()}, a forward "
                                                      "day of the benchmark's")
    four_setup(tmp_path)
    (tmp_path / "cost.yaml").write_text(yaml.safe_dump(costs(half_spread_bps=2.0, slippage_bps=3.0)))
    assert run(tmp_path) == 0
    assert others_ran(out(tmp_path), "btc-trend") == "BTC/USD: the costs file has no crypto section"
    four_setup(tmp_path)
    (tmp_path / BTC_FILE).write_text("date,open,high,low,close,volume\n2026-12-03,oops,1,1,1,1\n")
    assert run(tmp_path) == 0
    assert others_ran(out(tmp_path), "btc-trend").startswith("BTC/USD: bars file not readable")
    # a weekend day missing is not a forward day of the benchmark's: the rule still runs
    _, fwd, days = four_setup(tmp_path)
    saturday = next(d for d in days if d > fwd[3] and d.weekday() == 5)
    kept = [d for d in days if d != saturday]
    write_csv(tmp_path / BTC_FILE, kept, [50000.0 + 100 * i for i in range(len(kept))])
    assert run(tmp_path) == 0
    assert [b["status"] for b in out(tmp_path)["baselines"]] == ["ran"] * 4
    assert saturday - timedelta(days=1) in fwd


def test_bitcoin_trend_reads_no_bars_while_the_last_sessions_crypto_bar_is_not_complete(tmp_path):
    """A BTC/USD daily bar is complete at 00:00 UTC the next day (engine/data.py); the benchmark's session is
    complete at the US close. Between the two the last session has no BTC/USD bar yet."""
    _, fwd, _ = four_setup(tmp_path)
    last = fwd[-1]
    assert run(tmp_path, now=f"{last.isoformat()}T22:00:00") == 0           # after the US close, before midnight UTC
    r = out(tmp_path)
    assert r["last_date"] == last.isoformat()
    assert others_ran(r, "btc-trend") == f"BTC/USD: no completed bar on {last.isoformat()}, a forward day of the benchmark's"
    assert r["opens"]["BTC/USD"][-1][0] < last.isoformat()                  # the bar not yet complete is nowhere in the file
    assert run(tmp_path, now=f"{last.isoformat()}T23:59:59") == 0
    assert by_id(out(tmp_path))["btc-trend"]["status"] == "no bars"
    from datetime import timedelta
    assert run(tmp_path, now=f"{(last + timedelta(days=1)).isoformat()}T00:00:00") == 0
    r = out(tmp_path)
    assert [b["status"] for b in r["baselines"]] == ["ran"] * 4 and r["last_date"] == last.isoformat()


def test_the_bars_file_of_a_symbol_with_a_slash_has_an_underscore_in_its_place(tmp_path):
    assert fs.bars_file(tmp_path, "BTC/USD") == tmp_path / "BTC_USD.csv"
    assert fs.bars_file(tmp_path, "SPY") == tmp_path / "SPY.csv"            # every other symbol: as before
    four_setup(tmp_path)
    (tmp_path / "BTC").mkdir()
    os.replace(tmp_path / BTC_FILE, tmp_path / "BTC" / "USD.csv")           # a folder named for the pair is not read
    assert run(tmp_path) == 0
    assert others_ran(out(tmp_path), "btc-trend") == "BTC/USD: no bars file"


def test_baseline_symbols_add_to_opens_only_and_every_other_field_is_byte_for_byte_the_same(tmp_path, monkeypatch):
    _, fwd, days = four_setup(tmp_path)
    for sym in ("SPY", "QQQ", "IWM", "IEF"):
        (tmp_path / f"{sym}.meta.json").write_text(json.dumps({"symbol": sym, "feed": "iex", "adjustment": "all"}))

    def parts():
        full = json.loads((tmp_path / "o.json").read_text())      # dicts keep the file's key order
        assert list(full) == OLD_KEYS + TAX_KEYS + COST_KEYS + ["opens", "baselines", "last_bars", "shadow"]
        rest = json.dumps({k: v for k, v in full.items() if k not in ("opens", "baselines", "last_bars", "shadow")}, indent=1)
        return rest, full

    later = f"{(days[-1] + timedelta(days=1)).isoformat()}T00:10:00"     # the last weekend bar is known
    assert run(tmp_path, now=later) == 0
    with_text, full = parts()
    monkeypatch.setattr(bl, "BASELINES", ())
    assert run(tmp_path, now=later) == 0
    without_text, bare = parts()
    assert with_text == without_text                              # results, curves, series, costs: untouched
    assert (tmp_path / "o.json").read_text().startswith(without_text[:-2])
    assert list(full["series"]) == ["SPY", "QQQ"] == list(bare["series"])   # a baseline's bars never add to `series`
    assert list(bare["opens"]) == ["SPY", "QQQ"]
    assert list(full["opens"]) == ["SPY", "QQQ", "IWM", "IEF", "BTC/USD"]   # the order they were loaded in
    assert {k: full["opens"][k] for k in bare["opens"]} == bare["opens"]
    for sym in ("IWM", "IEF"):
        assert [d for d, _ in full["opens"][sym]] == [d.isoformat() for d in fwd]
    btc = [d for d, _ in full["opens"]["BTC/USD"]]                # every calendar day it has, weekends included
    assert btc == [d.isoformat() for d in days if d >= fs.FORWARD_START] and len(btc) > len(fwd)
    assert all(isinstance(o, float) for _, o in full["opens"]["BTC/USD"])


def test_the_scorecard_takes_a_file_with_all_four_baselines_and_with_two_that_have_no_bars(tmp_path):
    import loop_scorecard as sc
    four_setup(tmp_path)
    assert run(tmp_path) == 0
    card = sc.score([], out(tmp_path))
    assert [(e["id"], e["status"]) for e in card["baselines"]["entries"]] == [(i, "ran") for i in IDS]
    assert all(isinstance(e["ahead"], bool) for e in card["baselines"]["entries"])
    os.remove(tmp_path / BTC_FILE)
    os.remove(tmp_path / "IEF.csv")
    assert run(tmp_path) == 0
    card = sc.score([], out(tmp_path))
    assert [e["status"] for e in card["baselines"]["entries"]] == ["ran", "ran", "no bars", "no bars"]
    assert [e["ahead"] for e in card["baselines"]["entries"][2:]] == [None, None]


def test_an_entry_marked_not_built_still_reads_not_built(tmp_path, monkeypatch):
    """All four have shipped. The third status stays for an id added to the list before its strategy."""
    import dataclasses
    setup(tmp_path)
    later = dataclasses.replace(bl.BASELINES[3], id="later", label="Later", built=False)
    monkeypatch.setattr(bl, "BASELINES", bl.BASELINES[:2] + (later,))
    assert run(tmp_path) == 0
    rows = out(tmp_path)["baselines"]
    assert [b["status"] for b in rows] == ["ran", "ran", "not built"]
    assert keys(rows[2]) == IDLE_KEYS and rows[2]["reason"] == "its strategy has not shipped yet"


def test_the_four_baselines_are_the_same_whatever_the_candidates_and_rules_files_hold(tmp_path):
    four_setup(tmp_path)
    assert run(tmp_path) == 0
    want = out(tmp_path)["baselines"]
    (tmp_path / "c.yaml").write_text(yaml.safe_dump([{"symbol": "IWM", "strategy": "tsmom", "months": 12},
                                                     {"symbol": "IEF", "strategy": "buyhold"}]))
    (tmp_path / "r.yaml").write_text("symbol: IWM\nstrategy: trend\nmonths: 3\nset_on: 2026-12-04\nreason: x\n")
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert r["baselines"] == want and [b["status"] for b in want] == ["ran"] * 4
    assert list(r["series"]) == ["SPY", "IWM", "IEF"]             # the loop's own symbols, not a baseline's


# ---- 17.4: the Bitcoin baseline's last point, at the hour the workflow runs (plan/17, acceptance A4) ----

def test_at_2123_utc_the_days_unfinished_btc_bar_is_not_used_and_the_baseline_reads_no_bars(tmp_path):
    """daily-sim.yml runs at 21:23 UTC. The session's SPY bar is complete (US close), BTC/USD's bar for the same
    date is the day's unfinished bar, as the fetch writes it: dated today, complete at 00:00 UTC tomorrow."""
    _, fwd, days = four_setup(tmp_path, btc_after=0)
    last = fwd[-1]
    assert days[-1] == last                                                  # the file's last bar is today's
    now = f"{last.isoformat()}T21:23:00"
    assert run(tmp_path, now=now) == 0
    with_bar = out(tmp_path)
    assert with_bar["last_date"] == last.isoformat() and with_bar["days"] == 30
    row = by_id(with_bar)["btc-trend"]
    assert row["status"] == "no bars" and keys(row) == IDLE_KEYS
    assert row["reason"] == f"BTC/USD: no completed bar on {last.isoformat()}, a forward day of the benchmark's"
    assert "curve" not in row and "total_return" not in row                  # no last point at all, not a stale one
    assert [b["status"] for b in with_bar["baselines"]] == ["ran", "ran", "ran", "no bars"]
    assert with_bar["opens"]["BTC/USD"][-1][0] == (last - timedelta(days=1)).isoformat()
    # Not used means not read: the whole file is what it is with that bar gone.
    path = tmp_path / BTC_FILE
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[-1].startswith(last.isoformat())
    path.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
    assert run(tmp_path, now=now) == 0
    assert out(tmp_path) == with_bar
    # a run after 00:00 UTC (a hand-dispatched one next morning) completes it: the last point is that session's
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert run(tmp_path, now=f"{(last + timedelta(days=1)).isoformat()}T00:00:00") == 0
    done = by_id(out(tmp_path))["btc-trend"]
    assert done["status"] == "ran" and done["curve"][-1][0] == last.isoformat()


def test_at_0010_utc_the_day_after_the_session_the_btc_bar_is_complete_and_the_baseline_reads_a_number(tmp_path):
    """daily-sim.yml runs at 00:10 UTC, Tuesday to Saturday (plan/20, chunk 20.2). The Monday-to-Friday session's
    BTC/USD bar (dated the session) is complete at 00:00 UTC the next day, so the first forward file after the
    move has a number for btc-trend. The 21:23 test above stays as the unit test of an early run."""
    _, fwd, _ = four_setup(tmp_path, btc_after=0)
    last = fwd[-1]
    assert run(tmp_path, now=f"{(last + timedelta(days=1)).isoformat()}T00:10:00") == 0
    r = out(tmp_path)
    assert r["last_date"] == last.isoformat()
    row = by_id(r)["btc-trend"]
    assert row["status"] == "ran" and row["curve"][-1][0] == last.isoformat()
    assert "reason" not in row
    assert [b["status"] for b in r["baselines"]] == ["ran"] * 4


def test_a_btc_baseline_with_no_fills_is_a_run_not_a_gap(tmp_path):
    """A trend rule trades only when the price crosses its line. 'ran' with few or no fills is the baseline holding
    (or sitting in cash), and says nothing about a missing bar. A run on the weekend after, with the bar complete,
    is a run."""
    _, fwd, _ = four_setup(tmp_path)
    assert run(tmp_path, now=f"{(fwd[-1] + timedelta(days=1)).isoformat()}T19:43:00") == 0
    row = by_id(out(tmp_path))["btc-trend"]
    assert row["status"] == "ran" and row["fills"] <= 1 and row["refusals"] == 0
    assert row["curve"][-1][0] == fwd[-1].isoformat()


# ---- 24.4: candidates, generated and rules files go through the strict reader (A10) --------------

BAD_TEXT = {"repeat": "- {symbol: SPY, strategy: trend, months: 6, months: 7}\n",
            "zero": "- {symbol: SPY, strategy: trend, months: 010}\n"}


@pytest.mark.parametrize("kind,word", [("repeat", "months"), ("zero", "010")])
def test_a_candidates_file_with_a_repeated_key_or_a_leading_zero_is_refused(tmp_path, kind, word):
    setup(tmp_path)
    (tmp_path / "c.yaml").write_text(BAD_TEXT[kind], encoding="utf-8")
    with pytest.raises(paper_rules.RulesError, match=rf"c\.yaml:1: .*{word}"):
        fs.candidates(str(tmp_path / "c.yaml"), None)


@pytest.mark.parametrize("kind,word", [("repeat", "months"), ("zero", "010")])
def test_a_generated_file_with_a_repeated_key_or_a_leading_zero_is_refused(tmp_path, kind, word):
    setup(tmp_path)
    (tmp_path / "g.yaml").write_text(BAD_TEXT[kind], encoding="utf-8")
    with pytest.raises(paper_rules.RulesError, match=rf"g\.yaml:1: .*{word}"):
        fs.candidates(str(tmp_path / "c.yaml"), None, str(tmp_path / "g.yaml"))


@pytest.mark.parametrize("text,word", [("months: 6\nmonths: 7\n", "months"), ("months: 010\n", "010")])
def test_a_rules_file_with_a_repeated_key_or_a_leading_zero_is_refused(tmp_path, text, word):
    setup(tmp_path)
    (tmp_path / "r.yaml").write_text("symbol: QQQ\nstrategy: trend\nset_on: 2026-12-04\nreason: x\n" + text,
                                     encoding="utf-8")
    with pytest.raises(paper_rules.RulesError, match=word):
        fs.candidates(str(tmp_path / "c.yaml"), str(tmp_path / "r.yaml"))


def test_a_stored_generated_entry_with_an_unread_key_still_reads(tmp_path):
    # The generated file holds the generator's earlier output: stored history reads leniently (D19, D20, A7),
    # as loop_generate and loop_archive read it. A repeated key or a leading zero is still refused (above).
    setup(tmp_path)
    (tmp_path / "g.yaml").write_text("- {symbol: QQQ, strategy: buyhold, months: 6}\n", encoding="utf-8")
    got = fs.candidates(str(tmp_path / "c.yaml"), None, str(tmp_path / "g.yaml"))
    assert any(o[0].get("strategy") == "buyhold" and o[0].get("months") == 6 for o in got)


def test_a_candidates_entry_with_an_unread_key_is_still_refused(tmp_path):
    setup(tmp_path)
    (tmp_path / "c.yaml").write_text("- {symbol: QQQ, strategy: buyhold, months: 6}\n", encoding="utf-8")
    with pytest.raises(paper_rules.RulesError, match="months"):
        fs.candidates(str(tmp_path / "c.yaml"), None)
# ---- 20.1: the forward file keeps the benchmark's last two bars (last_bars) ----

def test_last_bars_are_the_benchmarks_last_two(tmp_path):
    ds = setup(tmp_path)
    assert run(tmp_path) == 0
    r = json.loads((tmp_path / "o.json").read_text())
    assert [x["date"] for x in r["last_bars"]] == [d.isoformat() for d in ds[-2:]]
    assert set(r["last_bars"][0]) == {"date", "close", "volume"}
    assert r["last_bars"][1]["close"] == pytest.approx(100 + 1.0 * (len(ds) - 1) * 0.1)
    assert r["last_bars"][1]["volume"] == 1000


def test_last_bars_with_no_forward_days(tmp_path):
    ds = setup(tmp_path, last_n_forward=0)
    assert run(tmp_path) == 0
    r = json.loads((tmp_path / "o.json").read_text())
    assert [x["date"] for x in r["last_bars"]] == [d.isoformat() for d in ds[-2:]]


# ---- plan/20, chunk 20.6 (A9, A10): a crypto candidate runs as crypto -------------------------------------------

BTC_WEEKLY = {"symbol": "BTC/USD", "strategy": "trend_weekly", "weeks": 4}


def crypto_setup(tmp_path, rules=(BTC_WEEKLY,)):
    """four_setup's bars and costs, with c.yaml holding the given rules beside SPY and QQQ."""
    sessions, fwd, days = four_setup(tmp_path)
    (tmp_path / "c.yaml").write_text(yaml.safe_dump(
        [{"symbol": "SPY", "strategy": "buyhold"}, *rules]))
    return fwd, days


def entry(r, label):
    return next(x for x in r["results"] if x["label"] == label)


def test_20_6_a9_a_crypto_candidate_runs_as_crypto_and_a_weekend_bar_does_not_raise(tmp_path, monkeypatch):
    from functools import partial
    from engine.backtest import run as run_one
    from engine.broker import SimBroker
    from engine.strategies import TrendSMAWeekly
    fwd, days = crypto_setup(tmp_path)
    stamped = []
    real_submit = SimBroker.submit
    monkeypatch.setattr(SimBroker, "submit", lambda self, o, *a, **k: (stamped.append((o.symbol, o.asset_class)),
                                                                       real_submit(self, o, *a, **k))[1])
    assert run(tmp_path) == 0
    r = out(tmp_path)
    b = entry(r, "BTC/USD weekly 4")
    assert b["rule"] == BTC_WEEKLY and b["fills"] > 0 and b["refusals"] == 0
    assert {ac for sym, ac in stamped if sym == "BTC/USD"} == {"crypto"}      # orders stamped crypto
    cost = yaml.safe_load((tmp_path / "cost.yaml").read_text())
    curve, fills, refusals = engine_run(tmp_path, TrendSMAWeekly("BTC/USD", 4), ["BTC/USD"], fwd[-1],
                                        relaxed_limits(), cost, asset_class="crypto")
    keep = set(fwd)
    assert b["curve"] == [[p.date.isoformat(), round(p.equity, 2)] for p in curve if p.date in keep]
    assert (b["fills"], b["refusals"]) == (fills, refusals)
    # the crypto costs were charged: with none, the same candidate ends higher
    (tmp_path / "cost.yaml").write_text(yaml.safe_dump(dict(cost, crypto={k: 0 for k in CRYPTO})))
    assert run(tmp_path) == 0
    assert entry(out(tmp_path), "BTC/USD weekly 4")["curve"][-1][1] > b["curve"][-1][1]


def test_20_6_a10_the_curve_and_the_doubled_cost_run_cover_exactly_the_benchmarks_dates(tmp_path):
    fwd, days = crypto_setup(tmp_path, rules=[BTC_WEEKLY, {"symbol": "BTC/USD", "strategy": "buyhold"}])
    assert run(tmp_path) == 0                     # the doubled run is compared on identical dates, or it raises
    r = out(tmp_path)
    want = [d.isoformat() for d in fwd]
    for label in ("BTC/USD weekly 4", "BTC/USD hold"):
        x = entry(r, label)
        assert [d for d, _ in x["curve"]] == want == [d for d, _ in r["benchmark_curve"]]
        assert x["stressed"]["total_return"] is not None and x["stressed"]["cost_multiplier"] == 2
        assert x["stressed"]["total_return"] <= x["total_return"] + 1e-9      # twice the costs never help


def test_20_6_a10_a_candidate_with_no_bar_on_a_benchmark_date_is_not_run_and_the_rest_are_scored(tmp_path, capsys):
    fwd, days = crypto_setup(tmp_path)
    gone = fwd[7]
    kept = [d for d in days if d != gone]
    write_csv(tmp_path / BTC_FILE, kept, [50000.0 + 100 * i for i in range(len(kept))])
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert [x["label"] for x in r["results"]] == ["QQQ hold", "SPY hold"]         # the rest are scored
    (nr,) = r["not_run"]
    assert nr["rule"] == BTC_WEEKLY and nr["label"] == "BTC/USD weekly 4"
    assert nr["reason"] == f"BTC/USD: no completed bar on {gone.isoformat()}, a forward day of the benchmark's"
    assert "not run" in capsys.readouterr().out
    assert list(r)[-3:] == ["baselines", "last_bars", "shadow"]


def test_20_6_a10_a_missing_bars_file_or_crypto_costs_is_not_run_too(tmp_path):
    fwd, days = crypto_setup(tmp_path)
    (tmp_path / BTC_FILE).unlink()
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert [x["label"] for x in r["results"]] == ["QQQ hold", "SPY hold"]
    assert r["not_run"][0]["reason"] == "BTC/USD: no bars file"
    crypto_setup(tmp_path)
    (tmp_path / "cost.yaml").write_text(yaml.safe_dump(costs(half_spread_bps=2.0, slippage_bps=3.0)))
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert r["not_run"][0]["reason"] == "BTC/USD: the costs file has no crypto section"


def test_20_6_an_equity_only_file_has_no_not_run_key_and_the_old_keys_hold(tmp_path):
    four_setup(tmp_path)
    assert run(tmp_path) == 0
    assert "not_run" not in out(tmp_path)


# ---- plan/20, chunk 20.7 (A11): the series entry of a crypto pair says crypto -----------------------------------

def test_20_7_a_crypto_pairs_series_entry_says_crypto_and_an_equity_entry_is_unchanged(tmp_path):
    fwd, days = crypto_setup(tmp_path)
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert r["series"]["BTC/USD"] == {"symbol": "BTC/USD", "feed": "unknown", "adjustment": "unknown",
                                      "dividends": None, "asset_class": "crypto"}
    assert r["series"]["SPY"] == r["benchmark_series"] and "asset_class" not in r["series"]["SPY"]


def test_20_7_the_crypto_entry_reads_the_feed_from_its_meta_file(tmp_path):
    write_csv(tmp_path / "BTC_USD.csv", [date(2026, 12, 3)], [1.0])
    (tmp_path / "BTC_USD.meta.json").write_text(json.dumps(
        {"symbol": "BTC/USD", "feed": "us", "adjustment": "raw", "asset_class": "crypto"}))
    got = fs.price_series(tmp_path / "BTC_USD.csv", "BTC/USD")
    assert got == {"symbol": "BTC/USD", "feed": "us", "adjustment": "unknown", "dividends": None,
                   "asset_class": "crypto"}


def test_20_7_a11_a_forward_file_with_a_crypto_candidate_passes_the_scorecard(tmp_path):
    import loop_scorecard as sc
    from engine import loop_log
    fwd, days = crypto_setup(tmp_path)
    assert run(tmp_path) == 0
    dec = tmp_path / "decisions.jsonl"
    qqq = {"symbol": "QQQ", "strategy": "buyhold"}
    loop_log.append(str(dec), {"date": fwd[1].isoformat(), "action": "changed", "rule_before": qqq,
                               "rule_after": BTC_WEEKLY, "reason": "made up", "forward_days": 1, "attempt_count": 31})
    card = tmp_path / "card.json"
    assert sc.main(["--decisions", str(dec), "--forward", str(tmp_path / "o.json"), "--out", str(card)]) == 0
    got = json.loads(card.read_text(encoding="utf-8"))
    assert got["changes"][0]["new_rule"]["status"] == "tracked"
    assert out(tmp_path)["series"]["BTC/USD"]["asset_class"] == "crypto"


# ---- plan/20, chunk 20.9 (A14): a crypto entry of the forward file is marked costs assumed ----------------------

def test_20_9_a14_a_crypto_entry_and_the_crypto_baseline_are_marked_and_a_stock_entry_is_not(tmp_path):
    fwd, days = crypto_setup(tmp_path)
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert entry(r, "BTC/USD weekly 4")["costs_assumed"] is True
    assert "costs_assumed" not in entry(r, "SPY hold")
    marks = {b["id"]: b.get("costs_assumed") for b in r["baselines"]}
    assert marks["btc-trend"] is True
    assert [i for i, v in marks.items() if v is not None] == ["btc-trend"]


# ---- 28.6, MU-W: the drawdown mark of a forward entry ---------------------------------------------


def test_mu_w_drawdown_ok_is_at_most_075_of_the_benchmarks_and_none_without_one():
    from collections import namedtuple
    P = namedtuple("P", "date equity")
    days = [date(2026, 12, 3) + timedelta(days=i) for i in range(3)]

    def curve(*eq):
        return [P(d, e) for d, e in zip(days, eq)]

    bench = curve(100.0, 50.0, 50.0)                 # peak 100, trough 50: drawdown 0.5; 0.75 of it is 0.375
    # (trough, drawdown): 62.5 -> 0.375 (exactly 0.75 of the benchmark's, exact in binary), 60 -> 0.4 (0.8 of it),
    # 65 -> 0.35 (0.7 of it)
    got = {}
    for trough in (62.5, 60.0, 65.0):
        mine = curve(100.0, trough, trough)
        r = fs._result({"symbol": "SPY", "strategy": "buyhold"}, "x", False, (mine, 0, 0, 0.0), mine, bench, bench)
        got[r["max_drawdown"]] = r["drawdown_ok"]
        assert r["benchmark_max_drawdown"] == 0.5
    assert got == {0.375: True, 0.4: False, 0.35: True}
    flat = curve(100.0, 100.0, 100.0)                # the benchmark never fell: no ratio to take
    mine = curve(100.0, 90.0, 90.0)
    r = fs._result({"symbol": "SPY", "strategy": "buyhold"}, "x", False, (mine, 0, 0, 0.0), mine, flat, flat)
    assert r["benchmark_max_drawdown"] == 0.0 and r["drawdown_ok"] is None
    assert fs.GATE_DD == 0.75


# ---- 26.3: the benchmark is the last completed session, with no hole and no extra (A7, A8) --------------------

def rewrite(tmp_path, sym, dates):
    write_csv(tmp_path / f"{sym}.csv", dates, [100 + i * 0.1 for i in range(len(dates))])


def refused(tmp_path, capsys, now):
    """main() on the bars in tmp_path as of `now`: its exit code and stderr, and whether a file was written."""
    code = run(tmp_path, now=now)
    return code, capsys.readouterr().err, (tmp_path / "o.json").exists()


@pytest.mark.parametrize("clock", ["T23:43:00", "T00:10:00"])
def test_a_benchmark_that_is_the_last_completed_session_runs_at_23_43_and_at_00_10(tmp_path, capsys, clock):   # A7
    ds = setup(tmp_path)
    last = ds[-1]
    now = f"{(last if clock.startswith('T23') else last + timedelta(days=1)).isoformat()}{clock}"
    assert run(tmp_path, now=now) == 0 and (tmp_path / "o.json").exists()


@pytest.mark.parametrize("clock", ["T23:43:00", "T00:10:00"])
def test_a_benchmark_one_day_early_stops_the_run_and_names_both_dates(tmp_path, capsys, clock):                # A7
    ds = setup(tmp_path)
    rewrite(tmp_path, "SPY", ds[:-1])                         # the benchmark ends a session early; QQQ has it
    last = ds[-1]
    now = f"{(last if clock.startswith('T23') else last + timedelta(days=1)).isoformat()}{clock}"
    code, err, wrote = refused(tmp_path, capsys, now)
    assert code != 0 and not wrote
    assert ds[-2].isoformat() in err and last.isoformat() in err, err
    assert not (tmp_path / "o.json").exists()


def test_a_late_run_whose_last_session_is_not_complete_asks_for_the_session_before(tmp_path, capsys):          # A7
    ds = setup(tmp_path)
    code, err, wrote = refused(tmp_path, capsys, f"{ds[-1].isoformat()}T15:00:00")      # mid-session on the last day
    assert code == 0 and wrote                                  # the day's bar is dropped; the one before is last


def test_a_benchmark_that_misses_a_session_inside_the_window_stops_the_run_naming_the_date(tmp_path, capsys):  # A8
    ds = setup(tmp_path)
    hole = ds[-4]
    rewrite(tmp_path, "SPY", [d for d in ds if d != hole])
    code, err, wrote = refused(tmp_path, capsys, default_now(tmp_path))
    assert code != 0 and not wrote and hole.isoformat() in err and "misses" in err, err


def test_a_benchmark_with_an_extra_date_stops_the_run_naming_the_date(tmp_path, capsys):                       # A8
    ds = setup(tmp_path)
    sat = next(d for d in (ds[-5] + timedelta(days=i) for i in range(1, 8)) if d.weekday() == 5)
    rewrite(tmp_path, "SPY", sorted(ds + [sat]))
    code, err, wrote = refused(tmp_path, capsys, default_now(tmp_path))
    assert code != 0 and not wrote and sat.isoformat() in err, err


def test_a_benchmark_the_calendar_agrees_with_is_not_refused(tmp_path, capsys):
    setup(tmp_path)
    assert refused(tmp_path, capsys, default_now(tmp_path))[::2] == (0, True)


# ---- 26.4: a candidate that cannot be scored is handled per entry (A9, A10, A11, A12) -------------------------

def candidates_file(tmp_path, *rules, current="symbol: SPY\nstrategy: buyhold\n"):
    (tmp_path / "c.yaml").write_text(yaml.safe_dump(list(rules)))
    (tmp_path / "r.yaml").write_text(current + "set_on: 2026-12-04\nreason: x\n")


def labels(rows):
    return [x["label"] for x in rows]


def test_26_4_a9_a_candidate_missing_a_benchmark_date_is_not_run_naming_the_date_and_the_rest_are_scored(tmp_path, capsys):
    ds = setup(tmp_path)
    candidates_file(tmp_path, {"symbol": "QQQ", "strategy": "buyhold"}, {"symbol": "IWM", "strategy": "buyhold"})
    gone = ds[-4]
    rewrite(tmp_path, "QQQ", [d for d in ds if d != gone])
    rewrite(tmp_path, "IWM", ds)
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert labels(r["results"]) == ["SPY hold", "IWM hold"]
    (nr,) = r["not_run"]
    assert nr["label"] == "QQQ hold" and nr["rule"] == {"symbol": "QQQ", "strategy": "buyhold"} and nr["current"] is False
    assert nr["reason"] == f"QQQ: no completed bar on {gone.isoformat()}, a forward day of the benchmark's"
    assert "QQQ hold: not run" in capsys.readouterr().out


def test_26_4_a9_a_candidate_that_ends_a_day_early_or_has_an_extra_date_is_not_run(tmp_path):
    ds = setup(tmp_path)
    candidates_file(tmp_path, {"symbol": "QQQ", "strategy": "buyhold"}, {"symbol": "IWM", "strategy": "buyhold"})
    rewrite(tmp_path, "QQQ", ds[:-1])
    sat = next(d for d in (ds[-5] + timedelta(days=i) for i in range(1, 8)) if d.weekday() == 5)
    rewrite(tmp_path, "IWM", sorted(ds + [sat]))
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert labels(r["results"]) == ["SPY hold"]
    why = {x["label"]: x["reason"] for x in r["not_run"]}
    assert why["QQQ hold"] == f"QQQ: no completed bar on {ds[-1].isoformat()}, a forward day of the benchmark's"
    assert why["IWM hold"].startswith("IWM: bars file not readable") and sat.isoformat() in why["IWM hold"]   # the loader


def test_26_4_a9_a_stock_with_a_bar_on_no_forward_day_of_the_benchmark_is_named_with_the_date():
    from types import SimpleNamespace as Bar
    want = [date(2026, 12, 3), date(2026, 12, 4)]
    mine = [Bar(date=d) for d in (date(2026, 12, 2), *want, date(2026, 12, 5))]       # as when no calendar is installed
    rule = {"symbol": "QQQ", "strategy": "buyhold"}
    assert fs.candidate_gap(rule, lambda *a: mine, want, {}) == \
        "QQQ: has a bar on 2026-12-05, not a forward day of the benchmark's"
    assert fs.candidate_gap(rule, lambda *a: mine[:3], want + [date(2026, 12, 7)], {}) == \
        "QQQ: no completed bar on 2026-12-07, a forward day of the benchmark's"
    assert fs.candidate_gap(rule, lambda *a: mine[:3], want, {}) is None


def test_26_4_a9_the_rule_in_force_is_not_run_the_same_way_and_the_file_is_written(tmp_path):
    ds = setup(tmp_path)
    candidates_file(tmp_path, {"symbol": "SPY", "strategy": "buyhold"}, current="symbol: QQQ\nstrategy: buyhold\n")
    rewrite(tmp_path, "QQQ", [d for d in ds if d != ds[-2]])
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert labels(r["results"]) == ["SPY hold"] and r["not_run"][0]["current"] is True


def test_26_4_a9_a_candidate_with_every_date_is_scored_as_before(tmp_path):
    setup(tmp_path)
    assert run(tmp_path) == 0
    assert "not_run" not in out(tmp_path)


def short_history(tmp_path, first):
    """setup's bars, with QQQ's cut to start at `first`; c.yaml holds QQQ rules of 24 and of 4 months beside SPY."""
    ds = setup(tmp_path)
    rewrite(tmp_path, "QQQ", [d for d in ds if d >= first])
    candidates_file(tmp_path, {"symbol": "QQQ", "strategy": "trend", "months": 24},
                    {"symbol": "QQQ", "strategy": "trend", "months": 4},
                    {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 104},
                    {"symbol": "QQQ", "strategy": "tsmom", "months": 23})
    return ds


def test_26_4_a10_a_look_back_longer_than_the_bars_is_not_run_not_scored_zero(tmp_path, capsys):
    short_history(tmp_path, date(2025, 10, 1))
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert labels(r["results"]) == ["SPY hold", "QQQ trend 4m"]
    why = {x["label"]: x["reason"] for x in r["not_run"]}
    assert set(why) == {"QQQ trend 24m", "QQQ weekly 104", "QQQ momentum 23m"}
    assert all(v.startswith("QQQ: bars too short") for v in why.values()), why
    assert "2025-10-01" in why["QQQ trend 24m"]
    assert "QQQ trend 24m: not run (QQQ: bars too short" in capsys.readouterr().out


def test_26_4_a10_a_rule_with_enough_history_has_the_numbers_it_had_without_the_check(tmp_path, monkeypatch):
    from engine import warmup
    short_history(tmp_path, date(2025, 10, 1))
    assert run(tmp_path) == 0
    now = out(tmp_path)
    monkeypatch.setattr(warmup, "gap", lambda *a, **k: None)         # the code as it was: no history check
    assert run(tmp_path) == 0
    before = out(tmp_path)
    assert entry(now, "QQQ trend 4m") == entry(before, "QQQ trend 4m")
    zero = entry(before, "QQQ trend 24m")                             # what the check stops: cash, scored as 0.0
    assert zero["fills"] == 0 and zero["total_return"] == 0.0


def test_26_4_a10_a_pair_whose_bars_are_too_short_is_not_run_too(tmp_path):
    fwd, days = crypto_setup(tmp_path, rules=[{"symbol": "BTC/USD", "strategy": "trend_weekly", "weeks": 104}])
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert labels(r["results"]) == ["QQQ hold", "SPY hold"]
    assert r["not_run"][0]["reason"].startswith("BTC/USD: bars too short")


def test_26_4_a11_a_default_written_out_is_the_same_rule_as_the_rule_in_force(tmp_path):
    t = tmp_path
    setup(t)
    (t / "r.yaml").write_text("symbol: QQQ\nstrategy: trend\nmonths: 10\nset_on: 2026-12-04\nreason: x\n")
    (t / "c.yaml").write_text("- {symbol: QQQ, strategy: trend}\n- {symbol: QQQ, strategy: trend, months: 12}\n")
    got = fs.candidates(str(t / "c.yaml"), str(t / "r.yaml"))
    assert [(c[0].get("months"), c[1]) for c in got] == [(10, True), (12, False)]


def test_26_4_a11_the_same_rule_spelled_twice_is_one_entry_in_the_file_and_one_line_in_n(tmp_path):
    setup(tmp_path)
    (tmp_path / "r.yaml").write_text("symbol: QQQ\nstrategy: trend\nmonths: 10\nset_on: 2026-12-04\nreason: x\n")
    (tmp_path / "c.yaml").write_text("- {symbol: QQQ, strategy: trend}\n- {symbol: QQQ, strategy: trend, months: 10}\n")
    reg = tmp_path / "trials.jsonl"
    assert run(tmp_path, "--trials", str(reg)) == 0
    assert labels(out(tmp_path)["results"]) == ["QQQ trend 10m"]
    assert len(reg.read_text().strip().split("\n")) == 1


def test_26_4_a12_a_window_of_one_day_writes_a_file_and_each_entry_says_too_few_days(tmp_path, capsys):
    setup(tmp_path, last_n_forward=1)
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert r["days"] == 1 and r["results"] == []
    assert labels(r["not_run"]) == ["QQQ hold", "SPY hold", "QQQ weekly 4"]
    for n in r["not_run"]:
        assert set(n) == {"rule", "label", "current", "reason"} and "too few days" in n["reason"], n
    assert r["shadow"]["status"] == "no bars" and "too few days" in r["shadow"]["reason"]
    assert all(b["status"] == "no bars" and "too few days" in b["reason"] for b in r["baselines"])
    assert "not run (too few days" in capsys.readouterr().out


def test_26_4_a12_a_window_of_one_day_with_an_ai_folder_and_a_pair_still_writes_a_file(tmp_path):
    four_setup(tmp_path, forward=1)
    (tmp_path / "ai").mkdir()
    (tmp_path / "c.yaml").write_text(yaml.safe_dump([{"symbol": "BTC/USD", "strategy": "buyhold"}]))
    assert run(tmp_path, "--ai-decisions", str(tmp_path / "ai")) == 0
    r = out(tmp_path)
    assert r["days"] == 1 and r["results"] == [] and r["ai_trader_note"]
    assert all("too few days" in n["reason"] for n in r["not_run"])
    assert [b["status"] for b in r["baselines"]] == ["no bars"] * len(r["baselines"])


def test_26_4_a12_two_days_are_scored_as_before(tmp_path):
    setup(tmp_path, last_n_forward=2)
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert r["days"] == 2 and "not_run" not in r and len(r["results"]) == 3


# ---- plan/27, chunk 27.9 (A17, A18): a crypto entry also reports its drawdown over every calendar day -------------

def weekend_dip_setup(tmp_path):
    """crypto_setup with a BTC buy-and-hold candidate, and BTC/USD closes that fall 10% on a forward Saturday and
    are back on Sunday: the benchmark's dates (weekdays) never see the fall. Returns (fwd, days, saturday)."""
    from datetime import timedelta
    fwd, days = crypto_setup(tmp_path, rules=[{"symbol": "BTC/USD", "strategy": "buyhold"}])
    sat = next(d for d in fwd[5:] if (d + timedelta(days=1)).weekday() == 5)    # a Friday of the window
    sat = sat + timedelta(days=1)
    closes = [50000.0 + 100 * i for i in range(len(days))]
    i = days.index(sat)
    closes[i] = closes[i - 1] * 0.90
    closes[i + 1] = closes[i - 1] * 1.01
    write_csv(tmp_path / BTC_FILE, days, closes)
    return fwd, days, sat


def test_27_9_a17_a_crypto_entry_reports_the_drawdown_over_every_calendar_day(tmp_path):
    from engine.metrics import max_drawdown
    from engine.strategies import TrendSMADaily
    fwd, days, sat = weekend_dip_setup(tmp_path)
    assert run(tmp_path) == 0
    r = out(tmp_path)
    cost = yaml.safe_load((tmp_path / "cost.yaml").read_text())
    for row, strat in ((entry(r, "BTC/USD hold"), None), (by_id(r)["btc-trend"], TrendSMADaily("BTC/USD", 200))):
        if strat is None:
            from engine.strategies import BuyAndHold as BuyHold
            strat = BuyHold("BTC/USD")
        curve, _, _ = engine_run(tmp_path, strat, ["BTC/USD"], fwd[-1], relaxed_limits(), cost, asset_class="crypto")
        assert any(p.date == sat for p in curve)
        every_day = max_drawdown([float(p.equity) for p in curve])
        assert row["max_drawdown_all_days"] == pytest.approx(every_day)
        assert row["max_drawdown"] == pytest.approx(max_drawdown([e for d, e in row["curve"]]), abs=1e-4)
        assert row["max_drawdown_all_days"] > row["max_drawdown"] + 0.02     # the weekend fall is only in the new one
    assert entry(r, "BTC/USD hold")["max_drawdown_all_days"] > 0.08


def test_27_9_a17_a_stock_entry_and_a_stock_baseline_have_no_such_field(tmp_path):
    crypto_setup(tmp_path)
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert "max_drawdown_all_days" not in entry(r, "SPY hold")
    assert [b["id"] for b in r["baselines"] if "max_drawdown_all_days" in b] == ["btc-trend"]


def test_27_9_a18_the_scorecard_and_the_bar_read_the_file_as_before_with_or_without_the_new_field(tmp_path):
    import copy
    import loop_decision as ld
    import loop_scorecard as sc
    weekend_dip_setup(tmp_path)
    assert run(tmp_path) == 0
    with_field = out(tmp_path)
    assert any("max_drawdown_all_days" in x for x in with_field["results"] + with_field["baselines"])
    without = copy.deepcopy(with_field)
    for x in without["results"] + without["baselines"]:
        x.pop("max_drawdown_all_days", None)
    assert sc.dumps(sc.score([], with_field)) == sc.dumps(sc.score([], without))
    rule = {"symbol": "BTC/USD", "strategy": "buyhold"}
    old = {"symbol": "SPY", "strategy": "buyhold"}
    n = {"n": 1, "effective": 1}
    assert ld.evidence([], old, rule, with_field, n) == ld.evidence([], old, rule, without, n)


# ---- 26.13: each rule row carries `weights` (A32, TW-2, D91) ------------------------------------

def test_a32_each_rule_row_has_weights_one_entry_per_curve_date_and_every_other_field_is_as_before(tmp_path, monkeypatch):
    setup(tmp_path, last_n_forward=12)
    assert run(tmp_path) == 0
    text = (tmp_path / "o.json").read_text()
    r = json.loads(text)
    assert r["results"]
    for row in r["results"]:
        assert list(row)[list(row).index("end_equity") + 1] == "weights"      # additive, right after the tax fields
        assert [d for d, _ in row["weights"]] == [d for d, _ in row["curve"]]
        assert all(isinstance(w, dict) for _, w in row["weights"])
    hold = next(x for x in r["results"] if x["label"] == "QQQ hold")
    assert all(w == {"QQQ": 1.0} for _, w in hold["weights"])     # held every session
    monkeypatch.setattr(fs, "decision_weights", lambda led, curve: None)   # the file as it was before the field
    assert run(tmp_path) == 0
    old = (tmp_path / "o.json").read_text()
    assert all("weights" not in x for x in json.loads(old)["results"])
    stripped = json.loads(text)
    for row in stripped["results"]:
        del row["weights"]
    assert json.dumps(stripped, indent=1) == json.dumps(json.loads(old), indent=1)   # nothing else moved


def test_a32_a_weekly_rule_changes_its_weights_on_a_week_end_only(tmp_path):
    ds = setup(tmp_path, last_n_forward=12)
    assert run(tmp_path) == 0
    row = next(x for x in out(tmp_path)["results"] if x["label"] == "QQQ weekly 4")
    changed = [d for (d, w), (_, prev) in zip(row["weights"][1:], row["weights"]) if w != prev]
    weekends = [d.isoformat() for d, n in zip(ds, ds[1:]) if n.isocalendar()[:2] != d.isocalendar()[:2]]
    assert all(d in weekends for d in changed)


def test_a32_the_ai_trader_row_and_baselines_carry_no_weights(tmp_path):
    setup(tmp_path)
    assert run(tmp_path) == 0
    r = out(tmp_path)
    assert all("weights" not in b for b in r["baselines"])


# --- 32.5 (severity 3 pins; green on today's code). No calendar, no bars file, no holiday list: the
# functions are called with fake readers and a made-up decision folder. ---

from datetime import datetime, timezone  # noqa: E402
from types import SimpleNamespace as _NS  # noqa: E402

from engine import ai_trader  # noqa: E402
from engine.data import DataError  # noqa: E402

_FWD = [date(2026, 12, 3), date(2026, 12, 4), date(2026, 12, 7), date(2026, 12, 8), date(2026, 12, 9)]


def _no_calendar(monkeypatch):
    """The session's open is a fixed 14:30 UTC, so decision files check without exchange_calendars."""
    monkeypatch.setattr(ai_trader, "session_open",
                        lambda day: datetime(day.year, day.month, day.day, 14, 30, tzinfo=timezone.utc))


def _decisions(tmp_path, *days_targets):
    folder = tmp_path / "dec"
    folder.mkdir(exist_ok=True)
    for day, targets in days_targets:
        (folder / f"{day.isoformat()}.json").write_text(json.dumps(
            {"session": day.isoformat(), "written_at": f"{day.isoformat()}T14:29:00Z",
             "targets": targets, "reason": "made up"}))
    return folder


def _bars(dates):
    return [_NS(date=d) for d in dates]


def _describe(adj=None):
    return lambda sym: {"symbol": sym, "adjustment": (adj or {}).get(sym, "all")}


def test_mu3_forward_sim_63_36_ai_replay_returns_the_replay_the_feeds_the_series_and_the_note(tmp_path, monkeypatch):
    _no_calendar(monkeypatch)
    # a file for 12-04 (names QQQ and SPY) and one for 12-03, the first forward day, which is left out
    folder = _decisions(tmp_path, (_FWD[0], {"SPY": 1}), (_FWD[1], {"QQQ": 0.5, "SPY": 0.5}))
    older = date(2026, 12, 1)                       # before FORWARD_START: not a forward day
    read = lambda sym: _bars([older] + _FWD)        # noqa: E731
    got = fs.ai_replay(folder, "SPY", _FWD, read, _describe())
    replay, feeds, series, note = got
    assert replay.used == ("2026-12-04",)
    assert list(feeds) == ["SPY", "QQQ"]            # the benchmark first, then the others
    assert list(series) == ["SPY", "QQQ"] and series["QQQ"]["adjustment"] == "all"
    assert note == "1 decision file not replayed: 2026-12-03 (the first forward day, which has no close before it)"


def test_mu3_forward_sim_63_36_a_log_with_nothing_left_out_has_no_note(tmp_path, monkeypatch):
    _no_calendar(monkeypatch)
    folder = _decisions(tmp_path, (_FWD[1], {"QQQ": 1}))
    replay, feeds, series, note = fs.ai_replay(folder, "SPY", _FWD, lambda s: _bars(_FWD), _describe())
    assert note is None and list(feeds) == ["SPY", "QQQ"]


def test_mu3_forward_sim_97_a_symbol_with_no_readable_bars_file_gives_no_replay_and_says_so(tmp_path, monkeypatch):
    _no_calendar(monkeypatch)
    folder = _decisions(tmp_path, (_FWD[1], {"QQQ": 1}))

    def read(sym):
        if sym == "QQQ":
            raise DataError("QQQ.csv: no such file")
        return _bars(_FWD)
    assert fs.ai_replay(folder, "SPY", _FWD, read, _describe()) == (None, None, None, "QQQ: no bars file that can be read")


def test_mu3_forward_sim_99_a_symbol_on_other_forward_days_than_the_benchmark_gives_no_replay(tmp_path, monkeypatch):
    _no_calendar(monkeypatch)
    folder = _decisions(tmp_path, (_FWD[1], {"QQQ": 1}))
    read = lambda sym: _bars(_FWD if sym == "SPY" else _FWD[:-1])        # noqa: E731
    assert fs.ai_replay(folder, "SPY", _FWD, read, _describe()) == (
        None, None, None, "QQQ: its forward dates are not the benchmark's")


def test_mu3_forward_sim_ai_replay_a_symbol_with_another_adjustment_gives_no_replay(tmp_path, monkeypatch):
    _no_calendar(monkeypatch)
    folder = _decisions(tmp_path, (_FWD[1], {"QQQ": 1}))
    got = fs.ai_replay(folder, "SPY", _FWD, lambda s: _bars(_FWD), _describe({"QQQ": "split"}))
    assert got == (None, None, None, "QQQ: its bars' adjustment is 'split', the benchmark's is 'all'")


def test_mu3_forward_sim_11_a_file_on_the_last_forward_day_is_not_called_after_it():
    # `last` is fwd[-1]. A file for the last day (here unused for another reason) keeps its own reason, and
    # a day after it is "after the last forward day". With fwd[-2] as `last` the first would be called "after".
    replay = _NS(unused=[("2026-12-09", "a reason of its own"), ("2026-12-10", "x"), ("2026-12-08", "y")])
    assert fs._left_out(replay, _FWD) == (
        "3 decision files not replayed: 2026-12-09 (a reason of its own); 2026-12-10 (after the last forward day); "
        "2026-12-08 (not a forward day of the benchmark's)")


def test_mu3_forward_sim_21_the_rule_in_force_is_counted_once_when_a_candidate_is_the_same_rule(tmp_path):
    (tmp_path / "r.yaml").write_text("symbol: QQQ\nstrategy: buyhold\nset_on: 2026-12-04\nreason: x\n")
    (tmp_path / "c.yaml").write_text("- {symbol: QQQ, strategy: buyhold}\n- {symbol: SPY, strategy: buyhold}\n"
                                     "- {symbol: SPY, strategy: buyhold}\n")
    got = fs.candidates(str(tmp_path / "c.yaml"), str(tmp_path / "r.yaml"))
    assert [(c[0]["symbol"], c[1]) for c in got] == [("QQQ", True), ("SPY", False)]


def _shadow_read(bars=None, boom=None):
    def read(sym):
        assert sym == "QQQ"                          # the shadow's own symbol
        if boom:
            raise boom
        return bars
    return read


def test_mu3_forward_sim_69_every_shadow_row_that_cannot_run_says_no_bars_and_why():
    two = [_NS(date=_FWD[0], equity=2000.0), _NS(date=_FWD[1], equity=2001.0)]
    nothing = fs.score_shadow(_shadow_read(), [], None, None)
    assert nothing["status"] == "no bars" and nothing["reason"] == "no forward days yet"
    assert nothing["rule"] == fs.SHADOW_RULE and nothing["since"] == "2026-12-05" and nothing["label"]
    one = fs.score_shadow(_shadow_read(), two[:1], None, None)
    assert one["status"] == "no bars" and one["reason"] == "too few days: 1 forward day, a return needs at least 2"
    for boom, name in ((OSError("x"), "OSError"), (DataError("x"), "DataError"), (ValueError("x"), "ValueError")):
        r = fs.score_shadow(_shadow_read(boom=boom), two, None, None)
        assert r["status"] == "no bars" and r["reason"] == f"QQQ: bars file not readable ({name})"
        assert r["rule"] == fs.SHADOW_RULE
    r = fs.score_shadow(_shadow_read(bars=_bars(_FWD[:1])), two, None, None)
    assert r["status"] == "no bars" and r["reason"] == "QQQ: its forward dates are not the benchmark's"
    assert set(r) == {"rule", "label", "since", "status", "reason"}


# ---- 26.6 (A16, D70): one list of the symbols to fetch --------------------------------------------

def _decision(folder, day, targets):
    folder.mkdir(exist_ok=True)
    (folder / f"{day}.json").write_text(json.dumps(
        {"session": day, "written_at": f"{day}T14:29:00Z", "targets": targets, "reason": "made up"}))


def _list_files(tmp_path):
    (tmp_path / "c.yaml").write_text(yaml.safe_dump([{"symbol": "QQQ", "strategy": "buyhold"},
                                                     {"symbol": "BTC/USD", "strategy": "buyhold"}]))
    (tmp_path / "r.yaml").write_text("symbol: SPY\nstrategy: buyhold\nset_on: 2026-12-04\nreason: x\n")
    (tmp_path / "g.yaml").write_text(yaml.safe_dump([{"symbol": "IWM", "strategy": "buyhold"}]))
    return ["--list-symbols", "--candidates", str(tmp_path / "c.yaml"), "--rules", str(tmp_path / "r.yaml"),
            "--generated", str(tmp_path / "g.yaml")]


def test_list_symbols_is_spy_the_rules_the_generated_and_the_ai_decisions(tmp_path, capsys):
    argv = _list_files(tmp_path)
    _decision(tmp_path / "ai", "2026-12-07", {"IEF": 0.5, "TLT": 0.2})        # TLT: in no candidate list
    assert fs.main(argv + ["--ai-decisions", str(tmp_path / "ai")]) == 0
    out = capsys.readouterr()
    assert out.out.split() == ["BTC/USD", "IEF", "IWM", "QQQ", "SPY", "TLT"] and out.err == ""
    assert not (tmp_path / "o.json").exists()                                  # no --bars-dir, no --out, nothing written


def test_list_symbols_without_a_usable_log_names_the_rules_alone(tmp_path, capsys):
    argv = _list_files(tmp_path)
    assert fs.main(argv) == 0                                                  # no --ai-decisions
    assert capsys.readouterr().out.split() == ["BTC/USD", "IWM", "QQQ", "SPY"]
    assert fs.main(argv + ["--ai-decisions", str(tmp_path / "missing")]) == 0   # no folder
    assert capsys.readouterr().out.split() == ["BTC/USD", "IWM", "QQQ", "SPY"]
    (tmp_path / "ai").mkdir()
    (tmp_path / "ai" / "junk.txt").write_text("x")                              # a refused log adds none
    assert fs.main(argv + ["--ai-decisions", str(tmp_path / "ai")]) == 0
    assert capsys.readouterr().out.split() == ["BTC/USD", "IWM", "QQQ", "SPY"]


def test_a_run_still_needs_bars_dir_and_out(tmp_path):
    with pytest.raises(SystemExit):
        fs.main(["--out", str(tmp_path / "o.json")])
