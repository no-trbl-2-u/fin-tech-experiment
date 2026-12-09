"""The rule in force is labelled as failing the return limb (plan/18, chunk 18.13, acceptance A13).

Reads the daily-loop skill's text: the loop writes the label on paper-config at its next run. Words, not behaviour.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import loop_decision as ld  # noqa: E402

SKILL = (ROOT / ".claude" / "skills" / "daily-loop" / "SKILL.md").read_text(encoding="utf-8")
FLAT = " ".join(SKILL.split())
LABEL = ("risk-reduction rule, fails return limb; 0016 supporting only; Sharpe 1.09 is an upper bound "
         "(95% interval 0.41 to 1.76)")


def test_the_skill_tells_the_loop_to_write_the_label_on_paper_config():
    assert LABEL in FLAT
    i = FLAT.index(LABEL)
    assert FLAT.index("6. **Decide.**") < i < FLAT.index("7. **Write the log.**")
    for words in ("`<pc>/paper_rules.yaml`", "rewrite the `reason` alone", "step 9's sentence on the current rule",
                  "the day's page", "Change nothing else under `config/` on `main`", "fails the gate's return limb"):
        assert words in FLAT, words


def test_a_new_reason_alone_is_logged_as_kept():
    rule = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}
    d = ld.decide([], "2026-12-08", rule, dict(rule), LABEL, 4, 0, first_count=154)
    assert d["action"] == "kept"


def test_the_fallback_rules_file_on_main_carries_the_label():
    import yaml
    rules = yaml.safe_load((ROOT / "config" / "paper_rules.yaml").read_text(encoding="utf-8"))
    assert rules["reason"] == LABEL
    assert (rules["symbol"], rules["strategy"], rules["vol_target"]) == ("QQQ", "buyhold", 0.15)


def test_the_dashboard_step_puts_the_label_in_the_current_rule_sentence():
    step9 = FLAT[FLAT.index("9. **Dashboard.**"):]
    assert "current rule in a sentence (the sentence carries step 6's label" in step9
    assert "risk-reduction rule, fails return limb" in step9
