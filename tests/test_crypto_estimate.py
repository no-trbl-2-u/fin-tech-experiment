"""Plan 37, A?cpt-estimate-cmd: scripts/crypto_estimate.py logs one checked estimate line, record-only.

Fakes only: a fake latest-trade function, a ledger written to a temp folder, a temp estimates folder. No network, no keys,
no broker. The script is static-checked to import no order-sending module and call no submit or cancel function.
"""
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

from engine import ledger as ledger_mod  # noqa: E402
from engine.cryptotrade import calllog  # noqa: E402
import crypto_estimate as est  # noqa: E402

SCRIPT = ROOT / "scripts" / "crypto_estimate.py"
B = "alpaca_paper_cdt"
UTC = timezone.utc
NOW = datetime(2026, 12, 12, 15, 0, tzinfo=UTC)


def at(hhmm, sec="00"):
    return f"2026-12-12T{hhmm}:{sec}+00:00"


def rec(ts, kind, **p):
    p.setdefault("broker", B)
    if kind in ("stop_placed", "stop_cancelled"):
        p, kind = {"msg": kind, **p}, "note"
    return (ts, kind, p)


def write_ledger(path, recs):
    prev, lines = ledger_mod.GENESIS, []
    for i, (ts, kind, payload) in enumerate(recs, 1):
        r = {"seq": i, "ts_utc": ts, "kind": kind, "payload": payload, "prev_hash": prev}
        r["hash"] = ledger_mod._hash(r)
        prev = r["hash"]
        lines.append(ledger_mod._canonical(r))
    Path(path).write_text("".join(x + "\n" for x in lines), encoding="utf-8")
    ledger_mod._write_head(str(path), len(lines), prev)
    return str(path)


def btc_buy(ts="13:30", qty="0.02", price=50000):
    return [rec(at(ts), "decision", client_order_id="cdt-A", qty=qty,
                decision={"symbol": "BTC/USD", "entry": price, "stop": 49000, "target": 52000, "reason": "x",
                          "written_at": at(ts), "inputs": []}),
            rec(at(ts), "order", client_order_id="cdt-A", symbol="BTC/USD", side="buy", qty=qty, est_price=price),
            rec(at(ts, "02"), "fill", client_order_id="cdt-A", symbol="BTC/USD", side="buy", qty=qty, price=price,
                filled_at=at(ts, "02")),
            rec(at(ts, "03"), "stop_placed", client_order_id="cdt-A", symbol="BTC/USD", stop_price=49000)]


@pytest.fixture(autouse=True)
def calls_in_tmp(tmp_path, monkeypatch):
    """The call-log wrapper appends under results/cryptotrade/calls; keep it in the temp folder."""
    monkeypatch.setattr(calllog, "CALLS_DIR", tmp_path / "calls")


class World:
    def __init__(self, tmp):
        self.tmp = tmp
        self.ledger = tmp / "ledger.jsonl"
        self.dir = tmp / "estimates"
        self.price = {"BTC/USD": Decimal("50500")}
        self.asked = []

    def trade(self, sym):
        self.asked.append(sym)
        if sym not in self.price:
            raise RuntimeError("no trade key=SECRET")
        return {"symbol": sym, "price": self.price[sym], "size": Decimal(1), "time": NOW - timedelta(seconds=20)}

    def run(self, *argv, now=NOW):
        out = io.StringIO()
        deps = est.Deps(now=lambda: now, trade=self.trade, estimates_dir=self.dir)
        code = est.main(["--ledger", str(self.ledger), *argv], deps=deps, out=out)
        return code, json.loads(out.getvalue().strip().splitlines()[-1])

    def lines(self):
        return [json.loads(x) for f in sorted(self.dir.glob("*.jsonl")) for x in f.read_text().splitlines()] \
            if self.dir.exists() else []

    def files(self):
        return sorted(p.relative_to(self.tmp).as_posix() for p in self.tmp.rglob("*") if p.is_file()
                      and not p.name.startswith("ledger.jsonl") and "calls" not in p.parts)


@pytest.fixture
def w(tmp_path):
    x = World(tmp_path)
    write_ledger(x.ledger, btc_buy())
    return x


BEST = ["--best", "ETH/USD", "--entry", "3000", "--stop", "2950", "--target", "3100", "--reason", "range break on volume"]


# ---- the record ----------------------------------------------------------------------------------------------------

def test_a_held_coin_and_a_best_candidate_make_one_checked_line(w):
    code, o = w.run(*BEST)
    assert code == 0 and o["outcome"] == "recorded" and o["written"] is True and o["held"] == 1
    (line,) = w.lines()
    assert line["estimate"] is True and line["kind"] == "estimate"
    assert line["date"] == "2026-12-12" and line["at_utc"] == "2026-12-12T15:00:00Z"
    (h,) = line["held"]
    q = Decimal("0.02") * Decimal("0.9975")                   # the buy's fee is taken in the coin (25 bps)
    net = q * Decimal("50500") * Decimal("0.9975")            # less the sell fee
    usd = net - Decimal("0.02") * 50000
    assert h["symbol"] == "BTC/USD" and h["qty"] == pytest.approx(float(q))
    assert h["entry_fill"] == 50000 and h["stop"] == 49000 and h["target"] == 52000
    assert h["price"] == 50500 and h["price_age_seconds"] == 20.0
    assert h["result_usd"] == pytest.approx(float(usd), abs=0.01)
    assert h["result_r"] == pytest.approx(float(usd / (q * 1000)), abs=1e-3)       # R: entry fill less the resting stop
    assert h["held_minutes"] == 90.0                          # filled 13:30:02, now 15:00:00
    assert h["unavailable"] is None
    assert line["best"] == {"symbol": "ETH/USD", "entry": 3000, "stop": 2950, "target": 3100,
                            "reason": "range break on volume"}
    assert w.asked == ["BTC/USD"]                             # only the held coin's trade is read, never the candidate's


def test_the_record_shape_is_pinned(w):
    w.run(*BEST)
    (line,) = w.lines()
    assert set(line) == {"kind", "estimate", "date", "at_utc", "fee_taker_bps", "held", "best", "notes"}
    assert line["fee_taker_bps"] == 25
    assert set(line["held"][0]) == {"symbol", "qty", "entry_fill", "avg_entry", "stop", "target", "price", "price_time",
                                    "price_age_seconds", "result_usd", "result_r", "held_minutes", "unavailable"}
    assert set(line["best"]) == {"symbol", "entry", "stop", "target", "reason"}
    assert any("record only" in n for n in line["notes"])


def test_best_none_names_no_coin_and_keeps_its_reason(w):
    code, o = w.run("--best", "none", "--reason", "nothing set up")
    assert code == 0 and o["outcome"] == "recorded"
    (line,) = w.lines()
    assert line["best"] == {"symbol": None, "entry": None, "stop": None, "target": None, "reason": "nothing set up"}
    assert len(line["held"]) == 1


def test_a_second_call_appends_a_second_line(w):
    w.run(*BEST)
    w.run("--best", "none", "--reason", "quiet", now=NOW + timedelta(minutes=15))
    assert [x["at_utc"] for x in w.lines()] == ["2026-12-12T15:00:00Z", "2026-12-12T15:15:00Z"]
    assert len(list(w.dir.glob("*.jsonl"))) == 1 and (w.dir / "2026-12-12.jsonl").is_file()


def test_nothing_held_and_no_best_writes_nothing(tmp_path):
    w = World(tmp_path)                                       # no ledger at all: a fresh pot
    code, o = w.run("--best", "none", "--reason", "quiet")
    assert code == 0 and o["outcome"] == "nothing_to_log" and o["written"] is False
    assert w.lines() == [] and not w.dir.exists()


def test_nothing_held_but_a_best_candidate_is_logged(tmp_path):
    w = World(tmp_path)
    code, o = w.run(*BEST)
    assert code == 0 and o["written"] is True
    (line,) = w.lines()
    assert line["held"] == [] and line["best"]["symbol"] == "ETH/USD"


def test_a_coin_whose_trade_cannot_be_read_is_logged_unavailable_and_the_run_succeeds(w):
    w.price = {}
    code, o = w.run("--best", "none", "--reason", "x")
    assert code == 0
    (h,) = w.lines()[0]["held"]
    assert h["price"] is None and h["result_usd"] is None and h["result_r"] is None
    assert h["unavailable"] == "RuntimeError" and "SECRET" not in json.dumps(w.lines())      # the type only


def test_a_coin_with_no_resting_stop_has_no_r(tmp_path):
    w = World(tmp_path)
    write_ledger(w.ledger, [r for r in btc_buy() if r[2].get("msg") != "stop_placed"])
    w.run("--best", "none", "--reason", "x")
    (h,) = w.lines()[0]["held"]
    assert h["stop"] is None and h["result_r"] is None and h["result_usd"] is not None


def test_a_partly_sold_coin_still_uses_its_buys_and_a_closed_coin_is_not_listed(tmp_path):
    w = World(tmp_path)
    sell = [rec(at("14:00"), "order", client_order_id="cdt-S", symbol="BTC/USD", side="sell", qty="0.01995", est_price=51000),
            rec(at("14:00", "01"), "fill", client_order_id="cdt-S", symbol="BTC/USD", side="sell", qty="0.01995",
                price=51000, filled_at=at("14:00", "01"))]
    write_ledger(w.ledger, btc_buy() + sell)
    code, o = w.run("--best", "none", "--reason", "x")
    assert code == 0 and o["outcome"] == "nothing_to_log" and w.asked == []


# ---- 37.14: a fee remainder is not a held coin ---------------------------------------------------------------------------

def eth_dust_buy(ts="13:40", qty="0.0000000003375", price=3000):
    return [rec(at(ts), "decision", client_order_id="cdt-E", qty=qty,
                decision={"symbol": "ETH/USD", "entry": price, "stop": 2900, "target": 3200, "reason": "x",
                          "written_at": at(ts), "inputs": []}),
            rec(at(ts), "order", client_order_id="cdt-E", symbol="ETH/USD", side="buy", qty=qty, est_price=price),
            rec(at(ts, "02"), "fill", client_order_id="cdt-E", symbol="ETH/USD", side="buy", qty=qty, price=price,
                filled_at=at(ts, "02"))]


def test_dust_only_holdings_and_best_none_write_nothing(tmp_path):
    w = World(tmp_path)
    w.price = {"BTC/USD": Decimal("50500"), "ETH/USD": Decimal("3000")}
    write_ledger(w.ledger, btc_buy(qty="0.00000000013") + eth_dust_buy())
    code, o = w.run("--best", "none", "--reason", "quiet")
    assert code == 0 and o["outcome"] == "nothing_to_log" and o["written"] is False
    assert w.lines() == [] and not w.dir.exists()


def test_a_dust_holding_beside_a_real_one_logs_only_the_real_one(tmp_path):
    w = World(tmp_path)
    w.price = {"BTC/USD": Decimal("50500"), "ETH/USD": Decimal("3000")}
    write_ledger(w.ledger, btc_buy() + eth_dust_buy())
    code, o = w.run("--best", "none", "--reason", "quiet")
    assert code == 0 and o["written"] is True
    (line,) = w.lines()
    assert [h["symbol"] for h in line["held"]] == ["BTC/USD"]


def test_a_dust_coin_can_be_the_best_candidate(tmp_path):
    w = World(tmp_path)
    w.price = {"ETH/USD": Decimal("3000")}
    write_ledger(w.ledger, eth_dust_buy())
    code, o = w.run(*BEST)
    assert code == 0 and o["written"] is True
    (line,) = w.lines()
    assert line["held"] == [] and line["best"]["symbol"] == "ETH/USD"


# ---- refusals write nothing ----------------------------------------------------------------------------------------

REFUSALS = [
    (["--best", "BTC/USD", "--entry", "50000", "--stop", "49000", "--target", "52000", "--reason", "r"], "held"),
    (["--best", "USDC/USD", "--entry", "1.0", "--stop", "0.9", "--target", "1.1", "--reason", "r"], "stablecoin"),
    (["--best", "ETH/USD", "--entry", "3000", "--stop", "3000", "--target", "3100", "--reason", "r"], "stop_not_below_entry"),
    (["--best", "ETH/USD", "--entry", "3000", "--stop", "3100", "--target", "3200", "--reason", "r"], "stop_not_below_entry"),
    (["--best", "ETH/USD", "--entry", "3000", "--stop", "2950", "--target", "3000", "--reason", "r"], "target_not_above_entry"),
    (["--best", "ETH/USD", "--entry", "3000", "--stop", "2950", "--target", "2900", "--reason", "r"], "target_not_above_entry"),
    (["--best", "ETH/USD", "--stop", "2950", "--target", "3100", "--reason", "r"], "price_missing"),
    (["--best", "ETH/USD", "--entry", "abc", "--stop", "2950", "--target", "3100", "--reason", "r"], "price_invalid"),
    (["--best", "ETH/USD", "--entry", "nan", "--stop", "2950", "--target", "3100", "--reason", "r"], "price_invalid"),
    (["--best", "ETH/USD", "--entry", "-3", "--stop", "-4", "--target", "3100", "--reason", "r"], "price_invalid"),
    (["--best", "ETH/USD", "--entry", "3000", "--stop", "2950", "--target", "3100"], "reason_missing"),
    (["--best", "ETH/USD", "--entry", "3000", "--stop", "2950", "--target", "3100", "--reason", "   "], "reason_missing"),
    (["--best", "none"], "reason_missing"),
    (["--best", "none", "--entry", "3000", "--reason", "r"], "none_with_prices"),
    (["--best", "eth", "--entry", "3000", "--stop", "2950", "--target", "3100", "--reason", "r"], "symbol_invalid"),
    (["--best", "ETH/USD", "--entry", "3000", "--stop", "2950", "--target", "3100", "--reason", "x" * 2000], "reason_too_long"),
]


@pytest.mark.parametrize("argv,code_name", REFUSALS)
def test_each_refusal_writes_nothing_and_reads_no_price(w, argv, code_name):
    before = w.files()
    code, o = w.run(*argv)
    assert code == 1 and o["outcome"] == "refused" and o["written"] is False and code_name in o["codes"]
    assert w.lines() == [] and w.files() == before
    assert code_name == "held" or w.asked == []      # a held coin needs its price: a dust holding is not held


def test_an_unreadable_ledger_or_config_writes_nothing(w, tmp_path):
    w.ledger.write_text("not json\n")
    code, o = w.run("--best", "none", "--reason", "x")
    assert code == 1 and o["error"] == "ledger_unreadable" and o["written"] is False and w.lines() == []
    out = io.StringIO()
    deps = est.Deps(now=lambda: NOW, trade=w.trade, estimates_dir=w.dir, config_path=tmp_path / "absent.yaml")
    assert est.main(["--ledger", str(w.ledger), "--best", "none", "--reason", "x"], deps=deps, out=out) == 1
    assert json.loads(out.getvalue())["error"] == "config_unreadable" and w.lines() == []


def test_usage_errors_exit_2_and_write_nothing(w):
    for argv in ([], ["--best"], ["--bogus"], ["--best", "none", "--reason", "x", "--dry"]):
        out = io.StringIO()
        assert est.main(["--ledger", str(w.ledger), *argv], deps=est.Deps(now=lambda: NOW, trade=w.trade,
                                                                           estimates_dir=w.dir), out=out) == 2
    assert w.lines() == []


# ---- record-only: sends nothing, writes nothing else ---------------------------------------------------------------

def test_the_ledger_is_not_changed_and_only_the_estimate_file_is_written(w):
    before = {p.name: p.read_bytes() for p in w.tmp.glob("ledger.jsonl*")}
    w.run(*BEST)
    assert {p.name: p.read_bytes() for p in w.tmp.glob("ledger.jsonl*")} == before
    assert w.files() == ["estimates/2026-12-12.jsonl"]


def test_the_default_folder_is_the_tracks_estimates_folder_and_it_is_ignored():
    assert est.Deps().estimates_dir is None and est.ESTIMATES_DIR == ROOT / "results" / "cryptotrade" / "estimates"
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "results/cryptotrade/estimates/" in ignore


def test_main_is_wrapped_by_the_call_log_and_logs_names_only(w, tmp_path):
    assert est.main.__calllog__ == "crypto_estimate" and hasattr(est.main, "__wrapped__")
    w.run("--best", "none", "--reason", "SECRETWORDS")
    text = "".join(p.read_text() for p in (tmp_path / "calls").glob("*.jsonl"))
    rec_ = json.loads(text.splitlines()[-1])
    assert rec_["command"] == "crypto_estimate" and rec_["args"] == ["--ledger", "--best", "--reason"]
    assert rec_["outcome"] == "recorded" and "SECRETWORDS" not in text


def test_the_script_imports_no_order_module_and_calls_no_submit_or_cancel():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    mods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            mods.add(n.module)
            mods |= {f"{n.module}.{a.name}" for a in n.names}
    banned = ("alpaca", "engine.alpaca_adapter", "engine.broker", "engine.envkeys", "engine.safety", "crypto_order",
              "crypto_flatten", "crypto_ledger", "engine.cryptotrade.coins", "engine.daytrade", "subprocess", "requests",
              "urllib", "http", "os")
    assert not [m for m in mods if m in banned or m.split(".")[0] in banned or m.endswith(".envkeys")], mods
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            f = n.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
            assert not any(w_ in name.lower() for w_ in ("submit", "cancel", "place", "replace_order", "close_position",
                                                         "make_broker", "environ", "getenv", "system", "popen")), name
            if isinstance(f, ast.Attribute) and f.attr == "append":      # a ledger append (a list append has a plain name)
                assert not (isinstance(f.value, ast.Name) and "ledger" in f.value.id.lower())
    src = SCRIPT.read_text(encoding="utf-8")
    for bad in ("submit_order", "paper=False", "TradingClient", "APCA", "environ", "getenv", ".env"):
        assert bad not in src, bad


def test_importing_the_script_loads_no_broker_adapter_and_no_key_reader():
    code = ("import sys; sys.path[:0] = ['scripts', '.']; import crypto_estimate; "
            "bad = [m for m in ('alpaca', 'engine.alpaca_adapter', 'engine.broker', 'engine.envkeys', 'crypto_order', "
            "'crypto_flatten', 'crypto_ledger', 'engine.cryptotrade.coins') if m in sys.modules]; print(bad); "
            "sys.exit(1 if bad else 0)")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_the_script_has_no_env_parameter_and_reads_no_key(w):
    import inspect
    assert "env" not in inspect.signature(est.main).parameters
