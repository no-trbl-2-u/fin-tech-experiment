# Bar design search, round 2 (synthetic returns only)

Reference material only (ADR-0001). No price data, no network, nothing in the repo or in `bd/a`, `bd/b` edited.
Reuses A's `lib.py` and `bounds.py` by import (which import the SIM harness by path). Run from this folder with
`PYTHONPATH=/home/user/fin-tech-experiment`. At most 2 processes at a time.

| Step | Command | Writes | Wall time (shared machine) |
|---|---|---|---|
| Extra OBF boundaries (m 2..60) | first call of `eng.obf_row` | `bounds_extra.json` | 34 s |
| Check vs round 1 (A's paths, per path) | `python check.py` | `check.json` | 35 s |
| Multi-change engine vs slow direct version | `python check_slow.py` | `check_slow.json` | about 1 min |
| B0 growing-registry fast vs harness calls | `python check_b0.py` | `check_b0.json` | about 1 min |
| Items 1 and 4 | `python run1.py` | `res1.json`, `raw1_<seed>.npz` (rule in force per session) | 476 s |
| Item 2 | `python run2.py a`, `python run2.py b` | `res2_a.json`, `res2_b.json` | 517 s, 435 s |
| Items 3, 5, 6 | `python run3.py 3` / `5` / `6` (`chain3.sh` runs them after run1) | `res3_<n>.json` | 81 s, 182 s, 166 s |
| Tables | `python tables.py` | `tables.md`, `results.json` | under 1 s |

Files: `eng.py` (the change-process engine, designs, generators), run scripts above.

Seeds: item 1 12001-12004 (no edge), 12011-12014 (one edge); item 2 12101; item 3 12201-12204; item 5
12301-12302 (gaming), 12311-12314 (power); item 6 12401-12408; checks 777 and 4242, and A's own seeds
1003, 1014, 1019, 2102 for the round-1 comparison. 1,000 paths a cell (enough for rates near 5% to about
+/- 1.4 points at 95%).

Definitions (one line each):
- Change process: each session every challenger is tested against the rule in force; the passing challenger
  with the largest statistic becomes the rule in force; limbs 1, 2-3 (20 sessions since last change), 5 (beats
  the fixed day-one shadow = series 0 over the challenger's own sessions; so series 0 is never re-adopted) and
  6 (not fragile) kept; the replaced rule rejoins as a challenger.
- (a) restart: at each change every challenger's test starts again: new full alpha/m, clock and paired data
  from the change day. (b) keep: clock = the challenger's own forward sessions, spent error kept, paired data
  over all shared sessions; a challenger past H = 504 is retired for good.
- F1 = OBF spending, H 504 (A's B2); F2 = mixture, width 1.0 (A's B5); F3 = F1 with null "lead <= 0.2" (A's
  B7b); F4 = one look at clock 504 (A's B4 L=504). B0 = today's bar at N = K+1; B1 = Memmel daily at 0.05/m.

Extra boundary sizes (A's `mc_size`): m=10 0.00479 (target 0.005), m=40 0.001246 (target 0.00125); `bounds_size_extra.json`.
