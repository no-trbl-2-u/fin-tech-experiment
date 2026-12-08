# Bar design search (section BD)

What this is: the code and the small result files behind section "BD" of
`../../../analysis-engine-audit-2026-12-08.md`. Reference material only (ADR-0001).
Synthetic returns only: no price bar, forward file or registry is read.

| Folder | What | Start with |
|---|---|---|
| `a/` | Round 1, implementer A: designs B0 to B5, B7 to B10 | `a/README.md`, `a/tables.md`, `a/frontier.md` |
| `b/` | Round 1, implementer B, written without sight of A: B0, B1, B2, B4, B5, B7a, B8, B9 | `b/README.md`, `b/final_tables.md` |
| `reconcile/` | A third pass that compared A and B figure by figure | `reconcile/compile.py` |
| `r2/` | Round 2: the whole change process, a growing registry, fading edges, cost, near-cash conditions, attacks | `r2/README.md`, `r2/tables.md` |

Each folder's README gives its commands, seeds and run times. The scripts import the
simulation harness from `../sim-opus/` and `../sim-paired/` through the checkout's
absolute path (`/home/user/fin-tech-experiment`; `a/lib.py` also reads the `REPO`
environment variable). On another machine, set that path to your checkout.

Left out to keep the repo small (each is rewritten by rerunning the folder's commands):
per-path arrays (`raw/*.npz`), run logs, and every result file over 200 KB
(`a/results.json`, `a/res_null.json`, `a/res_power.json`, `a/res_sweep.json`,
`a/res_robust.json`, `b/results.json`, `b/stage_null.json`, `b/stage_power.json`,
`b/stage_sweep.json`, `r2/bounds_extra.json`, `reconcile/pairs.csv`). The tables in
`a/tables.md`, `b/final_tables.md` and `r2/tables.md` hold the figures the section
quotes. `r2/` and `reconcile/` read `a/` and `b/` by relative path, so keep the four
folders side by side. Nothing here is in `run_all.sh`: a full rerun takes about two
hours of process time.
