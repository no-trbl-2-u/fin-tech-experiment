"""Spec 29, chunk 29.3 (A4, A5): the intraday universe, drawn once from a fake asset list. No network, no keys."""
import copy
import hashlib
import json
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import intraday_universe as cli  # noqa: E402

from engine import holdout  # noqa: E402
from engine.intraday import universe  # noqa: E402
from engine.intraday.universe import UniverseError  # noqa: E402

DRAWN = date(2026, 12, 9)
ENTRY = ROOT / "docs" / "experiments" / "intraday-orb-test-2026-12-08.md"


def asset(symbol, exchange="NASDAQ", status="active", cls="us_equity"):
    return NS(symbol=symbol, exchange=NS(value=exchange), status=NS(value=status), asset_class=NS(value=cls))


def twelve():
    return [asset("AAPL"), asset("MSFT"), asset("IBM", "NYSE"),
            asset("OLDCO", "NYSE", "inactive"), asset("GONE", "AMEX", "inactive"),
            asset("SPY", "ARCA"), asset("BATSX", "BATS"), asset("OTCCO", "OTC"),
            asset("BRK.B", "NYSE"), asset("ABCDEF"),
            asset("BTC/USD", "CRYPTO", cls="crypto"), asset("AAPL")]


class Strict:
    """Serves only the read-only asset list; any other attribute raises, so any other call is caught."""
    def __init__(self, assets):
        self._assets, self.calls = assets, []

    def get_all_assets(self, request=None):
        self.calls.append(("get_all_assets", request))
        return list(self._assets)

    def __getattr__(self, name):
        raise AssertionError(f"the universe builder called {name}")


class Bars:
    """Serves bars for names in `served`; refuses the rest; records every request."""
    def __init__(self, served=(), refuse=()):
        self.requests, self.served, self.refuse = [], set(served), set(refuse)

    def get_stock_bars(self, req):
        self.requests.append(req)
        sym = req["symbol"]
        if sym in self.refuse:
            raise RuntimeError("secret detail that must not be repeated")
        return NS(data={sym: [NS(timestamp=None)] if sym in self.served else []})

    def __getattr__(self, name):
        raise AssertionError(f"the delisted check called {name}")


def rb(symbol, start, end, timeframe, feed, adjustment, limit=None):
    return {"symbol": symbol, "start": start, "end": end, "timeframe": timeframe, "feed": feed,
            "adjustment": adjustment, "limit": limit}


def test_filter_counts_on_twelve_assets():
    u = universe.build_universe(twelve(), DRAWN)
    assert u["counts"] == {"listed": 12, "dropped": {"asset_class": 1, "exchange": 3, "plain_ticker": 2,
                                                     "duplicate": 1}, "kept": 5, "kept_active": 3,
                          "kept_inactive": 2}
    assert u["symbols"] == ["AAPL", "GONE", "IBM", "MSFT", "OLDCO"]


def test_each_dropped_asset_is_counted_once_so_the_counts_add_up():
    c = universe.build_universe(twelve(), DRAWN)["counts"]
    assert c["listed"] == sum(c["dropped"].values()) + c["kept"]


def test_the_file_states_the_rule_the_date_the_bias_and_a_hash():
    u = universe.build_universe(twelve(), DRAWN)
    assert u["date_drawn"] == "2026-12-09"
    assert u["rule"]["asset_class"] == "us_equity" and u["rule"]["exchanges"] == ["AMEX", "NASDAQ", "NYSE"]
    assert u["rule"]["status"] == "active and inactive" and u["decision"] == "D117"
    assert u["bias"] == universe.BIAS_STATEMENT
    body = {k: v for k, v in u.items() if k != "sha256"}
    assert u["sha256"] == hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"))
                                          .encode("utf-8")).hexdigest()


def test_the_same_list_gives_the_same_bytes_and_the_order_of_the_list_does_not_matter():
    a = universe.build_universe(twelve(), DRAWN)
    b = universe.build_universe(list(reversed(twelve())), DRAWN)
    assert a == b


def test_an_empty_or_unreadable_list_is_refused():
    with pytest.raises(UniverseError):
        universe.build_universe([], DRAWN)
    with pytest.raises(UniverseError):
        universe.build_universe([NS(symbol="AAPL")], DRAWN)


def test_the_asset_call_is_the_only_call_and_asks_for_us_equities_in_any_status():
    client = Strict(twelve())
    got = universe.fetch_assets(client, request_builder=lambda: "REQ")
    assert len(got) == 12 and client.calls == [("get_all_assets", "REQ")]
    with pytest.raises(AssertionError):
        client.place_order()


def test_the_module_names_no_order_path():
    src = (ROOT / "engine" / "intraday" / "universe.py").read_text(encoding="utf-8")
    for bad in ("alpaca_adapter", "ledger_branch", "submit_order", "cancel", "place_"):
        assert bad not in src


def test_five_delisted_names_are_named_and_checked_for_listing_and_bars():
    names = [d["symbol"] for d in universe.DELISTED]
    assert len(names) == 5 and len(set(names)) == 5
    assert all(2016 <= d["delisted_year"] <= 2024 for d in universe.DELISTED)
    listed = [asset(names[0], "NYSE", "inactive"), asset(names[1], "NASDAQ", "inactive"),
              asset(names[2], "ARCA", "inactive"), asset("AAPL")]
    bars = Bars(served=[names[0]], refuse=[names[3]])
    rec = universe.check_delisted(listed, bars, request_builder=rb)
    by = {r["symbol"]: r for r in rec["names"]}
    assert by[names[0]] == {**by[names[0]], "listed": True, "status": "inactive", "in_universe": True,
                            "bars_1day": True, "bars_5min": True}
    assert by[names[1]]["listed"] and by[names[1]]["bars_1day"] is False
    assert by[names[2]]["listed"] is True and by[names[2]]["in_universe"] is False      # ARCA is outside the rule
    assert by[names[3]]["listed"] is False and by[names[3]]["error_type"] == "RuntimeError"
    assert by[names[4]]["listed"] is False and by[names[4]]["bars_1day"] is False
    assert rec["listed_count"] == 3 and rec["bars_served_count"] == 1
    assert "secret detail" not in json.dumps(rec)
    for r in bars.requests:
        assert r["feed"] == "sip" and r["adjustment"] == "split" and r["end"] <= holdout.TUNING_END
        assert r["timeframe"] in ("1Day", "5Min") and r["limit"] == 1


def test_the_delisted_check_goes_into_the_file_and_the_hash_covers_it():
    u = universe.build_universe(twelve(), DRAWN)
    h0 = u["sha256"]
    u2 = universe.build_universe(twelve(), DRAWN, delisted=universe.check_delisted(twelve(), Bars(), request_builder=rb))
    assert u2["delisted_check"]["status"] == "run" and u["delisted_check"] == {"status": "not run"}
    assert u2["sha256"] != h0


def test_write_universe_refuses_a_second_draw_and_a_path_outside_the_folder(tmp_path):
    u = universe.build_universe(twelve(), DRAWN)
    p = universe.write_universe(u, root=tmp_path)
    assert p == tmp_path / "results" / "intraday" / "universe-2026-12-09.json"
    assert universe.verify_file(p)["sha256"] == u["sha256"]
    with pytest.raises(UniverseError, match="already"):
        universe.write_universe(u, root=tmp_path)
    later = universe.build_universe(twelve(), date(2026, 12, 10))
    with pytest.raises(UniverseError, match="already"):            # drawn once: a second date is refused too
        universe.write_universe(later, root=tmp_path)
    with pytest.raises(UniverseError):
        universe.write_universe(later, root=tmp_path, out_dir=tmp_path / "elsewhere")


def test_verify_file_fails_closed_on_a_changed_byte(tmp_path):
    p = universe.write_universe(universe.build_universe(twelve(), DRAWN), root=tmp_path)
    d = json.loads(p.read_text(encoding="utf-8"))
    d["symbols"].append("EVIL")
    p.write_text(json.dumps(d), encoding="utf-8")
    with pytest.raises(UniverseError, match="hash"):
        universe.verify_file(p)


def test_the_written_file_passes_the_holdout_check(tmp_path):
    u = universe.build_universe(twelve(), DRAWN,
                                delisted=universe.check_delisted(twelve(), Bars(), request_builder=rb))
    assert holdout.holdout_hits(u) == []


def test_the_bias_is_in_the_experiment_entry_in_the_same_words():
    assert universe.BIAS_STATEMENT in ENTRY.read_text(encoding="utf-8")
    assert "too high" in universe.BIAS_STATEMENT


def test_cli_draws_once_and_writes_the_file(tmp_path, capsys):
    client = Strict(twelve())
    assert cli.main([], asset_client=client, root=tmp_path, today=DRAWN, assets_request_builder=lambda: None) == 0
    out = tmp_path / "results" / "intraday" / "universe-2026-12-09.json"
    assert json.loads(out.read_text(encoding="utf-8"))["counts"]["kept"] == 5
    assert "kept 5" in capsys.readouterr().out
    assert cli.main([], asset_client=Strict(twelve()), root=tmp_path, today=date(2026, 12, 10),
                    assets_request_builder=lambda: None) == 2


def test_cli_can_run_the_delisted_check_and_records_it(tmp_path):
    names = [d["symbol"] for d in universe.DELISTED]
    client = Strict(twelve() + [asset(names[0], "NYSE", "inactive")])
    bars = Bars(served=[names[0]])
    assert cli.main(["--check-delisted"], asset_client=client, bars_client=bars, request_builder=rb,
                    root=tmp_path, today=DRAWN, assets_request_builder=lambda: None) == 0
    d = json.loads((tmp_path / "results" / "intraday" / "universe-2026-12-09.json").read_text(encoding="utf-8"))
    assert d["delisted_check"]["listed_count"] == 1 and d["delisted_check"]["bars_served_count"] == 1


# ---- hd-data: a reused ticker is order-free (A?hd-dup), refusals come before any key (A?hd-refuse) ------

def _with_reused():
    base = twelve()                                   # AAPL active appears twice already; make the twin inactive
    base[-1] = asset("AAPL", "NYSE", "inactive")
    return base


def test_a_reused_ticker_gives_the_same_universe_in_every_order():
    import random
    base = _with_reused()
    first = universe.build_universe(base, DRAWN)
    rng = random.Random(7)
    for _ in range(30):
        shuffled = base[:]
        rng.shuffle(shuffled)
        assert universe.build_universe(shuffled, DRAWN) == first
    assert universe.build_universe(list(reversed(base)), DRAWN)["sha256"] == first["sha256"]


def test_the_kept_row_of_a_reused_ticker_is_the_active_one_and_the_rule_says_so():
    base = _with_reused()
    for order in (base, list(reversed(base))):
        u = universe.build_universe(order, DRAWN)
        assert u["counts"]["dropped"]["duplicate"] == 1 and u["counts"]["kept"] == 5
        assert u["counts"]["kept_active"] == 3 and u["counts"]["kept_inactive"] == 2
    assert "active" in u["rule"]["duplicate_rule"] and "inactive" in u["rule"]["duplicate_rule"]
    assert "duplicate_rule" in json.dumps(u["rule"])


def test_a_reused_ticker_that_is_inactive_twice_stays_inactive():
    a = [asset("OLD", "NYSE", "inactive"), asset("OLD", "AMEX", "inactive"), asset("AAPL")]
    u = universe.build_universe(a, DRAWN)
    assert u["counts"]["kept_inactive"] == 1 and u["counts"]["dropped"]["duplicate"] == 1


def test_a_symbol_with_a_trailing_newline_is_not_a_plain_ticker():
    u = universe.build_universe([asset("AAPL"), asset("MSFT\n")], DRAWN)
    assert u["symbols"] == ["AAPL"] and u["counts"]["dropped"]["plain_ticker"] == 1


class NoKeys:
    """Everything a refusal must not touch: the .env reader, the key resolver and both client builders."""
    def __init__(self, monkeypatch):
        self.touched = []
        from engine import envkeys
        def boom(name):
            def f(*a, **k):
                self.touched.append(name)
                raise AssertionError(f"a refusal reached {name}")
            return f
        monkeypatch.setattr(envkeys, "with_env_file", boom("with_env_file"))
        monkeypatch.setattr(envkeys, "resolve", boom("resolve"))
        monkeypatch.setattr(universe, "_alpaca_trading_client", boom("trading client"))
        from engine.intraday import intake
        monkeypatch.setattr(intake, "_alpaca_client", boom("bars client"))


def _factory(touched):
    def f(env):
        touched.append("factory")
        raise AssertionError("the client factory was called")
    return f


def test_cli_second_draw_is_refused_before_a_key_is_read_or_a_client_built(tmp_path, monkeypatch, capsys):
    universe.write_universe(universe.build_universe(twelve(), DRAWN), root=tmp_path)
    guard, touched = NoKeys(monkeypatch), []
    (tmp_path / ".env").write_text("APCA_API_KEY_ID=x\nAPCA_API_SECRET_KEY=y\n")
    code = cli.main(["--check-delisted"], root=tmp_path, today=date(2026, 12, 10),
                    client_factory=_factory(touched), bars_factory=_factory(touched))
    assert code == 2 and touched == [] and guard.touched == []
    assert "drawn once" in capsys.readouterr().err


@pytest.mark.parametrize("sub", ["elsewhere", "data/intraday", "..", "results/intraday/../raw"])
def test_cli_out_outside_results_intraday_is_refused_before_a_key_is_read_or_a_client_built(
        tmp_path, monkeypatch, capsys, sub):
    guard, touched = NoKeys(monkeypatch), []
    code = cli.main(["--out", str(tmp_path / sub)], root=tmp_path, today=DRAWN,
                    client_factory=_factory(touched), bars_factory=_factory(touched))
    assert code == 2 and touched == [] and guard.touched == []
    assert "results" in capsys.readouterr().err
    assert not (tmp_path / "results").exists()


def test_cli_builds_the_clients_through_the_factories_once_the_checks_pass(tmp_path, monkeypatch):
    from engine import envkeys
    monkeypatch.setattr(envkeys, "with_env_file", lambda env, f: {"APCA_API_KEY_ID": "k", "APCA_API_SECRET_KEY": "s"})
    seen = []
    def fac(env):
        seen.append(env)
        return Strict(twelve())
    assert cli.main([], root=tmp_path, today=DRAWN, client_factory=fac,
                    assets_request_builder=lambda: None) == 0
    assert len(seen) == 1


def test_a_delisted_name_listed_twice_gives_the_same_check_and_hash_in_every_order():
    import random
    name = universe.DELISTED[0]["symbol"]
    base = [asset(name, "NYSE", "inactive"), asset(name, "OTC", "active"), asset(name, "NASDAQ", "inactive"),
            asset(name, "NYSE", "active", "crypto"), asset("AAPL")]
    orders = [base, list(reversed(base))]
    rng = random.Random(11)
    for _ in range(10):
        s = base[:]
        rng.shuffle(s)
        orders.append(s)
    seen = set()
    for order in orders:
        check = universe.check_delisted(order, Bars(), request_builder=rb)
        u = universe.build_universe(order, DRAWN, delisted=check)
        rec = {r["symbol"]: r for r in check["names"]}[name]
        seen.add((u["sha256"], rec["exchange"], rec["status"], rec["in_universe"]))
    assert len(seen) == 1
    # the entry agrees with the row build_universe keeps for that ticker (the active NASDAQ-listed rule row)
    kept = universe.build_universe([a for a in base if a.symbol == name], DRAWN)
    assert kept["counts"]["kept"] == 1
    _, exch, status, in_universe = seen.pop()
    assert (exch, status, in_universe) == ("NASDAQ", "inactive", True)
