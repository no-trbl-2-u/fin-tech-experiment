"""Spec 43, chunk 43.14 (A14): scripts/spread_whatif.py, the what-could-have-been report at other limit numbers.

Hypothetical arithmetic on the ledger. Fake client, data and clock: no network, no keys, no order. The ledgers here are
written by the real scripts (spread_order.py on a fake client), so the shadow units, marks and fills are the real shapes.
"""
import ast
import hashlib
import io
import json
import socket
import sys
import tokenize
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine import governor  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.spreadtrade import config as sconfig  # noqa: E402
from engine.spreadtrade import pot as spot  # noqa: E402
import spread_whatif as wi  # noqa: E402
from test_spread_order import (CFG, PUT_KEY, SPY_KEY, SPY_LONG, SPY_SHORT, World, clock, occ, open_filled,  # noqa: E402,F401
                               w)

UTC = timezone.utc
OTHER_KEY = "SPY|2027-01-15|call|700|705"
OTHER = {"long_strike": 700, "short_strike": 705, "limit_net": 1.5, "target_net": 3.0, "stop_net": 1.0}
LIMITS = governor.load_limits(ROOT / "config" / "limits.yaml")


@pytest.fixture(autouse=True)
def _forget_alpaca_py():
    before = set(sys.modules)
    yield
    for m in set(sys.modules) - before:
        if m == "alpaca" or m.startswith("alpaca."):
            del sys.modules[m]


def at(*a):
    return datetime(*a, tzinfo=UTC)


def story(w):
    """Dec 17: a real debit spread opens (one contract at 0.80); a second decision (one contract of it can lose $150)
    fits no room at 5% of $2,000 and is kept as a shadow unit. Dec 18: both are marked, the real one is closed at 1.00.
    Jan 14, from the guard hour: the shadow unit ends at a closing mark of 1.80."""
    open_filled(w)
    w.pair(700, 705, "2.90", "1.20")
    out, _ = w.run("open", "--decision", w.decision("b.json", **OTHER))
    assert out["codes"] == ["zero_qty"] and out["shadow"]["written"] is True
    w.run("refresh")
    w.clock.t = at(2026, 12, 18, 15, 30)
    w.set_quotes(SPY_LONG, "2.28", "2.32")
    w.pair(700, 705, "3.20", "1.20")
    w.run("refresh")
    w.client.fills = [("2.20", "1.20")]
    out, code = w.run("close", "--unit", SPY_KEY, "--limit-net", "1.00")
    assert code == 0 and out["outcome"] == "filled"
    w.clock.t = at(2027, 1, 14, 20, 20)
    w.pair(700, 705, "2.90", "1.10")
    w.run("refresh")
    assert w.notes("marks")[-1]["shadow"][OTHER_KEY]["ended"] is True


def report(w, grid=False):
    return wi.run(list(Ledger(w.ledger_path)), CFG, LIMITS, w.clock.t, grid)


def by_label(rep):
    return {(s["spread_pct"], s["open_pct"], s["stop_pct"]): s for s in rep["sets"]}


# ---- the sets -------------------------------------------------------------------------------------------------------------

def test_the_sets_are_the_specs_numbers_and_the_real_numbers_come_first():
    assert wi.SPREAD_PCTS == (2.5, 5, 10) and wi.OPEN_PCTS == (50, 75, 90) and wi.DAY_STOP_PCTS == (3, 6, 10)
    sets = wi.limit_sets(CFG)
    assert sets[0].real and (sets[0].spread_pct, sets[0].open_pct, sets[0].stop_pct) == (5, 75, 10)
    assert [(s.spread_pct, s.open_pct, s.stop_pct) for s in sets[1:]] == [
        (2.5, 75, 10), (10, 75, 10), (5, 50, 10), (5, 90, 10), (5, 75, 3), (5, 75, 6)]
    assert not any(s.real for s in sets[1:])


def test_grid_runs_every_combination_once():
    sets = wi.limit_sets(CFG, grid=True)
    assert len(sets) == 27 and sets[0].real and len({(s.spread_pct, s.open_pct, s.stop_pct) for s in sets}) == 27


def test_the_alternative_numbers_change_nothing_real():
    before = {p: p.read_bytes() for p in (ROOT / "config" / "options_spread.yaml", ROOT / "config" / "limits.yaml")}
    for s in wi.limit_sets(CFG, grid=True):
        s.apply(CFG)
    assert (CFG.spread_max_loss_pct, CFG.spread_open_risk_pct, CFG.daily_loss_stop_pct) == (5.0, 75.0, 10.0)
    cfg = sconfig.load()
    assert (cfg.spread_max_loss_pct, cfg.spread_open_risk_pct, cfg.daily_loss_stop_pct) == (5.0, 75.0, 10.0)
    assert {p: p.read_bytes() for p in before} == before


# ---- the replay ------------------------------------------------------------------------------------------------------------

def test_the_real_numbers_reproduce_the_real_pot_to_the_cent(w):
    story(w)
    rep = report(w)
    real = spot.from_ledger(w.ledger_path, CFG, w.clock.t)
    r0 = rep["sets"][0]
    assert r0["real"] and r0["matches_real"] is True
    assert r0["equity"] == real.equity == Decimal("2020") and r0["cash"] == real.cash
    assert rep["real"]["path"] == r0["path"] and [d.isoformat() for d, _ in r0["path"]] == [
        "2026-12-17", "2026-12-18", "2027-01-14"]
    assert r0["opened_real"] == 1 and r0["opened_shadow"] == 0 and r0["skipped"] == {"no_room": 1}
    assert r0["vs_real_usd"] == 0
    assert rep["ideas"] == {"real": 1, "shadow": 1}


def test_the_real_numbers_reproduce_the_real_pot_with_a_credit_spread_partial_close_and_fees(w):
    w.set_quotes(occ("SPY", datetime(2027, 1, 15).date(), "put", 716), "1.08", "1.12")
    w.set_quotes(occ("SPY", datetime(2027, 1, 15).date(), "put", 717), "1.98", "2.02")
    w.client.fills = [("1.10", "2.00")]
    out, code = w.run("open", "--decision", w.credit_decision())
    assert code == 0 and out["qty"] == 10
    w.run("refresh")
    w.clock.t = at(2026, 12, 18, 15, 30)
    w.client.fills = [("0.60", "1.10")]
    w.run("close", "--unit", PUT_KEY, "--limit-net", "0.50", "--qty", "4")
    w.clock.t = at(2026, 12, 21, 15, 30)
    w.run("refresh")
    w.client.fills = [("0.50", "1.00")]
    w.run("close", "--unit", PUT_KEY, "--limit-net", "0.50")
    rep = report(w)
    real = spot.from_ledger(w.ledger_path, CFG, w.clock.t)
    assert real.units == () and rep["sets"][0]["matches_real"] is True and rep["sets"][0]["equity"] == real.equity


def test_a_set_with_more_room_takes_the_shadow_unit_and_scales_the_real_one_to_the_cent(w):
    story(w)
    s = by_label(report(w))
    # 10% a spread: $200 of room; the real spread (a contract can lose $80) takes 2 contracts: 2 x (1.00 - 0.80) x 100
    # = +$40; the shadow unit ($150 a contract) takes 1: (1.80 - 1.50) x 100 = +$30.
    big = s[(10, 75, 10)]
    assert big["equity"] == Decimal("2070") and big["opened"] == 2 and big["opened_shadow"] == 1
    assert big["contracts"] == 3 and big["skipped"] == {} and big["vs_real_usd"] == Decimal("50")
    assert [e for _, e in big["path"]][-1] == Decimal("2070")
    # the shadow unit is open at 1.70 on the first day: 2 x 80 less 2 x 80 paid and the shadow's mark of 1.70
    day1 = dict(big["path"])
    assert day1[datetime(2026, 12, 17).date()] == Decimal("2000") + Decimal("20")      # (1.70 - 1.50) x 100 x 1


def test_a_set_with_less_room_opens_nothing_and_says_why(w):
    story(w)
    small = by_label(report(w))[(2.5, 75, 10)]
    assert small["equity"] == Decimal("2000") and small["opened"] == 0 and small["skipped"] == {"no_room": 2}
    assert small["vs_real_usd"] == Decimal("-20") and small["max_drawdown_pct"] == 0.0


def test_the_other_dials_leave_this_story_as_it_was(w):
    story(w)
    s = by_label(report(w))
    for k in ((5, 50, 10), (5, 90, 10), (5, 75, 3), (5, 75, 6)):
        assert s[k]["equity"] == Decimal("2020") and s[k]["vs_real_usd"] == 0, k


def test_a_set_that_is_halted_or_past_its_day_stop_skips_the_idea_and_counts_it(w):
    strikes = ((700, 705), (710, 715), (720, 725))
    for lo, hi in strikes:                                   # three spreads, each of the most $100 a spread allows
        w.pair(lo, hi, "2.00", "1.00")
        w.client.fills = [("2.00", "1.00")]
        out, code = w.run("open", "--decision", w.decision(f"{lo}.json", long_strike=lo, short_strike=hi,
                                                           limit_net=1.0, target_net=3.0, stop_net=0.5))
        assert code == 0 and out["outcome"] == "filled" and out["qty"] == 1
    w.clock.t = at(2026, 12, 18, 15, 30)
    for lo, hi in strikes:                                   # all three fall to nothing: a day's loss of 15%
        w.pair(lo, hi, "0.50", "1.50")
    w.run("refresh")
    w.pair(730, 735, "2.00", "1.00")
    out, _ = w.run("open", "--decision", w.decision("d.json", long_strike=730, short_strike=735, limit_net=1.0,
                                                    target_net=3.0, stop_net=0.5))
    assert out["codes"] == ["latch"] and out["shadow"]["written"] is True
    rep = report(w)
    real = spot.from_ledger(w.ledger_path, CFG, w.clock.t)
    assert real.stop_today and rep["sets"][0]["matches_real"] is True and rep["sets"][0]["equity"] == real.equity
    assert rep["sets"][0]["skipped"] == {"day_stop": 1}
    assert all(s["opened_shadow"] == 0 and sum(s["skipped"].values()) >= 1 for s in rep["sets"])


def test_a_unit_is_never_added_to_in_a_set(w):
    open_filled(w)
    w.run("open", "--decision", w.decision())
    rep = report(w)
    assert rep["ideas"]["real"] == 1


def test_a_real_order_that_never_filled_is_left_out(w):
    w.run("open", "--decision", w.decision())          # pending, never filled
    rep = report(w)
    assert rep["ideas"] == {"real": 0, "shadow": 0} and rep["sets"][0]["equity"] == Decimal("2000")
    assert rep["sets"][0]["matches_real"] is True


def test_an_empty_or_missing_ledger_is_a_flat_pot(tmp_path):
    buf = io.StringIO()
    code = wi.main(["--ledger", str(tmp_path / "none.jsonl"), "--now", "2026-12-17T20:00:00Z"], out=buf)
    assert code == 0 and "equity $2,000.00" in buf.getvalue()


def test_alloc_splits_whole_contracts_over_cumulative_steps():
    D = Decimal
    assert wi._alloc(10, [D("0.4"), D(1)]) == [4, 6]
    assert wi._alloc(3, [D(1) / 3, D(2) / 3, D(1)]) == [1, 1, 1]
    assert wi._alloc(2, [D("0.25"), D(1)]) == [1, 1] or sum(wi._alloc(2, [D("0.25"), D(1)])) == 2
    assert sum(wi._alloc(7, [D("0.1"), D("0.55"), D(1)])) == 7


# ---- the report: marked, read-only, no network ------------------------------------------------------------------------------

def test_every_line_is_marked_hypothetical_except_the_one_real_reference_line(w):
    story(w)
    buf = io.StringIO()
    code = wi.main(["--ledger", str(w.ledger_path), "--now", w.clock.t.strftime("%Y-%m-%dT%H:%M:%SZ")], out=buf)
    lines = buf.getvalue().splitlines()
    assert code == 0 and len(lines) > 8
    real = [x for x in lines if x.startswith("REAL (not hypothetical) |")]
    assert len(real) == 1
    assert all(x.startswith("HYPOTHETICAL |") for x in lines if x not in real)
    text = buf.getvalue()
    assert "matches the real pot to the cent: yes" in text and "changes no limit" in text
    assert "10% a spread, 75% open, 10% day stop" in text and "2.5% a spread" in text


def test_json_output_is_hypothetical_and_parses(w):
    story(w)
    buf = io.StringIO()
    wi.main(["--ledger", str(w.ledger_path), "--json", "--grid", "--now", "2027-01-14T21:00:00Z"], out=buf)
    rep = json.loads(buf.getvalue())
    assert rep["hypothetical"] is True and len(rep["sets"]) == 27 and rep["sets"][0]["matches_real"] is True


def test_a_broken_ledger_is_an_error_not_a_report(w):
    w.ledger_path.write_text("not json\n")
    buf = io.StringIO()
    code = wi.main(["--ledger", str(w.ledger_path)], out=buf)
    assert code == 1 and json.loads(buf.getvalue())["error"] and json.loads(buf.getvalue())["hypothetical"] is True


def test_usage_errors_exit_2():
    buf = io.StringIO()
    assert wi.main(["--nope"], out=buf) == 2


def test_the_report_writes_nothing_and_opens_no_connection(w, monkeypatch):
    story(w)

    def digest():
        return [hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(w.tmp.glob("osp-ledger.jsonl*"))]

    before, files = digest(), sorted(p.name for p in w.tmp.iterdir())

    def no_network(*a, **k):
        raise AssertionError("the what-if report opened a socket")

    monkeypatch.setattr(socket, "socket", no_network)
    monkeypatch.setattr(socket, "create_connection", no_network)
    buf = io.StringIO()
    assert wi.main(["--ledger", str(w.ledger_path), "--now", "2027-01-14T21:00:00Z"], out=buf) == 0
    assert digest() == before and sorted(p.name for p in w.tmp.iterdir()) == files
    assert w.client.submitted and len(w.client.submitted) == 2          # only the story's own two real orders


# ---- no gate, count, latch, governor state or report equity reads a shadow unit or the report ----------------------------------

def test_no_real_figure_changes_when_shadow_units_are_added(w):
    story(w)
    full = list(Ledger(w.ledger_path))
    bare = []
    for r in full:
        p = r["payload"]
        if r["kind"] == "note" and p.get("msg") == "shadow_open":
            continue
        if r["kind"] == "note" and p.get("msg") == "marks":
            p = {**p, "shadow": {}}
        bare.append({**r, "payload": p})
    for now in (at(2026, 12, 17, 16, 0), at(2026, 12, 18, 16, 0), at(2027, 1, 14, 21, 0)):
        a, b = spot.compute(full, CFG, now), spot.compute(bare, CFG, now)
        for f in ("cash", "free_cash", "equity", "equity_basis", "day_start_equity", "loss_today", "stop_today",
                  "peak", "drawdown_pct", "derisk", "halt_latched", "open_spread_risk_usd", "orders_today", "units",
                  "pending", "warnings"):
            assert getattr(a, f) == getattr(b, f), (now, f)
        assert a.governor_state() == b.governor_state() and a.latches == b.latches


def _py(root):
    return [p for p in Path(root).rglob("*.py") if ".claude" not in p.parts and "node_modules" not in p.parts]


def _code_without_comments(text):
    return " ".join(t.string for t in tokenize.generate_tokens(io.StringIO(text).readline)
                    if t.type != tokenize.COMMENT)


def test_nothing_in_the_engine_names_a_shadow_unit_or_the_report():
    """No engine code reads a shadow unit or the report. A comment may name the note it skips (the pot's does)."""
    for p in _py(ROOT / "engine"):
        code = _code_without_comments(p.read_text(encoding="utf-8"))
        assert "shadow_open" not in code and "spread_whatif" not in code, p


def _imports(path):
    out = set()
    for n in ast.walk(ast.parse(Path(path).read_text())):
        if isinstance(n, ast.ImportFrom):
            out.add(n.module or "")
            out |= {f"{n.module}.{a.name}" for a in n.names}
        elif isinstance(n, ast.Import):
            out |= {a.name for a in n.names}
    return out


def test_the_order_script_does_not_import_the_report_and_the_report_imports_no_broker_or_other_pot():
    assert not any("spread_whatif" in m for m in _imports(ROOT / "scripts" / "spread_order.py"))
    assert not any(m.startswith(("engine.cryptotrade", "engine.daytrade", "engine.alpaca_adapter", "alpaca"))
                   for m in _imports(ROOT / "scripts" / "spread_whatif.py"))


def test_the_report_never_names_a_key_an_endpoint_a_send_or_a_cancel():
    text = (ROOT / "scripts" / "spread_whatif.py").read_text()
    for name in ("ALPACA_API_KEY", "ALPACA_API_SECRET", "ALPACA_API_BASE_URL", "APCA_API", "submit", "cancel",
                 "make_broker", "requests", "urllib", "http"):
        assert name not in text, name
    assert "open(" not in text and "write_text" not in text and ".append(" in text      # lists only: no file is written
