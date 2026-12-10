"""Plan 33, chunks 33.2 and 33.3: the sell-side regulatory fees on stock and ETF sells (A4 to A8).
Made-up numbers and made-up bars only; no network, no broker call."""
import copy
import math
import os
import re

import pytest

from engine.broker import BrokerError, SELL_FEE_KEYS, load_costs, scale_costs, validate_costs
from helpers import costs as base_costs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FEES = {"sec_fee_rate": 0.00002, "taf_per_share": 0.0002, "taf_max_per_trade_usd": 10.0}      # a test's own numbers


def with_fees(**kw):
    return base_costs(sell_fees={**FEES, **kw})


# ---- 33.2, A5: the validator and scale_costs -------------------------------------------------------------------------

def test_a5_a_file_with_no_sell_fees_is_valid():
    assert validate_costs(base_costs()) == base_costs()


def test_a5_the_section_is_valid_with_its_three_keys():
    assert SELL_FEE_KEYS == ("sec_fee_rate", "taf_per_share", "taf_max_per_trade_usd")
    assert validate_costs(with_fees())["sell_fees"] == FEES
    assert validate_costs(with_fees(sec_fee_rate=0, taf_per_share=0, taf_max_per_trade_usd=0))   # zeros are allowed


@pytest.mark.parametrize("bad", [
    -0.1, float("nan"), float("inf"), True, False, "0.1", None, [1]], ids=repr)
@pytest.mark.parametrize("key", SELL_FEE_KEYS)
def test_a5_a_negative_non_numeric_or_boolean_value_is_refused(key, bad):
    with pytest.raises(BrokerError, match=key):
        validate_costs(with_fees(**{key: bad}))


@pytest.mark.parametrize("section", [[], "fees", 3, None, True], ids=repr)
def test_a5_a_section_that_is_not_a_mapping_is_refused(section):
    with pytest.raises(BrokerError, match="sell_fees"):
        validate_costs(base_costs(sell_fees=section))


def test_a5_an_unknown_key_or_a_missing_key_is_refused():
    with pytest.raises(BrokerError, match="taf_per_shar"):
        validate_costs(base_costs(sell_fees={**FEES, "taf_per_shar": 1.0}))
    for k in SELL_FEE_KEYS:
        short = {x: v for x, v in FEES.items() if x != k}
        with pytest.raises(BrokerError, match=k):
            validate_costs(base_costs(sell_fees=short))


def test_a5_scale_costs_doubles_every_rate_and_the_cap_and_shares_nothing():
    c = with_fees()
    before = copy.deepcopy(c)
    out = scale_costs(c, 2)
    assert out["sell_fees"] == {"sec_fee_rate": 0.00004, "taf_per_share": 0.0004, "taf_max_per_trade_usd": 20.0}
    assert c == before                                       # the input is unchanged
    assert out["sell_fees"] is not c["sell_fees"]
    out["sell_fees"]["sec_fee_rate"] = 99.0
    assert c["sell_fees"]["sec_fee_rate"] == FEES["sec_fee_rate"]
    assert scale_costs(c, 0)["sell_fees"] == dict.fromkeys(SELL_FEE_KEYS, 0.0)
    assert "sell_fees" not in scale_costs(base_costs(), 2)


def test_a5_the_repos_own_costs_file_loads_and_holds_the_section():
    c = load_costs(os.path.join(ROOT, "config", "costs.yaml"))
    assert set(c["sell_fees"]) == set(SELL_FEE_KEYS)
    assert all(not isinstance(v, bool) and math.isfinite(v) and v >= 0 for v in c["sell_fees"].values())
    assert scale_costs(c, 2)["sell_fees"]["taf_max_per_trade_usd"] == 2 * c["sell_fees"]["taf_max_per_trade_usd"]


# ---- 33.2, A4: the facts row and the SOURCE comment, and no rate in engine/ ------------------------------------------

def _facts():
    with open(os.path.join(ROOT, "docs", "ACCOUNT-FACTS.md"), encoding="utf-8") as f:
        return f.read()


def test_a4_account_facts_has_a_row_for_the_sell_side_regulatory_fees():
    rows = [ln for ln in _facts().splitlines() if ln.startswith("| ") and "sell-side regulatory fees" in ln.lower()]
    assert len(rows) == 1
    row = rows[0]
    for word in ("SEC", "TAF", "Section 31", "per share", "trade value", "CAT"):
        assert word in row, word
    for url in ("https://docs.alpaca.markets/us/docs/regulatory-fees",
                "https://files.alpaca.markets/disclosures/library/BrokFeeSched.pdf",
                "https://www.sec.gov/rules-regulations/fee-rate-advisories/2026-2", "finra.org"):
        assert url in row, url
    assert re.search(r"\b2026-12-10\b", row) and re.search(r"\|\s*\d{2,3}\s*\|\s*$", row)     # the date read; a confidence


def test_a4_the_costs_file_names_the_row_in_a_source_comment():
    text = open(os.path.join(ROOT, "config", "costs.yaml"), encoding="utf-8").read()
    i = text.index("sell_fees:")
    block = text[text.rindex("\n\n", 0, i):]
    assert "SOURCE" in block and "docs/ACCOUNT-FACTS.md" in block and "sell-side regulatory fees" in block.lower()
    for k in SELL_FEE_KEYS:
        line = next(ln for ln in block.splitlines() if ln.strip().startswith(k + ":"))
        assert "SOURCE" in line or "SOURCE" in block.splitlines()[block.splitlines().index(line) + 1]


def test_a4_no_fee_rate_is_a_literal_in_engine():
    live = {v for v in load_costs(os.path.join(ROOT, "config", "costs.yaml"))["sell_fees"].values() if v}
    texts = {}
    for name in os.listdir(os.path.join(ROOT, "engine")):
        if name.endswith(".py"):
            texts[name] = open(os.path.join(ROOT, "engine", name), encoding="utf-8").read()
    for name, text in texts.items():
        code = "\n".join(ln.split("#")[0] for ln in text.splitlines())
        for v in live:
            for form in (repr(v), f"{v:.6f}".rstrip("0"), f"{v:g}"):
                assert not re.search(r"(?<![\w.])" + re.escape(form) + r"(?![\w.])", code), (name, form)
