"""Spec 36, chunk 36.4 (A5): the UTC day of the crypto replay. Times only; no bars."""
from datetime import time
from decimal import Decimal

import pytest

from engine.intraday import crypto_clock as cc
from engine.intraday import sim


def test_the_day_is_288_bars_from_0000_to_2355():
    s = cc.slots()
    assert len(s) == 288 == cc.SLOTS_PER_DAY
    assert s[0] == time(0, 0) and s[-1] == time(23, 55)
    assert all(b > a for a, b in zip(s, s[1:]))
    assert all(t.minute % 5 == 0 for t in s)


def test_range_slots_for_60_120_and_240_minutes():
    assert cc.range_slots(60) == cc.slots()[:12]
    assert cc.range_slots(120) == cc.slots()[:24]
    assert cc.range_slots(240) == cc.slots()[:48]
    assert cc.range_slots(60)[-1] == time(0, 55)
    assert cc.range_slots(240)[-1] == time(3, 55)


@pytest.mark.parametrize("bad", [0, 5, 15, 30, 90, 180, 300, None, "60", 60.5])
def test_other_ranges_are_refused(bad):
    with pytest.raises(cc.ClockError):
        cc.range_slots(bad)


def test_the_last_trigger_bar_closes_at_2330():
    assert cc.trigger_allowed(time(23, 25))           # closes 23:30
    assert not cc.trigger_allowed(time(23, 30))       # closes 23:35
    assert not cc.trigger_allowed(time(23, 55))
    assert cc.trigger_allowed(time(1, 0))


def test_a_bar_off_the_grid_is_refused():
    with pytest.raises(cc.ClockError):
        cc.trigger_allowed(time(10, 3))
    with pytest.raises(cc.ClockError):
        cc.slot_index(time(10, 0, 30))
    assert cc.slot_index(time(0, 0)) == 0 and cc.slot_index(time(23, 55)) == 287


def test_the_flat_bar_is_2355_and_the_versions_are_the_entrys_six_in_order():
    assert cc.FLAT == time(23, 55)
    assert [v[0] for v in cc.VERSIONS] == ["CORB-060-1R", "CORB-060-2R", "CORB-120-1R", "CORB-120-2R",
                                           "CORB-240-1R", "CORB-240-2R"]
    assert [v[1:] for v in cc.VERSIONS] == [(60, 1), (60, 2), (120, 1), (120, 2), (240, 1), (240, 2)]


def test_stop_rounds_down_to_the_cent_over_a_dollar_else_eight_significant_digits():
    f = cc.floor_price
    assert f(Decimal("65000.129")) == 65000.12
    assert f(Decimal("1.019")) == 1.01
    assert f(Decimal("1.5")) == 1.5
    assert f(Decimal("0.123456789")) == 0.12345678
    assert f(Decimal("0.00001234567891")) == 1.2345678e-05
    assert f(Decimal("1")) == 1.0
    with pytest.raises(cc.ClockError):
        f(Decimal("0"))


def test_day_shape_is_what_the_replay_takes():
    sh = cc.day_shape(120)
    assert isinstance(sh, sim.DayShape)
    assert sh.slots == cc.slots() and sh.range_slots == cc.range_slots(120)
    assert sh.first == time(0, 0) and sh.flat == time(23, 55) and sh.range_minutes == 120
    with pytest.raises(sim.SimError):
        cc.day_shape(15)
