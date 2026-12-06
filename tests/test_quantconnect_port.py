"""The QuantConnect ports (plan spec 06, chunk 06.2, partial A2; ADR-0026, ADR-0041, ADR-0039).

The ports cannot run here (they import QuantConnect's AlgorithmImports). These tests read them as text and
as a Python syntax tree: no holdout date anywhere, the window inside tuning, the costs equal to
config/costs.yaml, the cash equal to our comparison run's, and our saved result for the same window.
Contract: docs/specs/quantconnect-crosscheck.md.
"""
import ast
import json
import re
from datetime import date
from pathlib import Path

import pytest
import yaml

from engine import holdout

ROOT = Path(__file__).resolve().parent.parent
PORTS = sorted((ROOT / "quantconnect").glob("*.py"))
BUYHOLD = ROOT / "quantconnect" / "spy_buyhold.py"
OUR_RESULT = ROOT / "results" / "0023-qc-spy-buyhold.json"
WINDOW = (date(2016, 1, 4), date(2024, 11, 29))


def _tree(path):
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def _constants(path):
    out = {}
    for node in _tree(path).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                out[node.targets[0].id] = ast.literal_eval(node.value)
            except ValueError:
                pass
    return out


def _call_dates(path, names):
    """Every date given to a call named in `names` as three integer literals."""
    hits = []
    for node in ast.walk(_tree(path)):
        if isinstance(node, ast.Call):
            f = node.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", None)
            if name in names:
                assert len(node.args) == 3 and all(isinstance(a, ast.Constant) for a in node.args), \
                    f"{path.name}: {name} must take three integer literals"
                hits.append(date(*(a.value for a in node.args)))
    return hits


def test_there_is_a_port():
    assert BUYHOLD in PORTS


# --- the holdout is never in a port ---------------------------------------------------------------------

@pytest.mark.parametrize("path", PORTS, ids=lambda p: p.name)
def test_no_holdout_date_anywhere_in_a_port(path):
    text = path.read_text(encoding="utf-8")
    for y, m, d in re.findall(r"(20\d\d)[-/. ,]+(\d{1,2})[-/. ,]+(\d{1,2})", text):
        try:
            day = date(int(y), int(m), int(d))
        except ValueError:
            continue
        assert not holdout.in_holdout(day) and day <= holdout.TUNING_END, f"{path.name}: {day}"
    # The holdout years are not in the file at all, not even in a comment.
    assert not re.search(r"\b202[5-6]\b", text), f"{path.name} names a holdout year"
    assert not re.search(r"\b2024[-/. ,]+12\b", text), f"{path.name} names December 2024"


@pytest.mark.parametrize("path", PORTS, ids=lambda p: p.name)
def test_a_port_window_ends_before_the_holdout(path):
    starts = _call_dates(path, {"set_start_date", "SetStartDate"})
    ends = _call_dates(path, {"set_end_date", "SetEndDate"})
    assert len(starts) == 1 and len(ends) == 1, "one start date and one end date"
    assert starts[0] < ends[0] <= holdout.TUNING_END


@pytest.mark.parametrize("path", PORTS, ids=lambda p: p.name)
def test_a_port_is_paper_only_and_self_contained(path):
    text = path.read_text(encoding="utf-8")
    tree = _tree(path)
    imports = [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))]
    assert [getattr(n, "module", None) for n in imports] == ["AlgorithmImports"]      # one file, nothing of ours
    for word in ("set_brokerage_model", "SetBrokerageModel", "live_mode", "LiveMode", "api_key", "token"):
        assert word not in text


# --- SPY buy-and-hold: window, cash and costs ------------------------------------------------------------

def test_buyhold_window_is_the_specs():
    assert _call_dates(BUYHOLD, {"set_start_date", "SetStartDate"}) == [WINDOW[0]]
    assert _call_dates(BUYHOLD, {"set_end_date", "SetEndDate"}) == [WINDOW[1]]


def test_buyhold_costs_equal_costs_yaml():
    costs = yaml.safe_load((ROOT / "config" / "costs.yaml").read_text(encoding="utf-8"))
    c = _constants(BUYHOLD)
    assert c["HALF_SPREAD_BPS"] == costs["half_spread_bps"]
    assert c["SLIPPAGE_BPS"] == costs["slippage_bps"]
    assert c["COMMISSION_USD"] == costs["commission_usd"]
    text = BUYHOLD.read_text(encoding="utf-8")
    # the constants are what the models are built from (QuantConnect's default slippage is zero)
    assert "ConstantFeeModel(COMMISSION_USD)" in text
    assert "ConstantSlippageModel((HALF_SPREAD_BPS + SLIPPAGE_BPS) / 10000.0)" in text
    # the models are set before SPY is added, so they apply to it
    assert text.index("add_security_initializer(") < text.index("add_equity(")


def test_buyhold_fills_at_the_next_open_on_adjusted_daily_bars():
    text = BUYHOLD.read_text(encoding="utf-8")
    assert "Resolution.DAILY" in text and "DataNormalizationMode.ADJUSTED" in text
    assert "market_on_open_order(" in text


def test_buyhold_header_tells_the_owner_what_to_hand_back():
    head = BUYHOLD.read_text(encoding="utf-8").split("# region imports")[0]
    assert "Compounding Annual Return" in head and "Drawdown" in head and "paste" in head.lower()


# --- our result for the same window, cash and costs ------------------------------------------------------

def test_our_result_matches_the_port():
    r = json.loads(OUR_RESULT.read_text(encoding="utf-8"))
    costs = yaml.safe_load((ROOT / "config" / "costs.yaml").read_text(encoding="utf-8"))
    assert holdout.holdout_hits(r) == []
    assert (r["strategy"], r["symbol"], r["asset_class"]) == ("buyhold", "SPY", "us_equity")
    assert (r["start"], r["end"]) == (WINDOW[0].isoformat(), WINDOW[1].isoformat())
    assert r["capital"] == _constants(BUYHOLD)["STARTING_CASH"]
    for k in ("half_spread_bps", "slippage_bps", "commission_usd"):
        assert r["costs_used"][k] == costs[k]
    assert r["fills"] == 1 and r["refusals"] == 0
    m = r["metrics"]["strategy"]
    assert m["start"] == "2016-01-04" and m["end"] == "2024-11-29"
    assert 0 < m["cagr"] < 1 and 0 < m["max_drawdown"] < 1
