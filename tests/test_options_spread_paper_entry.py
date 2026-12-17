"""Spec 43, chunk 43.1 (A1): the OSP-0001 entry fixes the pot, limits, times, orders, exits, floor, feed, the stage 3 gate,
the gross-failure lines and the known biases before any option paper order, and its "Result" is pending."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENTRY = ROOT / "docs" / "experiments" / "options-spread-paper-stage-2026-12-17.md"
README = ROOT / "docs" / "experiments" / "README.md"

HEADINGS = (
    "Hypothesis", "The pot", "Limits", "Session and guard times", "Orders", "Exits", "Underlyings and the floor",
    "Feed and marks", "The stage 3 gate", "Yardstick", "Metric", "Gross-failure lines", "Data window", "Known biases",
    "Result",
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


def test_law_and_status():
    t = _text()
    for s in ("OSP-0001", "spec `plan/43-", "ADR-0069 is Proposed", "stage 3", "No option paper order is sent before",
              "holdout stays sealed", "No attempt on any list"):
        assert s in t, s


def test_pot_names():
    p = _section("The pot")
    assert "$2,000" in p and "`osp-`" in p and "`alpaca_paper_osp`" in p and "`spread-ledger`" in p


def test_limits():
    lim = _section("Limits")
    for s in ("5%", "75%", "10%", "15%", "22%", "$100", "$1,500", "$200"):
        assert s in lim, s


def test_times():
    t = _section("Session and guard times")
    for s in ("10:00", "15:30", "10:15", "15:15"):
        assert s in t, s


def test_orders_exits_feed():
    assert "mleg" in _section("Orders") and "limit" in _section("Orders")
    assert "no resting order" in _section("Exits").lower() and "exit_by" in _section("Exits")
    assert "free option feed" in _section("Feed and marks")
    assert "$500 million" in _section("Underlyings and the floor")


def test_gate():
    g = _section("The stage 3 gate")
    assert "at least 1 month" in g and "at least 30 filled spread orders" in g and "75% of SPY's" in g
    assert "SPY" in _section("Yardstick")


def test_failure_lines_and_biases():
    assert "expiry day" in _section("Gross-failure lines")
    b = _section("Known biases")
    for s in ("free feed", "Alpaca's simulation", "No news is read"):
        assert s in b, s


def test_result_is_pending():
    body = _section("Result")
    lines = [l for l in body.splitlines() if l.strip().startswith("-")]
    assert lines and all("pending" in l for l in lines)


def test_registered_in_readme():
    r = README.read_text()
    assert "OSP-0001 (options-spread-paper-stage-2026-12-17)" in r
    assert ENTRY.name == "options-spread-paper-stage-2026-12-17.md"
