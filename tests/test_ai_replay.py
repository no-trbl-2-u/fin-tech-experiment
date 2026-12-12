"""`Replay`: the AI trader's decision log as a strategy (plan/12, chunk 12.2, part of A2;
docs/specs/ai-trader.md, "Replay").

Made-up bars, a made-up limits mapping and made-up decisions: no network, no git, no broker
call, no model call, no file under config/. Every session is on or after 2026-12-03, so nothing
is in the holdout.
"""
import json
from datetime import date
from pathlib import Path

import pytest

pytest.importorskip("exchange_calendars")

from engine import ai_trader as at  # noqa: E402
from engine.backtest import run_multi  # noqa: E402
from engine.broker import SimBroker  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.strategies import Context  # noqa: E402
from synth import make_bars, weekdays  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
S = weekdays(date(2026, 12, 3), 10)          # 12-03 (a Thursday) to 12-16; the open is 14:30 UTC
CASH = 10_000
SPY_C = [100, 101, 102, 101, 103, 104, 102, 105, 106, 107]
QQQ_C = [200, 198, 202, 205, 203, 207, 210, 208, 212, 215]
IWM_C = [50, 50.5, 50.2, 51, 51.5, 51.2, 52, 52.4, 52.1, 53]


def gap(closes):
    return [round(c * 1.001, 4) for c in closes]         # a small gap up: the sizing buffer covers it


FEEDS = {"SPY": make_bars(S, SPY_C, opens=gap(SPY_C)),   # the benchmark first: its dates are the sessions
         "QQQ": make_bars(S, QQQ_C, opens=gap(QQQ_C), symbol="QQQ"),
         "IWM": make_bars(S, IWM_C, opens=gap(IWM_C), symbol="IWM")}
COSTS = {"half_spread_bps": 1.0, "slippage_bps": 1.0, "commission_usd": 0.0, "short_term_tax_rate": 0.0}


def limits(**over):
    """A made-up limits mapping. config/limits.yaml is not read."""
    d = {"permanent_stop_usd": 1e9, "mode": "paper", "armed": False, "allow_short": False,
         "allowed_asset_classes": ["us_equity"], "blocked_symbols": ["ZZZT"], "max_position_pct": 100,
         "max_orders_per_day": 1000, "daily_loss_stop_usd": 1e9, "max_order_usd": 1e9}
    d.update(over)
    return d


def dec(day, targets, written_at=None):
    """A decision for session `day`, stamped one minute before that session's open."""
    return {"session": day.isoformat(), "written_at": written_at or f"{day.isoformat()}T14:29:00Z",
            "targets": dict(targets), "reason": "made up"}


def close_of(replay, i):
    """What the replay answers at the close of S[i], seeing the bars up to that day."""
    bars = tuple(sorted((b for f in FEEDS.values() for b in f[:i + 1]), key=lambda b: (b.date, b.symbol)))
    return replay.target_weights(bars, Context(bars[-1].known_at, False))


def play(tmp_path, decisions, name="l", lim=None, start=None, end=None):
    led = Ledger(tmp_path / f"{name}.jsonl")
    broker = SimBroker(CASH, lim or limits(), COSTS, led)
    curve = run_multi(at.Replay(decisions, S), FEEDS, broker, led, start or S[0], end or S[-1])
    return curve, list(led), broker


def rows(led, kind):
    return [r["payload"] for r in led if r["kind"] == kind]


def trades_before(led, day):
    """Every order, fill and refusal the broker logged before session `day`, in order."""
    out = []
    for r in led:
        p = r["payload"]
        when = p.get("date") or p.get("sim_date")
        if r["kind"] in ("order", "fill", "refusal") and when < day.isoformat():
            out.append((r["kind"], p))
    return out


# ---- what it answers ----------------------------------------------------------------------------

def test_at_the_close_of_d_it_answers_the_file_for_the_next_session():
    r = at.Replay([dec(S[3], {"QQQ": 0.6, "SPY": 0.3})], S)
    assert close_of(r, 2) == {"QQQ": 0.6, "SPY": 0.3}


def test_before_the_first_file_it_is_cash():
    r = at.Replay([dec(S[3], {"QQQ": 0.6})], S)
    assert close_of(r, 0) == {} and close_of(r, 1) == {}
    assert close_of(at.Replay([], S), 4) == {}


def test_a_missing_day_holds_the_last_targets():
    r = at.Replay([dec(S[2], {"QQQ": 0.6}), dec(S[6], {"SPY": 1})], S)
    assert [close_of(r, i) for i in range(1, 5)] == [{"QQQ": 0.6}] * 4
    assert close_of(r, 5) == {"SPY": 1} and close_of(r, 9) == {"SPY": 1}


def test_empty_targets_are_cash_and_then_held():
    r = at.Replay([dec(S[2], {"QQQ": 0.6}), dec(S[4], {})], S)
    assert close_of(r, 2) == {"QQQ": 0.6}
    assert close_of(r, 3) == {} and close_of(r, 4) == {}


def test_it_never_answers_a_file_for_a_session_on_or_before_d():
    r = at.Replay([dec(S[4], {"QQQ": 0.6})], S)
    assert close_of(r, 2) == {}                            # two sessions ahead: not yet
    assert close_of(r, 3) == {"QQQ": 0.6}                  # the close before its session
    only_today = at.Replay([dec(S[4], {"QQQ": 0.6})], S[4:])
    assert close_of(only_today, 4) == {}                   # the file for the day just closed is not read


def test_a_file_for_the_first_session_has_no_close_before_it_and_is_never_used():
    r = at.Replay([dec(S[0], {"SPY": 1})], S)
    assert all(close_of(r, i) == {} for i in range(len(S)))
    assert r.used == () and [s for s, _ in r.unused] == [S[0].isoformat()]


def test_a_file_for_a_day_that_is_not_in_the_sessions_is_never_used():
    r = at.Replay([dec(S[5], {"SPY": 1})], S[:5] + S[6:])
    assert all(close_of(r, i) == {} for i in (0, 4, 6, 9))
    assert r.used == () and r.unused[0][0] == S[5].isoformat()


def test_after_the_last_known_session_it_holds():
    r = at.Replay([dec(S[2], {"QQQ": 0.6})], S)
    assert close_of(r, 9) == {"QQQ": 0.6}                  # no next session is known: hold


def test_the_answer_is_a_copy_and_the_same_every_time():
    d = dec(S[2], {"QQQ": 0.6})
    r = at.Replay([d], S)
    close_of(r, 1)["QQQ"] = 1
    d["targets"]["QQQ"] = 1                                # the caller's object changing later changes nothing
    assert close_of(r, 1) == {"QQQ": 0.6} and close_of(r, 1) == {"QQQ": 0.6}
    assert close_of(r, 5) == {"QQQ": 0.6} and close_of(r, 0) == {}     # any order of asking


def test_used_lists_the_files_replayed_oldest_first():
    r = at.Replay([dec(S[6], {"SPY": 1}), dec(S[2], {"QQQ": 0.6})], S)
    assert r.used == (S[2].isoformat(), S[6].isoformat()) and r.unused == ()


# ---- a file it must not use ---------------------------------------------------------------------

@pytest.mark.parametrize("stamp", ["T14:30:00Z", "T14:30:01Z", "T21:00:00Z"])
def test_a_file_written_at_or_after_its_open_is_never_used(tmp_path, stamp):
    late = dec(S[3], {"QQQ": 0.9}, written_at=S[3].isoformat() + stamp)
    r = at.Replay([late], S)
    assert all(close_of(r, i) == {} for i in range(len(S)))
    assert r.used == () and r.unused[0][0] == S[3].isoformat() and "written_at" in r.unused[0][1]
    curve, led, broker = play(tmp_path, [late])
    assert rows(led, "order") == [] and rows(led, "fill") == [] and broker.positions() == {}
    assert all(p.equity == CASH for p in curve)


def test_a_late_file_leaves_the_earlier_targets_held(tmp_path):
    good = dec(S[2], {"SPY": 0.5})
    late = dec(S[5], {"QQQ": 0.9}, written_at=S[5].isoformat() + "T15:00:00Z")
    with_late, led_a, _ = play(tmp_path, [good, late], "a")
    without, led_b, _ = play(tmp_path, [good], "b")
    assert with_late == without
    assert rows(led_a, "fill") == rows(led_b, "fill") and len(rows(led_a, "fill")) == 1


@pytest.mark.parametrize("bad", [
    {"session": "2026-12-05", "written_at": "2026-12-04T20:00:00Z", "targets": {"SPY": 1}, "reason": "x"},
    {"session": S[3].isoformat(), "written_at": "yesterday", "targets": {"SPY": 1}, "reason": "x"},
    {"session": S[3].isoformat(), "written_at": S[3].isoformat() + "T14:29:00Z", "targets": {"ZZZT": 1},
     "reason": "x"},
    {"session": S[3].isoformat(), "written_at": S[3].isoformat() + "T14:29:00Z",
     "targets": {"SPY": 0.8, "QQQ": 0.8}, "reason": "x"},
    {"session": S[3].isoformat(), "targets": {"SPY": 1}, "reason": "x"},
    "not a decision",
])
def test_a_decision_the_checker_refuses_is_never_used(bad, monkeypatch):
    monkeypatch.setattr(at, "ALWAYS_BLOCKED", frozenset({"ZZZT"}))      # empty since ADR-0061; ZZZT is made up
    r = at.Replay([bad], S)
    assert all(close_of(r, i) == {} for i in range(len(S)))
    assert r.used == () and len(r.unused) == 1


def test_two_files_for_one_session_are_both_left_out():
    r = at.Replay([dec(S[3], {"SPY": 1}), dec(S[3], {"QQQ": 1})], S)
    assert all(close_of(r, i) == {} for i in range(len(S)))
    assert r.used == () and [s for s, _ in r.unused] == [S[3].isoformat()] * 2


@pytest.mark.parametrize("sessions", [[], [S[1], S[0]], [S[0], S[0]], ["2026-12-03"], None])
def test_sessions_must_be_dates_oldest_first(sessions):
    with pytest.raises(at.AITraderError) as e:
        at.Replay([], sessions)
    assert e.value.field == "sessions"


def test_a_close_that_is_not_one_of_the_sessions_is_refused():
    r = at.Replay([dec(S[3], {"SPY": 1})], S[2:])
    with pytest.raises(at.AITraderError) as e:
        close_of(r, 1)
    assert e.value.field == "sessions"
    with pytest.raises(at.AITraderError):
        r.target_weights((), Context(FEEDS["SPY"][0].known_at, False))


# ---- through run_multi and SimBroker --------------------------------------------------------------

def test_the_order_fills_at_the_open_of_the_files_session(tmp_path):
    curve, led, broker = play(tmp_path, [dec(S[3], {"QQQ": 0.6, "SPY": 0.3})])
    fills = rows(led, "fill")
    assert sorted(f["symbol"] for f in fills) == ["QQQ", "SPY"]
    for f in fills:
        assert f["date"] == S[3].isoformat() and f["signal_date"] == S[2].isoformat()
        assert f["price"] == pytest.approx(f["bar_open"] * 1.0002)       # the costs every rule pays
    assert [p.date for p in curve] == S
    assert all(p.equity == CASH for p in curve[:3]) and curve[-1].equity != CASH
    qqq_open = FEEDS["QQQ"][3].open
    held = broker.positions()["QQQ"]
    assert held * QQQ_C[2] == pytest.approx(0.6 * CASH / 1.0052, rel=1e-4)   # sized at the close before
    assert held * qqq_open < 0.61 * CASH


def test_a_file_for_session_d_changes_no_order_before_ds_open(tmp_path):
    base = [dec(S[2], {"SPY": 0.5})]
    _, led_a, _ = play(tmp_path, base, "a")
    _, led_b, _ = play(tmp_path, base + [dec(S[6], {"QQQ": 0.9})], "b")
    assert trades_before(led_a, S[6]) == trades_before(led_b, S[6]) != []
    extra = [f for f in rows(led_b, "fill") if f not in rows(led_a, "fill")]
    assert extra and all(f["date"] == S[6].isoformat() and f["signal_date"] == S[5].isoformat() for f in extra)


def test_removing_every_file_after_d_leaves_the_curve_up_to_d_unchanged(tmp_path):
    log = [dec(S[1], {"SPY": 0.5}), dec(S[3], {"QQQ": 0.7}), dec(S[5], {"IWM": 0.4, "SPY": 0.4}),
           dec(S[7], {}), dec(S[8], {"QQQ": 1})]
    full, led_full, _ = play(tmp_path, log, "full")
    for i in (1, 3, 5, 7):
        cut, led_cut, _ = play(tmp_path, [d for d in log if d["session"] <= S[i].isoformat()], f"cut{i}")
        nxt = min((date.fromisoformat(d["session"]) for d in log if d["session"] > S[i].isoformat()))
        k = S.index(nxt)                                   # the first session a removed file could touch
        assert cut[:k] == full[:k] and k > i
        assert trades_before(led_cut, nxt) == trades_before(led_full, nxt)
        assert cut[k:] != full[k:]


def test_a_missing_day_places_no_order(tmp_path):
    curve, led, broker = play(tmp_path, [dec(S[2], {"SPY": 0.5})])
    assert [f["date"] for f in rows(led, "fill")] == [S[2].isoformat()]
    assert len(rows(led, "order")) == 1 and len(rows(led, "decision")) == 2    # cash, then the file
    qty = broker.positions()["SPY"]
    for i in range(2, len(S)):                             # held, not rebalanced: the curve follows SPY
        assert curve[i].equity == pytest.approx(broker.cash() + qty * SPY_C[i])


def test_empty_targets_sell_to_cash(tmp_path):
    curve, led, broker = play(tmp_path, [dec(S[2], {"QQQ": 0.6, "SPY": 0.3}), dec(S[5], {})])
    sells = [f for f in rows(led, "fill") if f["side"] == "sell"]
    assert sorted(f["symbol"] for f in sells) == ["QQQ", "SPY"]
    assert all(f["date"] == S[5].isoformat() and f["signal_date"] == S[4].isoformat() for f in sells)
    assert broker.positions() == {} and broker.cash() == pytest.approx(curve[-1].equity)
    assert len({p.equity for p in curve[5:]}) == 1          # cash from then on


def test_the_account_is_cash_until_the_first_file(tmp_path):
    curve, led, _ = play(tmp_path, [dec(S[6], {"SPY": 1})])
    assert all(p.equity == CASH for p in curve[:6])
    assert trades_before(led, S[6]) == []


def test_a_target_the_limits_refuse_is_a_refusal_in_the_ledger_and_is_not_retried(tmp_path):
    lim = limits(max_position_pct=25, index_etf_symbols=["SPY"])     # QQQ may be 25% of the account at most
    log = [dec(S[2], {"QQQ": 0.6}), dec(S[6], {"QQQ": 0.6, "SPY": 0.3})]
    curve, led, broker = play(tmp_path, log, lim=lim)
    refusals = rows(led, "refusal")
    assert [(r["source"], r["order"]["symbol"], r["sim_date"]) for r in refusals] == [
        ("governor", "QQQ", S[2].isoformat()), ("governor", "QQQ", S[6].isoformat())]
    assert all("max_position_pct" in " ".join(r["reasons"]) for r in refusals)
    assert broker.n_refusals == 2
    # S[3], S[4], S[5]: the same targets are held, so the refused order is not sent again
    assert [o["sim_date"] for o in rows(led, "order")] == [S[6].isoformat()]
    assert all(p.equity == CASH for p in curve[:6])
    # the replay went on: the next file's SPY order filled, its QQQ order was refused again, once
    assert [(f["symbol"], f["date"]) for f in rows(led, "fill")] == [("SPY", S[6].isoformat())]
    assert set(broker.positions()) == {"SPY"} and len(curve) == len(S)


def test_an_order_cap_refuses_it_like_any_other_order(tmp_path):
    lim = limits(max_order_usd=500)
    _, led, broker = play(tmp_path, [dec(S[2], {"SPY": 0.5})], lim=lim)
    assert ["max_order_usd" in " ".join(r["reasons"]) for r in rows(led, "refusal")] == [True]
    assert rows(led, "fill") == [] and broker.positions() == {}


def test_every_fill_has_its_order_in_the_ledger_and_the_ledger_verifies(tmp_path):
    log = [dec(S[1], {"SPY": 0.5}), dec(S[3], {"QQQ": 0.7}), dec(S[5], {"IWM": 0.4, "SPY": 0.4}), dec(S[7], {})]
    led = Ledger(tmp_path / "l.jsonl")
    broker = SimBroker(CASH, limits(), COSTS, led)
    run_multi(at.Replay(log, S), FEEDS, broker, led, S[0], S[-1])
    kinds = [r["kind"] for r in led]
    assert kinds.count("fill") == broker.n_fills == kinds.count("order") > 4
    assert all(kinds[i - 1] in ("order", "note") for i, k in enumerate(kinds) if k == "fill")
    assert led.verify() == (True, None)
    assert {r["payload"]["strategy"] for r in led if r["kind"] == "decision"} == {"Replay"}


def test_a_folder_read_by_load_dir_replays(tmp_path):
    folder = tmp_path / "ai_trader"
    folder.mkdir()
    for d in (dec(S[4], {}), dec(S[2], {"QQQ": 0.6, "SPY": 0.3})):
        (folder / f"{d['session']}.json").write_text(json.dumps(d), encoding="utf-8")
    decisions = at.load_dir(folder, frozenset({"SPY", "QQQ"}))
    r = at.Replay(decisions, S)
    assert r.used == (S[2].isoformat(), S[4].isoformat())
    _, led, broker = play(tmp_path, decisions)
    assert [f["side"] for f in rows(led, "fill")] == ["buy", "buy", "sell", "sell"] and broker.positions() == {}


def test_the_module_sizes_and_fills_nothing_itself():
    src = (ROOT / "engine" / "ai_trader.py").read_text(encoding="utf-8")
    imports = [ln.strip() for ln in src.splitlines() if ln.strip().startswith(("import ", "from "))]
    assert [ln for ln in imports if "engine" in ln] == ["from engine.governor import ALWAYS_BLOCKED"]
    for word in ("Order(", "submit", "qty", "Fill", "weights_to_orders", "est_price"):
        assert word not in src, f"engine/ai_trader.py names {word}"
