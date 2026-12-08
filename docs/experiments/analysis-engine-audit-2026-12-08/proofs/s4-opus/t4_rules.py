import os, tempfile
from engine import paper_rules, loop_log
D = tempfile.mkdtemp()
def load(text):
    p = os.path.join(D, "r.yaml"); open(p, "w").write(text)
    try:
        r = paper_rules.load(p); s = paper_rules.build(r)
        return f"ACCEPTED label={paper_rules.label(r)!r} built={type(s).__name__}{vars(s) if hasattr(s,'__dict__') else ''}"
    except Exception as e:
        return f"REFUSED {type(e).__name__}: {e}"
H = "set_on: 2026-12-04\nreason: x\nsymbol: QQQ\n"
print("trend + weeks: 26 (meant months/wrong key):", load(H + "strategy: trend\nweeks: 26\n"))
print("trend_weekly + months: 6 (wrong key):", load(H + "strategy: trend_weekly\nmonths: 6\n"))
print("buyhold + months: 10:", load(H + "strategy: buyhold\nmonths: 10\n"))
print("duplicate strategy key:", load(H + "strategy: trend\nmonths: 6\nstrategy: buyhold\n"))
print("months: 010 (YAML 1.1 octal):", load(H + "strategy: trend\nmonths: 010\n"))
print("vol_target: 15% :", load(H + "strategy: buyhold\nvol_target: 15%\n"))
print("vol_target: 1e-1 (YAML1.1 string):", load(H + "strategy: buyhold\nvol_target: 1e-1\n"))
print("set_by missing/arbitrary:", load(H + "strategy: buyhold\nset_by: [1,2]\n"))
print("rule_key trend+weeks == trend 10m:", loop_log.rule_key({"symbol":"QQQ","strategy":"trend","weeks":26}) == loop_log.rule_key({"symbol":"QQQ","strategy":"trend"}))
