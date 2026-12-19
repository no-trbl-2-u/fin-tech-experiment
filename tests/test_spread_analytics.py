"""Plan 40, chunk 40.?osp-analytics: the options pot's analytics from a fixture ledger with a multi-day hold.

Made-up records written through the real hash-chained Ledger with a controlled clock. No network, no key, no bars.
Timeline (New York is UTC-5 in December):
  Mon 12-14 10:00  call unit (debit 2.00, 2 contracts, width 5, R 2.00) decided, ordered, filled
  Tue 12-15 10:00  put unit (credit 1.50, 1 contract, width 5, R 3.50) filled
  Wed 12-16 11:00  the call unit is closed at its target; the put unit stays open; one shadow unit begins
"""
import json
import sys
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine import analytics_shapes as shapes  # noqa: E402
from engine import ledger as ledger_mod  # noqa: E402
from engine.spreadtrade import config as sc  # noqa: E402
from engine.spreadtrade import pot  # noqa: E402
import spread_analytics as cli  # noqa: E402

CFG = sc.load()
B = CFG.broker
CALL = "SPY|2027-01-15|call|717|722"
PUT = "SPY|2027-01-15|put|700|705"
WIDE = "QQQ|2027-01-15|call|500|510"
NOW = datetime(2026, 12, 19, 15, 0, tzinfo=timezone.utc)


class Clock:
    t = None


def z(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    class FakeDT(datetime):
        @classmethod
        def now(cls, tz=None):
            return Clock.t
    monkeypatch.setattr(ledger_mod, "datetime", FakeDT)


def new_writer(path):
    led = ledger_mod.Ledger(path)

    def add(ts, kind, **p):
        Clock.t = z(ts)
        p.setdefault("broker", B)
        if kind not in ("order", "fill", "refusal", "decision", "note"):
            p, kind = {"msg": kind, **p}, "note"
        led.append(kind, p)
    add.path = path
    return add


@pytest.fixture
def writer(tmp_path):
    return new_writer(tmp_path / "ledger.jsonl")


def quote(bid, ask, age):
    return {"symbol": "X", "open_interest": 900, "quote": {"bid": bid, "ask": ask, "mid": (bid + ask) / 2,
                                                            "time": "2026-12-14T14:59:50Z", "age_s": age}}


def open_unit(add, ts_dec, ts_ord, ts_fill, cid, key, side, qty, px, ls, ss, quotes=True):
    und, exp, right = key.split("|")[:3]
    if quotes:
        add(ts_dec, "decision", client_order_id=cid, unit=key, qty=qty, max_loss_usd=1,
            quotes={"long": quote(1.00, 1.10, 3.0), "short": quote(0.40, 0.46, 7.5)})
    add(ts_ord, "order", client_order_id=cid, intent="open", unit=key, underlying=und, expiry=exp, right=right,
        long_symbol="L", short_symbol="S", long_strike=ls, short_strike=ss, qty=qty, net_side=side, limit_net=px,
        max_loss_usd=100, order_class="mleg", target_net=4, stop_net=1, exit_by="2027-01-14")
    add(ts_fill, "fill", client_order_id=cid, intent="open", unit=key, qty=qty, net_side=side, net_price=px,
        long_price=1, short_price=1, fees_usd="1.30", filled_at=ts_fill)


def marks(add, ts, **units):
    add(ts, "marks", at=ts, units={k: {"value": v, "long_mid": 1, "short_mid": 1, "basis": "quote"}
                                   for k, v in units.items()}, shadow={})


def multi_day(add, shadow=True, why=None, reason="target reached"):
    open_unit(add, "2026-12-14T15:00:00+00:00", "2026-12-14T15:00:12+00:00", "2026-12-14T15:00:20+00:00", "osp-1",
              CALL, "debit", 2, "2.00", 717, 722)
    marks(add, "2026-12-14T20:00:00+00:00", **{CALL: 2.5})
    open_unit(add, "2026-12-15T15:00:00+00:00", "2026-12-15T15:00:05+00:00", "2026-12-15T15:00:10+00:00", "osp-2",
              PUT, "credit", 1, "1.50", 700, 705, quotes=False)
    marks(add, "2026-12-15T20:00:00+00:00", **{CALL: 1.0, PUT: 1.0})
    marks(add, "2026-12-16T15:00:00+00:00", **{CALL: 3.0, PUT: 1.2})
    add("2026-12-16T15:55:00+00:00", "close_request", client_order_id="osp-3", intent="close", unit=CALL, qty=2,
        limit_net=3.0, reason=reason, **({"why": why} if why else {}), quotes={})
    add("2026-12-16T15:55:01+00:00", "order", client_order_id="osp-3", intent="close", unit=CALL, underlying="SPY",
        expiry="2027-01-15", right="call", long_symbol="L", short_symbol="S", long_strike=717, short_strike=722,
        qty=2, net_side="debit", limit_net=3.0, max_loss_usd=0, order_class="mleg")
    add("2026-12-16T16:00:00+00:00", "fill", client_order_id="osp-3", intent="close", unit=CALL, qty=2,
        net_side="debit", net_price="3.00", long_price=1, short_price=1, fees_usd="1.30",
        filled_at="2026-12-16T16:00:00+00:00")
    if shadow:
        add("2026-12-16T16:30:00+00:00", "shadow_open", shadow_id="shadow-1", unit=WIDE, underlying="QQQ",
            expiry="2027-01-15", right="call", long_symbol="L", short_symbol="S", long_strike=500, short_strike=510,
            width=10, net_side="debit", qty=1, limit_net=4.0, entry_net=4.0, refused_for=["latch"], at="2026-12-16T16:30:00Z")
        add("2026-12-16T19:00:00+00:00", "marks", at="2026-12-16T19:00:00Z", units={PUT: {"value": 1.0, "basis": "quote"}},
            shadow={WIDE: {"value": 5.0, "basis": "quote"}})


def run(tmp_path, ledger, date, extra=()):
    import io
    out = io.StringIO()
    code = cli.main(["--date", date, "--ledger", str(ledger), "--out-dir", str(tmp_path / "res"), *extra], out=out,
                    deps=cli.Deps(now=lambda: NOW))
    return code, json.loads(out.getvalue())


def doc(tmp_path, date):
    return json.loads((tmp_path / "res" / "analytics" / f"{date}.json").read_text())


def test_the_closed_unit_is_on_the_day_it_closed_and_the_open_unit_beside_it(writer, tmp_path):
    multi_day(writer)
    code, res = run(tmp_path, writer.path, "2026-12-16")
    assert code == 0 and res["trades"] == 2
    d = doc(tmp_path, "2026-12-16")
    call, put = d["trades"]
    assert call["symbol"] == CALL and call["client_order_id"] == "osp-1" and call["exit_kind"] == "target"
    assert call["seconds_in_trade"] == 2 * 86400 + 3600 - 20 + 0 or call["seconds_in_trade"] == (
        z("2026-12-16T16:00:00Z") - z("2026-12-14T15:00:20Z")).total_seconds()
    # R = 2.00; marks 2.5, 1.0, 3.0 -> +0.25, -0.50, +0.50
    assert call["mfe_r"] == 0.5 and call["mae_r"] == -0.5
    assert call["quote_age_seconds"] == 7.5 and call["decision_to_order_seconds"] == 12.0
    assert call["order_to_fill_seconds"] == 8.0
    assert call["spread_at_entry"] == pytest.approx(0.10 + 0.06)
    assert put["symbol"] == PUT and put["exit_kind"] == "open" and put["client_order_id"] == "osp-2"
    # credit, entry 1.50, width 5, R = 3.50; the holder gains when the mark falls: 1.0 -> +0.5/3.5, 1.2 -> +0.3/3.5
    assert put["mfe_r"] == pytest.approx(0.5 / 3.5, abs=1e-6) and put["mae_r"] == pytest.approx(0.3 / 3.5, abs=1e-6)
    assert put["quote_age_seconds"] is None and put["spread_at_entry"] is None
    assert [u["unit"] for u in d["units_open"]] == [PUT]
    assert d["units_open"][0]["r_now"] == pytest.approx(0.5 / 3.5, abs=1e-6)
    for t in d["trades"]:
        shapes.validate("trade", t)
    shapes.validate("day", d["day"])
    assert d["day"]["trades"] == 2 and d["passed_over"] == [] and d["paper_only"] is True


def test_a_day_before_the_close_shows_the_unit_open(writer, tmp_path):
    multi_day(writer)
    run(tmp_path, writer.path, "2026-12-14")
    d = doc(tmp_path, "2026-12-14")
    assert [(t["symbol"], t["exit_kind"]) for t in d["trades"]] == [(CALL, "open")]
    assert d["trades"][0]["mfe_r"] == 0.25 and d["trades"][0]["mae_r"] == 0.25
    assert d["trades"][0]["seconds_in_trade"] == (z("2026-12-15T05:00:00Z") - z("2026-12-14T15:00:20Z")).total_seconds()
    run(tmp_path, writer.path, "2026-12-17")
    assert [(t["symbol"], t["exit_kind"]) for t in doc(tmp_path, "2026-12-17")["trades"]] == [(PUT, "open")]


def test_day_figures(writer, tmp_path):
    multi_day(writer)
    run(tmp_path, writer.path, "2026-12-16")
    day = doc(tmp_path, "2026-12-16")["day"]
    assert day["window_start_utc"] == "2026-12-16T15:00:00Z" and day["window_end_utc"] == "2026-12-16T20:30:00Z"
    assert day["benchmark_symbol"] == "SPY" and day["benchmark_return_pct"] is None
    start = D("1847.40")                 # equity after the 12-15 marks: 1747.40 cash + 200 - 100
    end = D("1747.40") + D(600) - D("1.30") - D(100)      # the put marked at 1.0 at 14:00
    assert day["pot_return_pct"] == pytest.approx(float((end - start) / start * 100), abs=1e-5)
    # the pot's own figures agree
    s = pot.compute(list(ledger_mod.Ledger(writer.path)), CFG, z("2026-12-17T04:59:59Z"))
    assert s.day_start_equity == start and s.equity == end


def test_a_day_with_no_fill_or_marks_has_a_null_return_with_a_why(writer, tmp_path):
    multi_day(writer)
    run(tmp_path, writer.path, "2026-12-18")
    d = doc(tmp_path, "2026-12-18")
    assert d["day"]["pot_return_pct"] is None
    assert any(m["field"] == "pot_return_pct" for m in d["missing"])


def test_the_same_bytes_on_a_second_run(writer, tmp_path):
    multi_day(writer)
    run(tmp_path, writer.path, "2026-12-16")
    p = tmp_path / "res" / "analytics" / "2026-12-16.json"
    first = p.read_bytes()
    run(tmp_path, writer.path, "2026-12-16")
    assert p.read_bytes() == first and first.endswith(b"\n")


def test_sealed_dates_are_a_usage_error_and_write_nothing(writer, tmp_path):
    multi_day(writer)
    for d in ("2024-12-03", "2025-06-01", "2026-12-02"):
        code, res = run(tmp_path, writer.path, d)
        assert code == 2 and "sealed" in res["error"]
    assert not (tmp_path / "res").exists()
    assert run(tmp_path, writer.path, "2026-12-20")[0] == 2        # the future
    assert run(tmp_path, writer.path, "nope")[0] == 2


def test_exit_kind_prefers_the_close_requests_why_then_the_reason_text(writer, tmp_path):
    cases = [({"kind": "stop"}, "target reached", "stop"), ({"kind": "exit_by"}, "x", "flatten"),
             ({"kind": "early"}, "target", "other"), (None, "guard: exit_by 2026-12-16 reached on 2026-12-16", "flatten"),
             (None, "target hit", "target"), (None, "stop hit", "stop"), (None, "I felt like it", "other"),
             (None, None, "other")]
    for i, (why, reason, want) in enumerate(cases):
        sub = tmp_path / f"c{i}"
        sub.mkdir()
        add = new_writer(sub / "l.jsonl")
        multi_day(add, shadow=False, why=why, reason=reason)
        run(sub, add.path, "2026-12-16")
        assert doc(sub, "2026-12-16")["trades"][0]["exit_kind"] == want, (why, reason)


def test_no_mark_between_open_and_close_is_null_with_a_why(writer, tmp_path):
    open_unit(writer, "2026-12-14T15:00:00+00:00", "2026-12-14T15:00:12+00:00", "2026-12-14T15:00:20+00:00", "osp-1",
              CALL, "debit", 2, "2.00", 717, 722)
    run(tmp_path, writer.path, "2026-12-14")
    d = doc(tmp_path, "2026-12-14")
    assert d["trades"][0]["mfe_r"] is None and d["trades"][0]["mae_r"] is None
    assert {m["field"] for m in d["missing"] if m["where"] == CALL} == {"mfe_r", "mae_r"}


def test_shadow_units_sit_apart_and_change_no_figure(writer, tmp_path):
    multi_day(writer)
    run(tmp_path, writer.path, "2026-12-16")
    with_shadow = doc(tmp_path, "2026-12-16")
    (s,) = with_shadow["shadow"]
    assert s["hypothetical"] is True and s["unit"] == WIDE and s["refused_for"] == ["latch"]
    assert s["marks"] == [{"at": "2026-12-16T19:00:00Z", "value": 5.0}]
    assert s["last_r"] == pytest.approx(0.25)         # debit 4.00 -> 5.00 over R 4.00
    other = tmp_path / "o"
    other.mkdir()
    again = new_writer(other / "l.jsonl")
    # the same ledger without the shadow unit's two records
    for r in ledger_mod.Ledger(writer.path):
        if r["payload"].get("msg") != "shadow_open":
            again(r["ts_utc"], r["kind"], **{**r["payload"], **({"shadow": {}} if "shadow" in r["payload"] else {})})
    run(other, other / "l.jsonl", "2026-12-16")
    without = doc(other, "2026-12-16")
    assert without["shadow"] == []
    assert without["trades"] == with_shadow["trades"] and without["day"] == with_shadow["day"]


def test_candidates_are_counted_in_the_missing_line(writer, tmp_path):
    multi_day(writer)
    cdir = tmp_path / "cand"
    cdir.mkdir()
    rows = [{"kind": "candidate", "record": {"symbol": "AAPL", "seen_utc": "2026-12-16T15:00:00Z", "scan_rank": 1,
                                             "outcome": "skipped", "reason": "no_setup", "refusal_code": None}},
            {"kind": "candidate", "record": {"symbol": "SPY", "seen_utc": "2026-12-16T15:01:00Z", "scan_rank": 2,
                                             "outcome": "taken", "reason": None, "refusal_code": None}}]
    (cdir / "2026-12-16.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    run(tmp_path, writer.path, "2026-12-16", ("--candidates-dir", str(cdir)))
    why = [m["why"] for m in doc(tmp_path, "2026-12-16")["missing"] if m["where"] == "passed_over"][0]
    assert why.startswith("1 of the 2 underlyings") and "no hypothetical" in why


def test_a_missing_ledger_is_a_fresh_pot_and_a_cut_ledger_is_exit_1(tmp_path):
    code, _ = run(tmp_path, tmp_path / "none.jsonl", "2026-12-16")
    assert code == 0 and doc(tmp_path, "2026-12-16")["trades"] == []
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"seq": 1, "kind": "note"}\n')
    code, res = run(tmp_path, bad, "2026-12-16")
    assert code == 1 and res["error"] in ("ledger_unverified", "ledger_unreadable")


def test_it_opens_nothing_for_writing_but_its_own_file():
    src = (ROOT / "scripts" / "spread_analytics.py").read_text()
    assert '@calllog.logged("spread_analytics")' in src      # wrapped at integration (40.?osp-calls)
    for banned in ("ALPACA", "os.environ", "import requests", "urllib", "make_broker", "import spread_order"):
        assert banned not in src, banned
