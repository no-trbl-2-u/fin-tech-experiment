import sys
sys.path.insert(0, "scripts")
import loop_decision, run_backtest
rule = {"symbol": "SPY", "strategy": "trend", "months": 10}
for k in (0, 5):
    print("new_rules_tried", k, "-> attempt_count", loop_decision.decide([], "2026-12-08", rule, rule, "r", 3, k, 154, registry_n=200)["attempt_count"])
print("run_backtest has a registry option:", any("trials" in a.dest for a in __import__("argparse").ArgumentParser()._actions) or "--trials" in open(run_backtest.__file__).read())
