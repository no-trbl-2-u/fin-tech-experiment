import sys, json
sys.path.insert(0,"/home/user/fin-tech-experiment/scripts"); sys.path.insert(0,"/home/user/fin-tech-experiment")
import loop_generate as lg
exec(open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"t_e2e.py")).read().split("# 1 determinism")[0])
for st in ("2024-12-02","2024-11-29","2024-11-27","2024-11-20"):
    t=box(); a=args(t,"2026-12-07"); a[a.index("--start")+1]=st
    try: rc=lg.main(a)
    except Exception as e: rc=f"CRASH {type(e).__name__}: {e}"
    print(st,"rc",rc)
