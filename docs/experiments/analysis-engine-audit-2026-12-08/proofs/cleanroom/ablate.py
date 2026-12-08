import os, sys, importlib, io, contextlib, logging
logging.disable(logging.WARNING)
import compare as C, gen
flags = ["CLIP", "OPEN_MARK", "SELL_ROUND", "EST_CLOSE"]
paths = gen.write_all(); (C.WORK/"tmp").mkdir(parents=True, exist_ok=True)
lim = str(C.REPO/"config/limits.yaml"); cst=str(C.REPO/"config/costs.yaml")
cap = float(sys.argv[1]) if len(sys.argv)>1 else 2000.0
eng = {}
for s,p in paths.items():
    for k,(mke,mkm) in C.STRATS.items():
        eng[(s,k)] = C.run_engine(p, mke, lim, cst, cap)
for off in [None]+flags:
    for f in flags: os.environ[f] = "0" if f==off else "1"
    sim, met = C.load_mine("fixed")
    rows=[]
    for s,p in paths.items():
        for k,(mke,mkm) in C.STRATS.items():
            e = eng[(s,k)]; m = C.run_mine(sim, met, p, mkm, lim, cst, cap)
            first, fd, md, bd = C.diff(e, m)
            if first or fd or md or bd:
                ee, me = e["metrics"]["end_equity"], m["daily"][-1]["equity"]
                es_, ms_ = e["metrics"]["sharpe"], m["metrics"]["sharpe"]
                rows.append((s,k, str(first[0]) if first else (fd[1] or {}).get("date"), ee/me-1, es_-ms_))
    print(f"== spec reading for {off} (others = engine): {len(rows)} of 28 differ")
    for r in rows: print(f"   {r[0]:10} {r[1]:14} first {r[2]}  end equity eng/mine-1 {r[3]:+.4%}  Sharpe eng-mine {r[4]:+.4f}")
