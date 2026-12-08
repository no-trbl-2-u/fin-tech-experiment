from engine import trials, loop_log
a = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15, "reason": "day 1"}
b = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15, "reason": "day 2"}
print("loop_log.rule_key equal:", loop_log.rule_key(a) == loop_log.rule_key(b))
print("trials.distinct_key:", trials.distinct_key(a), "|", trials.distinct_key(b))
print("crypto symbol fallback, default written vs omitted:", trials.distinct_key({"symbol": "BTC/USD", "strategy": "trend"}) == trials.distinct_key({"symbol": "BTC/USD", "strategy": "trend", "months": 10}))
