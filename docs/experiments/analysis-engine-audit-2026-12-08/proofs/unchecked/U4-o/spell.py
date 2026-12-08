import os, tempfile
from engine import generator as gen, trials
from datetime import date
a = {"symbol": "QQQ", "strategy": "trend", "set_on": date(2026,12,1), "reason": "x"}
b = {**a, "months": 10}
print("same leader key:", gen.key(a) == gen.key(b), gen.key(a))
na, nb = gen.proposals(a), gen.proposals(b)
print("keys equal sets:", sorted(map(gen.key, na)) == sorted(map(gen.key, nb)))
diff = [(x, y) for x in na for y in nb if gen.key(x) == gen.key(y) and x != y]
print("same key, different rule dict:", diff)
def fake(rule):
    return {"rule": rule, "key": gen.key(rule), "window": {"start": "1990-01-02", "end": "2024-12-02"},
            "metrics": {"sharpe": 0.5, "total_return": 1.0}, "returns": [["1990-01-05", 0.01], ["1990-01-12", 0.02]]}
d = tempfile.mkdtemp(dir=".")
p = os.path.join(d, "trials.jsonl")
x, y = diff[0]
print("day1 added", len(trials.append(p, [gen.trial_line(fake(x), "2026-12-07")])))
print("day2 added", len(trials.append(p, [gen.trial_line(fake(y), "2026-12-08")])))
print("counts:", trials.counts(trials.read(p)))
# cyrillic symbol through generator check
c = {"symbol": "АNТ", "strategy": "buyhold"}
print("generator.checked cyrillic ANT:", gen.checked(c))
