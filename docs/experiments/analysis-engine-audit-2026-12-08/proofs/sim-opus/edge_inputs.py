"""Edge inputs through the REAL code: loop_decision.evidence(), overfit.dsr_of() and loop_decision.main()
end to end (temp decisions log, empty trial registry, empty results dir). Seed 777.

PYTHONPATH=<repo root> python edge_inputs.py -> edge_results.json
"""
import contextlib
import io
import json
import os
import sys
import tempfile

import numpy as np

from pathlib import Path as _P
import os as _os, tempfile as _tf
HERE = _P(__file__).resolve().parent
ROOT = HERE.parents[4]
OUTDIR = _os.environ.get("SIM_OUT") or _tf.gettempdir()      # outputs go here, never into the checkout
sys.path.insert(0, str(HERE))
import common as C  # noqa: E402
import loop_decision as ld  # noqa: E402
from engine import overfit  # noqa: E402

SEED = 777
OUT = _os.path.join(OUTDIR, "")
rng = np.random.default_rng(SEED)


def ev_summary(ev):
    L = ev["limbs"]
    return {"passed": ev["passed"], "failing": [k for k, v in L.items() if not v["ok"]],
            "dsr": L["deflated_sharpe"]["value"], "dsr_note": L["deflated_sharpe"]["note"],
            "shadow": L["beats_shadow"]["value"], "sessions": L["challenger_sessions"]["value"]}


def doc_from(eq, T):
    return C.fdoc_for(eq, T, C.sessions(T))


def run_main(eq, T, after_idx, tmp):
    """loop_decision.main() as the loop calls it, with an empty registry and results dir."""
    fd = doc_from(eq, T)
    fpath = os.path.join(tmp, "fwd.json"); json.dump(fd, open(fpath, "w"))
    b = os.path.join(tmp, "before.yaml"); a = os.path.join(tmp, "after.yaml")
    open(b, "w").write("symbol: QQQ\nstrategy: buyhold\nvol_target: 0.15\n")
    r = C.cand_rule(after_idx - 1)
    open(a, "w").write("".join(f"{k}: {v}\n" for k, v in r.items()))
    log = os.path.join(tmp, "dec.jsonl"); trials = os.path.join(tmp, "trials.jsonl")
    for p in (log, trials):
        if os.path.exists(p):
            os.remove(p)
    rd = os.path.join(tmp, "results"); os.makedirs(rd, exist_ok=True)
    so, se_ = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(so), contextlib.redirect_stderr(se_):
        code = ld.main(["--log", log, "--date", fd["last_date"], "--before", b, "--after", a, "--reason", "sim",
                        "--forward", fpath, "--trials", trials, "--results-dir", rd])
    line = json.loads(open(log).read().splitlines()[-1]) if os.path.exists(log) else None
    return {"exit": code, "stdout": so.getvalue().strip()[:300], "stderr": se_.getvalue().strip()[:400],
            "attempt_count": None if line is None else line["attempt_count"]}


def main():
    out = {"seed": SEED}
    # 1. 1, 2, 5 days of data (two series, rho .5, SR .7 each; plus a strong candidate)
    rows = []
    for T in (1, 2, 3, 5):
        eq = C.gen_equity(rng, 1, 3, max(T, 2), [0.7, 0.7, 8.0], 0.5)[0][:, :T]
        if T == 1:
            fd = doc_from(eq, 1)
        else:
            fd = doc_from(eq, T)
        ev = ld.evidence([], C.INCUMBENT, C.cand_rule(1), fd, {"n": 3, "effective": 3})
        rows.append({"days": T, **ev_summary(ev)})
    out["short_series"] = rows

    # 2. identical, near-identical, several near-identical, flat. T = 120 sessions, N = K+1 and 168.
    T = 120
    base = C.gen_equity(rng, 1, 1, T, [0.7], 0.0)[0]          # (1, T)
    cases = {}

    def add(name, eq, Ns=(None, 168)):
        K = eq.shape[0] - 1
        r = []
        for N in Ns:
            NN = K + 1 if N is None else N
            best = None
            for i in range(1, K + 1):
                ev = ld.evidence([], C.INCUMBENT, C.cand_rule(i - 1), doc_from(eq, T), {"n": NN, "effective": NN})
                s = ev_summary(ev)
                if best is None or (s["dsr"] or -1) > (best["dsr"] or -1):
                    best = {"cand": i, **s}
            r.append({"N": NN, **best})
        cases[name] = r

    add("identical_to_incumbent", np.vstack([base, base]))
    nz = base * (1 + 1e-4 * rng.standard_normal(base.shape))     # 0.01% equity jitter
    add("near_identical_1", np.round(np.vstack([base, nz]), 2))
    near = [base] + [np.round(base * (1 + 1e-4 * rng.standard_normal(base.shape)), 2) for _ in range(5)]
    add("near_identical_5", np.vstack(near))
    flat = np.full((1, T), 2000.0)
    add("flat_challenger_vs_random_incumbent", np.vstack([base, flat]))
    add("all_flat", np.vstack([flat, flat, flat]))
    # a near-cash challenger: +0.5 cent a day drift with cent rounding, against a losing incumbent
    loser = np.round(C.gen_equity(np.random.default_rng(5), 1, 1, T, [-1.0], 0.0)[0], 2)
    cash = np.round(2000 + 0.04 * np.arange(T) + 0.02 * np.random.default_rng(6).standard_normal(T), 2)
    add("near_cash_challenger_vs_losing_incumbent", np.vstack([loser, cash[None, :]]))
    out["degenerate"] = cases

    # 2b. how often does a near-identical candidate pass by session 250, from the real evidence()?
    # Real call on every day 60..250 for 200 paths; rho .999 (near identical), all SR 0.7, K=1, N=2.
    hits = 0
    rr = np.random.default_rng(SEED + 1)
    for p in range(200):
        eq = C.gen_equity(rr, 1, 2, 250, [0.7, 0.7], 0.999)[0]
        days = C.sessions(250)
        for t in range(60, 251):
            if C.real_pass(eq, t, 1, 2, days)["passed"]:
                hits += 1
                break
    out["near_identical_rho0999_sr07_real_calls"] = {"paths": 200, "seed": SEED + 1, "P_change_by_250": hits / 200}

    # 3. main() end to end: N as coded, and a refused change writes nothing
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        eq = C.gen_equity(np.random.default_rng(SEED + 2), 1, 6, 80, [0.7] * 5 + [9.0], 0.5)[0]
        out["main_strong_candidate_K5"] = run_main(eq, 80, 5, tmp)
        eq2 = C.gen_equity(np.random.default_rng(SEED + 3), 1, 2, 80, [0.0, 0.0], 0.5)[0]
        out["main_null_candidate_K1"] = run_main(eq2, 80, 1, tmp)
        eq3 = np.vstack([base[:, :80], base[:, :80]])
        out["main_identical_candidate"] = run_main(eq3, 80, 1, tmp)

    # 4. how much N matters: dsr_of on one fixed series, N from 2 to 10,000, with the cross-sectional
    # variance from (a) 2 uncorrelated rules (b) 2 rules at rho .99
    rr = np.random.default_rng(SEED + 4)
    rows = []
    for rho in (0.0, 0.99):
        eq = C.gen_equity(rr, 1, 2, 250, [0.7, 1.5], rho)[0]
        rets = [list(eq[i, 1:] / eq[i, :-1] - 1) for i in range(2)]
        for N in (2, 6, 21, 168, 1000, 10000):
            rows.append({"rho": rho, "N": N, "dsr": round(overfit.dsr_of(rets[1], rets, N), 4),
                         "sharpe_ann": round(overfit.sharpe(rets[1], 252), 3)})
    out["dsr_vs_N_one_draw"] = rows

    # 5. A bigger edge can LOWER the DSR (real dsr_of and evidence()): K=1, incumbent fixed (true SR 0,
    # seed SEED+5, 250 sessions); challenger = the incumbent's daily returns + a constant daily lead,
    # so it always beats the shadow and its Sharpe rises with the lead.
    inc = C.gen_equity(np.random.default_rng(SEED + 5), 1, 1, 250, [0.0], 0.0)[0, 0]
    ri = inc[1:] / inc[:-1] - 1
    rows = []
    for lead_ann in (0.0, 0.05, 0.10, 0.15, 0.20, 0.30, 0.50, 1.0):
        rc = ri + lead_ann / 252
        ch = np.round(2000 * np.concatenate([[1], np.cumprod(1 + rc)]), 2)
        eq = np.vstack([inc, ch])
        r_i = list(eq[0, 1:] / eq[0, :-1] - 1); r_c = list(eq[1, 1:] / eq[1, :-1] - 1)
        row = {"lead_ann_return": lead_ann, "sharpe_inc_ann": round(overfit.sharpe(r_i, 252), 3),
               "sharpe_ch_ann": round(overfit.sharpe(r_c, 252), 3)}
        for N in (2, 21, 168):
            ev = ld.evidence([], C.INCUMBENT, C.cand_rule(0), doc_from(eq, 250), {"n": N, "effective": N})
            row[f"dsr_N{N}"] = ev["limbs"]["deflated_sharpe"]["value"]
            row[f"passed_N{N}"] = ev["passed"]
        rows.append(row)
    out["bigger_edge_lower_dsr_K1"] = rows
    out["emax_coef"] = {N: round(C.emax_coef(N), 4) for N in (2, 3, 6, 21, 168, 1000)}
    json.dump(out, open(OUT + "edge_results.json", "w"), indent=1, default=str)
    print(json.dumps(out, indent=1, default=str)[:6000])


if __name__ == "__main__":
    main()
