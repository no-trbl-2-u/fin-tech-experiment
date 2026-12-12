"""Spec 37, chunk 37.2 (A2): the crypto pot's config file and loader; the stock pot's config is unchanged."""
import sys
from datetime import time
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.cryptotrade import config as cc  # noqa: E402
from engine.daytrade import config as dc  # noqa: E402


def _write(tmp_path, **over):
    d = yaml.safe_load((ROOT / "config" / "crypto_daytrade.yaml").read_text())
    for k, v in over.items():
        if v is KeyError:
            d.pop(k)
        else:
            d[k] = v
    p = tmp_path / "c.yaml"
    p.write_text(yaml.safe_dump(d))
    return p


def test_the_file_holds_the_owners_answers():
    c = cc.load()
    assert (c.pot_usd, c.risk_per_trade_pct, c.max_position_pct, c.max_trades_per_day) == (2000.0, 0.5, 50.0, None)
    assert (c.session_start, c.session_end, c.last_entry, c.flat_from) == (time(13), time(21), time(20, 30), time(23, 55))
    assert (c.broker, c.client_order_id_prefix, c.ledger_branch) == ("alpaca_paper_cdt", "cdt-", "crypto-ledger")
    assert set(c.stablecoins) == {"DAI", "PYUSD", "TUSD", "USDC", "USDG", "USDT"}
    assert c.stop_limit_band_pct == 1.0 and c.quantity_decimals == 9 and c.long_only is True


def test_fees_and_drawdown_come_from_their_own_files():
    c = cc.load()
    costs = yaml.safe_load((ROOT / "config" / "costs.yaml").read_text())["crypto"]
    assert (c.fee_taker_bps, c.fee_maker_bps) == (costs["fee_taker_bps"], costs["fee_maker_bps"])
    lim = yaml.safe_load((ROOT / "config" / "limits.yaml").read_text())
    assert c.daily_loss_stop_pct == lim["daily_loss_stop_pct"]
    text = (ROOT / "config" / "crypto_daytrade.yaml").read_text()
    assert "fee_taker_bps" not in text.split("\n#")[0] and "daily_loss_stop_pct:" not in text


def test_caps_follow_equity_and_the_stop_limit_band():
    c = cc.load()
    assert c.risk_usd(2000) == 10.0 and c.risk_usd(3000) == 15.0
    assert c.max_position_usd(2000) == 1000.0 and c.max_position_usd(1500) == 750.0
    assert c.stop_limit_price(100.0) == pytest.approx(99.0)


def test_the_session_and_entry_windows():
    c = cc.load()
    assert c.in_session(time(13)) and c.in_session(time(20, 59)) and not c.in_session(time(21)) and not c.in_session(time(12, 59))
    assert c.entry_allowed(time(20, 29)) and not c.entry_allowed(time(20, 30)) and not c.entry_allowed(time(1))


@pytest.mark.parametrize("over,msg", [
    ({"extra": 1}, "unknown keys"),
    ({"pot_usd": KeyError}, "missing keys"),
    ({"pot_usd": 0}, "positive"),
    ({"max_position_pct": 101}, "at most 100"),
    ({"max_trades_per_day": 0}, "positive integer"),
    ({"long_only": False}, "long_only"),
    ({"client_order_id_prefix": "dt-"}, "cdt-"),
    ({"broker": "alpaca_paper_dt"}, "alpaca_paper_cdt"),
    ({"ledger_branch": "daytrade-ledger"}, "crypto-ledger"),
    ({"risk_per_trade_pct": 50}, "charter"),
    ({"session_start": "21:30"}, "session_start < last_entry"),
    ({"last_entry": "21:30"}, "session_start < last_entry"),
    ({"flat_from": "20:00"}, "session_start < last_entry"),
    ({"session_start": "1pm"}, "HH:MM"),
    ({"stablecoins": []}, "stablecoins"),
    ({"quantity_decimals": 0}, "quantity_decimals"),
    ({"stop_limit_band_pct": 60}, "under 50"),
    ({"scan_top": 0}, "scan_top"),
    ({"scan_top": -3}, "scan_top"),
    ({"scan_top": 2.5}, "scan_top"),
    ({"scan_top": True}, "scan_top"),
    ({"scan_top": "25"}, "scan_top"),
    ({"scan_top": None}, "scan_top"),
    ({"scan_top": KeyError}, "missing keys"),
])
def test_the_loader_refuses(tmp_path, over, msg):
    with pytest.raises(cc.CryptoTradeConfigError, match=msg):
        cc.load(_write(tmp_path, **over))


def test_scan_top_is_a_width_with_the_default_25_and_is_no_limit(tmp_path):
    """A?cpt-scan-wide: one key, a whole number of coins the scan lists; no limit changes with it."""
    c = cc.load()
    assert c.scan_top == 25 and isinstance(c.scan_top, int)
    assert "scan_top" in cc.KEYS
    assert yaml.safe_load((ROOT / "config" / "crypto_daytrade.yaml").read_text())["scan_top"] == 25
    assert cc.load(_write(tmp_path, scan_top=1)).scan_top == 1
    # the limits are as they were: the width touches none of them
    assert (c.pot_usd, c.risk_per_trade_pct, c.max_position_pct, c.max_trades_per_day) == (2000.0, 0.5, 50.0, None)
    assert (c.session_start, c.session_end, c.last_entry, c.flat_from) == (time(13), time(21), time(20, 30), time(23, 55))


def test_the_stock_pot_config_is_unchanged():
    s = dc.load()
    assert (s.broker, s.client_order_id_prefix, s.ledger_branch) == ("alpaca_paper_dt", "dt-", "daytrade-ledger")
    assert s.whole_shares is True and s.pot_usd == 2000
    assert set(cc.FIXED.values()).isdisjoint({s.broker, s.client_order_id_prefix, s.ledger_branch})
