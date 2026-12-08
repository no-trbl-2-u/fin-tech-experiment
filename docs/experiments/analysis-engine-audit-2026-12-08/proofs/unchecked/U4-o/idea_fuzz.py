import json
from engine import idea, governor
base = {"date": "2026-12-07", "title": "Hold QQQ only while its range is narrow", "strategy_name": "range_filter",
        "rule": "Hold QQQ while range under 8%.", "evidence": "On 9 of 12 days.", "source": None,
        "test": "Backtest on QQQ.", "test_window_end": "2024-12-02", "symbols": ["QQQ"]}
print("blocked:", governor.ALWAYS_BLOCKED)
cases = {
 "ok": {},
 "cyrillic ANT (А,Т)": {"symbols": ["АNТ"]},
 "greek caps": {"symbols": ["ΑΒΓ"]},
 "latin-1 caps": {"symbols": ["ÅÄÖ"]},
 "ANT": {"symbols": ["ANT"]},
 "lower": {"symbols": ["qqq"]},
 "dup": {"symbols": ["QQQ", "QQQ"]},
 "int sym": {"symbols": [1]},
 "empty list": {"symbols": []},
 "tw 2024-12-03": {"test_window_end": "2024-12-03"},
 "date no pad": {"date": "2026-12-7"},
 "src empty": {"source": ""},
 "src false": {"source": False},
 "name trend": {"strategy_name": "trend"},
 "name holdout_x": {"strategy_name": "holdout_x"},
 "title LS": {"title": "a b"},
 "evidence arabic digit": {"evidence": "On ٣ days"},
 "title nbsp lead": {"title": " abc"},
 "evidence fullwidth digit": {"evidence": "On ９ days"},
}
for name, ch in cases.items():
    d = {**base, **ch}
    try:
        idea.check(d); print(f"{name:28s} ACCEPTED")
    except idea.IdeaError as e:
        print(f"{name:28s} refused: {e}"[:140])
for m in ("missing title",):
    d = dict(base); del d["title"]
    try: idea.check(d); print("missing ACCEPTED")
    except idea.IdeaError as e: print("missing refused:", e)
