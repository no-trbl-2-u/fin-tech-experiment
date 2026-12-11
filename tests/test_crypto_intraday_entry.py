"""Spec 36, chunk 36.1 (A1): the I-0002 entry fixes its rule, versions, floors, costs, bias and pass mark
before any bar is fetched, and its "Result" section holds no result yet. Reads two documents only: no
network, no data file."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENTRY = ROOT / "docs" / "experiments" / "intraday-crypto-test-2026-12-11.md"
README = ROOT / "docs" / "experiments" / "README.md"

HEADINGS = (
    "Hypothesis", "The rule in plain words", "The grid", "The universe, and its bias", "Floors", "Data",
    "Fills and costs", "Sizing and limits", "Benchmark", "Pass/fail numbers", "Reported beside the gate",
    "Owner questions this entry depends on", "Known biases", "Isolation", "Result",
)
VERSIONS = ("CORB-060-1R", "CORB-060-2R", "CORB-120-1R", "CORB-120-2R", "CORB-240-1R", "CORB-240-2R")


def _text():
    return ENTRY.read_text()


def _section(name):
    m = re.search(r"^## " + re.escape(name) + r".*?\n(.*?)(?=^## |\Z)", _text(), re.S | re.M)
    assert m, name
    return m.group(1)


def test_entry_has_every_heading():
    for h in HEADINGS:
        assert re.search(r"^#+ " + re.escape(h), _text(), re.M), h


def test_result_is_written_once_after_the_one_run_and_says_it_fails():
    # Empty until 36.10; the one real run of 2026-12-11 wrote it once (A12).
    body = _section("Result")
    assert "**The experiment fails.**" in body
    assert "results/intraday/report-I-0002.json" in body
    for v in VERSIONS:
        assert body.count(f"| {v} |") == 1, v


def test_names_all_six_versions_and_the_grid_numbers():
    t = _text()
    for v in VERSIONS:
        assert v in t, v
    assert "L = 60, 120 or 240" in t and "T = 1 or 2" in t
    assert "6 attempts" in t and 'run: "I-0002"' in t


def test_floors_are_fixed():
    f = _section("Floors")
    assert "30 full prior UTC days" in f
    assert "the 5 with the largest median daily dollar volume" in f and "Top 5 by volume each day" in f
    assert "The $250,000 floor is not run." in f
    assert "95%" in f and "8,640" in f
    assert "under 3" in f


def test_costs_at_1x_2x_4x():
    c = _section("Fills and costs")
    assert "`fee_taker_bps` 25" in c and "`half_spread_bps` 5" in c and "`slippage_bps` 5" in c
    assert "70 bps a round trip" in c and "$3.50" in c
    assert "2x doubles the spread and the slippage and leaves the fee alone" in c
    assert "4x run" in c and "not gated" in c


def test_sizing_defaults():
    s = _section("Sizing and limits")
    for w in ("$2,000", "0.5%", "25%", "8 decimals", "$10", "3%", "00:00 UTC", "15%", "22%",
              "`crypto_exempt_symbols` emptied", "max_trades_per_day: null"):
        assert w in s, w


def test_yardstick_and_pass_mark():
    p = _section("Pass/fail numbers")
    assert "engine.grid.verdict" in p and "0.75 x SPY's" in p
    assert "at 1x costs and at 2x costs" in p
    assert "Deflated Sharpe Ratio is at least 0.95" in p
    assert "N the number of lines on the intraday attempt list" in p and "(12:" in p
    assert "not known is never a pass" in p
    assert "BTC/USD held" in _section("Benchmark")


def test_survivorship_statement_is_present_and_fixed():
    t = _text()
    m = re.search(r"^> (Survivorship: .*)$", t, re.M)
    assert m
    s = m.group(1)
    for w in ("never listed", "delisted", "too high", "confidence 60", "survived to be listed", "reused or renamed"):
        assert w in s, w
    assert "BTC/USD and ETH/USD only" in _section("The universe, and its bias")


def test_holdout_line():
    d = _section("Data")
    assert "2024-12-03 to 2026-12-02 stays sealed" in d
    assert "23:59:59 UTC on 2024-12-02" in d
    # no date after the end is named as an input
    for y in re.findall(r"\b(20\d\d)-(\d\d)-(\d\d)\b", d):
        ymd = "-".join(y)
        assert ymd <= "2024-12-02" or ymd in ("2024-12-03", "2026-12-02"), ymd


def test_registered_in_readme():
    r = README.read_text()
    assert "I-0002 (intraday-crypto-test-2026-12-11)" in r
    assert ENTRY.name == "intraday-crypto-test-2026-12-11.md"
