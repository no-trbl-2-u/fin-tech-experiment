"""Spec 41, chunk 41.1, A2: cockpit/public/limits.json is what scripts/cockpit_limits.py writes from the config files.

The limits are never retyped: the script reads them through the engine's own loaders. These tests fail when a limit
changes and the committed file does not. They never edit the real config: a changed limit is a copy in a temp folder.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import cockpit_limits  # noqa: E402

COMMITTED = ROOT / "cockpit" / "public" / "limits.json"


def _fresh_paths(tmp_path):
    """The config files copied to a temp folder, as paths for build()."""
    cfg = tmp_path / "config"
    cfg.mkdir()
    for name in ("limits.yaml", "daytrade.yaml", "crypto_daytrade.yaml", "costs.yaml", "options_spread.yaml"):
        shutil.copy(ROOT / "config" / name, cfg / name)
    return {"limits_path": cfg / "limits.yaml", "daytrade_path": cfg / "daytrade.yaml",
            "crypto_path": cfg / "crypto_daytrade.yaml", "costs_path": cfg / "costs.yaml",
            "options_path": cfg / "options_spread.yaml"}


def test_committed_file_equals_a_fresh_run():
    assert COMMITTED.exists(), "run: python scripts/cockpit_limits.py"
    assert COMMITTED.read_text(encoding="utf-8") == cockpit_limits.render(cockpit_limits.build())


def test_check_flag_passes_on_the_committed_file():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "cockpit_limits.py"), "--check"],
                       capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout + r.stderr


def test_the_file_carries_every_limit_the_loaders_return():
    from engine import governor
    from engine.cryptotrade import config as cc
    from engine.daytrade import config as dc
    got = json.loads(COMMITTED.read_text(encoding="utf-8"))
    lim = governor.load_limits(ROOT / "config" / "limits.yaml")
    assert got["account"] == lim
    assert got["drawdown"] == governor.drawdown_limits(lim)
    from engine import slice as eslice
    assert got["etf"] == {"pot_usd": eslice.VIRTUAL_USD, "broker": eslice.BROKER}   # the daily slice's start (41.3)
    assert got["stock"]["pot_usd"] == dc.load().pot_usd
    assert got["stock"]["client_order_id_prefix"] == "dt-"
    assert got["crypto"]["pot_usd"] == cc.load().pot_usd
    assert got["crypto"]["client_order_id_prefix"] == "cdt-"
    assert got["crypto"]["fee_taker_bps"] == cc.load().fee_taker_bps
    from engine.spreadtrade import config as sc
    spot = sc.load()
    assert got["options"]["pot_usd"] == spot.pot_usd
    assert got["options"]["prefix"] == "osp-" and got["options"]["broker"] == spot.broker
    assert got["options"]["spread_max_loss_pct"] == spot.spread_max_loss_pct
    assert got["options"]["spread_open_risk_pct"] == spot.spread_open_risk_pct
    assert got["options"]["etfs"] == list(spot.etfs)
    # a time of day is text, a tuple is a list: the file is plain JSON
    assert got["stock"]["flat_by"] == "15:50"
    assert isinstance(got["crypto"]["stablecoins"], list)


def test_a_changed_limit_makes_the_file_differ(tmp_path):
    """The red case: a limit changes (a temp copy of limits.yaml), the committed file does not follow."""
    paths = _fresh_paths(tmp_path)
    assert cockpit_limits.render(cockpit_limits.build(**paths)) == COMMITTED.read_text(encoding="utf-8")
    lim = paths["limits_path"]
    text = lim.read_text(encoding="utf-8")
    assert "max_position_pct: 25 " in text
    lim.write_text(text.replace("max_position_pct: 25 ", "max_position_pct: 30 "), encoding="utf-8")
    changed = cockpit_limits.render(cockpit_limits.build(**paths))
    assert changed != COMMITTED.read_text(encoding="utf-8")
    assert json.loads(changed)["account"]["max_position_pct"] == 30


@pytest.mark.parametrize("name,old,new", [
    ("daytrade.yaml", "max_position_usd: 1000 ", "max_position_usd: 900 "),
    ("crypto_daytrade.yaml", None, None),
])
def test_a_changed_pot_config_makes_the_file_differ(tmp_path, name, old, new):
    paths = _fresh_paths(tmp_path)
    p = paths["daytrade_path"] if name == "daytrade.yaml" else paths["crypto_path"]
    text = p.read_text(encoding="utf-8")
    if old is None:
        import re
        m = re.search(r"^pot_usd:\s*(\d+)", text, re.M)
        old, new = m.group(0), f"pot_usd: {int(m.group(1)) + 500}"
    assert old in text
    p.write_text(text.replace(old, new, 1), encoding="utf-8")
    assert cockpit_limits.render(cockpit_limits.build(**paths)) != COMMITTED.read_text(encoding="utf-8")


def test_a_changed_options_pot_config_makes_the_file_differ(tmp_path):
    """The options spread pot's numbers are read through its own loader: a changed dial (a temp copy) moves the file."""
    paths = _fresh_paths(tmp_path)
    p = paths["options_path"]
    text = p.read_text(encoding="utf-8")
    assert "spread_max_loss_pct: 5 " in text
    p.write_text(text.replace("spread_max_loss_pct: 5 ", "spread_max_loss_pct: 4 ", 1), encoding="utf-8")
    changed = cockpit_limits.render(cockpit_limits.build(**paths))
    assert changed != COMMITTED.read_text(encoding="utf-8")
    assert json.loads(changed)["options"]["spread_max_loss_pct"] == 4.0


def test_check_mode_fails_on_a_stale_file(tmp_path):
    stale = tmp_path / "limits.json"
    stale.write_text("{}\n", encoding="utf-8")
    assert cockpit_limits.main(["--check", "--out", str(stale)]) == 1
    cockpit_limits.main(["--out", str(stale)])
    assert cockpit_limits.main(["--check", "--out", str(stale)]) == 0


def test_a_changed_etf_slice_start_makes_the_file_differ(monkeypatch):
    """The daily ETF slice's start comes from engine/slice.py VIRTUAL_USD, not from a number typed in the script."""
    before = cockpit_limits.render(cockpit_limits.build())
    monkeypatch.setattr(cockpit_limits.eslice, "VIRTUAL_USD", 2500.0)
    after = cockpit_limits.render(cockpit_limits.build())
    assert after != before
    assert json.loads(after)["etf"]["pot_usd"] == 2500.0
