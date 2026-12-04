import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_dashboard as bd  # noqa: E402


def row(sym="QQQ", s="w26", ret=2.8, bret=2.45, ddr=0.68, ee=7600.0, rp=5000.0, out="cash", cm=1):
    return {"sym": sym, "s": s, "out": out, "cm": cm, "ret": ret, "bret": bret, "ddr": ddr,
            "se": 2000.0, "ee": ee, "rp": rp}


def test_template_has_each_slot_once_and_no_hardcoded_data():
    t = bd.TEMPLATE.read_text()
    for k in bd.SLOTS:
        assert t.count(k) == 1, k
    assert '"rows":[' not in t and "ck2" not in t


def test_headline_rules():
    h, sel = bd.headline([row(), row(sym="SPY", s="bh", ret=2.44, ddr=1.0)], 0.24)
    assert h.startswith("One setting beat SPY before tax: QQQ with the weekly 26 rule.") and sel["sym"] == "QQQ"
    h, _ = bd.headline([row(rp=0.0)], 0.24)                                    # no tax due -> wins after tax
    assert h.startswith("1 setting beat SPY after tax")
    h, sel = bd.headline([row(ret=1.7, ddr=0.6), row(sym="SPY", s="bh", ret=2.44, ddr=1.0)], 0.24)
    assert h.startswith("No setting beat SPY yet. Closest: QQQ") and "(-75 points)" in h
    h, _ = bd.headline([row(cm=4), row(ret=1.0, ddr=0.5)], 0.24)               # only cost 1x rows count
    assert h.startswith("No setting")


def test_label_names_out_symbol():
    assert bd.label(row(s="m6", out="IEF")) == "QQQ with the monthly 6 rule, IEF when out"
    assert bd.label(row(sym="BTC", s="bh")) == "BTC with buy and hold"
