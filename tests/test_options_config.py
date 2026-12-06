"""config/options.yaml and its loader (plan 05.1)."""
import copy
import os

import pytest
import yaml

from engine.options import (FEE_KEYS, FILL_POINTS, VOL_PREMIUM_KINDS, OptionsError, load_options_config,
                            validate_options_config)
from helpers import ROOT

OPTIONS_PATH = os.path.join(ROOT, "config", "options.yaml")


def good():
    return copy.deepcopy(load_options_config(OPTIONS_PATH))


def test_repo_file_loads_with_the_adr_0040_values():
    d = load_options_config(OPTIONS_PATH)
    assert d["fill_point"] == "far"                       # ADR-0040 default
    assert d["half_spread"] == pytest.approx(0.063)       # half of 12.6%
    assert d["vol_window_days"] == 60                     # plan 05.6: fitted on Feb-Jun 2024 (experiment 0025)
    assert d["vol_premium_kind"] in VOL_PREMIUM_KINDS
    assert d["vol_premium"] == pytest.approx(0.01425)
    assert d["fees"]["commission_per_contract"] == 0      # no commission
    assert set(FEE_KEYS) <= set(d["fees"])


def test_every_value_in_the_file_is_marked_source_or_assumption():
    lines = open(OPTIONS_PATH, encoding="utf-8").read().splitlines()
    data = yaml.safe_load("\n".join(lines))
    keys = [k for k in data if k != "fees"] + list(data["fees"])
    for k in keys:
        line = next(x for x in lines if x.strip().startswith(f"{k}:"))
        assert "SOURCE" in line or "ASSUMPTION" in line, k


@pytest.mark.parametrize("fp", FILL_POINTS)
def test_each_fill_point_is_accepted(fp):
    d = good()
    d["fill_point"] = fp
    assert validate_options_config(d)["fill_point"] == fp


@pytest.mark.parametrize("mutate", [
    lambda d: d.pop("fill_point"),
    lambda d: d.pop("half_spread"),
    lambda d: d.pop("vol_window_days"),
    lambda d: d.pop("fees"),
    lambda d: d.update(fill_point="bid"),
    lambda d: d.update(fill_point=None),
    lambda d: d.update(half_spread=-0.01),
    lambda d: d.update(half_spread=1.0),
    lambda d: d.update(half_spread="0.063"),
    lambda d: d.update(half_spread=True),
    lambda d: d.update(half_spread=float("nan")),
    lambda d: d.update(vol_window_days=1),
    lambda d: d.update(vol_window_days=20.5),
    lambda d: d.update(vol_window_days=True),
    lambda d: d.pop("vol_premium"),
    lambda d: d.pop("vol_premium_kind"),
    lambda d: d.update(vol_premium_kind="both"),
    lambda d: d.update(vol_premium=-0.01),
    lambda d: d.update(vol_premium=10),
    lambda d: d.update(vol_premium="0.01"),
    lambda d: d.update(vol_premium=float("inf")),
    lambda d: d.update(fees=[]),
    lambda d: d["fees"].pop("orf_per_contract"),
    lambda d: d["fees"].update(occ_per_contract=-1),
    lambda d: d["fees"].update(cat_per_contract=float("inf")),
    lambda d: d["fees"].update(sec_fee_rate_sell=1.5),
])
def test_bad_config_is_refused(mutate):
    d = good()
    mutate(d)
    with pytest.raises(OptionsError):
        validate_options_config(d)


def test_not_a_mapping_and_missing_file_are_refused(tmp_path):
    with pytest.raises(OptionsError):
        validate_options_config([1, 2])
    with pytest.raises(OptionsError):
        load_options_config(tmp_path / "nope.yaml")
    p = tmp_path / "bad.yaml"
    p.write_text("fill_point: [unclosed\n", encoding="utf-8")
    with pytest.raises(OptionsError):
        load_options_config(p)
