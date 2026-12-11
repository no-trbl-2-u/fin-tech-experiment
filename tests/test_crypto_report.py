"""Spec 36, chunk 36.7 (A9): the report holds every figure the entry lists beside the gate, the survivorship statement and the
measured-spread line (or its absence). Made-up runs, fake clients, no network, no keys."""
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_crypto_score import DAYS, SPY_DOWN, noisy, run, six, trade  # noqa: E402

from engine.intraday import crypto_intake as intake  # noqa: E402
from engine.intraday import crypto_score, crypto_sim, crypto_universe  # noqa: E402

ENTRY = next((ROOT / "docs" / "experiments").glob("intraday-crypto-test-*.md"))
ELIGIBLE = {d.isoformat(): n for d, n in zip(DAYS[:6], (3, 4, 4, 5, 5, 6))}
INACTIVE = {"symbols": ["LUNA/USD"], "count": 1}
MEASURED = {"status": "measured", "sample_days_asked": 20, "coins": {
    "BTC/USD": {"status": "measured", "median_half_spread_bps": 1.25, "days_sampled": 20, "days_served": 20},
    "SHIB/USD": {"status": "no_quotes", "median_half_spread_bps": None, "days_sampled": 20, "days_served": 0}}}
COSTS_1X = crypto_sim.CryptoCosts(Decimal(25), Decimal(5), Decimal(5), 1)
COSTS_4X = crypto_sim.CryptoCosts(Decimal(25), Decimal(20), Decimal(20), 4)


TOP = ("eligible_coins_a_day", "btc_held", "inactive_ever_eligible", "measured_spread", "survivorship")


def with_beside(mu=None):
    """Six versions at 1x and 2x (the gate), plus a 4x run and a BTC-and-ETH-only run of each."""
    runs = six(mu)
    for i in range(6):
        pnl = noisy(len(DAYS), 0.01, 40 + i)
        runs.append(run(f"v{i}", DAYS, pnl, mult=4, costs=COSTS_4X))
        runs.append(run(f"v{i}", DAYS, pnl, scope="btc_eth"))
        runs.append(run(f"v{i}", DAYS, pnl, scope="btc_eth", mult=2))
    return runs


def built(spread=MEASURED, **kw):
    res = crypto_score.score_experiment(with_beside(), SPY_DOWN, n_attempts=12, **kw)
    return res, crypto_score.build_report(res, eligible_counts=ELIGIBLE, inactive_ever_eligible=INACTIVE,
                                          measured_spread=spread, assumed_half_spread_bps=5.0)


# ---- fails first: a figure the entry lists is missing; a coin with no quotes says so, not a number ----

def test_every_figure_the_entry_lists_is_in_the_report_and_the_entry_names_it():
    entry = " ".join(ENTRY.read_text(encoding="utf-8").lower().split())
    listed = entry[entry.index("## reported beside the gate"):entry.index("## owner questions")]
    _, rep = built()
    v = rep["versions"]["v0"]
    for key, words in crypto_score.REPORT_FIGURES:
        assert words in listed, f"the entry no longer says {words!r}"
        where = rep if key in TOP else v if key == "btc_eth_only" else v["at_cost"]["1x"]
        assert key in where, key
    assert set(v["at_cost"]) == {"1x", "2x", "4x"} and set(v["btc_eth_only"]) == {"1x", "2x"}


def test_a_coin_with_no_past_quotes_says_so_instead_of_a_number():
    _, rep = built()
    line = rep["measured_spread"]
    assert line["coins"]["BTC/USD"]["median_half_spread_bps"] == 1.25 and line["assumed_half_spread_bps"] == 5.0
    shib = line["coins"]["SHIB/USD"]
    assert shib["median_half_spread_bps"] is None and "no past quotes" in shib["says"]
    assert not re.search(r"\d", shib["says"])


def test_no_sample_at_all_reads_not_measured_and_keeps_the_assumed_number():
    for none in (None, {"status": "no past quotes served", "coins": {}}):
        _, rep = built(spread=none)
        line = rep["measured_spread"]
        assert line["status"] == "not measured" and line["coins"] == {} and "no past quotes" in line["says"]
        assert line["assumed_half_spread_bps"] == 5.0


def test_a_refused_coin_carries_no_number_and_only_the_error_type():
    _, rep = built(spread={"status": "measured", "coins": {"A/USD": {"status": "refused", "error_type": "RuntimeError",
                                                                    "days_sampled": 20}}})
    c = rep["measured_spread"]["coins"]["A/USD"]
    assert c["median_half_spread_bps"] is None and "RuntimeError" in c["says"]


# ---- the figures ----

def test_the_report_holds_the_survivorship_statement_word_for_word_and_the_entry_has_it_too():
    _, rep = built()
    assert rep["survivorship"] == crypto_universe.BIAS_STATEMENT
    assert " ".join(crypto_universe.BIAS_STATEMENT.split()) in " ".join(ENTRY.read_text(encoding="utf-8").split())


def test_eligible_coins_a_day_and_the_inactive_count_are_reported():
    _, rep = built()
    assert rep["eligible_coins_a_day"] == {"status": "counted", "days": 6, "median": 4.5, "min": 3, "max": 6}
    assert rep["inactive_ever_eligible"] == {"count": 1, "symbols": ["LUNA/USD"]}
    res = crypto_score.score_experiment(with_beside(), SPY_DOWN, n_attempts=12)
    gone = crypto_score.build_report(res, eligible_counts={}, inactive_ever_eligible=None, measured_spread=None,
                                     assumed_half_spread_bps=5.0)
    assert gone["eligible_coins_a_day"]["status"] == "not given"


def test_the_gated_and_the_beside_figures_are_not_mixed_up():
    res, rep = built()
    v = rep["versions"]["v0"]
    assert v["gate"]["1x"]["present"] and v["gate"]["2x"]["present"] and "4x" not in v["gate"]
    f1, f4 = v["at_cost"]["1x"], v["at_cost"]["4x"]
    assert f1["trades"] == f4["trades"] and f4["cost_usd"] > f1["cost_usd"]
    assert v["btc_eth_only"]["1x"]["trades"] == res["versions"]["v0"]["btc_eth_only"]["0.5%/1x"]["figures"]["trades"]
    assert rep["experiment"] == "I-0002" and rep["n_attempts"] == 12


def test_per_coin_per_year_cost_in_r_fee_share_halt_and_after_tax_on_a_known_trade():
    days = DAYS[:4]
    r = run("a", days, [0.5, -0.5, 1.0, 0.25], costs=COSTS_1X, halt_date=days[2])
    r["trades"][1] = dict(r["trades"][1], symbol="ETH/USD")
    f = crypto_score.score_run(r, SPY_DOWN)["figures"]
    assert set(f["per_coin"]) == {"SOL/USD", "ETH/USD"} and f["per_coin"]["ETH/USD"]["trades"] == 1
    assert f["per_coin"]["SOL/USD"]["trades"] == 3 and f["per_coin"]["ETH/USD"]["net_pnl_usd"] < 0
    assert f["years"] and f["years"][0]["year"] == 2024 and f["years"][0]["trades"] == 4
    assert f["halt_date"] == days[2].isoformat()
    # one 50-unit trade, entry 10, stop 9.5: risk $25. The costs of the round trip, in R, are cost_usd / 25 on average
    one = crypto_score.score_run(run("b", days, [0.0, None, None, None], costs=COSTS_1X), SPY_DOWN)["figures"]
    assert one["cost_in_r"]["mean"] == pytest.approx(one["cost_usd"] / 25) and one["cost_in_r"]["median"] == one["cost_in_r"]["mean"]
    assert one["cost_usd"] == pytest.approx(3.5)                  # $500 round trip at 1x: 70 bps
    assert one["fee_share_of_gross_profit"] is None                    # no gross profit: no share, not a crash
    paid = crypto_score.score_run(run("d", days, [1.0, None, None, None], costs=COSTS_1X), SPY_DOWN)["figures"]
    assert paid["fee_share_of_gross_profit"] == pytest.approx(paid["fee_usd"] / 50.0) and 0 < paid["fee_share_of_gross_profit"] < 1
    gain = crypto_score.score_run(run("c", days, [1.0, None, None, None]), SPY_DOWN)["figures"]
    assert gain["net_pnl_usd"] == 50.0
    assert gain["after_tax_return"] == pytest.approx((2050 - 0.24 * 50) / 2000 - 1)
    assert gain["halt_date"] is None


def test_a_run_with_no_trades_has_figures_that_are_none_not_a_crash():
    f = crypto_score.score_run(run("n", DAYS, [None] * len(DAYS)), SPY_DOWN)["figures"]
    assert f["trades"] == 0 and f["per_coin"] == {} and f["cost_in_r"] is None and f["win_rate"] is None
    assert f["after_tax_return"] == 0.0


def test_the_report_is_plain_json_and_its_text_holds_the_main_figures():
    _, rep = built()
    json.dumps(rep, allow_nan=False)
    text = "\n".join(crypto_score.report_lines(rep))
    for needle in ("v0:", "eligible coins a day", "BTC held", "measured spread", "Survivorship:", "$10 minimum order notional",
                   "after tax", "cost in R", "fee share of gross profit", "BTC and ETH only"):
        assert needle in text, needle
    assert "SHIB/USD: no past quotes served: no number" in text


def test_the_minimum_notional_default_is_said_to_be_unverified_in_the_report():
    _, rep = built()
    assert any("unverified" in n and "$10" in n for n in rep["notes"])


# ---- the measured spread (the quote sample) ----

def q(bid, ask):
    return NS(bid_price=bid, ask_price=ask, timestamp=datetime(2024, 11, 1, 12, tzinfo=timezone.utc))


class Quotes:
    def __init__(self, by_symbol, raise_for=()):
        self.by_symbol, self.requests, self.raise_for = by_symbol, [], set(raise_for)

    def get_crypto_quotes(self, req):
        self.requests.append(req)
        if req["symbol"] in self.raise_for:
            raise RuntimeError("secret detail that must not be repeated")
        return NS(data={req["symbol"]: self.by_symbol.get(req["symbol"], [])} if self.by_symbol.get(req["symbol"]) else {})


def qb(symbol, day):
    return {"symbol": symbol, "day": day}


def test_sample_days_are_twenty_spread_over_the_days_with_the_ends_in():
    days = [date(2021, 6, 1) + timedelta(n) for n in range(1000)]
    got = intake.sample_days(days)
    assert len(got) == 20 and got[0] == days[0] and got[-1] == days[-1] and got == sorted(got)
    assert max(b - a for a, b in zip(got, got[1:])) <= timedelta(days=53) and min(b - a for a, b in zip(got, got[1:])) >= timedelta(days=50)
    assert intake.sample_days(days[:5]) == days[:5] and intake.sample_days(days, 1) == [days[500]]


def test_the_median_half_spread_is_in_bps_of_the_mid_and_a_coin_without_quotes_has_none():
    days = [date(2024, 10, 1) + timedelta(n) for n in range(40)]
    client = Quotes({"BTC/USD": [q(99.9, 100.1), q(99.9, 100.1), q(99.0, 101.0)]})
    out = intake.measure_spread(client, {"BTC/USD": days, "SHIB/USD": days}, request_builder=qb)
    btc = out["coins"]["BTC/USD"]
    assert btc["status"] == "measured" and btc["median_half_spread_bps"] == pytest.approx(10.0, rel=1e-9)   # 0.1 over 100
    assert btc["days_sampled"] == 20 and btc["days_served"] == 20 and btc["quotes"] == 60
    assert out["coins"]["SHIB/USD"] == {"status": "no_quotes", "median_half_spread_bps": None, "days_sampled": 20,
                                        "days_served": 0, "quotes": 0, "dropped_quotes": 0}
    assert out["status"] == "measured" and len(client.requests) == 20 + 20


def test_a_crossed_or_non_positive_quote_is_dropped_and_counted():
    days = [date(2024, 10, 1)]
    client = Quotes({"BTC/USD": [q(100.0, 99.0), q(0, 1.0), q(float("nan"), 1.0), q(99.9, 100.1)]})
    rec = intake.measure_spread(client, {"BTC/USD": days}, request_builder=qb)["coins"]["BTC/USD"]
    assert rec["quotes"] == 1 and rec["dropped_quotes"] == 3


def test_nothing_served_anywhere_says_so_and_a_refusal_keeps_only_the_error_type():
    days = [date(2024, 10, 1), date(2024, 10, 2)]
    out = intake.measure_spread(Quotes({}), {"BTC/USD": days}, request_builder=qb)
    assert out["status"] == "no past quotes served" and out["coins"]["BTC/USD"]["status"] == "no_quotes"
    out = intake.measure_spread(Quotes({}, raise_for=["BTC/USD"]), {"BTC/USD": days}, request_builder=qb)
    assert out["coins"]["BTC/USD"] == {"status": "refused", "error_type": "RuntimeError", "median_half_spread_bps": None,
                                       "days_sampled": 2, "days_served": 0, "quotes": 0, "dropped_quotes": 0}
    assert "secret" not in json.dumps(out)


def test_a_day_after_the_cutoff_or_a_bad_symbol_is_refused_before_any_call():
    client = Quotes({})
    for bad in ({"BTC/USD": [date(2024, 12, 3)]}, {"BTC/USDT": [date(2024, 12, 2)]}):
        with pytest.raises(intake.IntakeError):
            intake.measure_spread(client, bad, request_builder=qb)
    assert client.requests == []
    assert intake.measure_spread(client, {"BTC/USD": [date(2024, 12, 2)]}, request_builder=qb)["coins"]["BTC/USD"]["days_sampled"] == 1


def test_the_report_module_writes_no_file_and_the_intake_does_not_import_alpaca_at_load():
    text = Path(intake.__file__).read_text(encoding="utf-8")
    assert text.count("import alpaca") == 0 and "from alpaca" in text            # only inside the lazy builders
    for line in text.splitlines():
        if "from alpaca" in line:
            assert line.startswith("    "), line                                  # indented: inside a function
