# Bar design search (section BD), implementer A

Synthetic returns only. Nothing in the repo checkout is edited; the SIM harness is imported by path
(`proofs/sim-opus/common.py` through `proofs/sim-paired/variants.py`). numpy only. At most 2 processes.

Run from this folder with `PYTHONPATH=/home/user/fin-tech-experiment` (REPO env var overrides the repo path).

| Step | Command | Wall time (shared 4-core machine) | Writes |
|---|---|---|---|
| Boundaries + size check | `python bounds.py` | 5 s boundaries, about 3 min size check | `bounds.json`, `bounds_size.json` |
| Table 1 (no edge) | `python run.py null 2` | 779 s | `res_null.json`, `raw/null_*.npz` |
| Tables 2, 3 (power, ordering) | `python run.py power 2` | 684 s | `res_power.json`, `raw/power_*.npz` |
| Table 4 (lead sweep) | `python run.py sweep 1` | 812 s (1 process) | `res_sweep.json`, `raw/sweep_*.npz` |
| Table 5 (robustness) | `python run.py robust 1` | 357 s (1 process) | `res_robust.json` |
| Table 6 (gaming) | `python gaming.py` | about 1 min | `res_gaming.json` |
| Table 7 (floor) | `python floor.py` | under 1 s | `floor.json` |
| Checks vs plain Python | `python check.py` | 236 s | `check.json` |
| B0/B1 vs SIM, SIM2 | `python repro.py` | under 1 s | `repro.json` |
| Tables | `python tables.py` | under 1 s | `tables.md`, `results.json` |

Files: `lib.py` (designs), `bounds.py` (spending boundaries), `run.py` (cells, seeds), `check.py`, `repro.py`,
`gaming.py`, `floor.py`, `tables.py`.

Seeds (all listed per row in the JSON): null 1001-1024 (SIM), 8001-8002 (SIM2); power SIM2's 2001-2024 and
2101-2104, new 1200-1203 for 1.2 vs 0.7; sweep SIM 3001-3060, SIM2 6001-6018, new 9101+; robustness 9501-9510;
gaming 9901-9902; checks 20261209; boundary size checks 51-66. Sessions past a SIM cell's own length
(null after 500, sweep after 252) come from a second generator seeded seed + 500000 and continue the
same curves, so the first 500 / 252 sessions are SIM's paths exactly.

Paths: 2,000 a cell (null, power, sweep); 1,000 a cell for robustness; 200 for gaming.

Also: `python msprt_size.py` (about 3 min) writes `msprt_size.json`, the B5 size check on iid increments;
`python frontier.py` writes `frontier.md` (Frontier, Tables 2 short, 5, 6). Results: `results.json` holds every
table; `tables.md` and `frontier.md` are the markdown.
