"""Spec 36, chunk 36.3 (A3): the crypto universe, drawn once from a fake asset list. No network, no keys."""
import ast
import copy
import json
import re
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.intraday import crypto_intake as intake  # noqa: E402
from engine.intraday import crypto_universe as cu  # noqa: E402
from engine.intraday import universe as stock_universe  # noqa: E402
from engine.intraday.crypto_universe import UniverseError  # noqa: E402

DRAWN = date(2026, 12, 11)


def asset(symbol, status="active", cls="crypto", exchange="CRYPTO"):
    return NS(symbol=symbol, exchange=NS(value=exchange), status=NS(value=status), asset_class=NS(value=cls))


def assets():
    return [asset("BTC/USD"), asset("ETH/USD"), asset("SOL/USD"), asset("OLD/USD", "inactive"),
            asset("GONE/USD", "inactive"), asset("USDT/USD"), asset("USDC/USD"), asset("DAI/USD", "inactive"),
            asset("TUSD/USD"), asset("PYUSD/USD"), asset("USDG/USD"), asset("BTC/USDT"), asset("ETH/BTC"),
            asset("BTCUSD"), asset("AAPL", exchange="NASDAQ", cls="us_equity"), asset("BTC/USD", "inactive")]


class Strict:
    """Serves only the read-only asset list; any other attribute raises, so any other call is caught."""
    def __init__(self, items):
        self._assets, self.calls = items, []

    def get_all_assets(self, request=None):
        self.calls.append(request)
        return list(self._assets)

    def __getattr__(self, name):
        raise AssertionError(f"the universe builder called {name}")


class Bars:
    """Serves bars for coins in `served`; refuses `refuse`; records every request."""
    def __init__(self, served=(), refuse=()):
        self.requests, self.served, self.refuse = [], set(served), set(refuse)

    def get_crypto_bars(self, req):
        self.requests.append(req)
        if req["symbol"] in self.refuse:
            raise RuntimeError("secret detail that must not be repeated")
        return NS(data={req["symbol"]: [NS(timestamp=None)] if req["symbol"] in self.served else []})


def rb(symbol, start, end, timeframe="5Min", limit=None):
    return {"symbol": symbol, "start": start, "end": end, "timeframe": timeframe, "limit": limit}


def test_the_rule_keeps_coin_slash_usd_and_counts_each_drop_once():
    u = cu.build_universe(assets(), DRAWN)
    assert u["symbols"] == ["BTC/USD", "ETH/USD", "GONE/USD", "OLD/USD", "SOL/USD"]
    assert u["inactive_symbols"] == ["GONE/USD", "OLD/USD"]
    c = u["counts"]
    assert c["listed"] == 16 and c["kept"] == 5 and c["kept_active"] == 3 and c["kept_inactive"] == 2
    assert c["dropped"] == {"asset_class": 1, "not_coin_usd": 3, "stablecoin": 6, "duplicate": 1}
    assert sum(c["dropped"].values()) + c["kept"] == c["listed"]
    assert u["date_drawn"] == "2026-12-11" and u["bias"] == cu.BIAS_STATEMENT and u["rule"]["status"] == "active and inactive"


def test_every_stablecoin_is_dropped_and_counted_by_name():
    u = cu.build_universe(assets(), DRAWN)
    assert u["counts"]["stablecoins_dropped"] == {"DAI": 1, "PYUSD": 1, "TUSD": 1, "USDC": 1, "USDG": 1, "USDT": 1}
    assert not [s for s in u["symbols"] if s.split("/")[0] in cu.STABLECOINS]
    assert cu.STABLECOINS == ("DAI", "PYUSD", "TUSD", "USDC", "USDG", "USDT")


def test_a_pair_quoted_in_another_coin_is_out():
    u = cu.build_universe([asset("BTC/USD"), asset("BTC/USDT"), asset("ETH/BTC"), asset("SOL/USDC")], DRAWN)
    assert u["symbols"] == ["BTC/USD"] and u["counts"]["dropped"]["not_coin_usd"] == 3


def test_a_symbol_listed_twice_keeps_the_active_row_whatever_the_order():
    a = [asset("BTC/USD", "inactive"), asset("BTC/USD", "active"), asset("ETH/USD")]
    u1, u2 = cu.build_universe(a, DRAWN), cu.build_universe(list(reversed(a)), DRAWN)
    assert u1 == u2 and u1["inactive_symbols"] == [] and u1["counts"]["dropped"]["duplicate"] == 1


def test_the_order_of_the_list_changes_nothing_and_the_record_is_deterministic():
    a = assets()
    assert cu.build_universe(a, DRAWN) == cu.build_universe(list(reversed(a)), DRAWN)


def test_an_empty_or_unreadable_list_is_refused():
    with pytest.raises(UniverseError):
        cu.build_universe([], DRAWN)
    with pytest.raises(UniverseError):
        cu.build_universe([NS(symbol="BTC/USD")], DRAWN)


def test_only_the_read_only_asset_list_is_called_on_the_account_client():
    c = Strict(assets())
    got = cu.fetch_assets(c, request_builder=lambda: "REQ")
    assert c.calls == ["REQ"] and len(got) == len(assets())


def test_the_real_asset_request_asks_for_crypto_with_no_status():
    import importlib.util
    if importlib.util.find_spec("alpaca") is None:
        pytest.skip("alpaca-py is not installed")
    try:
        req = cu._alpaca_assets_request()
        assert req.asset_class.value == "crypto" and req.status is None
    finally:
        for m in [m for m in sys.modules if m == "alpaca" or m.startswith("alpaca.")]:
            del sys.modules[m]


# ---- drawn once, frozen, hashed ----------------------------------------------------------------------------

def test_the_file_is_written_under_results_intraday_and_read_back(tmp_path):
    u = cu.build_universe(assets(), DRAWN)
    p = cu.write_universe(u, root=tmp_path)
    assert p == tmp_path / "results" / "intraday" / "universe-crypto-2026-12-11.json"
    assert cu.verify_file(p) == u
    assert [f.relative_to(tmp_path).as_posix() for f in tmp_path.rglob("*") if f.is_file()] == \
        ["results/intraday/universe-crypto-2026-12-11.json"]


def test_a_second_draw_of_any_date_is_refused_and_the_file_is_untouched(tmp_path):
    cu.write_universe(cu.build_universe(assets(), DRAWN), root=tmp_path)
    p = tmp_path / "results" / "intraday" / "universe-crypto-2026-12-11.json"
    before = p.read_bytes()
    for day in (DRAWN, date(2026, 12, 12)):
        with pytest.raises(UniverseError, match="drawn once"):
            cu.write_universe(cu.build_universe(assets()[:3], day), root=tmp_path)
        with pytest.raises(UniverseError, match="drawn once"):
            cu.check_draw(tmp_path)
    assert p.read_bytes() == before and len(list(p.parent.iterdir())) == 1


def test_the_stock_universe_file_does_not_block_the_crypto_draw_and_the_other_way_round(tmp_path):
    folder = tmp_path / "results" / "intraday"
    folder.mkdir(parents=True)
    (folder / "universe-2026-12-09.json").write_text("{}")
    assert cu.check_draw(tmp_path) == folder
    cu.write_universe(cu.build_universe(assets(), DRAWN), root=tmp_path)
    assert (folder / "universe-2026-12-09.json").read_text() == "{}"


def test_a_folder_other_than_results_intraday_is_refused(tmp_path):
    with pytest.raises(UniverseError, match="results/intraday"):
        cu.check_draw(tmp_path, out_dir=tmp_path / "elsewhere")
    with pytest.raises(UniverseError, match="results/intraday"):
        cu.write_universe(cu.build_universe(assets(), DRAWN), root=tmp_path, out_dir=tmp_path / "log")
    assert cu.check_draw(tmp_path, out_dir=tmp_path / "results" / "intraday") == tmp_path / "results" / "intraday"


def test_a_changed_file_fails_its_hash(tmp_path):
    p = cu.write_universe(cu.build_universe(assets(), DRAWN), root=tmp_path)
    u = json.loads(p.read_text())
    u["symbols"] = u["symbols"] + ["XYZ/USD"]
    p.write_text(json.dumps(u))
    with pytest.raises(UniverseError, match="hash"):
        cu.verify_file(p)
    p.write_text("not json")
    with pytest.raises(UniverseError):
        cu.verify_file(p)


def test_the_hash_covers_every_other_field():
    u = cu.build_universe(assets(), DRAWN)
    body = {k: v for k, v in u.items() if k != "sha256"}
    assert u["sha256"] == stock_universe._hash(body)
    other = copy.deepcopy(body)
    other["date_drawn"] = "2026-12-12"
    assert stock_universe._hash(other) != u["sha256"]


# ---- the bias words ----------------------------------------------------------------------------------------

def _squash(text):
    return re.sub(r"\s+", " ", text.replace(">", " ")).strip()


def test_the_bias_statement_says_what_the_spec_says():
    s = cu.BIAS_STATEMENT
    for words in ("never listed", "delisted before it recorded them", "fell to near zero", "probably too high",
                  "direction: too high", "confidence 60", "first bar", "survived to be listed", "same direction",
                  "reused or renamed symbol", "two histories", "direction unknown"):
        assert words in s, words
    assert cu.build_universe(assets(), DRAWN)["bias"] == s


def test_the_bias_statement_is_word_for_word_in_the_experiment_entry():
    entries = sorted((ROOT / "docs" / "experiments").glob("intraday-crypto-test-*.md"))
    if not entries:
        pytest.skip("the I-0002 entry (chunk 36.1) is not in this checkout yet; this test reads it once it lands")
    assert _squash(cu.BIAS_STATEMENT) in _squash(entries[0].read_text(encoding="utf-8"))


# ---- the delisted check ------------------------------------------------------------------------------------

def test_the_delisted_check_asks_one_daily_and_one_five_minute_request_for_each_inactive_coin():
    bars = Bars(served={"OLD/USD"})
    d = cu.check_delisted(assets(), bars, request_builder=rb)
    asked = [(r["symbol"], r["timeframe"], r["limit"]) for r in bars.requests]
    assert sorted(asked) == [("GONE/USD", "1Day", 1), ("GONE/USD", "5Min", 1), ("OLD/USD", "1Day", 1),
                             ("OLD/USD", "5Min", 1)]
    assert all(r["start"] == intake.HISTORY_START and r["end"] == intake.CUTOFF for r in bars.requests)
    assert d["status"] == "run" and d["inactive_count"] == 2 and d["served_both"] == 1
    assert d["served_1day"] == 1 and d["served_5min"] == 1
    assert {n["symbol"]: (n["bars_1day"], n["bars_5min"]) for n in d["names"]} == {"OLD/USD": (True, True),
                                                                                  "GONE/USD": (False, False)}


def test_a_refused_request_is_recorded_by_type_only():
    d = cu.check_delisted(assets(), Bars(refuse={"OLD/USD"}), request_builder=rb)
    old = [n for n in d["names"] if n["symbol"] == "OLD/USD"][0]
    assert old["error_type"] == "RuntimeError" and old["bars_1day"] is False and "secret" not in json.dumps(d)


def test_the_check_is_stored_in_the_frozen_record_and_a_draw_without_it_says_not_run():
    d = cu.check_delisted(assets(), Bars(served={"OLD/USD"}), request_builder=rb)
    assert cu.build_universe(assets(), DRAWN, d)["delisted_check"] == d
    assert cu.build_universe(assets(), DRAWN)["delisted_check"] == {"status": "not run"}


# ---- static ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("rel", ["engine/intraday/crypto_universe.py", "engine/intraday/crypto_floors.py"])
def test_the_new_modules_import_no_order_path_and_name_no_sealed_path(rel):
    text = (ROOT / rel).read_text(encoding="utf-8")
    mods = set()
    for n in ast.walk(ast.parse(text)):
        if isinstance(n, ast.Import):
            mods |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            mods |= {n.module or ""} | {f"{n.module}.{a.name}" for a in n.names}
    for bad in ("engine.alpaca_adapter", "engine.ledger_branch", "engine.trials", "daily_paper_run"):
        assert not any(m == bad or m.startswith(bad + ".") for m in mods), bad
    for call in ("submit_order", "cancel_order", "MarketOrderRequest", "LimitOrderRequest"):
        assert call not in text
    code = [n.value for n in ast.walk(ast.parse(text)) if isinstance(n, ast.Constant) and isinstance(n.value, str)
            and len(n.value) < 60]
    assert not [s for s in code if "sealed" in s or "forward" in s]
