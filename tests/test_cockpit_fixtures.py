"""Spec 41, chunk 41.1, A1: the cockpit's fixtures hold one of each upstream shape, and none holds a secret.

The scan refuses a key-shaped string (an Alpaca key id, a long base64 or hex secret) and an account-number-shaped
string (a long digit run, an Alpaca account number) anywhere in cockpit/test/fixtures/, ledger hashes aside (a ledger
line's `hash` and `prev_hash` are 64 hex characters by design). It is shown red on a planted bad fixture.
"""
import json
import re
import shutil
from pathlib import Path

import pytest

from engine import ledger as ledger_mod

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "cockpit" / "test" / "fixtures"
FILES = {
    "account": "account.json", "positions": "positions.json", "orders": "orders.json", "orders_open": "orders-open.json",
    "fees": "fees.json", "bars_stock": "bars-stock.json", "bars_crypto": "bars-crypto.json", "history": "account-history.json",
    "clock": "clock.json", "etf": "ledger-etf.jsonl", "stock": "ledger-stock.jsonl", "crypto": "ledger-crypto.jsonl",
    "loop": "loop-decisions.jsonl", "real": "real-money.json",
}
SCANNED = (".json", ".jsonl", ".md", ".txt")
HASH_KEYS = ("hash", "prev_hash")

# key-shaped: an Alpaca key id (PK/AK/CK + 18 letters or digits), a secret or token of 32 or more base64/hex characters
# (hyphens excluded, so a 36-character UUID is not one), a name that says it holds a secret, a PEM block or a bearer value.
KEY_ID = re.compile(r"(?<![A-Za-z0-9])(?:PK|AK|CK)[A-Z0-9]{18}(?![A-Za-z0-9])")
LONG_TOKEN = re.compile(r"[A-Za-z0-9+/_=]{32,}")
SECRET_NAME = re.compile(r"secret|api[_-]?key|password|passwd|authorization|bearer|private[_-]?key|(access|auth|refresh|api|id)[_-]?token|^token$", re.I)
PEM = re.compile(r"-----BEGIN [A-Z ]*(PRIVATE KEY|CERTIFICATE)-----")
# account-number-shaped: nine or more digits in a row (not after a decimal point: 0.769861657 is a quantity), or an
# Alpaca paper account number (PA followed by 8 or more letters or digits)
LONG_DIGITS = re.compile(r"(?<![\d.])\d{9,}")
ALPACA_ACCOUNT = re.compile(r"(?<![A-Za-z0-9])PA[A-Z0-9]{8,}(?![A-Za-z0-9])")


UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
EPOCH_KEYS = ("timestamp",)       # a list of epoch seconds (portfolio history) is ten digits by design


def _values(node, key=None):
    """(key, text) for every string and number in a parsed JSON value; key is the nearest object key."""
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _values(v, k)
    elif isinstance(node, list):
        for v in node:
            yield from _values(v, key)
    elif isinstance(node, str):
        yield key, node
    elif isinstance(node, (int, float)) and not isinstance(node, bool):
        yield key, repr(node)


def _names(node):
    if isinstance(node, dict):
        for k, v in node.items():
            yield k
            yield from _names(v)
    elif isinstance(node, list):
        for v in node:
            yield from _names(v)


def problems_in_text(name, text):
    """What is wrong with one file's text, as a list of messages (empty when clean)."""
    out = []
    if PEM.search(text):
        out.append(f"{name}: a PEM block")
    docs = []
    try:
        if name.endswith(".jsonl"):
            docs = [json.loads(line) for line in text.splitlines() if line.strip()]
        elif name.endswith(".json"):
            docs = [json.loads(text)]
    except ValueError as e:
        return out + [f"{name}: not JSON ({e})"]
    pairs = [p for d in docs for p in _values(d)] if docs else [(None, text)]
    for key, s in pairs:
        if key in HASH_KEYS and re.fullmatch(r"[0-9a-f]{64}", s):
            continue                                    # a ledger line's own hashes
        s = UUID.sub("", s)                             # a UUID is 36 characters of hex and hyphens by design
        for label, rx in (("key id", KEY_ID), ("long secret-like token", LONG_TOKEN), ("long digit run", LONG_DIGITS),
                          ("account number", ALPACA_ACCOUNT)):
            if label == "long digit run" and key in EPOCH_KEYS:
                continue
            if not docs and label == "long secret-like token":      # prose: a file path is long and has no digit
                rx = re.compile(r"(?=[A-Za-z0-9+/_=]*\d)[A-Za-z0-9+/_=]{32,}")
            m = rx.search(s)
            if m:
                out.append(f"{name}: {label} {m.group(0)[:6]}... in {key}")
    for n in sorted({n for d in docs for n in _names(d)}):
        if SECRET_NAME.search(n):
            out.append(f"{name}: a field named {n}")
    return out


def scan_dir(folder):
    out = []
    for p in sorted(Path(folder).rglob("*")):
        if p.is_file() and p.suffix in SCANNED:
            out += problems_in_text(p.name, p.read_text(encoding="utf-8"))
    return out


def load(name):
    text = (FIX / FILES[name]).read_text(encoding="utf-8")
    if FILES[name].endswith(".jsonl"):
        return [json.loads(line) for line in text.splitlines()]
    return json.loads(text)


# ---- the fixtures are all there, in the shapes the upstream has -----------------------

def test_every_fixture_file_is_there_and_has_content():
    for name, f in FILES.items():
        assert (FIX / f).stat().st_size > 20, f
    assert (FIX / "README.md").exists()


def test_account_shape():
    a = load("account")
    for k in ("status", "currency", "cash", "equity", "last_equity", "portfolio_value", "buying_power", "long_market_value"):
        assert k in a, k
    assert a["status"] == "ACTIVE" and a["currency"] == "USD"
    assert all(isinstance(a[k], str) for k in ("cash", "equity", "last_equity"))     # the broker sends decimals as text


def test_positions_shape():
    ps = load("positions")
    assert {p["symbol"] for p in ps} == {"QQQ", "ETHUSD"}
    for p in ps:
        for k in ("qty", "avg_entry_price", "market_value", "cost_basis", "unrealized_pl", "current_price", "lastday_price", "side"):
            assert k in p, k


def test_orders_shape_has_each_track_and_a_bracket_with_nested_legs():
    os_ = load("orders")
    assert [o["created_at"] for o in os_] == sorted(o["created_at"] for o in os_)         # oldest first
    for o in os_:
        for k in ("id", "client_order_id", "symbol", "side", "status", "qty", "notional", "filled_qty", "filled_avg_price",
                  "filled_at", "order_class", "type", "legs", "limit_price", "stop_price", "created_at"):
            assert k in o, k
    coid = [o["client_order_id"] for o in os_]
    assert any(c.startswith("dt-") for c in coid) and any(c.startswith("cdt-") for c in coid)
    assert any(not c.startswith(("dt-", "cdt-")) for c in coid)                         # the daily loop's bare UUID
    brackets = [o for o in os_ if o["order_class"] == "bracket"]
    assert len(brackets) >= 1
    for b in brackets:
        assert b["client_order_id"].startswith("dt-")
        assert {leg["type"] for leg in b["legs"]} == {"limit", "stop"}
        assert not any(leg["client_order_id"].startswith(("dt-", "cdt-")) for leg in b["legs"])    # a leg has no prefix
        assert sum(leg["status"] == "filled" for leg in b["legs"]) == 1                  # one exit fired, the other cancelled
    stops = [o for o in os_ if o["client_order_id"].startswith("cdt-") and o["client_order_id"].endswith("-stop")]
    assert stops and all(o["client_order_id"][:-5] in coid for o in stops)               # the stop's id is <parent>-stop
    assert [o["id"] for o in load("orders_open")] == [o["id"] for o in os_ if o["status"] == "new"]


def test_fees_bars_history_clock_shapes():
    fees = load("fees")
    assert {f["activity_type"] for f in fees} == {"FEE", "CFEE"}
    assert all(f["net_amount"].startswith("-") for f in fees)
    for f in fees:
        for k in ("id", "date", "net_amount", "symbol", "description"):
            assert k in f, k
    sb, cb = load("bars_stock"), load("bars_crypto")
    for b in (sb, cb):
        assert "next_page_token" in b
        for rows in b["bars"].values():
            assert all(set(r) == {"t", "o", "h", "l", "c", "v", "n", "vw"} for r in rows)
    assert {"SPY", "QQQ"} <= set(sb["bars"]) and {"BTC/USD", "ETH/USD"} <= set(cb["bars"])
    h = load("history")
    assert len(h["timestamp"]) == len(h["equity"]) == len(h["profit_loss"]) == len(h["profit_loss_pct"])
    assert h["timeframe"] == "1D" and h["base_value"] == 100000.0
    assert set(load("clock")) == {"timestamp", "is_open", "next_open", "next_close"}


def test_real_money_rows_are_two_fake_accounts_with_a_fresh_and_a_stale_copy():
    """41.9: the rows of the D1 table real_money; account 0000 copied 2 hours before the fixtures' now, 1111 40 hours before."""
    from datetime import datetime
    rows = load("real")["rows"]
    now = datetime.fromisoformat("2026-12-12T23:30:00+00:00")
    cols = {"as_of_utc", "account_label", "last4", "total_value", "cash", "equity_value", "crypto_value", "positions"}
    assert all(set(r) == cols for r in rows)
    assert {r["last4"] for r in rows} == {"0000", "1111"}
    age = lambda r: (now - datetime.fromisoformat(r["as_of_utc"].replace("Z", "+00:00"))).total_seconds() / 3600
    newest = {k: min(age(r) for r in rows if r["last4"] == k) for k in ("0000", "1111")}
    assert newest == {"0000": 2.0, "1111": 40.0}
    assert len({(r["as_of_utc"], r["last4"]) for r in rows}) == len(rows)         # the table's primary key
    assert all(r["total_value"] == r["cash"] + r["equity_value"] + r["crypto_value"] for r in rows)
    assert all(set(p) == {"symbol", "quantity", "value"} for r in rows for p in r["positions"])


@pytest.mark.parametrize("track,broker,prefix", [("etf", "alpaca_paper", None), ("stock", "alpaca_paper_dt", "dt-"),
                                                 ("crypto", "alpaca_paper_cdt", "cdt-")])
def test_each_ledger_is_a_whole_hash_chain_of_its_track(track, broker, prefix, tmp_path):
    recs = load(track)
    assert [set(r) for r in recs] == [{"seq", "ts_utc", "kind", "payload", "prev_hash", "hash"}] * len(recs)
    assert [r["seq"] for r in recs] == list(range(1, len(recs) + 1))
    copy = tmp_path / "ledger.jsonl"                         # verified on a copy: the ledger class may write beside it
    shutil.copy(FIX / FILES[track], copy)
    ok, bad = ledger_mod.Ledger(str(copy)).verify()
    assert ok, f"{track} ledger fails at seq {bad}"
    for r in recs:
        p = r["payload"]
        if r["kind"] in ("order", "fill", "refusal") or (r["kind"] == "decision" and track != "etf"):
            assert p["broker"] == broker                  # the daily loop's decision records carry no broker
            if prefix and "client_order_id" in p:
                assert p["client_order_id"].startswith(prefix)
    kinds = {r["kind"] for r in recs}
    want = {"etf": {"decision", "order", "fill", "note", "reconcile"}, "stock": {"decision", "order", "fill", "refusal", "note"},
            "crypto": {"decision", "order", "fill", "note"}}[track]
    assert want <= kinds


def test_the_options_ledger_is_a_whole_hash_chain_of_the_pot_and_its_fills_are_the_brokers(tmp_path):
    """Spec 43's pot, in the shapes of plan 43 "Record shapes": the same history as orders-options.json (opts chunk)."""
    path = FIX / "ledger-options.jsonl"
    recs = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert [r["seq"] for r in recs] == list(range(1, len(recs) + 1))
    copy = tmp_path / "ledger.jsonl"
    shutil.copy(path, copy)
    ok, bad = ledger_mod.Ledger(str(copy)).verify()
    assert ok, f"options ledger fails at seq {bad}"
    assert all(r["payload"]["broker"] == "alpaca_paper_osp" for r in recs)
    assert all(r["payload"]["client_order_id"].startswith("osp-") for r in recs if r["kind"] in ("order", "fill"))
    parents = {o["client_order_id"]: o for o in json.loads((FIX / "orders-options.json").read_text(encoding="utf-8"))}
    assert all(o["order_class"] == "mleg" and len(o["legs"]) == 2 for o in parents.values())
    fills = [r["payload"] for r in recs if r["kind"] == "fill"]
    assert sorted(f["client_order_id"] for f in fills) == sorted(c for c, o in parents.items() if float(o["filled_qty"]) > 0)
    for f in fills:
        assert f["qty"] == float(parents[f["client_order_id"]]["filled_qty"])
    assert all(p["asset_class"] == "us_option" for p in json.loads((FIX / "positions-options.json").read_text(encoding="utf-8")))


def test_the_ledgers_fills_are_the_brokers_fills():
    """Each ledger fill is a filled broker order (or a bracket leg) with the same quantity and price."""
    flat = {}
    for o in load("orders"):
        flat[o["id"]] = o
        for leg in o["legs"] or []:
            flat[leg["id"]] = leg
    fills = [r["payload"] for t in ("etf", "stock", "crypto") for r in load(t) if r["kind"] == "fill"]
    assert len(fills) == 9        # two ETF, four stock (two buys, two bracket exits), three crypto
    for f in fills:
        o = flat[f["order_id"]]
        assert o["status"] == "filled", f["order_id"]
        assert float(o["filled_qty"]) == pytest.approx(f["qty"]) and float(o["filled_avg_price"]) == pytest.approx(f["price"])
        assert o["side"] == f["side"] and o["symbol"] == f["symbol"]


def test_the_account_adds_up():
    """The account's equity less the $100,000 base is the three pots' P&L (README), to the cent."""
    a = load("account")
    assert round(float(a["equity"]) - 100000, 2) == -2.93
    assert round(float(a["cash"]) + sum(float(p["market_value"]) for p in load("positions")), 2) == float(a["equity"])
    h = load("history")
    assert h["equity"][-1] == float(a["equity"]) and h["equity"][-2] == float(a["last_equity"])


def test_the_pots_replay_to_the_readme_numbers():
    from datetime import datetime, timezone
    from decimal import Decimal
    from engine import slice as eslice
    from engine.cryptotrade import config as cdc, pot as cdpot
    from engine.daytrade import config as dtc, pot as dtpot
    now = datetime(2026, 12, 12, 23, 30, tzinfo=timezone.utc)
    sl = eslice.slice_state(load("etf"), {"QQQ": 1.28125}, {"QQQ": 640.0})
    assert (sl["cash"], round(sl["equity"], 2)) == (1179.0, 1999.0)
    st = dtpot.compute(load("stock"), dtc.load(), now, {})
    assert (round(st.cash, 2), round(st.equity, 2), st.positions) == (2009.52, 2009.52, ())
    cr = cdpot.compute(load("crypto"), cdc.load(), now, {"ETH/USD": Decimal("1456")})
    assert (round(cr.cash, 2), round(cr.equity, 2)) == (Decimal("1262.37"), Decimal("1988.55"))


# ---- no key, secret or account number --------------------------------------------------

def test_no_fixture_holds_a_key_or_an_account_number():
    assert scan_dir(FIX) == []


def test_the_scan_sees_ledger_hashes_only_as_hashes():
    line = json.loads((FIX / "ledger-etf.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert re.fullmatch(r"[0-9a-f]{64}", line["hash"])
    assert problems_in_text("x.jsonl", json.dumps(line)) == []                         # a hash field passes
    moved = {"kind": "note", "payload": {"msg": line["hash"]}}                         # the same string elsewhere does not
    assert problems_in_text("x.jsonl", json.dumps(moved)) != []


BAD = {
    "alpaca key id": ('{"key": "PKABCDEFGHIJ0123456X"}', "key id"),
    "alpaca key id (AK)": ('{"x": "AKABCDEFGHIJ0123456X"}', "key id"),
    "base64 secret": ('{"x": "wJalrXUtnFEMI/K7MDENG/bPxRfiCYzEXAMPLEKEY12"}', "long secret-like token"),
    "hex secret": ('{"x": "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"}', "long secret-like token"),
    "digit run": ('{"account": "123456789012"}', "long digit run"),
    "account number": ('{"account_number": "PA3ABCDEF12"}', "account number"),
    "secret field": ('{"api_key": "x"}', "a field named api_key"),
    "authorization": ('{"Authorization": "x"}', "a field named Authorization"),
    "pem": ('{"x": "-----BEGIN PRIVATE KEY-----"}', "a PEM block"),
    "in a ledger line": ('{"seq":1,"kind":"note","payload":{"msg":"key PKABCDEFGHIJ0123456X"},"prev_hash":"' + "0" * 64 + '","hash":"' + "1" * 64 + '"}', "key id"),
}


@pytest.mark.parametrize("label", sorted(BAD))
def test_the_scan_goes_red_on_a_planted_bad_fixture(label, tmp_path):
    """Plant a bad file beside the good ones in a temp copy of the fixtures: the scan must name it."""
    body, want = BAD[label]
    folder = tmp_path / "fixtures"
    shutil.copytree(FIX, folder)
    assert scan_dir(folder) == []
    (folder / "planted.json").write_text(body, encoding="utf-8") if not label.startswith("in a ledger") else (folder / "planted.jsonl").write_text(body + "\n", encoding="utf-8")
    found = scan_dir(folder)
    assert found and any(want in m for m in found), found
    assert all(m.startswith("planted.") for m in found)


def test_a_quantity_and_a_uuid_are_not_mistaken_for_secrets():
    ok = '{"qty": "0.769861657", "id": "5a000000-0000-4000-8000-000000000001", "client_order_id": "dt-2026-12-11-1-51000000-0000-4000-8000-000000000001"}'
    assert problems_in_text("x.json", ok) == []
