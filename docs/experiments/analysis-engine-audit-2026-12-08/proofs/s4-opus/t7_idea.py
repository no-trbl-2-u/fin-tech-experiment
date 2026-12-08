from engine import idea
base = {"date": "2026-12-07", "title": "Hold QQQ while range narrow", "strategy_name": "range_filter", "rule": "one sentence",
        "evidence": "range below 2% on 40 days", "source": None, "test": "grid on tuning window", "test_window_end": "2024-12-02", "symbols": ["QQQ"]}
for k, v in [("test_window_end", "2024-12-02"), ("test_window_end", "2024-12-03"), ("strategy_name", "trend"),
             ("evidence", "beat by 3% in the hold-out period"), ("evidence", "beat by 3% in 2025 after the tuning window"),
             ("test", "test on 2025-01-01 to 2026-06-30 bars")]:
    try: idea.check(dict(base, **{k: v})); print(k, repr(v), "ACCEPTED")
    except idea.IdeaError as e: print(k, repr(v), "refused:", e)
