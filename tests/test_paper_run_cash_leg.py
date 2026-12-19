"""23.5 (A7, ADR-0043): `daily_paper_run.py --cash-symbol BIL` holds the share the rule does not use in BIL.
Fake clients and made-up bars only: no network, no keys.

Covers: orders for both legs with a price for each; the flag absent leaves the orders and the decision exactly as
they were; a BIL price that is missing drops only the BIL leg, with the reason; a held BIL position with no price
does not stop the run; the sells go before the buys; BIL is the daily slice's own holding (and a dt- BIL holding is
not); the flag is never part of a rule's identity."""
import os
import sys
from datetime import date, datetime, timezone
from types import SimpleNamespace as NS

import pytest
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import daily_paper_run as cli  # noqa: E402

from engine import loop_log, paper_rules  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.strategies import weights_to_orders  # noqa: E402
from helpers import relaxed_limits  # noqa: E402
import test_daily_run_ignores_daytrade as dtt  # noqa: E402
from test_daily_paper_run import BarsTo, FakeTrading  # noqa: E402

UTC = timezone.utc
NOW = datetime(2026, 12, 3, 15, 0, tzinfo=UTC)
ENV = {"APCA_API_KEY_ID": "dummy-id", "APCA_API_SECRET_KEY": "dummy-secret"}
LAST = date(2026, 12, 2)
BIL_PX, SPY_PX = 91.0, 500.0


class Data:
    """Bars per symbol. SPY alternates up and down 1% (a rule with a volatility target holds part of the
    sleeve); BIL is flat. A symbol in `missing` has no bars; one in `broken` raises on the read."""

    def __init__(self, missing=(), broken=(), spy_flat=False):
        self.missing, self.broken = set(missing), set(broken)
        self.by = {"SPY": BarsTo(LAST, days=300).bars, "BIL": BarsTo(LAST, days=300).bars}
        for i, b in enumerate(self.by["SPY"]):
            b.close = SPY_PX if spy_flat else SPY_PX * (1.01 if i % 2 else 0.99)
        for b in self.by["BIL"]:
            b.close = BIL_PX

    def get_stock_bars(self, req):
        sym = req[0]
        if sym in self.broken:
            raise RuntimeError("boom")
        return NS(data={} if sym in self.missing else {sym: self.by[sym]})


@pytest.fixture
def env(tmp_path):
    (tmp_path / "limits.yaml").write_text(yaml.safe_dump(relaxed_limits()))
    (tmp_path / "exp").mkdir()
    (tmp_path / "exp" / "0001-x.md").write_text("- status: shakedown\n")
    (tmp_path / "rules.yaml").write_text("symbol: SPY\nstrategy: buyhold\nvol_target: 0.15\nset_on: 2026-12-04\n"
                                         "set_by: claude\nreason: x\nmin_order_usd: 1.0\n")
    return tmp_path


def go(env, *extra, trading=None, data=None):
    argv = ["--experiment", "0001", "--limits", str(env / "limits.yaml"),
            "--experiments-dir", str(env / "exp"), "--ledger", str(env / "p" / "ledger.jsonl"),
            "--stop-path", str(env / "STOP"), *extra]
    return cli.main(argv, data_client=data or Data(), trading_client=trading or FakeTrading(equity=100_000.0),
                    request_builder=lambda *a: a, order_builder=lambda o: ("REQ", o.symbol, o.side, o.qty),
                    env=ENV, now=NOW)


def seed(env, symbol, qty, price):
    (env / "p").mkdir(exist_ok=True)
    Ledger(env / "p" / "ledger.jsonl").append("fill", {"broker": "alpaca_paper", "symbol": symbol, "side": "buy",
                                                        "qty": qty, "price": price})


def decision(env):
    return [r["payload"] for r in Ledger(env / "p" / "ledger.jsonl") if r["kind"] == "decision"][-1]


def notes(env, msg):
    return [r["payload"] for r in Ledger(env / "p" / "ledger.jsonl")
            if r["kind"] == "note" and r["payload"].get("msg") == msg]


def sent(t):
    return [(s[1], s[2], s[3]) for s in t.submitted]


def held(symbol, qty, price):
    return NS(symbol=symbol, qty=str(qty), current_price=str(price), asset_class=NS(value="us_equity"))


def test_both_legs_are_ordered_with_a_price_for_each(env, capsys):
    t = FakeTrading(equity=100_000.0)
    assert go(env, "--rules", str(env / "rules.yaml"), "--cash-symbol", "BIL", "--submit", trading=t) == 0
    d = decision(env)
    w = d["targets"]["SPY"]
    assert 0 < w < 1 and d["targets"]["BIL"] == pytest.approx(1 - w)
    by = {o["symbol"]: o for o in d["intended_orders"]}
    assert set(by) == {"SPY", "BIL"}
    assert by["SPY"]["est_price"] == pytest.approx(Data().by["SPY"][-1].close)
    assert by["BIL"]["est_price"] == pytest.approx(BIL_PX)
    # the sleeve is the $2,000 slice: both legs together are at most that
    assert sum(o["qty"] * o["est_price"] for o in d["intended_orders"]) <= 2000.0 + 1e-6
    assert {s[0] for s in sent(t)} == {"SPY", "BIL"}
    assert d["cash_symbol"] == "BIL" and d["cash_leg_dropped"] is None
    assert d["strategy"] == "VolTarget"                              # the rule's own name, not "Rotate"


def test_the_sells_go_before_the_buys(env):
    # the slice holds SPY and no BIL; the rule now asks for less SPY and the rest in BIL: SPY is sold, then BIL bought
    seed(env, "SPY", 4.0, SPY_PX)                                    # worth about $2,000
    t = FakeTrading(equity=100_000.0, positions=[NS(symbol="SPY", qty="4.0")])
    assert go(env, "--rules", str(env / "rules.yaml"), "--cash-symbol", "BIL", "--submit", trading=t) == 0
    sides = [s[1] for s in sent(t)]
    assert sides == sorted(sides, key=lambda x: x != "sell") and sides[0] == "sell" and "buy" in sides
    assert [s[0] for s in sent(t)] == ["SPY", "BIL"]
    assert [o["side"] for o in decision(env)["intended_orders"]] == ["sell", "buy"]


def test_absent_flag_the_orders_and_the_decision_are_exactly_as_before(env):
    t = FakeTrading(equity=100_000.0)
    assert go(env, "--rules", str(env / "rules.yaml"), "--submit", trading=t) == 0
    d = decision(env)
    assert "cash_symbol" not in d and "cash_leg_dropped" not in d and set(d["targets"]) == {"SPY"}
    last_close = Data().by["SPY"][-1].close
    want = weights_to_orders({"SPY": d["targets"]["SPY"]}, {}, 2000.0, {"SPY": last_close}, LAST, min_notional=1.0)
    assert [o["symbol"] for o in d["intended_orders"]] == ["SPY"]
    assert d["intended_orders"] == [o.to_payload() for o in want]
    assert [(s[0], s[1]) for s in sent(t)] == [("SPY", "buy")]
    assert notes(env, "cash_leg_dropped") == []


def test_absent_flag_never_asks_for_a_second_symbols_bars(env):
    asked = []

    class Spy(Data):
        def get_stock_bars(self, req):
            asked.append(req[0])
            return super().get_stock_bars(req)
    assert go(env, "--rules", str(env / "rules.yaml"), data=Spy()) == 0
    assert set(asked) == {"SPY"}


@pytest.mark.parametrize("how", ["no bars", "read fails"])
def test_a_missing_bil_price_drops_the_bil_leg_only_and_says_why(env, capsys, how):
    d = Data(missing=["BIL"]) if how == "no bars" else Data(broken=["BIL"])
    t = FakeTrading(equity=100_000.0)
    assert go(env, "--rules", str(env / "rules.yaml"), "--cash-symbol", "BIL", "--submit", trading=t, data=d) == 0
    out = capsys.readouterr().out
    assert "cash leg BIL dropped" in out and "no price for BIL" in out
    assert [s[0] for s in sent(t)] == ["SPY"]                          # the rule's own leg still goes out
    dec = decision(env)
    assert set(dec["targets"]) == {"SPY"} and "no price for BIL" in dec["cash_leg_dropped"]
    assert len(notes(env, "cash_leg_dropped")) == 1 and notes(env, "cash_leg_dropped")[0]["symbol"] == "BIL"


def test_a_stale_bil_bar_drops_the_bil_leg_only(env, capsys):
    d = Data()
    d.by["BIL"] = BarsTo(date(2026, 11, 10), days=200).bars
    t = FakeTrading(equity=100_000.0)
    assert go(env, "--rules", str(env / "rules.yaml"), "--cash-symbol", "BIL", "--submit", trading=t, data=d) == 0
    assert "older than" in capsys.readouterr().out and [s[0] for s in sent(t)] == ["SPY"]


def test_a_held_bil_position_with_no_price_does_not_stop_the_run(env, capsys):
    seed(env, "BIL", 5.0, BIL_PX)
    t = FakeTrading(equity=100_000.0, positions=[held("BIL", 5.0, BIL_PX)])
    assert go(env, "--rules", str(env / "rules.yaml"), "--cash-symbol", "BIL", "--submit", trading=t,
              data=Data(missing=["BIL"])) == 0
    assert [(s[0], s[1]) for s in sent(t)] == [("SPY", "buy")]         # BIL neither sold nor bought
    assert [n["symbol"] for n in notes(env, "held_cash_leg_no_price")] == ["BIL"]


def test_a_held_bil_position_is_the_slices_own_and_is_sold_down_when_the_rule_takes_more(env, capsys):
    seed(env, "BIL", 21.0, BIL_PX)                                     # about $1,900 of the $2,000 slice in BIL
    t = FakeTrading(equity=100_000.0, positions=[held("BIL", 21.0, BIL_PX)])
    assert go(env, "--rules", str(env / "rules.yaml"), "--cash-symbol", "BIL", "--submit", "--lookback-days", "420",
              trading=t, data=Data()) == 0
    out = capsys.readouterr().out
    assert "was not bought by this ledger" not in out and not notes(env, "held_not_bought_by_ledger")
    assert [(x[0], x[1]) for x in sent(t)] == [("BIL", "sell"), ("SPY", "buy")]       # 75% in BIL: sold down to it
    assert sent(t)[0][2] < 21.0
    sl = notes(env, "slice_state")[-1]["slice"]
    assert sl["ok"] is True and sl["positions"].get("BIL") == pytest.approx(21.0)


def test_bil_the_ledger_never_bought_is_left_alone_not_sold(env):
    t = FakeTrading(equity=100_000.0, positions=[held("BIL", 7.0, BIL_PX)])     # the owner's own BIL
    assert go(env, "--rules", str(env / "rules.yaml"), "--cash-symbol", "BIL", "--submit", trading=t) == 0
    assert ("BIL", "sell") not in [(s[0], s[1]) for s in sent(t)]
    assert [n["symbol"] for n in notes(env, "held_not_bought_by_ledger")] == ["BIL"]


def test_the_flag_is_not_part_of_a_rules_identity(env):
    rules = paper_rules.load(str(env / "rules.yaml"))
    key = loop_log.rule_key(rules)
    assert go(env, "--rules", str(env / "rules.yaml"), "--cash-symbol", "BIL") == 0
    assert decision(env)["rules"] == paper_rules.label(rules)
    assert loop_log.rule_key(paper_rules.load(str(env / "rules.yaml"))) == key
    with pytest.raises(paper_rules.RulesError):                          # and never a key of the rules file
        paper_rules.check({**rules, "cash_symbol": "BIL"})


@pytest.mark.parametrize("sym", ["SPY", "BTC/USD", "bil", "TOOLONG"])
def test_the_cash_symbol_must_be_another_us_equity_ticker(env, capsys, sym):
    t = FakeTrading(equity=100_000.0)
    assert go(env, "--rules", str(env / "rules.yaml"), "--cash-symbol", sym, "--submit", trading=t) == 2
    assert t.submitted == [] and "REFUSED" in capsys.readouterr().err


def test_a_bil_position_of_the_daytrade_pot_is_not_the_daily_slices(env, monkeypatch):
    # dt_filter needs no change: it takes out dt- orders by prefix whatever the symbol, so BIL the pot holds
    # is neither counted in the slice nor sold, and the daily slice's own BIL is still its own.
    monkeypatch.setitem(dtt.PX, "BIL", BIL_PX)
    seed(env, "BIL", 10.0, BIL_PX)
    t = dtt.Account(daily=(("BIL", 10.0),), daily_cash=100_000.0 - 10 * BIL_PX, dt=[dtt.open_position("BIL", qty=20, buy=BIL_PX)])
    assert go(env, "--rules", str(env / "rules.yaml"), "--cash-symbol", "BIL", "--submit", trading=t) == 0
    assert not notes(env, "held_not_bought_by_ledger") and not notes(env, "held_beyond_ledger")
    sl = notes(env, "slice_state")[-1]["slice"]
    assert sl["ok"] is True and sl["positions"]["BIL"] == pytest.approx(10.0)
    assert all(s[3] <= 10.0 + 1e-9 for s in t.submitted if s[1] == "BIL" and s[2] == "sell")


def _real_limits_env(env, peak=None):
    import shutil
    shutil.copy(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "limits.yaml"),
                env / "limits.yaml")
    (env / "p").mkdir(exist_ok=True)
    if peak:
        Ledger(env / "p" / "ledger.jsonl").append("note", {"msg": "safety_peak", "peak_equity": peak})


def _refusals(env):
    return [r["payload"] for r in Ledger(env / "p" / "ledger.jsonl") if r["kind"] == "refusal"]


def test_23_5_derisk_caps_the_bil_leg_at_the_exposure_factor_and_the_governor_allows_every_order(env):
    # The real limits file and the real governor: 2,400 peak, 2,000 equity is 16.7% down, so the run is de-risked.
    # The rule's 25% is cut to 12.5%; BIL would be 87.5% but the governor refuses a buy over 50% of equity.
    _real_limits_env(env, peak=2400.0)
    t = FakeTrading(equity=2000.0)
    assert go(env, "--rules", str(env / "rules.yaml"), "--cash-symbol", "BIL", "--submit", trading=t) == 0
    d = decision(env)
    assert d["targets"]["SPY"] == pytest.approx(0.125) and d["targets"]["BIL"] <= 0.5 + 1e-9
    assert {s[0] for s in sent(t)} == {"SPY", "BIL"} and _refusals(env) == []


def test_23_5_an_ordinary_run_keeps_the_whole_unused_share_in_bil(env):
    _real_limits_env(env, peak=2000.0)
    t = FakeTrading(equity=2000.0)
    assert go(env, "--rules", str(env / "rules.yaml"), "--cash-symbol", "BIL", "--submit", trading=t) == 0
    d = decision(env)
    assert d["targets"]["SPY"] == pytest.approx(0.25) and d["targets"]["BIL"] == pytest.approx(0.75)
    assert _refusals(env) == []
