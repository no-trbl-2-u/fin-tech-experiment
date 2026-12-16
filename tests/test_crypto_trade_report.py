"""Spec 37, chunk 37.9 (A9): the crypto pot's day report (made-up records, no network, nothing sent anywhere)."""
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine import ledger as ledger_mod  # noqa: E402
from engine.cryptotrade import config as cc  # noqa: E402
from engine.cryptotrade import report  # noqa: E402
import crypto_report as cli  # noqa: E402

CFG = cc.load()
B = CFG.broker
D10, D11 = date(2026, 12, 10), date(2026, 12, 11)


def rec(ts, kind, **p):
    p.setdefault("broker", B)
    if kind in ("stop_placed", "stop_cancelled", "target_sell", "flatten_run", "dry_run"):   # written as notes
        p, kind = {"msg": kind, **p}, "note"
    return {"seq": 1, "ts_utc": ts, "kind": kind, "payload": p}


def order(ts, coid, sym, side, qty, **kw):
    return rec(ts, "order", client_order_id=coid, symbol=sym, side=side, qty=qty, est_price=1, **kw)


def fill(ts, coid, sym, side, qty, price, **kw):
    return rec(ts, "fill", client_order_id=coid, symbol=sym, side=side, qty=qty, price=price, **kw)


HELD = "0.01995"     # 0.02 BTC bought less the 0.25% fee in the coin
RECS = [
    # day 10: BTC bought, resting stop, target hit
    order("2026-12-10T14:00:00+00:00", "cdt-1", "BTC/USD", "buy", "0.02", stop_price="49000", target_price="52000"),
    fill("2026-12-10T14:00:05+00:00", "cdt-1", "BTC/USD", "buy", "0.02", "50000"),
    rec("2026-12-10T14:00:06+00:00", "stop_placed", client_order_id="cdt-s1", symbol="BTC/USD", stop_price="49000",
        order_id="o1"),
    rec("2026-12-10T16:00:00+00:00", "stop_cancelled", symbol="BTC/USD", order_id="o1"),
    rec("2026-12-10T16:00:01+00:00", "target_sell", symbol="BTC/USD", client_order_id="cdt-t1"),
    order("2026-12-10T16:00:02+00:00", "cdt-t1", "BTC/USD", "sell", HELD),
    fill("2026-12-10T16:00:03+00:00", "cdt-t1", "BTC/USD", "sell", HELD, "52000"),
    # day 11: ETH stopped out; SOL flattened late; a refusal
    order("2026-12-11T13:30:00+00:00", "cdt-2", "ETH/USD", "buy", "1", stop_price="2900", target_price="3200"),
    fill("2026-12-11T13:30:02+00:00", "cdt-2", "ETH/USD", "buy", "1", "3000"),
    rec("2026-12-11T13:30:03+00:00", "stop_placed", client_order_id="cdt-s2", symbol="ETH/USD", stop_price="2900",
        order_id="o2"),
    fill("2026-12-11T15:00:00+00:00", "cdt-s2", "ETH/USD", "sell", "0.9975", "2900"),
    rec("2026-12-11T15:10:00+00:00", "refusal", code="daily_loss_stop", symbol="SOL/USD"),
    rec("2026-12-11T15:11:00+00:00", "refusal", code="daily_loss_stop", symbol="SOL/USD"),
    rec("2026-12-11T15:12:00+00:00", "refusal", reason="over_cap"),
    order("2026-12-11T20:00:00+00:00", "cdt-3", "SOL/USD", "buy", "10", stop_price="95", target_price="110"),
    fill("2026-12-11T20:00:02+00:00", "cdt-3", "SOL/USD", "buy", "10", "100"),
    order("2026-12-11T23:56:00+00:00", "cdt-3-flat", "SOL/USD", "sell", "9.975"),
    fill("2026-12-11T23:56:05+00:00", "cdt-3-flat", "SOL/USD", "sell", "9.975", "101"),
    # past the UTC day's end: not in the day's report
    order("2026-12-12T00:00:01+00:00", "cdt-4", "BTC/USD", "buy", "0.01", stop_price="49000"),
    fill("2026-12-12T00:00:02+00:00", "cdt-4", "BTC/USD", "buy", "0.01", "50000"),
    # the stock pot's record is ignored
    {"seq": 1, "ts_utc": "2026-12-11T14:00:00+00:00", "kind": "fill",
     "payload": {"broker": "alpaca_paper_dt", "client_order_id": "dt-1", "symbol": "SPY", "side": "buy", "qty": 1,
                 "price": 5}},
]
SPY = {"2026-12-10": 500.0, "2026-12-11": 495.0, "2026-12-12": 400.0}
BTC = {"2026-12-10": 50000.0, "2026-12-11": 51000.0, "2026-12-12": 40000.0}


def build(recs=RECS, day=D11, marks=None, orders=None, spy=SPY, btc=BTC):
    return report.build_report(recs, CFG, day, marks or {}, spy, btc, orders)


def test_outcomes_pnl_and_r_multiples():
    rep = build()
    by = {t["symbol"]: t for t in rep["trades"]}
    assert set(by) == {"ETH/USD", "SOL/USD"}      # the BTC trade closed on day 10 and BTC/USD at 00:00:01 is day 12
    eth, sol = by["ETH/USD"], by["SOL/USD"]
    assert eth["outcome"] == "stop" and eth["exit_price"] == 2900 and eth["entry_price"] == 3000
    assert eth["stop"] == 2900 and eth["target"] == 3200 and eth["qty"] == pytest.approx(0.9975)
    # paid 3000; sold 0.9975 x 2900 = 2892.75 less 0.25% = 2885.51875
    assert eth["pnl_usd"] == pytest.approx(2885.51875 - 3000, abs=1e-3)
    assert eth["r_multiple"] == pytest.approx((2885.51875 - 3000) / 100, abs=1e-3)
    assert sol["outcome"] == "flatten" and sol["exit_time"].startswith("2026-12-11T23:56")
    d10 = build(day=D10)
    btc = d10["trades"][0]
    assert btc["outcome"] == "target"
    assert btc["pnl_usd"] == pytest.approx(1037.4 * 0.9975 - 1000, abs=1e-3)
    assert btc["r_multiple"] == pytest.approx(btc["pnl_usd"] / 20, abs=1e-3)


def test_manual_and_open_outcomes():
    recs = [order("2026-12-11T14:00:00+00:00", "cdt-5", "BTC/USD", "buy", "0.02", stop_price="49000"),
            fill("2026-12-11T14:00:01+00:00", "cdt-5", "BTC/USD", "buy", "0.02", "50000"),
            fill("2026-12-11T14:30:00+00:00", "cdt-6", "BTC/USD", "sell", "0.01995", "50100"),
            order("2026-12-11T15:00:00+00:00", "cdt-7", "ETH/USD", "buy", "1", stop_price="2900"),
            fill("2026-12-11T15:00:01+00:00", "cdt-7", "ETH/USD", "buy", "1", "3000")]
    rep = build(recs, marks={"ETH/USD": 3100})
    by = {t["symbol"]: t for t in rep["trades"]}
    assert by["BTC/USD"]["outcome"] == "manual"
    assert by["ETH/USD"]["outcome"] == "open" and by["ETH/USD"]["exit_price"] is None
    assert by["ETH/USD"]["pnl_is_unrealized"] and by["ETH/USD"]["pnl_usd"] == pytest.approx(0.9975 * 3100 - 3000, abs=1e-3)
    assert rep["pot"]["open_positions"] == [{"symbol": "ETH/USD", "qty": 0.9975}]


def test_fees_with_the_buy_fee_in_the_coin():
    rep = build(day=D10)
    # buy: 0.02 x 50000 x 0.25% = 2.5 USD, 0.00005 coin; sell: 1037.4 x 0.25% = 2.5935
    assert rep["fills"] == 2
    assert rep["fees"]["usd"] == pytest.approx(2.5 + 2.5935, abs=1e-4)
    assert rep["fees"]["coin_qty"] == pytest.approx(0.00005)
    rep2 = build(day=D11)
    assert rep2["fills"] == 4
    ex = build([fill("2026-12-11T14:00:00+00:00", "cdt-8", "BTC/USD", "buy", "0.02", "50000", fee_usd="2")])
    assert ex["fees"]["usd"] == 2 and ex["fees"]["coin_qty"] == pytest.approx(2 / 50000)


def test_refusals_by_reason_and_the_pot_block():
    rep = build()
    assert rep["refusals"] == {"daily_loss_stop": 2, "over_cap": 1} and rep["refusals_total"] == 3
    pot = rep["pot"]
    assert pot["ok"] and pot["open_positions"] == []
    exp = (2885.51875 - 3000) + (9.975 * 101 * 0.9975 - 1000 * 0.9975 * 0 - 1000) + (1037.4 * 0.9975 - 1000)
    assert pot["since_start_usd"] == pytest.approx(exp, abs=1e-2)
    assert pot["realized_today"] == pytest.approx(exp - (1037.4 * 0.9975 - 1000), abs=1e-2)
    assert set(pot["latches"]) == {"daily_loss_stop", "derisk", "halt"}


def test_utc_day_boundary():
    rep = build()
    assert rep["fills"] == 4 and all(not t["entry_time"].startswith("2026-12-12") for t in rep["trades"])
    nxt = build(day=date(2026, 12, 12))
    assert nxt["fills"] == 1 and nxt["trades"][0]["symbol"] == "BTC/USD" and nxt["trades"][0]["outcome"] == "open"
    assert nxt["pot"]["realized_today"] == 0


def _acct(**kw):
    base = {"cdt-1": ("filled", "0.02"), "cdt-s1": ("canceled", None), "cdt-t1": ("filled", HELD),
            "cdt-2": ("filled", "1"), "cdt-s2": ("filled", None), "cdt-3": ("filled", "10"),
            "cdt-3-flat": ("filled", "9.975"), "cdt-4": ("filled", "0.01")}
    base.update(kw)
    return [{"client_order_id": k, "status": s, "qty": q, "filled_qty": q, "side": "buy", "symbol": "X"}
            for k, (s, q) in base.items() if s is not None] + [
        {"client_order_id": "dt-9", "status": "filled", "qty": "1", "filled_qty": "1"}]


def test_reconcile_clean_and_each_difference():
    clean = build(orders=_acct())
    assert clean["reconciled"] is True and clean["reconcile"]["differences"] == []
    assert build()["reconciled"] is None                                   # no account read
    missing = build(orders=_acct(**{"cdt-2": (None, None)}))
    assert missing["reconciled"] is False
    assert [(d["code"], d["client_order_id"]) for d in missing["reconcile"]["differences"]] == [("missing_in_account", "cdt-2")]
    extra = build(orders=_acct() + [{"client_order_id": "cdt-99", "status": "filled", "qty": "1", "filled_qty": "1"}])
    assert [d["code"] for d in extra["reconcile"]["differences"]] == ["extra_in_account"]
    qty = build(orders=_acct(**{"cdt-3": ("filled", "11")}))
    assert {d["code"] for d in qty["reconcile"]["differences"]} == {"qty_mismatch"}
    assert qty["reconciled"] is False
    st = build(orders=_acct(**{"cdt-1": ("canceled", "0.02")}))
    assert [d["code"] for d in st["reconcile"]["differences"]] == ["status_mismatch"]
    nofill = build(orders=_acct(**{"cdt-s1": ("filled", "1")}))
    assert nofill["reconcile"]["differences"][0]["ledger"] == "no fill"


def test_a_refused_order_is_not_expected_in_the_account():
    recs = [order("2026-12-11T14:00:00+00:00", "cdt-9", "BTC/USD", "buy", "0.02"),
            rec("2026-12-11T14:00:01+00:00", "refusal", client_order_id="cdt-9", code="over_cap")]
    assert build(recs, orders=[])["reconciled"] is True


def test_a_send_alpaca_never_received_is_not_expected_in_the_account():
    # 2026-12-15: 114 missing_in_account, all sends of 2026-12-13 and 14 that raised and ended not_received
    recs = [order("2026-12-11T14:00:00+00:00", "cdt-9-stop", "BTC/USD", "sell", "0.02"),
            rec("2026-12-11T14:00:01+00:00", "note", client_order_id="cdt-9-stop", msg="submit outcome unknown",
                error="APIError"),
            rec("2026-12-11T14:30:00+00:00", "note", client_order_id="cdt-9-stop", msg="order_final",
                status="not_received", order_id=None, filled_qty=0.0)]
    assert build(recs, orders=[])["reconciled"] is True
    unknown = recs[:2]                                    # still unknown: the account must say
    assert [d["code"] for d in build(unknown, orders=[])["reconcile"]["differences"]] == ["missing_in_account"]


def test_a_sale_floored_to_the_step_closes_the_trade_and_the_next_buy_is_a_new_trade():
    # 2026-12-13 to 15 on crypto-ledger: 0.0206954 bought, 0.020643661 sold (the held 0.0206436615 floored)
    recs = [order("2026-12-11T13:40:00+00:00", "cdt-a", "BTC/USD", "buy", "0.0206954"),
            fill("2026-12-11T13:40:01+00:00", "cdt-a", "BTC/USD", "buy", "0.0206954", "47886.078"),
            fill("2026-12-11T13:50:00+00:00", "cdt-a-flat", "BTC/USD", "sell", "0.020643661", "47754.51"),
            order("2026-12-11T15:55:00+00:00", "cdt-b", "BTC/USD", "buy", "0.021423979"),
            fill("2026-12-11T15:55:01+00:00", "cdt-b", "BTC/USD", "buy", "0.021423979", "45126.788")]
    rows = build(recs)["trades"]
    assert [(r["client_order_id"], r["outcome"]) for r in rows] == [("cdt-a", "flatten"), ("cdt-b", "open")]
    assert rows[1]["entry_price"] == pytest.approx(45126.788)


def test_a_trades_stop_is_the_one_placed_after_its_buy_never_an_earlier_trades():
    recs = [order("2026-12-11T13:40:00+00:00", "cdt-a", "BTC/USD", "buy", "0.02"),
            fill("2026-12-11T13:40:01+00:00", "cdt-a", "BTC/USD", "buy", "0.02", "48000"),
            rec("2026-12-11T13:40:02+00:00", "stop_placed", client_order_id="cdt-a-stop", symbol="BTC/USD",
                stop_price="47660"),
            fill("2026-12-11T13:50:00+00:00", "cdt-a-stop", "BTC/USD", "sell", "0.01995", "47660"),
            order("2026-12-11T15:55:00+00:00", "cdt-b", "BTC/USD", "buy", "0.02"),
            fill("2026-12-11T15:55:01+00:00", "cdt-b", "BTC/USD", "buy", "0.02", "45126.788"),
            rec("2026-12-11T15:55:02+00:00", "stop_placed", client_order_id="cdt-b-stop", symbol="BTC/USD",
                stop_price="44860"),
            rec("2026-12-11T16:30:00+00:00", "stop_placed", client_order_id="cdt-b-stop2", symbol="BTC/USD",
                stop_price="45000")]
    rows = build(recs)["trades"]
    assert [r["stop"] for r in rows] == [47660.0, 44860.0]


def test_a_sale_short_by_more_than_a_step_leaves_the_trade_open():
    recs = [order("2026-12-11T13:40:00+00:00", "cdt-a", "BTC/USD", "buy", "0.02"),
            fill("2026-12-11T13:40:01+00:00", "cdt-a", "BTC/USD", "buy", "0.02", "47886.078"),
            fill("2026-12-11T13:50:00+00:00", "cdt-a-x", "BTC/USD", "sell", "0.01", "47754.51")]
    assert [r["outcome"] for r in build(recs)["trades"]] == ["open"]


def test_spy_and_btc_held_over_the_same_dates():
    rep = build()
    assert rep["start_date"] == "2026-12-10"
    spy, btc = rep["spy"], rep["btc"]
    assert spy["start_date"] == btc["start_date"] == "2026-12-10" and spy["end_date"] == btc["end_date"] == "2026-12-11"
    assert spy["final_usd"] == pytest.approx(2000 * 495 / 500, abs=1e-2) and spy["max_drawdown_pct"] == pytest.approx(1.0)
    assert btc["final_usd"] == pytest.approx(2040) and btc["return_pct"] == pytest.approx(2.0)
    assert btc["max_drawdown_pct"] == 0          # the 12-12 close is past the day
    gone = build(spy={}, btc={})
    assert gone["spy"] == {"available": False} and gone["btc"] == {"available": False}
    assert gone["stage_3"]["drawdown_pass"] is None


def test_stage_3_block():
    s3 = build()["stage_3"]
    assert s3["days_since_start"] == 1 and s3["fills_so_far"] == 6 and s3["fills_needed"] == 30
    assert not s3["fills_met"] and not s3["one_month_met"]
    assert "plumbing" in s3["note"].lower() and "gross-failure" in s3["note"]
    assert s3["spy_max_drawdown_pct"] == pytest.approx(1.0)
    # the pot's equity ends day 10 at 2034.8, then falls on day 11: drawdown vs SPY's 1%
    assert s3["pot_max_drawdown_pct"] > 0 and s3["drawdown_pass"] is (s3["pot_max_drawdown_pct"] <= 0.75)
    # a flat pot against a falling SPY passes; a falling pot against a flat SPY fails
    flat = build([], spy={"2026-12-11": 100.0, "2026-12-12": 100.0}, btc={})
    assert flat["stage_3"]["drawdown_pass"] is True
    losing = build(spy={"2026-12-10": 500.0, "2026-12-11": 500.0})
    assert losing["stage_3"]["drawdown_pass"] is (losing["stage_3"]["pot_max_drawdown_pct"] <= 0)
    many = [fill(f"2026-11-{(i % 28) + 1:02d}T10:00:00+00:00", f"cdt-m{i}", "BTC/USD", "buy", "0.0001", "50000")
            for i in range(30)]
    assert build(many)["stage_3"]["fills_met"] and build(many)["stage_3"]["one_month_met"] is True


# ---- the script -------------------------------------------------------------------------------------------------------

def write_ledger(path, recs, head=True):
    prev, lines = ledger_mod.GENESIS, []
    for i, r in enumerate(recs, 1):
        r = {"seq": i, "ts_utc": r["ts_utc"], "kind": r["kind"], "payload": r["payload"], "prev_hash": prev}
        r["hash"] = ledger_mod._hash(r)
        prev = r["hash"]
        lines.append(ledger_mod._canonical(r))
    Path(path).write_text("".join(x + "\n" for x in lines), encoding="utf-8")
    if head and lines:
        ledger_mod._write_head(str(path), len(lines), prev)
    return str(path)


def run_cli(tmp_path, argv, **deps):
    spy = tmp_path / "spy.csv"
    spy.write_text("date,open,high,low,close,volume\n2026-12-10,1,1,1,500,1\n2026-12-11,1,1,1,495,1\n")
    d = cli.Deps(now=lambda: datetime(2026, 12, 12, 1, 0, tzinfo=timezone.utc), spy_csv=spy,
                 btc_closes=lambda s, e: dict(BTC), broker_orders=lambda since: _acct(), **deps)
    import io
    out = io.StringIO()
    code = cli.main(argv, env={}, out=out, deps=d)
    return code, json.loads(out.getvalue())


def test_cli_writes_the_files_and_prints_one_json_object(tmp_path):
    led = write_ledger(tmp_path / "ledger.jsonl", RECS)
    code, out = run_cli(tmp_path, ["--ledger", led, "--day", "2026-12-11", "--out", str(tmp_path / "res")])
    assert code == 0 and out["ok"] and out["reconciled"] is True and out["fills"] == 4
    j = json.loads((tmp_path / "res" / "2026-12-11.json").read_text())
    assert j["spy"]["final_usd"] == pytest.approx(1980) and j["btc"]["available"]
    md = (tmp_path / "res" / "2026-12-11.md").read_text()
    assert "Crypto pot, 2026-12-11" in md and "Stage 3" in md


def test_cli_no_broker_and_default_day(tmp_path):
    led = write_ledger(tmp_path / "ledger.jsonl", RECS)
    code, out = run_cli(tmp_path, ["--ledger", led, "--no-broker", "--out", str(tmp_path / "r")])
    assert code == 0 and out["day"] == "2026-12-12" and out["reconciled"] is None


def test_cli_unreadable_ledger_fails_closed(tmp_path):
    led = write_ledger(tmp_path / "ledger.jsonl", RECS)
    text = Path(led).read_text().replace("50000", "50001", 1)
    Path(led).write_text(text)
    code, out = run_cli(tmp_path, ["--ledger", led, "--day", "2026-12-11", "--out", str(tmp_path / "res")])
    assert code == 1 and out["ok"] is False and out["error"] == "ledger_or_config_unreadable"
    assert not (tmp_path / "res").exists()
    bad = tmp_path / "bad.jsonl"
    bad.write_text("not json\n")
    code, out = run_cli(tmp_path, ["--ledger", str(bad), "--out", str(tmp_path / "res")])
    assert code == 1


def test_cli_usage_errors_exit_2(tmp_path):
    assert run_cli(tmp_path, ["--day", "tomorrow"])[0] == 2
    assert run_cli(tmp_path, ["--day", "2027-01-01"])[0] == 2
    assert run_cli(tmp_path, ["--nope"])[0] == 2


def test_the_report_names_no_order_method_and_does_not_import_the_stock_pot():
    import ast
    for p in (ROOT / "engine" / "cryptotrade" / "report.py", ROOT / "scripts" / "crypto_report.py"):
        names = set()
        for n in ast.walk(ast.parse(p.read_text())):
            if isinstance(n, ast.Attribute):
                names.add(n.attr)
            elif isinstance(n, ast.ImportFrom):
                assert "daytrade" not in (n.module or "") and "daytrade" not in [a.name for a in n.names]
        assert not names & {"submit", "submit_order", "cancel_order_by_id", "close_position", "replace_order_by_id"}
    assert "paper=True" in (ROOT / "scripts" / "crypto_report.py").read_text()
