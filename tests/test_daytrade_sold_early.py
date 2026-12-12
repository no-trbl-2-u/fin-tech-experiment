"""Spec 35, chunk 35.25 (A?dt-sell-analytics; ADR-0062 item 3): the day's analytics follow each position the session
sold to the flat-by time on the same bars (hypothetical, never a result), beside the trade the cash went to, and the
weekly review adds them up. Made-up ledger, made-up bars, no network. Feeds no rule and no limit (a static test)."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import test_daytrade_analytics as ax  # noqa: E402   the analytics fixtures
import test_daytrade_report as fx  # noqa: E402
import daytrade_analytics as cli  # noqa: E402

DAY = ax.DAY
A1, B1 = "dt-2026-12-10-1-aaaa", "dt-2026-12-10-2-bbbb"
S1 = "dt-2026-12-10-s-1-0000"
S2 = "dt-2026-12-10-s-2-0001"


def sell_decision(ts, coid, sym, qty, avg, stop, target, cash_for="BBB", **over):
    """The record `daytrade_order.py sell` writes first (its own field names)."""
    p = {"broker": fx.BROKER, "client_order_id": coid, "action": "sell",
         "decision": {"symbol": sym, "reason": "a better setup", "cash_for": cash_for, "inputs": [], "written_at": ts},
         "symbol": sym, "qty": qty, "avg_entry": avg, "stop": stop, "target": target, "bid": avg - 0.1,
         "result_usd": -2.0, "result_r": -0.2, "risk_per_share_usd": avg - stop, "cash_for": cash_for,
         "legs": ["l1", "l2"], "quote": {"bid": avg - 0.1, "ask": avg, "quote_time": ts, "quote_age_seconds": 1.0},
         "pot": {"session_date": DAY, "cash": 100.0, "equity": 2000.0, "trades_today": 1}}
    p.update(over)
    return (ts, "decision", p)


def sell_fill(ts, coid, sym, qty, px):
    return fx.fill(ts, coid, sym, "sell", qty, px)           # a session sell's fill carries no leg


def base_records(sell_px=19.90, with_b=True, b_closed=True, second_sell=False):
    r = [fx.decision(fx.at("14:40"), A1, "AAA", 20, 20.00, 19.50, 21.00),
         fx.bracket(fx.at("14:40"), A1, "AAA", 20, 20.00, 19.50, 21.00),
         fx.fill(fx.at("14:40"), A1, "AAA", "buy", 20, 20.00),
         sell_decision(fx.at("15:10"), S1, "AAA", 20, 20.00, 19.50, 21.00),
         fx.flatten_order(fx.at("15:10"), S1, "AAA", 20, sell_px),
         sell_fill(fx.at("15:10"), S1, "AAA", 20, sell_px)]
    if with_b:
        r += [fx.decision(fx.at("15:12"), B1, "BBB", 25, 10.00, 9.80, 10.40),
              fx.bracket(fx.at("15:12"), B1, "BBB", 25, 10.00, 9.80, 10.40),
              fx.fill(fx.at("15:12"), B1, "BBB", "buy", 25, 10.00)]
        if b_closed:
            r.append(fx.fill(fx.at("16:00"), B1, "BBB", "sell", 25, 10.40, "take_profit"))
    return r


def bars_table(aaa=None):
    return {
        "AAA": aaa if aaa is not None else [
            ax.bar("14:40", 20.0, 20.4, 19.8, 20.2),
            ax.bar("15:10", 19.9, 25.0, 1.0, 19.9),              # the sell's own minute: must not count
            ax.bar("15:11", 19.95, 20.3, 19.9, 20.2), ax.bar("15:30", 20.2, 21.0, 20.1, 20.9),   # the target
            ax.bar("15:31", 21.0, 30.0, 10.0, 21.0)],
        "BBB": [ax.bar("15:12", 10.0, 10.1, 9.9, 10.0), ax.bar("16:00", 10.0, 10.4, 9.95, 10.3)],
        "SPY": ax.fake_bars_table()["SPY"],
    }


def world(tmp_path, records=None, table=None, boom=()):
    return ax.World(tmp_path, records=records if records is not None else base_records(),
                    bars=ax.Bars(table if table is not None else bars_table(), boom=boom))


def only(w):
    code, res = w.run()
    assert code == 0, res
    rows = w.rec()["sold_early"]
    assert len(rows) == 1
    return rows[0]


def test_a_sold_position_is_followed_to_the_flat_by_time_and_recorded_beside_what_the_cash_went_to(tmp_path):
    w = world(tmp_path)
    row = only(w)
    assert row["symbol"] == "AAA" and row["quantity"] == 20 and row["client_order_id"] == S1
    assert row["sell_time_utc"] == f"{DAY}T15:10:00Z" and row["sell_price"] == 19.90
    assert (row["realized_usd"], row["realized_r"]) == (-2.0, -0.2)                  # (19.90-20)*20 ; -0.10/0.50
    assert (row["stop"], row["target"], row["avg_entry"]) == (19.50, 21.00, 20.00)
    assert row["hypothetical"] is True
    assert row["hypothetical_exit_kind"] == "target" and row["hypothetical_exit_price"] == 21.0
    assert (row["hypothetical_usd"], row["hypothetical_r"]) == (20.0, 2.0)           # +1.00 x 20 ; 1.00/0.50
    rep = row["replacement"]
    assert rep["paired"] == "by time: the first buy of the pot filled after the sell, not the session's stated intent"
    assert (rep["symbol"], rep["client_order_id"], rep["cash_for"]) == ("BBB", B1, "BBB")
    assert (rep["result_usd"], rep["result_r"], rep["why"]) == (10.0, 2.0, None)     # 25 x 0.40 ; 0.40/0.20
    assert set(row) == {"symbol", "client_order_id", "quantity", "sell_time_utc", "sell_price", "realized_usd",
                        "realized_r", "stop", "target", "avg_entry", "hypothetical", "hypothetical_exit_kind",
                        "hypothetical_exit_price", "hypothetical_usd", "hypothetical_r", "replacement"}


def test_a_day_with_no_sell_has_the_key_as_an_empty_list_and_no_missing_row(tmp_path):
    w = ax.World(tmp_path)
    code, _ = w.run()
    assert code == 0 and w.rec()["sold_early"] == []
    assert all("sold_early" not in m["where"] for m in w.rec()["missing"])


def test_a_bar_touching_stop_and_target_is_a_stop_the_passed_over_rule(tmp_path):
    t = bars_table([ax.bar("14:40", 20.0, 20.4, 19.8, 20.2), ax.bar("15:11", 19.9, 21.5, 19.4, 20.0)])
    row = only(world(tmp_path, table=t))
    assert row["hypothetical_exit_kind"] == "stop" and row["hypothetical_exit_price"] == 19.5
    assert (row["hypothetical_usd"], row["hypothetical_r"]) == (-10.0, -1.0)


def test_neither_touched_is_a_flatten_at_the_last_close_before_the_flat_by_time(tmp_path):
    t = bars_table([ax.bar("15:11", 19.9, 20.3, 19.8, 20.1), ax.bar("20:49", 20.1, 20.4, 20.0, 20.3),
                    ax.bar("20:50", 20.3, 99.0, 1.0, 50.0)])                 # at the flat-by time: outside
    row = only(world(tmp_path, table=t))
    assert row["hypothetical_exit_kind"] == "flatten" and row["hypothetical_exit_price"] == 20.3
    assert (row["hypothetical_usd"], row["hypothetical_r"]) == (6.0, 0.6)


def test_the_first_buy_after_the_sell_is_the_replacement_even_when_the_session_named_another(tmp_path):
    r = base_records()
    r[3] = sell_decision(fx.at("15:10"), S1, "AAA", 20, 20.00, 19.50, 21.00, cash_for="ZZZ")
    rep = only(world(tmp_path, records=r))["replacement"]
    assert rep["symbol"] == "BBB" and rep["cash_for"] == "ZZZ"


def test_a_buy_before_the_sell_is_not_the_replacement_and_no_later_buy_is_null_with_a_why(tmp_path):
    rep = only(world(tmp_path, records=base_records(with_b=False)))["replacement"]
    assert (rep["symbol"], rep["result_usd"], rep["result_r"]) == (None, None, None)
    assert "no buy" in rep["why"]


def test_a_replacement_still_open_at_the_end_of_the_day_is_null_with_a_why(tmp_path):
    rep = only(world(tmp_path, records=base_records(b_closed=False)))["replacement"]
    assert rep["symbol"] == "BBB" and rep["result_usd"] is None and rep["result_r"] is None
    assert "open" in rep["why"]


def test_missing_bars_give_a_row_with_nulls_and_a_missing_row_never_an_exception(tmp_path):
    w = world(tmp_path, table={"AAA": [], "BBB": bars_table()["BBB"], "SPY": ax.fake_bars_table()["SPY"]})
    row = only(w)
    assert row["hypothetical"] is True and row["hypothetical_exit_kind"] is None
    assert row["hypothetical_usd"] is None and row["hypothetical_r"] is None and row["realized_usd"] == -2.0
    miss = [m for m in w.rec()["missing"] if m["where"].startswith("sold_early")]
    assert miss and all(m["field"] and m["why"] for m in miss)


def test_a_failing_bars_request_names_only_its_type(tmp_path):
    w = world(tmp_path, boom=("AAA",))
    row = only(w)
    assert row["hypothetical_usd"] is None
    text = w.path.read_text(encoding="utf-8")
    assert "secret-looking" not in text and "ConnectionError" in text


@pytest.mark.parametrize("damage", [
    lambda p: p.update(stop="x"), lambda p: p.update(stop=None), lambda p: p.update(avg_entry=None),
    lambda p: p.update(symbol=None), lambda p: p.update(client_order_id=None), lambda p: p.pop("target")])
def test_an_unreadable_sell_record_is_a_missing_row_and_no_exception(tmp_path, damage):
    r = base_records()
    damage(r[3][2])
    w = world(tmp_path, records=r)
    code, res = w.run()
    assert code == 0, res
    assert any(m["where"].startswith("sold_early") for m in w.rec()["missing"])


def test_a_sell_with_no_fill_is_a_row_with_nulls_and_a_why(tmp_path):
    r = [x for x in base_records() if not (x[1] == "fill" and x[2].get("client_order_id") == S1)]
    w = world(tmp_path, records=r)
    row = only(w)
    assert row["sell_price"] is None and row["realized_usd"] is None and row["hypothetical_usd"] is None
    assert any(m["where"].startswith("sold_early") for m in w.rec()["missing"])


def test_two_sells_give_two_rows_in_ledger_order(tmp_path):
    r = base_records() + [
        fx.decision(fx.at("17:00"), "dt-2026-12-10-3-cccc", "CCC", 10, 50.00, 49.00, 52.00),
        fx.bracket(fx.at("17:00"), "dt-2026-12-10-3-cccc", "CCC", 10, 50.00, 49.00, 52.00),
        fx.fill(fx.at("17:00"), "dt-2026-12-10-3-cccc", "CCC", "buy", 10, 50.00),
        sell_decision(fx.at("18:00"), S2, "CCC", 10, 50.00, 49.00, 52.00, cash_for="none yet"),
        fx.flatten_order(fx.at("18:00"), S2, "CCC", 10, 49.50),
        sell_fill(fx.at("18:00"), S2, "CCC", 10, 49.50)]
    t = bars_table()
    t["CCC"] = [ax.bar("18:01", 49.5, 50.0, 49.4, 49.8), ax.bar("19:00", 49.8, 50.2, 49.7, 50.0)]
    w = world(tmp_path, records=r, table=t)
    code, _ = w.run()
    rows = w.rec()["sold_early"]
    assert code == 0 and [x["symbol"] for x in rows] == ["AAA", "CCC"]
    assert rows[1]["replacement"]["symbol"] is None and rows[1]["hypothetical_exit_kind"] == "flatten"


def test_nothing_else_in_the_day_file_changes_whatever_the_sold_block_holds(tmp_path, monkeypatch):
    """Every other key, and every `missing` row not about a sale, is the same bytes with or without the block."""
    def other(rec):
        out = {k: v for k, v in rec.items() if k != "sold_early"}
        out["missing"] = [m for m in rec["missing"] if not m["where"].startswith("sold_early")]
        return json.dumps(out, sort_keys=True)
    for n, (table, damage) in enumerate([(None, None), ({"AAA": [], "SPY": ax.fake_bars_table()["SPY"]}, None),
                                         (None, lambda p: p.update(stop="x"))]):
        r = base_records()
        if damage:
            damage(r[3][2])
        (tmp_path / f"w{n}").mkdir()
        w = world(tmp_path / f"w{n}", records=r, table=table)
        assert w.run()[0] == 0
        with_block = other(w.rec())
        monkeypatch.setattr(cli, "_sold_early", lambda *a, **k: [])
        (tmp_path / f"v{n}").mkdir()
        w2 = world(tmp_path / f"v{n}", records=r, table=table)
        assert w2.run()[0] == 0
        monkeypatch.undo()
        assert with_block == other(w2.rec()), n


def test_the_same_inputs_give_the_same_bytes(tmp_path):
    w = world(tmp_path)
    w.run()
    first = w.path.read_bytes()
    w.run()
    assert w.path.read_bytes() == first


def test_only_the_injected_bars_are_asked_and_only_for_symbols_of_the_day(tmp_path):
    w = world(tmp_path)
    w.run()
    assert {c[0] for c in w.bars.calls} <= {"AAA", "BBB", "SPY"}


# ---- it feeds no rule and no limit -----------------------------------------------------------------------------------------

KEY = re.compile(r"sold_early")
ALLOWED = {"scripts/daytrade_analytics.py", "scripts/weekly/stock_track.py", "scripts/weekly/analytics_blocks.py",
           "docs/dashboard/weekly-template.html",
           "scripts/crypto_analytics.py", "scripts/weekly/coin_track.py"}     # the crypto twin's (37.13): same key, own files


def test_no_module_outside_the_analytics_and_the_weekly_reader_names_the_key():
    globs = ("scripts/**/*.py", "scripts/**/*.mjs", "engine/**/*.py", "config/**/*", ".claude/**/*.py",
             ".github/**/*.yml", "docs/**/*.html", "docs/**/*.js", "src/**/*.ts", "src/**/*.tsx")
    seen, offenders = set(), []
    for g in globs:
        for p in ROOT.glob(g):
            if not p.is_file() or "__pycache__" in p.parts or "node_modules" in p.parts:
                continue
            rel = p.relative_to(ROOT).as_posix()
            seen.add(rel)
            try:
                text = p.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if KEY.search(text) and rel not in ALLOWED:
                offenders.append(rel)
    assert {"scripts/daytrade_analytics.py", "engine/daytrade/pot.py", "scripts/daytrade_order.py"} <= seen
    assert offenders == []
    for name in ALLOWED:                                    # not vacuous: the three readers do name it
        assert KEY.search((ROOT / name).read_text(encoding="utf-8")), name
