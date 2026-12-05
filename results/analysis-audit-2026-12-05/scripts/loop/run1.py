import sys, json, time
sys.path.insert(0, "/tmp/claude-0/s/334031442525/scratchpad/audit/loop")
import numpy as np, fastsim as F, nullgen as N
P = N.real_params(); dates = P["dates"]; cal = F.Cal(dates); n = len(dates)
rules = F.rule_space(); print("rules", len(rules), "days", n)
def sharpe(eq):
    r = eq[1:] / eq[:-1] - 1; return r.mean() / r.std(ddof=1) * np.sqrt(252) if r.std() > 0 else 0.0
def one(rs_, rq_):
    so, sc = N.to_prices(rs_); qo, qc = N.to_prices(rq_)
    res = F.run_rules({"SPY": sc, "QQQ": qc}, {"SPY": so, "QQQ": qo}, cal, rules, sc)
    bench = F.CAP * sc / sc[0]; bsh = sharpe(bench)
    ms = [m for _, m, _ in res]
    gp = [i for i, m in enumerate(ms) if m["gate"]]
    best = max(range(len(ms)), key=lambda i: (ms[i]["gate"], ms[i]["tr"]))
    diffs = np.array([m["diff"] for m in ms]); shd = np.array([sharpe(e) - bsh for _, _, e in res])
    sp = [i for i, r in enumerate(rules) if r[0] == "SPY"]
    spb = max(sp, key=lambda i: (ms[i]["gate"], ms[i]["tr"]))
    # fragility of the grid's best: re-run it at 2x costs
    F.ADJ, F.BUF = 3e-4, 0.005 + 3e-4
    sym, s_, k_, vt_ = rules[best]
    w = F.signal({"SPY": sc, "QQQ": qc}[sym], cal, s_, k_)
    if vt_ is not None: w = w * F.vol_scale(F.rolling_vol({"SPY": sc, "QQQ": qc}[sym]), cal, vt_)
    m2 = F.metrics(F.simulate_o({"SPY": sc, "QQQ": qc}[sym], {"SPY": so, "QQQ": qo}[sym], w), bench)
    F.ADJ, F.BUF = 1.5e-4, 0.005 + 1.5e-4
    return dict(spy_n_gate=int(sum(ms[i]["gate"] for i in sp)), spy_best_gate=bool(ms[spb]["gate"]), spy_best_beats=bool(ms[spb]["ret_ok"]),
                spy_n_beat=int(sum(ms[i]["ret_ok"] for i in sp)), spy_max_diff=float(max(ms[i]["diff"] for i in sp)),
                best_beats_2x=bool(m2["ret_ok"]), best_gate_2x=bool(m2["gate"]), n_gate=len(gp), best_gate=bool(ms[best]["gate"]), best_diff=float(ms[best]["diff"]),
                best_beats=bool(ms[best]["ret_ok"]), n_beat=int((diffs >= 0).sum()), max_diff=float(diffs.max()),
                max_sh_diff=float(shd.max()), best_rule=str(rules[best]), n_dd_ok=int(sum(m["dd_ok"] for m in ms)),
                n_beat_only_nonbuy=int(sum(1 for (r, m) in zip(rules, ms) if m["ret_ok"] and r[1] != "buyhold")))
t = time.time(); out = {}
S = 500
for name, gen in (("grw", N.grw), ("shuffle", N.block_shuffle)):
    rows = []
    for seed in range(S):
        rng = np.random.default_rng(1000 + seed)
        rs_, rq_ = gen(P, n - 1, rng)
        rows.append(one(rs_, rq_))
    out[name] = rows; print(name, "done", time.time() - t, flush=True)
# real data
so, sc, qo, qc = P["so"], P["sc"], P["qo"], P["qc"]
res = F.run_rules({"SPY": sc, "QQQ": qc}, {"SPY": so, "QQQ": qo}, cal, rules, sc)
bench = F.CAP * sc / sc[0]; bsh = sharpe(bench)
ms = [m for _, m, _ in res]
best = max(range(len(ms)), key=lambda i: (ms[i]["gate"], ms[i]["tr"]))
real = dict(n_gate=sum(m["gate"] for m in ms), best_rule=str(rules[best]), best_gate=bool(ms[best]["gate"]), best_diff=ms[best]["diff"],
            max_diff=max(m["diff"] for m in ms), n_beat=sum(m["ret_ok"] for m in ms),
            max_sh_diff=max(sharpe(e) - bsh for _, _, e in res), bench_sharpe=bsh, bench_tr=ms[0]["btr"],
            gate_rules=[str(rules[i]) for i, m in enumerate(ms) if m["gate"]],
            spy_only_max_diff=max(m["diff"] for r, m in zip(rules, ms) if r[0] == "SPY"),
            spy_only_n_beat=sum(m["ret_ok"] for r, m in zip(rules, ms) if r[0] == "SPY"),
            spy_only_n_gate=sum(m["gate"] for r, m in zip(rules, ms) if r[0] == "SPY"),
            cur_rule_diff=[m["diff"] for r, m in zip(rules, ms) if r == ("QQQ", "buyhold", None, 0.15)][0],
            cur_rule_sh=[sharpe(e) for (r, m, e) in res if r == ("QQQ", "buyhold", None, 0.15)][0])
out["real"] = real
json.dump(out, open("run1.json", "w"), default=lambda o: o.item() if hasattr(o, "item") else str(o))
print(json.dumps(real, indent=1))
