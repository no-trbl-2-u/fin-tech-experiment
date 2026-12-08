# Re-test scripts for the tier 1 rows (RF)

What this is: the scripts of the reviewers who each tried to prove one tier 1 row of
`../../../analysis-engine-audit-2026-12-08.md` wrong (section "RF"). One folder per row.
The reviewers did not see the other proofs. `SIM/` holds the one re-test of the four
SIM rows: `sim3.py <cell> <paths> <look step> <seed>` (minutes per cell; its results are
in `SIM/results.jsonl`) and `simc.py` (seconds).

All data is hand-made inside the scripts (synthetic bars, fake clients, temporary
folders). No real bar, no network and no broker call is used. Nothing here is in
`run_all.sh`: run the scripts one at a time, from the repo root:

    PYTHONPATH=. python3 docs/experiments/analysis-engine-audit-2026-12-08/proofs/refute/S1-H/t.py

`P2-A/mc.py` takes about a minute; the rest take seconds.

Paths: several scripts put the checkout's absolute path
(`/home/user/fin-tech-experiment`) on `sys.path` or read `config/` through it. On
another machine, change that path to your checkout. Temporary files go to the system
temp folder.
