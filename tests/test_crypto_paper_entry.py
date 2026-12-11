"""Spec 37, chunk 37.1 (A1): the CDT-0001 entry fixes the pot, limits, hours, exits, coins, costs and the stage 3
gate before any crypto paper order, and its "Result" section holds the dry and first sessions only. Reads the entry, the README and the session note."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENTRY = ROOT / "docs" / "experiments" / "crypto-paper-stage-2026-12-11.md"
README = ROOT / "docs" / "experiments" / "README.md"

HEADINGS = (
    "Hypothesis", "The pot", "Limits", "Session hours, and why", "Exits", "Coins", "Costs", "The stage 3 gate",
    "Yardstick", "Metric", "Gross-failure lines", "Data window", "Known biases", "Result",
)


def _text():
    return ENTRY.read_text()


def _section(name):
    m = re.search(r"^## " + re.escape(name) + r".*?\n(.*?)(?=^## |\Z)", _text(), re.S | re.M)
    assert m, name
    return m.group(1)


def test_entry_exists_with_every_heading():
    assert ENTRY.is_file()
    for h in HEADINGS:
        assert re.search(r"^#+ " + re.escape(h), _text(), re.M), h


def test_law_lines():
    t = _text()
    for s in ("spec `plan/37-", "ADR-0056 (Proposed", "ADR-0054", "ADR-0049 item 4", "stage 3"):
        assert s in t, s


def test_pot_names():
    p = _section("The pot")
    assert "$2,000" in p and "`cdt-`" in p and "`alpaca_paper_cdt`" in p and "`crypto-ledger`" in p


def test_limits_numbers():
    t = _section("Limits")
    assert "0.5%" in t and "50%" in t and "3%" in t and "00:00 UTC" in t and "none a day" in t


def test_hours_and_why():
    h = _section("Session hours, and why")
    for s in ("13:00", "21:00", "20:30", "23:55", "00:00 UTC", "46.4%", "weekends included"):
        assert s in h, s
    for c in ("BTC", "ETH", "XRP", "DOGE", "SOL", "LINK", "AVAX", "LTC"):
        assert c in h, c
    assert "2024-06-01 to 2024-12-02" in h


def test_exits_and_coins_and_costs():
    e = _section("Exits")
    assert "`gtc`" in e and "1%" in e and "0.25%" in e and "23:55" in e and "cancels the stop" in e
    c = _section("Coins")
    for s in ("DAI", "PYUSD", "TUSD", "USDC", "USDG", "USDT"):
        assert s in c, s
    k = _section("Costs")
    assert "0.25%" in k and "0.15%" in k and "config/costs.yaml" in k


def test_gate_and_yardstick():
    g = _section("The stage 3 gate")
    assert "1 month" in g and "30 paper fills" in g and "75%" in g and "tracking-error" in g
    assert "not an edge test" in g
    y = _section("Yardstick")
    assert "SPY" in y and "BTC held" in y


def test_gross_failure_and_biases():
    g = _section("Gross-failure lines")
    assert "past 00:00 UTC" in g and "resting stop" in g and "outside paper" in g and "ledger lacks" in g
    b = _section("Known biases")
    assert "Alpaca's venue only" in b and "46%" in b and "AI's" in b and "short month" in b


def test_result_holds_the_dry_and_first_sessions_and_nothing_later():
    # 2026-12-11: the dry session and the first live paper session ran (chunk 37.11); the schedule's arming and
    # the month's record are still to come.
    body = _section("Result")
    head, _, rest = body.partition("- Schedule:")
    assert "- Dry session:" in head and "- First session with paper orders:" in head
    assert "pending" not in head.lower()
    assert "docs/experiments/crypto-sessions/2026-12-11.md" in head
    assert (ROOT / "docs" / "experiments" / "crypto-sessions" / "2026-12-11.md").is_file()
    lines = [l for l in rest.splitlines() if l.strip().startswith("-") and ":" in l]
    assert lines and all("pending" in l for l in lines)


def test_registered_in_readme():
    r = README.read_text()
    assert "CDT-0001 (crypto-paper-stage-2026-12-11)" in r
    assert ENTRY.name == "crypto-paper-stage-2026-12-11.md"
