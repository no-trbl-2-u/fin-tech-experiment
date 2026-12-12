"""Plan 37.17: scripts/crypto_shadow.py keeps the shadow book, record-only and hypothetical, and engine/cryptotrade/shadow.py
rebuilds its state from the day's lines. Fakes only: a fake latest-trade function, a ledger in a temp folder, a temp shadow
folder. No network, no keys, no broker. The script is static-checked to import no order-sending module."""
import ast
import io
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine.cryptotrade import calllog  # noqa: E402
from engine.cryptotrade import config as cconfig  # noqa: E402
from engine.cryptotrade import shadow as sh  # noqa: E402
import crypto_shadow as cs  # noqa: E402
import test_crypto_estimate as te  # noqa: E402   its ledger helpers

SCRIPT = ROOT / "scripts" / "crypto_shadow.py"
UTC = timezone.utc
NOW = datetime(2026, 12, 12, 15, 0, tzinfo=UTC)
CFG = cconfig.load()
POT = Decimal(str(CFG.pot_usd))
BPS = Decimal(str(CFG.fee_taker_bps))


@pytest.fixture(autouse=True)
def sh_calls_in_tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(calllog, "CALLS_DIR", tmp_path / "calls")


class ShWorld:
    def __init__(self, tmp):
        self.tmp = tmp
        self.ledger = tmp / "ledger.jsonl"
        self.dir = tmp / "shadow"
        self.price = {"BTC/USD": Decimal("50000"), "ETH/USD": Decimal("3000"), "DOGE/USD": Decimal("0.1")}
        self.asked = []

    def trade(self, sym):
        self.asked.append(sym)
        if sym not in self.price:
            raise RuntimeError("no trade key=SECRET")
        return {"symbol": sym, "price": self.price[sym], "size": Decimal(1), "time": NOW - timedelta(seconds=20)}

    def run(self, *argv, now=NOW):
        out = io.StringIO()
        deps = cs.Deps(now=lambda: now, trade=self.trade, shadow_dir=self.dir)
        code = cs.main([argv[0], "--ledger", str(self.ledger), *argv[1:]], deps=deps, out=out)
        return code, json.loads(out.getvalue().strip().splitlines()[-1])

    def lines(self, day="2026-12-12"):
        p = self.dir / f"{day}.jsonl"
        return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []

    def files(self):
        return sorted(p.relative_to(self.tmp).as_posix() for p in self.tmp.rglob("*") if p.is_file()
                      and not p.name.startswith("ledger.jsonl") and "calls" not in p.parts)


@pytest.fixture
def sw(tmp_path):
    return ShWorld(tmp_path)


def buy(sw, sym="BTC/USD", usd="1000", reason="own call", **kw):
    return sw.run("buy", "--symbol", sym, "--usd", usd, "--reason", reason, **kw)


def sell(sw, sym="BTC/USD", reason="own exit", *extra, **kw):
    return sw.run("sell", "--symbol", sym, "--reason", reason, *extra, **kw)


# ---- the start line ------------------------------------------------------------------------------------------------

def test_37_17_the_first_command_of_the_day_writes_the_start_line_at_the_pots_equity(sw):
    code, o = buy(sw)
    assert code == 0 and o["outcome"] == "recorded" and o["written"] is True
    start, first = sw.lines()
    assert start["kind"] == "start" and start["shadow"] is True and start["hypothetical"] is True
    assert start["cash"] == str(POT) or Decimal(start["cash"]) == POT
    assert start["at_utc"] == "2026-12-12T15:00:00Z" and start["cash_after"] == start["cash"]
    assert first["kind"] == "buy" and sw.lines().count(start) == 1


def test_37_17_the_start_is_the_pots_equity_from_its_ledger_marked_at_the_latest_trade(sw):
    te.write_ledger(sw.ledger, te.btc_buy())            # a held coin: 0.02 BTC bought at 50000
    sw.price["BTC/USD"] = Decimal("50500")
    code, _o = sw.run("status")
    assert code == 0
    q = Decimal("0.02") * (1 - BPS / 10000)
    expect = POT - Decimal("0.02") * 50000 + q * Decimal("50500")
    assert Decimal(sw.lines()[0]["cash"]) == expect.quantize(sh.USD_PLACES)


def test_37_17_each_day_starts_fresh_at_the_pots_equity_with_nothing_carried_over(sw):
    buy(sw)
    day2 = NOW + timedelta(days=1)
    code, o = sw.run("status", now=day2)
    assert code == 0 and o["holdings"] == [] and Decimal(o["cash"]) == POT
    assert [x["kind"] for x in sw.lines("2026-12-13")] == ["start"]
    assert [x["kind"] for x in sw.lines("2026-12-12")] == ["start", "buy"]
    code, o = sell(sw, now=day2)                       # yesterday's coin is not in today's book
    assert code == 1 and o["codes"] == ["not_in_shadow_book"]


def test_37_17_an_unreadable_ledger_refuses_the_start_and_writes_nothing(sw):
    te.write_ledger(sw.ledger, te.btc_buy())
    sw.ledger.write_text(sw.ledger.read_text().replace("BTC/USD", "ETH/USD", 1), encoding="utf-8")
    code, o = buy(sw)
    assert code == 1 and o["outcome"] == "refused" and "ledger_unreadable" in o["codes"] and o["written"] is False
    assert sw.files() == []
    code, o = sw.run("status")
    assert code == 1 and "ledger_unreadable" in o["codes"] and sw.files() == []


# ---- the arithmetic -------------------------------------------------------------------------------------------------

def test_37_17_a_buy_charges_the_taker_fee_on_the_notional_to_the_cent(sw):
    code, o = buy(sw, usd="1000")
    assert code == 0
    _start, b = sw.lines()
    fee = Decimal("1000") * BPS / 10000
    assert b["kind"] == "buy" and Decimal(b["qty"]) == Decimal("0.02") and Decimal(b["usd"]) == 1000
    assert Decimal(b["fee_usd"]) == fee and b["fee_taker_bps"] == CFG.fee_taker_bps
    assert Decimal(b["cash_after"]) == POT - 1000 - fee
    assert b["price"] == "50000" and b["price_time"] == "2026-12-12T14:59:40Z" and b["at_utc"] == "2026-12-12T15:00:00Z"
    assert b["shadow"] is True and b["hypothetical"] is True and b["reason"] == "own call"
    assert o["cash_after"] == b["cash_after"]


def test_37_17_a_sale_of_the_whole_holding_is_at_the_latest_price_less_the_fee(sw):
    buy(sw, usd="1000")
    sw.price["BTC/USD"] = Decimal("51000")
    code, _o = sell(sw)
    assert code == 0
    s = sw.lines()[-1]
    fee_buy, fee_sell = Decimal("1000") * BPS / 10000, Decimal("1020") * BPS / 10000
    assert s["kind"] == "sell" and Decimal(s["qty"]) == Decimal("0.02") and Decimal(s["fee_usd"]) == fee_sell
    assert Decimal(s["cash_after"]) == POT - 1000 - fee_buy + 1020 - fee_sell
    st = sh.replay(sw.lines())
    assert st.holdings == {} and st.cash == Decimal(s["cash_after"])
    assert st.realized == Decimal("1020") - fee_sell - (1000 + fee_buy)


def test_37_17_a_part_sale_leaves_the_rest_at_its_average_cost(sw):
    buy(sw, usd="1000")
    code, _o = sell(sw, "BTC/USD", "trim", "--qty", "0.005")
    assert code == 0
    st = sh.replay(sw.lines())
    assert st.holdings["BTC/USD"]["qty"] == Decimal("0.015")
    assert st.holdings["BTC/USD"]["cost"] / Decimal("0.015") == (Decimal(1000) + Decimal("2.5")) / Decimal("0.02")


def test_37_17_there_is_no_leverage_a_buy_past_the_shadow_cash_is_refused(sw):
    buy(sw, usd="1900")
    before = (sw.dir / "2026-12-12.jsonl").read_bytes()
    code, o = buy(sw, usd="500")
    assert code == 1 and o["codes"] == ["exceeds_shadow_cash"] and o["written"] is False
    assert (sw.dir / "2026-12-12.jsonl").read_bytes() == before
    code, o = buy(sw, usd=str(POT))                    # the whole cash leaves no room for the fee
    assert code == 1 and o["codes"] == ["exceeds_shadow_cash"]


def test_37_17_no_trading_rule_applies_any_coin_any_size_adding_and_trading_again(sw):
    for sym, usd in (("BTC/USD", "100"), ("BTC/USD", "100"), ("DOGE/USD", "5"), ("ETH/USD", "700")):
        code, o = buy(sw, sym, usd)
        assert code == 0, o
    st = sh.replay(sw.lines())
    assert sorted(st.holdings) == ["BTC/USD", "DOGE/USD", "ETH/USD"] and len(st.trades) == 4
    assert st.holdings["BTC/USD"]["qty"] == Decimal("0.004")


# ---- the refusals ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("argv,code_name", [
    (["buy", "--symbol", "BTCUSD", "--usd", "10", "--reason", "x"], "symbol_invalid"),
    (["buy", "--symbol", "BTC/USDT", "--usd", "10", "--reason", "x"], "symbol_invalid"),
    (["buy", "--symbol", "btc/usd", "--usd", "10", "--reason", "x"], "symbol_invalid"),
    (["buy", "--symbol", "BTC/USD", "--usd", "10", "--reason", ""], "reason_missing"),
    (["buy", "--symbol", "BTC/USD", "--usd", "10", "--reason", "   "], "reason_missing"),
    (["buy", "--symbol", "BTC/USD", "--usd", "10"], "reason_missing"),
    (["buy", "--symbol", "BTC/USD", "--usd", "0", "--reason", "x"], "amount_not_positive"),
    (["buy", "--symbol", "BTC/USD", "--usd", "-5", "--reason", "x"], "amount_not_positive"),
    (["buy", "--symbol", "BTC/USD", "--usd", "abc", "--reason", "x"], "amount_not_positive"),
    (["buy", "--symbol", "BTC/USD", "--usd", "nan", "--reason", "x"], "amount_not_positive"),
    (["buy", "--symbol", "BTC/USD", "--usd", "99999", "--reason", "x"], "exceeds_shadow_cash"),
    (["buy", "--symbol", "XYZ/USD", "--usd", "10", "--reason", "x"], "price_unreadable"),
    (["sell", "--symbol", "BTC/USD", "--reason", "x"], "not_in_shadow_book"),
    (["sell", "--symbol", "BTCUSD", "--reason", "x"], "symbol_invalid"),
    (["sell", "--symbol", "BTC/USD", "--reason", ""], "reason_missing"),
])
def test_37_17_each_refusal_exits_1_with_its_code_and_writes_nothing(sw, argv, code_name):
    code, o = sw.run(argv[0], *argv[1:])
    assert code == 1 and o["outcome"] == "refused" and code_name in o["codes"] and o["written"] is False
    assert sw.files() == [] and "SECRET" not in json.dumps(o)


def test_37_17_a_sale_refusals_after_a_buy_quantity_zero_and_more_than_held(sw):
    buy(sw)
    before = (sw.dir / "2026-12-12.jsonl").read_bytes()
    for extra, name in ((["--qty", "0.5"], "qty_exceeds_holding"), (["--qty", "0"], "qty_not_positive"),
                        (["--qty", "-1"], "qty_not_positive"), (["--qty", "x"], "qty_not_positive")):
        code, o = sell(sw, "BTC/USD", "x", *extra)
        assert code == 1 and name in o["codes"], extra
    code, o = sell(sw, "ETH/USD")
    assert code == 1 and o["codes"] == ["not_in_shadow_book"]
    del sw.price["BTC/USD"]
    code, o = sell(sw)
    assert code == 1 and o["codes"] == ["price_unreadable"] and o["error_type"] == "RuntimeError"
    assert (sw.dir / "2026-12-12.jsonl").read_bytes() == before


def test_37_17_a_refused_first_command_writes_no_start_line_either(sw):
    code, _o = buy(sw, sym="XYZ/USD")
    assert code == 1 and sw.files() == []


def test_37_17_usage_errors_exit_2_and_write_nothing(sw):
    for argv in ([], ["bogus"], ["buy"], ["buy", "--symbol", "BTC/USD"], ["sell", "--qty", "1"]):
        out = io.StringIO()
        assert cs.main(argv, deps=cs.Deps(now=lambda: NOW, trade=sw.trade, shadow_dir=sw.dir), out=out) == 2
    assert sw.files() == []


# ---- status ---------------------------------------------------------------------------------------------------------

def test_37_17_status_shows_cash_holdings_equity_result_and_the_real_pot_beside_it(sw):
    buy(sw, usd="1000")
    sw.price["BTC/USD"] = Decimal("51000")
    code, o = sw.run("status")
    assert code == 0 and o["shadow"] is True and o["hypothetical"] is True and o["written"] is False
    fee = Decimal("2.5")
    assert Decimal(o["cash"]) == POT - 1000 - fee
    (h,) = o["holdings"]
    assert h["symbol"] == "BTC/USD" and Decimal(h["qty"]) == Decimal("0.02") and Decimal(h["price"]) == 51000
    assert Decimal(h["avg_cost"]) == Decimal("1002.5") / Decimal("0.02") and Decimal(h["value"]) == 1020
    assert h["price_source"] == "latest"
    assert Decimal(o["equity"]) == POT - 1000 - fee + 1020 and Decimal(o["start_equity"]) == POT
    assert o["result_usd"] == "17.50" and o["result_pct"] == str((Decimal("17.5") / POT * 100).quantize(Decimal("0.0001")))
    assert o["real"]["result_usd"] == "0.00" and Decimal(o["real"]["equity"]) == POT and o["difference_usd"] == "17.50"


def test_37_17_status_values_a_coin_whose_price_cannot_be_read_at_its_last_recorded_price(sw):
    buy(sw, usd="1000")
    del sw.price["BTC/USD"]
    code, o = sw.run("status")
    assert code == 0
    (h,) = o["holdings"]
    assert h["price_source"] == "last_recorded" and Decimal(h["price"]) == 50000 and h["unavailable"] == "RuntimeError"


def test_37_17_status_with_an_unreadable_ledger_after_the_start_still_shows_the_shadow_with_no_real_figure(sw):
    buy(sw)
    sw.ledger.write_text("not a ledger\n", encoding="utf-8")
    code, o = sw.run("status")
    assert code == 0 and o["real"] is None and "difference_usd" not in o


def test_37_17_a_later_command_the_same_day_adds_one_line_and_never_a_second_start(sw):
    buy(sw)
    buy(sw, "ETH/USD", "300", now=NOW + timedelta(minutes=15))
    assert [x["kind"] for x in sw.lines()] == ["start", "buy", "buy"]
    assert len(list(sw.dir.glob("*.jsonl"))) == 1


# ---- the pure state ---------------------------------------------------------------------------------------------------

def _ln(kind, **kw):
    return {"kind": kind, "shadow": True, "hypothetical": True, **kw}


def test_37_17_replay_rebuilds_cash_and_holdings_from_the_lines_alone():
    st = sh.replay([_ln("start", cash="1000"),
                    _ln("buy", symbol="A/USD", qty="2", price="100", fee_usd="0.5", cash_after="999"),   # cash_after is not trusted
                    _ln("sell", symbol="A/USD", qty="1", price="110", fee_usd="0.25")])
    assert st.cash == Decimal("1000") - 200 - Decimal("0.5") + 110 - Decimal("0.25")
    assert st.holdings == {"A/USD": {"qty": Decimal(1), "cost": Decimal("100.25")}}
    assert st.realized == 110 - Decimal("0.25") - Decimal("100.25") and st.last_price == {"A/USD": 110}


@pytest.mark.parametrize("lines", [
    [_ln("buy", symbol="A/USD", qty="1", price="1", fee_usd="0")],                                    # before the start
    [_ln("start", cash="0")],
    [_ln("start", cash="10"), _ln("start", cash="10")],
    [_ln("start", cash="10"), _ln("sell", symbol="A/USD", qty="1", price="1", fee_usd="0")],          # long only
    [_ln("start", cash="10"), _ln("hold")],
    [{"kind": "start", "cash": "10"}],                                                                # not marked shadow
])
def test_37_17_replay_fails_closed_on_a_line_that_makes_no_sense(lines):
    with pytest.raises(sh.ShadowError):
        sh.replay(lines)


def test_37_17_a_file_that_cannot_be_replayed_is_a_failure_not_a_write(sw):
    sw.dir.mkdir()
    (sw.dir / "2026-12-12.jsonl").write_text('{"kind": "buy"}\n', encoding="utf-8")
    before = (sw.dir / "2026-12-12.jsonl").read_bytes()
    code, o = buy(sw)
    assert code == 1 and o["error"] == "shadow_file_unreadable" and (sw.dir / "2026-12-12.jsonl").read_bytes() == before


# ---- record-only ------------------------------------------------------------------------------------------------------

def test_37_17_the_ledger_is_not_changed_and_only_the_shadow_file_is_written(sw):
    te.write_ledger(sw.ledger, te.btc_buy())
    before = {p.name: p.read_bytes() for p in sw.tmp.glob("ledger.jsonl*")}
    buy(sw)
    sell(sw)
    sw.run("status")
    assert {p.name: p.read_bytes() for p in sw.tmp.glob("ledger.jsonl*")} == before
    assert sw.files() == ["shadow/2026-12-12.jsonl"]


def test_37_17_the_default_folder_is_the_tracks_shadow_folder_and_it_is_ignored():
    assert cs.Deps().shadow_dir is None and cs.SHADOW_DIR == ROOT / "results" / "cryptotrade" / "shadow"
    assert "results/cryptotrade/shadow/" in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()


def test_37_17_out_dir_overrides_the_folder(tmp_path):
    out = io.StringIO()
    w = ShWorld(tmp_path)
    code = cs.main(["status", "--ledger", str(w.ledger), "--out-dir", str(tmp_path / "elsewhere")],
                   deps=cs.Deps(now=lambda: NOW, trade=w.trade), out=out)
    assert code == 0 and (tmp_path / "elsewhere" / "2026-12-12.jsonl").is_file()


def test_37_17_main_is_wrapped_by_the_call_log_and_logs_names_only(sw, tmp_path):
    assert cs.main.__calllog__ == "crypto_shadow" and hasattr(cs.main, "__wrapped__")
    buy(sw, reason="SECRETWORDS")
    text = "".join(p.read_text() for p in (tmp_path / "calls").glob("*.jsonl"))
    r = json.loads(text.splitlines()[-1])
    assert r["command"] == "crypto_shadow" and r["args"] == ["buy", "--ledger", "--symbol", "--usd", "--reason"]
    assert r["outcome"] == "recorded" and "SECRETWORDS" not in text


def test_37_17_the_script_imports_no_order_module_and_calls_no_submit_or_cancel():
    for path in (SCRIPT, ROOT / "engine" / "cryptotrade" / "shadow.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        mods = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                mods |= {a.name for a in n.names}
            elif isinstance(n, ast.ImportFrom) and n.module:
                mods.add(n.module)
                mods |= {f"{n.module}.{a.name}" for a in n.names}
        banned = ("alpaca", "engine.alpaca_adapter", "engine.broker", "engine.envkeys", "engine.safety", "crypto_order",
                  "crypto_flatten", "crypto_ledger", "engine.cryptotrade.coins", "engine.cryptotrade.decision",
                  "engine.daytrade", "subprocess", "requests", "urllib", "http", "os", "engine.ledger")
        assert not [m for m in mods if m in banned or m.split(".")[0] in banned or m.endswith(".envkeys")], (path, mods)
        for n in ast.walk(tree):
            if isinstance(n, ast.Call):
                f = n.func
                name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
                assert not any(x in name.lower() for x in ("submit", "cancel", "place", "replace_order", "close_position",
                                                           "make_broker", "environ", "getenv", "system", "popen")), name
        src = path.read_text(encoding="utf-8")
        for bad in ("submit_order", "paper=False", "TradingClient", "APCA", "environ", "getenv", ".env"):
            assert bad not in src, bad


def test_37_17_importing_the_script_loads_no_broker_adapter_and_no_key_reader():
    code = ("import sys; sys.path[:0] = ['scripts', '.']; import crypto_shadow; "
            "bad = [m for m in ('alpaca', 'engine.alpaca_adapter', 'engine.broker', 'engine.envkeys', 'crypto_order', "
            "'crypto_flatten', 'crypto_ledger', 'engine.cryptotrade.coins') if m in sys.modules]; print(bad); "
            "sys.exit(1 if bad else 0)")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_37_17_the_script_has_no_env_parameter_and_changes_no_config_or_limit():
    import inspect
    assert "env" not in inspect.signature(cs.main).parameters
    src = SCRIPT.read_text(encoding="utf-8")
    assert "write_text" not in src and "limits.yaml" not in src and "Ledger(" not in src and "append(" in src
