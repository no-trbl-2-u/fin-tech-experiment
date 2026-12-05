import json
import os
import sys
from datetime import date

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


def run(tmp_path, *extra, now="2027-06-01T00:00:00"):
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
                          "baselines"]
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
    assert [b["status"] for b in r["baselines"]] == ["ran", "ran", "not built", "not built"]
    dates = [d for d, _ in r["benchmark_curve"]]
    for b, entry in zip(r["baselines"], bl.BASELINES):
        assert (b["label"], b["symbols"], b["parameters"]) == (entry.label, list(entry.symbols),
                                                               dict(entry.parameters))
        assert "current" not in b and "rule" not in b           # never the rule in use, never a paper rule
        if b["status"] == "ran":
            assert list(b) == RAN_KEYS
            assert [d for d, _ in b["curve"]] == dates          # on the benchmark curve's dates
            assert b["curve"][0][1] == 2000.0                   # the candidates' starting capital
            assert isinstance(b["fills"], int) and isinstance(b["refusals"], int)
        else:
            assert list(b) == IDLE_KEYS and b["reason"]
    assert len(r["results"]) == 3 and all("id" not in x for x in r["results"])
    text = capsys.readouterr().out
    for b in r["baselines"]:
        assert f"baseline {b['label']}: " in text
    assert text.count("not built") == 2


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
        assert list(full) == OLD_KEYS + TAX_KEYS + COST_KEYS + ["opens", "baselines"]
        return json.dumps({k: v for k, v in full.items() if k != "baselines"}, indent=1), full["baselines"]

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
    assert trend["status"] == "no bars" and list(trend) == IDLE_KEYS and "SPY" in trend["reason"]
    assert vol["status"] == "ran"                               # 22 closes are enough for the volatility target
    assert len(r["results"]) == 3 and r["days"] == 10           # the candidates are still scored
    assert f"baseline {trend['label']}: no bars" in capsys.readouterr().out


def test_a_missing_bars_file_reads_no_bars_and_the_candidates_are_still_scored(tmp_path):
    ds = setup(tmp_path)
    os.remove(tmp_path / "SPY.csv")
    cands = [({"symbol": "QQQ", "strategy": "buyhold"}, True)]
    r = fs.simulate(cands, tmp_path, relaxed_limits(), costs(), bench="QQQ",
                    now=datetime_utc(2027, 6, 1))
    assert [b["status"] for b in r["baselines"]] == ["no bars", "no bars", "not built", "not built"]
    assert all("SPY" in b["reason"] and list(b) == IDLE_KEYS for b in r["baselines"][:2])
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
    assert list(r) == [k for k in OLD_KEYS if k != "benchmark_curve"] + COST_KEYS + ["opens", "baselines"]
    assert [b["status"] for b in r["baselines"]] == ["no bars", "no bars", "not built", "not built"]
    assert all(list(b) == IDLE_KEYS for b in r["baselines"])
    assert all("no forward days" in b["reason"] for b in r["baselines"][:2])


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
        assert len(r["results"]) == 1 and [b["status"] for b in r["baselines"][2:]] == ["not built", "not built"]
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
        assert list(full) == OLD_KEYS + TAX_KEYS + COST_KEYS + ["opens", "baselines"]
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
    assert text.endswith(json.dumps({"baselines": json.loads(text)["baselines"]}, indent=1)[1:])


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
    assert list(r)[-4:] == COST_KEYS + ["opens", "baselines"]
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
    assert list(r) == OLD_KEYS + TAX_KEYS + COST_KEYS + ["opens", "baselines"]
    assert r["costs_used"] == costs(**BASE_COSTS) == yaml.safe_load((tmp_path / "cost.yaml").read_text())
    assert r["cost_model"] == broker.COST_MODEL == 1 and type(r["cost_model"]) is int
    crypto = {"fee_taker_bps": 25, "fee_maker_bps": 15, "half_spread_bps": 5, "slippage_bps": 5}
    sweep_setup(tmp_path, cost=dict(BASE_COSTS, short_term_tax_rate=0.5, crypto=crypto), forward=0)
    assert run(tmp_path) == 0
    r = out(tmp_path)                                                   # no forward days: still named
    assert list(r) == [k for k in OLD_KEYS if k != "benchmark_curve"] + COST_KEYS + ["opens", "baselines"]
    assert r["costs_used"] == costs(**BASE_COSTS, short_term_tax_rate=0.5, crypto=crypto)   # base values, not doubled
    assert r["cost_model"] == 1 and r["results"] == []


def test_the_sweep_adds_keys_and_every_field_that_existed_before_is_unchanged(tmp_path, monkeypatch):
    sweep_setup(tmp_path)
    for sym in ("SPY", "QQQ", "IWM", "DIA"):
        (tmp_path / f"{sym}.meta.json").write_text(json.dumps({"symbol": sym, "feed": "iex", "adjustment": "all"}))

    def without_the_sweep():
        full = json.loads((tmp_path / "o.json").read_text())             # dicts keep the file's key order
        assert list(full) == OLD_KEYS + TAX_KEYS + COST_KEYS + ["opens", "baselines"]
        for x in full["results"]:
            assert list(x) == RESULT_KEYS + ["stressed", "fragile",      # the two new keys come last,
                                             "realised_pnl", "start_equity", "end_equity"]   # then 14.5's three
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
