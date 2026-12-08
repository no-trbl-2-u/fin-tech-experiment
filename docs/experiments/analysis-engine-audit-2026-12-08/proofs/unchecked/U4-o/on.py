import sys; sys.path.insert(0, "/home/user/fin-tech-experiment/scripts")
import loop_generate as lg
for s in ("ON", "NO", "QQQ"):
    try: print(s, repr(lg.entry({"symbol": s, "strategy": "buyhold"})))
    except lg.GenError as e: print(s, "GenError:", e)
