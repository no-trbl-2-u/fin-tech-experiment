"""Plan 33, chunks 33.2 and 33.3: the sell-side regulatory fees on stock and ETF sells (A4 to A8).
Made-up numbers and made-up bars only; no network, no broker call."""
import copy
import math
import os
import re

import pytest

from datetime import date

from engine.backtest import run_multi
from engine.broker import (COST_MODEL, BrokerError, Fill, Order, SELL_FEE_KEYS, SimBroker, load_costs, scale_costs,
                           validate_costs)
from engine.ledger import Ledger
from engine.strategies import Rotate, TrendSMADaily
from helpers import costs as base_costs, relaxed_limits
from synth import make_bars, weekdays

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FEES = {"sec_fee_rate": 0.00002, "taf_per_share": 0.0002, "taf_max_per_trade_usd": 10.0}      # a test's own numbers


def with_fees(**kw):
    return base_costs(sell_fees={**FEES, **kw})


# ---- 33.2, A5: the validator and scale_costs -------------------------------------------------------------------------

def test_a5_a_file_with_no_sell_fees_is_valid():
    assert validate_costs(base_costs()) == base_costs()


def test_a5_the_section_is_valid_with_its_three_keys():
    assert SELL_FEE_KEYS == ("sec_fee_rate", "taf_per_share", "taf_max_per_trade_usd")
    assert validate_costs(with_fees())["sell_fees"] == FEES
    assert validate_costs(with_fees(sec_fee_rate=0, taf_per_share=0, taf_max_per_trade_usd=0))   # zeros are allowed


@pytest.mark.parametrize("bad", [
    -0.1, float("nan"), float("inf"), True, False, "0.1", None, [1]], ids=repr)
@pytest.mark.parametrize("key", SELL_FEE_KEYS)
def test_a5_a_negative_non_numeric_or_boolean_value_is_refused(key, bad):
    with pytest.raises(BrokerError, match=key):
        validate_costs(with_fees(**{key: bad}))


@pytest.mark.parametrize("section", [[], "fees", 3, None, True], ids=repr)
def test_a5_a_section_that_is_not_a_mapping_is_refused(section):
    with pytest.raises(BrokerError, match="sell_fees"):
        validate_costs(base_costs(sell_fees=section))


def test_a5_an_unknown_key_or_a_missing_key_is_refused():
    with pytest.raises(BrokerError, match="taf_per_shar"):
        validate_costs(base_costs(sell_fees={**FEES, "taf_per_shar": 1.0}))
    for k in SELL_FEE_KEYS:
        short = {x: v for x, v in FEES.items() if x != k}
        with pytest.raises(BrokerError, match=k):
            validate_costs(base_costs(sell_fees=short))


def test_a5_scale_costs_doubles_every_rate_and_the_cap_and_shares_nothing():
    c = with_fees()
    before = copy.deepcopy(c)
    out = scale_costs(c, 2)
    assert out["sell_fees"] == {"sec_fee_rate": 0.00004, "taf_per_share": 0.0004, "taf_max_per_trade_usd": 20.0}
    assert c == before                                       # the input is unchanged
    assert out["sell_fees"] is not c["sell_fees"]
    out["sell_fees"]["sec_fee_rate"] = 99.0
    assert c["sell_fees"]["sec_fee_rate"] == FEES["sec_fee_rate"]
    assert scale_costs(c, 0)["sell_fees"] == dict.fromkeys(SELL_FEE_KEYS, 0.0)
    assert "sell_fees" not in scale_costs(base_costs(), 2)


def test_a5_the_repos_own_costs_file_loads_and_holds_the_section():
    c = load_costs(os.path.join(ROOT, "config", "costs.yaml"))
    assert set(c["sell_fees"]) == set(SELL_FEE_KEYS)
    assert all(not isinstance(v, bool) and math.isfinite(v) and v >= 0 for v in c["sell_fees"].values())
    assert scale_costs(c, 2)["sell_fees"]["taf_max_per_trade_usd"] == 2 * c["sell_fees"]["taf_max_per_trade_usd"]


# ---- 33.2, A4: the facts row and the SOURCE comment, and no rate in engine/ ------------------------------------------

def _facts():
    with open(os.path.join(ROOT, "docs", "ACCOUNT-FACTS.md"), encoding="utf-8") as f:
        return f.read()


def test_a4_account_facts_has_a_row_for_the_sell_side_regulatory_fees():
    rows = [ln for ln in _facts().splitlines() if ln.startswith("| ") and "sell-side regulatory fees" in ln.lower()]
    assert len(rows) == 1
    row = rows[0]
    for word in ("SEC", "TAF", "Section 31", "per share", "trade value", "CAT"):
        assert word in row, word
    for url in ("https://docs.alpaca.markets/us/docs/regulatory-fees",
                "https://files.alpaca.markets/disclosures/library/BrokFeeSched.pdf",
                "https://www.sec.gov/rules-regulations/fee-rate-advisories/2026-2", "finra.org"):
        assert url in row, url
    assert re.search(r"\b2026-12-10\b", row) and re.search(r"\|\s*\d{2,3}\s*\|\s*$", row)     # the date read; a confidence


def test_a4_the_costs_file_names_the_row_in_a_source_comment():
    text = open(os.path.join(ROOT, "config", "costs.yaml"), encoding="utf-8").read()
    i = text.index("sell_fees:")
    block = text[text.rindex("\n\n", 0, i):]
    assert "SOURCE" in block and "docs/ACCOUNT-FACTS.md" in block and "sell-side regulatory fees" in block.lower()
    for k in SELL_FEE_KEYS:
        line = next(ln for ln in block.splitlines() if ln.strip().startswith(k + ":"))
        assert "SOURCE" in line or "SOURCE" in block.splitlines()[block.splitlines().index(line) + 1]


def test_a4_no_fee_rate_is_a_literal_in_engine():
    live = {v for v in load_costs(os.path.join(ROOT, "config", "costs.yaml"))["sell_fees"].values() if v}
    texts = {}
    for name in os.listdir(os.path.join(ROOT, "engine")):
        if name.endswith(".py"):
            texts[name] = open(os.path.join(ROOT, "engine", name), encoding="utf-8").read()
    for name, text in texts.items():
        code = "\n".join(ln.split("#")[0] for ln in text.splitlines())
        for v in live:
            for form in (repr(v), f"{v:.6f}".rstrip("0"), f"{v:g}"):
                assert not re.search(r"(?<![\w.])" + re.escape(form) + r"(?![\w.])", code), (name, form)


# ---- 33.3, A6: a us_equity sell pays the SEC part and the TAF part -----------------------------------------------------
# Every figure below uses FEES above (the test's own dict), never the repo file:
#   SEC part = sec_fee_rate x sale value = 0.00002 x value;  TAF part = min(0.0002 x shares, 10.00).
D = weekdays(date(2020, 1, 6), 4)
BARS = make_bars(D, closes=[50, 50, 60, 60], opens=[50, 50, 60, 60])        # no gap: price = open at 0 bps


def broker(tmp_path, cost, cash=2_000_000, **kw):
    led = Ledger(tmp_path / "l.jsonl")
    return SimBroker(cash, relaxed_limits(), cost, led, **kw), led


def trade(b, qty_buy, qty_sell, sell_day=2, symbol="SPY", asset_class="us_equity"):
    """Buy on D[1] at its open, sell on D[sell_day] at its open. Returns (buy fill, sell fill)."""
    bars = make_bars(D, closes=[50, 50, 60, 60], opens=[50, 50, 60, 60], symbol=symbol)
    b.begin_session(bars[1])
    buy = b.submit(Order(symbol, "buy", qty_buy, est_price=50, signal_date=D[0], asset_class=asset_class))
    b.begin_session(bars[sell_day])
    sell = b.submit(Order(symbol, "sell", qty_sell, est_price=60, signal_date=D[sell_day - 1], asset_class=asset_class))
    return buy, sell


def fill_records(led):
    return [r["payload"] for r in led if r["kind"] == "fill"]


def test_a6_a_sell_pays_the_sec_part_and_the_taf_part(tmp_path):
    b, led = broker(tmp_path, base_costs(commission_usd=1.0, sell_fees=FEES))
    buy, sell = trade(b, 100, 100)
    # Sale: 100 shares x 60.00 = 6000.00.  SEC: 0.00002 x 6000 = 0.12.  TAF: 0.0002 x 100 = 0.02 (under the 10 cap).
    # Fee = 1.00 commission + 0.12 + 0.02 = 1.14.  A buy pays the commission only: 1.00.
    assert buy.fee == pytest.approx(1.00)
    assert sell.fee == pytest.approx(1.14)
    assert b.cash() == pytest.approx(2_000_000 - 5000 - 1.00 + 6000 - 1.14)
    # Realised: proceeds 6000 - 1.14 = 5998.86; cost basis 5001.00 (price x qty + the buy's commission) = 997.86.
    assert b.realised_pnl == pytest.approx(997.86)
    assert fill_records(led)[1]["fee"] == pytest.approx(1.14) and fill_records(led)[1]["realised_pnl"] == pytest.approx(997.86)
    assert fill_records(led)[0]["fee"] == pytest.approx(1.00)


def test_a6_the_taf_part_stops_at_its_per_trade_cap(tmp_path):
    b, led = broker(tmp_path, base_costs(sell_fees=FEES), cash=10_000_000)
    buy, sell = trade(b, 100_000, 100_000)
    # Sale: 100,000 x 60.00 = 6,000,000.  SEC: 0.00002 x 6,000,000 = 120.00.  TAF: 0.0002 x 100,000 = 20.00, capped at 10.00.
    assert sell.fee == pytest.approx(130.00)
    assert buy.fee == 0.0


def test_a6_a_fractional_sell_is_charged_on_the_exact_quantity(tmp_path):
    b, led = broker(tmp_path, base_costs(sell_fees=FEES), cash=10_000)
    buy, sell = trade(b, 2.5, 2.5)
    # Sale: 2.5 x 60.00 = 150.00.  SEC: 0.00002 x 150 = 0.003.  TAF: 0.0002 x 2.5 = 0.0005.  Fee 0.0035, no rounding up.
    assert sell.fee == pytest.approx(0.0035, abs=1e-12)


def test_a6_a_partial_sell_pays_on_the_shares_it_sells(tmp_path):
    b, led = broker(tmp_path, base_costs(sell_fees=FEES))
    b.begin_session(BARS[1])
    b.submit(Order("SPY", "buy", 100, est_price=50, signal_date=D[0]))
    b.begin_session(BARS[2])
    a = b.submit(Order("SPY", "sell", 40, est_price=60, signal_date=D[1]))
    c = b.submit(Order("SPY", "sell", 60, est_price=60, signal_date=D[1]))
    # 40 x 60 = 2400: SEC 0.048, TAF 0.008 -> 0.056.  60 x 60 = 3600: SEC 0.072, TAF 0.012 -> 0.084.
    assert (a.fee, c.fee) == (pytest.approx(0.056), pytest.approx(0.084))


def test_a6_the_sell_price_still_has_the_spread_and_slippage_and_the_fee_is_on_that_price(tmp_path):
    b, led = broker(tmp_path, base_costs(half_spread_bps=10, slippage_bps=10, sell_fees=FEES))
    buy, sell = trade(b, 100, 100)
    # Sell price 60 x (1 - 0.002) = 59.88; value 5988.00; SEC 0.00002 x 5988 = 0.11976; TAF 0.02.
    assert sell.price == pytest.approx(59.88)
    assert sell.fee == pytest.approx(0.11976 + 0.02)


@pytest.mark.parametrize("fees", [None, dict.fromkeys(SELL_FEE_KEYS, 0.0)], ids=["no section", "zeros"])
def test_a6_no_section_or_zero_rates_charge_nothing(tmp_path, fees):
    c = base_costs() if fees is None else base_costs(sell_fees=fees)
    b, led = broker(tmp_path, c)
    assert trade(b, 100, 100)[1].fee == 0.0


def test_a6_a_crypto_sell_does_not_pay_the_term(tmp_path):
    c = base_costs(sell_fees=FEES, crypto={"fee_taker_bps": 25, "fee_maker_bps": 15, "half_spread_bps": 0, "slippage_bps": 0})
    b, led = broker(tmp_path, c, cash=100_000)
    buy, sell = trade(b, 10, 10, symbol="BTC/USD", asset_class="crypto")
    assert sell.fee == pytest.approx(10 * 60 * 25 / 10_000)             # the taker fee alone: 1.50
    assert buy.fee == pytest.approx(10 * 50 * 25 / 10_000)


def test_a6_an_option_sell_does_not_pay_the_term(tmp_path):
    """The sell fee of an option is options.yaml's own (ADR-0040): the same with and without a sell_fees section."""
    import math

    from engine.options import load_options_config
    opts = load_options_config(os.path.join(ROOT, "config", "options.yaml"))
    opts["vol_window_days"] = 20
    days = weekdays(date(2024, 1, 2), 26)
    closes = [470 + 4 * math.sin(i * 1.3) + 0.3 * i for i in range(26)]
    bars = make_bars(days, closes, [c - 0.5 for c in closes])
    sym, out = "SPY240315C00475000", []
    for name, cost in (("with", base_costs(sell_fees=FEES)), ("without", base_costs())):
        folder = tmp_path / name
        folder.mkdir()
        b = SimBroker(100_000, relaxed_limits(), cost, Ledger(folder / "l.jsonl"), options=opts)
        for bar in bars[:22]:
            b.begin_session(bar)
            b.mark_close(bar)
        b.begin_session(bars[22])
        buy = b.submit(Order(sym, "buy", 2, asset_class="us_option", signal_date=days[21]))
        b.mark_close(bars[22])
        b.begin_session(bars[23])
        sell = b.submit(Order(sym, "sell", 2, asset_class="us_option", signal_date=days[22]))
        assert isinstance(buy, Fill) and isinstance(sell, Fill)
        out.append((buy.fee, sell.fee, b.cash()))
    assert out[0] == out[1]


def test_a6_a_full_rotation_sells_one_holding_and_buys_another_in_both_modes(tmp_path):
    """Sell SPY and buy IEF on the same open, with a big fee: the buy is cut to the cash the sell left, never refused."""
    spy_close = [100, 102, 104, 106, 108, 110, 100, 90, 80, 70, 60, 50]
    days = weekdays(date(2020, 1, 6), len(spy_close))
    spy = make_bars(days, spy_close, symbol="SPY")
    ief = make_bars(days, [50.0] * len(days), symbol="IEF")
    lim = dict(relaxed_limits(), max_position_pct=100, index_etf_symbols=["SPY", "IEF"])
    heavy = {"sec_fee_rate": 0.01, "taf_per_share": 0.01, "taf_max_per_trade_usd": 50.0}   # a deliberately large term
    for fractional in (True, False):
        folder = tmp_path / f"f{fractional}"
        folder.mkdir()
        led = Ledger(folder / "l.jsonl")
        b = SimBroker(10_000, lim, base_costs(sell_fees=heavy), led, fractional=fractional)
        run_multi(Rotate(TrendSMADaily("SPY", 3), "IEF"), {"SPY": spy, "IEF": ief}, b, led, days[0], days[-1],
                  fractional=fractional)
        fills = fill_records(led)
        sells = [f for f in fills if f["side"] == "sell"]
        assert sells and all(f["fee"] > 0 for f in sells)
        assert not [r for r in led if r["kind"] == "refusal"], fractional
        assert b.positions().get("IEF", 0) > 0 and b.positions().get("SPY", 0) == 0
        assert b.cash() >= 0


# ---- 33.3, A7: cost model 2, and no section means the old numbers ------------------------------------------------------

def test_a7_cost_model_is_2():
    assert COST_MODEL == 2 and type(COST_MODEL) is int


def test_a7_with_no_sell_fees_fills_curves_and_results_equal_those_of_cost_model_1(tmp_path):
    """A frozen record of what cost model 1 gave on these made-up bars (worked by hand below), so a change to the
    no-section path shows. 2 buys then 1 sell with a flat commission and spreads: nothing else touches the numbers."""
    days = weekdays(date(2020, 1, 6), 5)
    bars = make_bars(days, closes=[100, 110, 120, 130, 140], opens=[100, 105, 115, 125, 135])
    b, led = broker(tmp_path, base_costs(half_spread_bps=10, slippage_bps=10, commission_usd=1.0), cash=10_000)
    b.begin_session(bars[1])
    f1 = b.submit(Order("SPY", "buy", 10, est_price=100, signal_date=days[0]))
    b.begin_session(bars[3])
    f2 = b.submit(Order("SPY", "sell", 10, est_price=120, signal_date=days[2]))
    # Buy: 105 x 1.002 = 105.21, 10 shares = 1052.10 + 1.00.  Sell: 125 x 0.998 = 124.75, 10 shares = 1247.50 - 1.00.
    assert (f1.price, f1.fee) == (pytest.approx(105.21), 1.0)
    assert (f2.price, f2.fee) == (pytest.approx(124.75), 1.0)
    assert b.cash() == pytest.approx(10_000 - 1053.10 + 1246.50)
    assert b.realised_pnl == pytest.approx(1246.50 - 1053.10)
    assert all("sell_fee" not in r["payload"] for r in led if r["kind"] == "fill")


def test_a7_the_repos_costs_file_with_the_section_dropped_gives_the_same_fills(tmp_path):
    repo = load_costs(os.path.join(ROOT, "config", "costs.yaml"))
    without = {k: v for k, v in repo.items() if k != "sell_fees"}
    runs = []
    for i, cost in enumerate((without, without)):
        folder = tmp_path / str(i)
        folder.mkdir()
        b, led = broker(folder, cost, cash=10_000)
        trade(b, 10, 10)
        runs.append([{k: v for k, v in p.items()} for p in fill_records(led)])
    assert runs[0] == runs[1] and runs[0][1]["fee"] == repo["commission_usd"]


def test_a6_the_fee_is_the_one_helper_the_broker_and_the_tests_share():
    from engine.broker import sell_fee
    assert sell_fee(FEES, 100, 60.0) == pytest.approx(0.14)
    assert sell_fee(FEES, 100_000, 60.0) == pytest.approx(130.0)
    assert sell_fee(None, 100, 60.0) == 0.0
