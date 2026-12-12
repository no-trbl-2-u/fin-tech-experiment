"""Spec 37, chunk 37.13 (A?cpt-sold-early): the day's crypto analytics follow each coin the session sold early with
`sell-target --now` to the flat-from time on the same bars (hypothetical, never a result), beside the first buy filled
after the sale (paired by time), and the weekly review adds them up. Made-up ledger, made-up bars, no network. Feeds no
rule and no limit (a static test)."""
import json
import re
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import test_crypto_analytics as ax  # noqa: E402   the analytics fixtures
import crypto_analytics as cli  # noqa: E402
from engine.cryptotrade import report  # noqa: E402
from engine.ledger import Ledger  # noqa: E402

DAY, KEEP, CFG = ax.DAY, ax.KEEP, ax.CFG
S1 = "cdt-2026-12-11-sell-aaaa0001"
S2 = "cdt-2026-12-11-sell-aaaa0002"
FEE = 1 - CFG.fee_taker_bps / 10000
HELD = 0.01995                                    # 0.02 BTC bought less the buy fee in the coin
AVG = 50000.0


def early_note(ts, coid, sym, qty, reason="momentum faded", early=True, **over):
    """The note `crypto_order.py sell-target --now --reason` writes before it sends the sell."""
    p = {"client_order_id": coid, "symbol": sym, "qty": qty, "price": "50300", "target": "52000", "early": early,
         "reason": reason if early else "target reached", "cancelled_stop": "cdt-A-stop"}
    p.update(over)
    return ax.rec(ts, "target_sell", **p)


def buy_a():
    return [ax.decision(ax.at("13:30"), "cdt-A", "BTC/USD", "0.02", 50000, 49000, 52000, ax.at("13:29", "50"),
                        ax.at("13:29", "58"), "49990", "50000"),
            ax.order(ax.at("13:30", "01"), "cdt-A", "BTC/USD", "buy", "0.02", stop_price="49000", target_price="52000"),
            ax.fill(ax.at("13:30", "03"), "cdt-A", "BTC/USD", "buy", "0.02", "50000"),
            ax.rec(ax.at("13:30", "04"), "stop_placed", client_order_id="cdt-A-stop", symbol="BTC/USD",
                   stop_price="49000", order_id="oA"),
            ax.rec(ax.at("15:10"), "stop_cancelled", symbol="BTC/USD", order_id="oA")]


def early_sell(hhmm="15:10", coid=S1, px="50400"):
    return [early_note(ax.at(hhmm), coid, "BTC/USD", str(HELD)),
            ax.order(ax.at(hhmm, "01"), coid, "BTC/USD", "sell", str(HELD)),
            ax.fill(ax.at(hhmm, "02"), coid, "BTC/USD", "sell", str(HELD), px)]


def buy_b(closed=True):
    r = [ax.decision(ax.at("15:12"), "cdt-B", "ETH/USD", "1", 3000, 2900, 3200, ax.at("15:11", "30"),
                     ax.at("15:11", "55"), "2999", "3000"),
         ax.order(ax.at("15:12", "01"), "cdt-B", "ETH/USD", "buy", "1", stop_price="2900", target_price="3200"),
         ax.fill(ax.at("15:12", "02"), "cdt-B", "ETH/USD", "buy", "1", "3000"),
         ax.rec(ax.at("15:12", "03"), "stop_placed", client_order_id="cdt-B-stop", symbol="ETH/USD",
                stop_price="2900", order_id="oB")]
    if closed:
        r += [ax.fill(ax.at("16:00"), "cdt-B-stop", "ETH/USD", "sell", "0.9975", "2900")]
    return r


def base_records(**kw):
    return buy_a() + early_sell(**kw) + buy_b()


def btc_bars(extra=()):
    return [ax.bar("13:30", 50000, 50500, 49900, 50400),
            ax.bar("15:10", 50300, 90000, 1, 50300),                         # the sell's own minute: must not count
            ax.bar("15:11", 50300, 50900, 50100, 50800), *extra]


def table(btc=None):
    t = ax.bars_table()
    t["BTC/USD"] = btc if btc is not None else btc_bars([ax.bar("15:30", 50800, 52100, 50700, 52000),   # the target
                                                          ax.bar("15:31", 52000, 99999, 1, 52000)])
    t["ETH/USD"] = [ax.bar("15:12", 3000, 3010, 2990, 3000), ax.bar("16:00", 3000, 3010, 2890, 2900)]
    return t


def sub(tmp_path, name):
    (tmp_path / name).mkdir()
    return tmp_path / name


def world(tmp_path, records=None, tbl=None, boom=()):
    return ax.World(tmp_path, records=records if records is not None else base_records(),
                    bars=ax.Bars(tbl if tbl is not None else table(), boom=boom), candidates=False)


def only(w):
    code, res = w.run()
    assert code == 0, res
    rows = w.rec()["sold_early"]
    assert len(rows) == 1
    return rows[0]


def usd(px):                                      # per the HELD coins: sell fee off the proceeds, buy fee in the cost
    return round(HELD * (px * FEE - AVG / FEE), 2)


def rr(px, stop=49000.0):
    return round((px * FEE * FEE - AVG) / (AVG - stop), 4)


def test_an_early_sale_is_followed_to_the_flat_from_time_and_recorded_beside_the_next_buy_paired_by_time(tmp_path):
    w = world(tmp_path)
    row = only(w)
    assert row["symbol"] == "BTC/USD" and row["client_order_id"] == S1 and row["quantity"] == HELD
    assert row["sell_time_utc"] == f"{DAY}T15:10:02Z" and row["sell_price"] == 50400.0
    assert (row["stop"], row["target"], row["avg_entry"]) == (49000.0, 52000.0, 50000.0)
    assert (row["realized_usd"], row["realized_r"]) == (usd(50400), rr(50400))
    assert row["hypothetical"] is True
    assert row["hypothetical_exit_kind"] == "target" and row["hypothetical_exit_price"] == 52000.0
    assert (row["hypothetical_usd"], row["hypothetical_r"]) == (usd(52000), rr(52000))
    rep = row["replacement"]
    b = [t for t in report.build_report(list(Ledger(w.ledger)), CFG, date.fromisoformat(DAY), {}, {}, {})["trades"]
         if t["symbol"] == "ETH/USD"][0]
    assert rep["paired"] == "by time: the first buy of the pot filled after the sale, not the session's stated intent"
    assert (rep["symbol"], rep["client_order_id"]) == ("ETH/USD", "cdt-B")
    assert (rep["result_usd"], rep["result_r"], rep["why"]) == (b["pnl_usd"], b["r_multiple"], None)
    assert rep["result_usd"] < 0 and rep["result_r"] < 0
    assert set(row) == {"symbol", "client_order_id", "quantity", "sell_time_utc", "sell_price", "realized_usd",
                        "realized_r", "stop", "target", "avg_entry", "hypothetical", "hypothetical_exit_kind",
                        "hypothetical_exit_price", "hypothetical_usd", "hypothetical_r", "replacement"}


def test_a_day_with_no_early_sale_has_the_key_as_an_empty_list_and_no_missing_row(tmp_path):
    w = ax.World(tmp_path, candidates=False)
    assert w.run()[0] == 0
    assert w.rec()["sold_early"] == []
    assert all("sold_early" not in m["where"] for m in w.rec()["missing"])


def test_a_target_sale_and_a_flatten_are_not_early_sales(tmp_path):
    w = ax.World(tmp_path, candidates=False)         # the day's ETH target sale (early false) and the SOL flatten
    w.run()
    assert w.rec()["sold_early"] == []
    r = buy_a() + [early_note(ax.at("15:10"), S1, "BTC/USD", str(HELD), early=False),
                   ax.fill(ax.at("15:10", "02"), S1, "BTC/USD", "sell", str(HELD), "52000")]
    w2 = world(sub(tmp_path, "x"), records=r)
    assert w2.run()[0] == 0 and w2.rec()["sold_early"] == []


def test_a_stop_touched_first_is_a_stop_in_dollars_and_r(tmp_path):
    t = table(btc_bars([ax.bar("15:20", 50300, 50500, 48900, 49000)]))
    row = only(world(tmp_path, tbl=t))
    assert row["hypothetical_exit_kind"] == "stop" and row["hypothetical_exit_price"] == 49000.0
    assert (row["hypothetical_usd"], row["hypothetical_r"]) == (usd(49000), rr(49000))
    assert row["hypothetical_usd"] < 0 and row["hypothetical_r"] < -1


def test_a_bar_touching_stop_and_target_is_a_stop(tmp_path):
    t = table(btc_bars([ax.bar("15:20", 50300, 52500, 48900, 50000)]))
    assert only(world(tmp_path, tbl=t))["hypothetical_exit_kind"] == "stop"


def test_neither_touched_is_a_flatten_at_the_last_close_before_the_flat_from_time(tmp_path):
    t = table(btc_bars([ax.bar("23:54", 50800, 51000, 50500, 50900),
                        ax.bar("23:55", 50900, 99999, 1, 10)]))             # at the flat-from time: outside
    row = only(world(tmp_path, tbl=t))
    assert row["hypothetical_exit_kind"] == "flatten" and row["hypothetical_exit_price"] == 50900.0
    assert (row["hypothetical_usd"], row["hypothetical_r"]) == (usd(50900), rr(50900))


def test_a_sale_at_or_after_the_flat_from_time_has_nothing_to_follow_and_says_why(tmp_path):
    r = buy_a() + early_sell("23:56")
    w = world(tmp_path, records=r)
    row = only(w)
    assert row["hypothetical_exit_kind"] is None and row["hypothetical_usd"] is None and row["realized_usd"] is not None
    assert any(m["where"].startswith("sold_early") and "flat-from" in m["why"] for m in w.rec()["missing"])


def test_the_first_buy_after_the_sale_is_the_replacement_whatever_the_file_order(tmp_path):
    r = sorted(buy_b() + buy_a() + early_sell(), key=lambda x: x[0])
    assert only(world(tmp_path, records=r))["replacement"]["symbol"] == "ETH/USD"


def test_a_buy_before_the_sale_is_not_the_replacement(tmp_path):
    before = [(ax.at("15:00", "0" + str(i)), k, p) for i, (_t, k, p) in enumerate(buy_b(closed=False)[:3])]
    r = sorted(buy_a() + before + early_sell(), key=lambda x: x[0])
    rep = only(world(tmp_path, records=r))["replacement"]
    assert rep["symbol"] is None and "no buy" in rep["why"]


def test_no_later_buy_is_null_with_a_why_and_an_open_replacement_has_no_result_yet(tmp_path):
    rep = only(world(tmp_path, records=buy_a() + early_sell()))["replacement"]
    assert (rep["symbol"], rep["result_usd"], rep["result_r"]) == (None, None, None) and "no buy" in rep["why"]
    rep = only(world(sub(tmp_path, "o"), records=buy_a() + early_sell() + buy_b(closed=False)))["replacement"]
    assert rep["symbol"] == "ETH/USD" and rep["result_usd"] is None and rep["result_r"] is None
    assert "open" in rep["why"]


def test_a_buy_on_the_next_utc_day_is_not_the_replacement(tmp_path):
    nxt = [("2026-12-12T00:10:00+00:00", k, p) for _t, k, p in buy_b(closed=False)[:3]]
    rep = only(world(tmp_path, records=buy_a() + early_sell() + nxt))["replacement"]
    assert rep["symbol"] is None and "no buy" in rep["why"]


def test_missing_bars_give_a_row_with_nulls_and_a_missing_row_never_an_exception(tmp_path):
    t = table()
    t["BTC/USD"] = [ax.bar("13:30", 50000, 50500, 49900, 50400)]            # nothing after the sale
    w = world(tmp_path, tbl=t)
    row = only(w)
    assert row["hypothetical"] is True and row["hypothetical_exit_kind"] is None
    assert row["hypothetical_usd"] is None and row["hypothetical_r"] is None and row["realized_usd"] is not None
    miss = [m for m in w.rec()["missing"] if m["where"].startswith("sold_early")]
    assert miss and all(m["field"] and m["why"] for m in miss)


def test_a_failing_bars_request_names_only_its_type(tmp_path):
    w = world(tmp_path, boom=("BTC/USD",))
    row = only(w)
    assert row["hypothetical_usd"] is None
    text = w.path.read_text(encoding="utf-8")
    assert "secret-looking" not in text and "ConnectionError" in text


def _damage_note(**kw):
    def f(r):
        i = next(n for n, x in enumerate(r) if x[2].get("msg") == "target_sell")
        r[i][2].update(kw)
    return f


@pytest.mark.parametrize("damage", [
    _damage_note(symbol=None), _damage_note(client_order_id=None), _damage_note(symbol=7), _damage_note(qty="x"),
    _damage_note(early="yes")])
def test_an_unreadable_sale_record_is_a_missing_row_or_not_an_early_sale_and_never_an_exception(tmp_path, damage):
    r = base_records()
    damage(r)
    w = world(tmp_path, records=r)
    code, res = w.run()
    assert code == 0, res


def test_a_record_with_no_symbol_or_id_is_a_missing_row(tmp_path):
    r = base_records()
    _damage_note(symbol=None)(r)
    w = world(tmp_path, records=r)
    assert w.run()[0] == 0 and w.rec()["sold_early"] == []
    assert any(m["where"] == "sold_early" and m["field"] == "row" for m in w.rec()["missing"])


def test_a_sale_with_no_fill_is_a_row_with_nulls_and_a_why(tmp_path):
    r = [x for x in base_records() if not (x[1] == "fill" and x[2].get("client_order_id") == S1)]
    w = world(tmp_path, records=r)
    row = only(w)
    assert row["sell_price"] is None and row["realized_usd"] is None and row["hypothetical_usd"] is None
    assert any(m["where"].startswith("sold_early") for m in w.rec()["missing"])


def test_a_decision_with_no_readable_stop_or_target_is_nulls_and_a_why(tmp_path):
    r = base_records()
    r[0][2]["decision"]["stop"] = "x"
    w = world(tmp_path, records=r)
    code, res = w.run()
    assert code == 0, res
    rows = w.rec()["sold_early"]
    assert len(rows) <= 1 and all(x["hypothetical_usd"] is None for x in rows)


def test_two_early_sales_give_two_rows_in_ledger_order(tmp_path):
    r = base_records() + [
        ax.decision(ax.at("17:00"), "cdt-C", "SOL/USD", "10", 100, 95, 110, ax.at("16:59", "40"), ax.at("16:59", "50"),
                    "99.9", "100"),
        ax.order(ax.at("17:00", "01"), "cdt-C", "SOL/USD", "buy", "10", stop_price="95", target_price="110"),
        ax.fill(ax.at("17:00", "02"), "cdt-C", "SOL/USD", "buy", "10", "100"),
        early_note(ax.at("18:00"), S2, "SOL/USD", "9.975"),
        ax.order(ax.at("18:00", "01"), S2, "SOL/USD", "sell", "9.975"),
        ax.fill(ax.at("18:00", "02"), S2, "SOL/USD", "sell", "9.975", "99")]
    t = table()
    t["SOL/USD"] = [ax.bar("18:01", 99, 100, 98, 99.5), ax.bar("19:00", 99.5, 99.9, 99, 99.6)]
    w = world(tmp_path, records=r, tbl=t)
    assert w.run()[0] == 0
    rows = w.rec()["sold_early"]
    assert [x["symbol"] for x in rows] == ["BTC/USD", "SOL/USD"]
    assert rows[1]["hypothetical_exit_kind"] == "flatten" and rows[1]["replacement"]["symbol"] is None


def test_nothing_else_in_the_day_file_changes_whatever_the_block_holds(tmp_path, monkeypatch):
    """Every other key, and every `missing` row not about a sale, is the same bytes with or without the block."""
    def other(rec):
        out = {k: v for k, v in rec.items() if k != "sold_early"}
        out["missing"] = [m for m in rec["missing"] if not m["where"].startswith("sold_early")]
        return json.dumps(out, sort_keys=True)
    cases = [(None, None), ({**table(), "BTC/USD": []}, None), (None, _damage_note(symbol=None))]
    for n, (tbl, damage) in enumerate(cases):
        r = base_records()
        if damage:
            damage(r)
        (tmp_path / f"w{n}").mkdir()
        w = world(tmp_path / f"w{n}", records=r, tbl=tbl)
        assert w.run()[0] == 0
        with_block = other(w.rec())
        monkeypatch.setattr(cli, "_sold_early", lambda *a, **k: [])
        (tmp_path / f"v{n}").mkdir()
        w2 = world(tmp_path / f"v{n}", records=r, tbl=tbl)
        assert w2.run()[0] == 0
        monkeypatch.undo()
        assert with_block == other(w2.rec()), n


def test_trades_day_and_the_pot_figures_are_those_of_the_file_without_early_sales(tmp_path):
    """The same ledger with the note's `early` flag off: `day`, `trades` and `fees` are the same bytes."""
    w = world(tmp_path)
    w.run()
    a = w.rec()
    r = base_records()
    _damage_note(early=False)(r)
    w2 = world(sub(tmp_path, "n"), records=r)
    w2.run()
    b = w2.rec()
    assert b["sold_early"] == []
    for k in ("day", "fees", "date"):
        assert a[k] == b[k], k
    assert a["trades"][0]["symbol"] == "BTC/USD"


def test_the_same_inputs_give_the_same_bytes(tmp_path):
    w = world(tmp_path)
    w.run()
    first = w.path.read_bytes()
    w.run()
    assert w.path.read_bytes() == first


def test_only_the_injected_bars_are_asked_and_for_no_symbol_the_sale_does_not_name(tmp_path):
    w = world(tmp_path)
    w.run()
    assert {c[0] for c in w.bars.calls} <= {"BTC/USD", "ETH/USD"}


# ---- it feeds no rule and no limit -----------------------------------------------------------------------------------------

KEY = re.compile(r"sold_early")
ALLOWED = {"scripts/crypto_analytics.py", "scripts/weekly/coin_track.py", "scripts/weekly/analytics_blocks.py",
           "docs/dashboard/weekly-template.html",
           "scripts/daytrade_analytics.py", "scripts/weekly/stock_track.py"}    # the other track's own, named by the key too


def test_no_module_outside_the_analytics_and_the_weekly_readers_names_the_key():
    globs = ("scripts/**/*.py", "scripts/**/*.mjs", "engine/**/*.py", "config/**/*", ".claude/**/*.py",
             ".claude/**/*.md", ".github/**/*.yml", "docs/**/*.html", "docs/**/*.js", "src/**/*.ts", "src/**/*.tsx")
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
    assert {"scripts/crypto_analytics.py", "engine/cryptotrade/pot.py", "scripts/crypto_order.py",
            "engine/cryptotrade/report.py"} <= seen
    assert offenders == []
    for name in ("scripts/crypto_analytics.py", "scripts/weekly/coin_track.py", "scripts/weekly/analytics_blocks.py"):
        assert KEY.search((ROOT / name).read_text(encoding="utf-8")), name       # not vacuous
