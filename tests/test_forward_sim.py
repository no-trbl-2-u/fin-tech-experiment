import json
import os
import sys
from datetime import date

import pytest
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import forward_sim as fs  # noqa: E402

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
                          "results", "benchmark_curve"]
    drop = ("benchmark_series", "series")
    assert {k: v for k, v in full.items() if k not in drop} == {k: v for k, v in bare.items() if k not in drop}
    assert "benchmark SPY: feed iex, adjustment all, dividends yes" in capsys.readouterr().out
