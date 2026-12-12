"""Plan 37.17: the day's crypto analytics carry a `shadow` block read from the day's shadow file
(results/cryptotrade/shadow/<DATE>.jsonl, git-ignored). Record-only and hypothetical: nothing reads these numbers to decide
anything. Made-up ledger, made-up bars, no network."""
import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import test_crypto_analytics as ax  # noqa: E402   the analytics fixtures
import crypto_analytics as cli  # noqa: E402

CSR_DAY = ax.DAY
CSR_NOTE = "paper-on-paper: shadow fills at the last price with the taker fee, no spread or slippage; one day shows nothing about skill"


def csr_line(kind, at, **kw):
    return {"kind": kind, "shadow": True, "hypothetical": True, "date": CSR_DAY, "at_utc": f"{CSR_DAY}T{at}:00Z", **kw}


def csr_start(cash="2000"):
    return csr_line("start", "13:00", cash=cash, price=None, price_time=None, fee_usd="0", cash_after=cash)


def csr_buy(sym, qty, price, fee, at="14:00"):
    return csr_line("buy", at, symbol=sym, qty=qty, usd=str(Decimal(qty) * Decimal(price)), price=price,
                    price_time=f"{CSR_DAY}T{at}:00Z", fee_usd=fee, cash_after="0", reason="own call")


def csr_sell(sym, qty, price, fee, at="16:00"):
    return csr_line("sell", at, symbol=sym, qty=qty, price=price, price_time=f"{CSR_DAY}T{at}:00Z", fee_usd=fee,
                    cash_after="0", reason="own exit")


def csr_world(tmp_path, lines=None, raw=None):
    Path(tmp_path).mkdir(parents=True, exist_ok=True)
    w = ax.World(tmp_path, candidates=False)
    if lines is not None or raw is not None:
        d = w.out / "shadow"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{CSR_DAY}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines or []) + (raw or ""), encoding="utf-8")
    code, res = w.run()
    assert code == 0, res
    return w


def test_csr_a_day_with_no_shadow_file_has_a_null_block_and_no_missing_row_and_is_no_error(tmp_path):
    w = csr_world(tmp_path)
    assert w.rec()["shadow"] is None
    assert all("shadow" not in m["where"] for m in w.rec()["missing"])


def test_csr_the_shadow_block_has_the_trades_the_valuation_and_the_difference_to_the_actual_day(tmp_path):
    lines = [csr_start("3000"),
             csr_buy("ETH/USD", "0.5", "3000", "3.75"),              # held open: valued at ETH's last bar close of the day
             csr_buy("SOL/USD", "10", "100", "2.5", "15:00"), csr_sell("SOL/USD", "10", "110", "2.75")]
    w = csr_world(tmp_path, lines)
    b = w.rec()["shadow"]
    assert b["recorded"] is True and b["hypothetical"] is True and b["note"] == CSR_NOTE
    assert b["start_equity_usd"] == 3000.0 and b["start_at"] == f"{CSR_DAY}T13:00:00Z"
    assert [(t["kind"], t["symbol"]) for t in b["trades"]] == [("buy", "ETH/USD"), ("buy", "SOL/USD"), ("sell", "SOL/USD")]
    (h,) = b["holdings"]
    assert h["symbol"] == "ETH/USD" and h["price"] == 3250.0 and h["price_source"] == "last_bar_close" and h["value_usd"] == 1625.0
    cash = Decimal(3000) - 1500 - Decimal("3.75") - 1000 - Decimal("2.5") + 1100 - Decimal("2.75")
    assert b["end_equity_usd"] == float(round(cash + 1625, 2)) == 3216.0
    assert b["shadow_result_usd"] == 216.0 and b["shadow_result_pct"] == 7.2
    actual = w.rec()["day"]["pot_return_pct"] * ax.CFG.pot_usd / 100
    assert b["actual_result_usd"] == pytest.approx(actual, abs=0.01)
    assert b["actual_result_pct"] == pytest.approx(actual / 3000 * 100, abs=0.001)
    assert b["difference_usd"] == pytest.approx(216.0 - b["actual_result_usd"], abs=0.011)
    assert "last_bar_close" in b["valuation"] and "last_recorded" in b["valuation"]


def test_csr_a_coin_whose_bars_cannot_be_read_is_valued_at_its_last_recorded_price_and_says_so(tmp_path):
    from test_crypto_analytics import Bars
    Path(tmp_path).mkdir(parents=True, exist_ok=True)
    w = ax.World(tmp_path, candidates=False, bars=Bars(boom={"DOGE/USD"}))
    d = w.out / "shadow"
    d.mkdir(parents=True)
    (d / f"{CSR_DAY}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in
                                                [csr_start("1000"), csr_buy("DOGE/USD", "1000", "0.1", "0.25")]), encoding="utf-8")
    code, _res = w.run()
    assert code == 0
    b = w.rec()["shadow"]
    (h,) = b["holdings"]
    assert h["price_source"] == "last_recorded" and h["price"] == 0.1 and b["end_equity_usd"] == 999.75
    assert b["shadow_result_usd"] == -0.25
    assert "SECRET" not in json.dumps(w.rec()).upper().replace("SECRET-LOOKING", "")


def test_csr_a_flat_book_needs_no_bars_for_its_value(tmp_path):
    lines = [csr_start("1000"), csr_buy("DOGE/USD", "1000", "0.1", "0.25"), csr_sell("DOGE/USD", "1000", "0.11", "0.275")]
    w = csr_world(tmp_path, lines)
    b = w.rec()["shadow"]
    assert b["holdings"] == [] and b["shadow_result_usd"] == pytest.approx(9.48, abs=0.01)
    assert all(c[0] != "DOGE/USD" for c in w.bars.calls)


def test_csr_a_shadow_file_that_cannot_be_read_is_a_null_block_and_a_missing_row_never_an_error(tmp_path):
    w = csr_world(tmp_path, [csr_start()], raw="{broken\n")
    assert w.rec()["shadow"] is None
    assert any(m["where"] == "shadow" for m in w.rec()["missing"])
    w2 = csr_world(tmp_path / "b", [csr_buy("ETH/USD", "1", "1", "0")])            # no start line
    assert w2.rec()["shadow"] is None


def test_csr_the_shadow_file_moves_no_other_figure_of_the_day(tmp_path):
    a = csr_world(tmp_path / "a").rec()
    b = csr_world(tmp_path / "b", [csr_start(), csr_buy("ETH/USD", "0.5", "3000", "3.75")]).rec()
    a.pop("shadow"), b.pop("shadow")
    assert a == b


def test_csr_the_shadow_dir_option_and_the_default_folder_beside_analytics(tmp_path):
    (tmp_path / "x").mkdir()
    w = ax.World(tmp_path / "x", candidates=False)
    other = tmp_path / "elsewhere"
    other.mkdir()
    (other / f"{CSR_DAY}.jsonl").write_text(json.dumps(csr_start("500")) + "\n", encoding="utf-8")
    code, _res = w.run("--shadow-dir", str(other))
    assert code == 0 and w.rec()["shadow"]["start_equity_usd"] == 500.0 and w.rec()["shadow"]["trades"] == []
    assert cli.SHADOW_SUB == "shadow"
