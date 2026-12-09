---
date: 2026-12-09
---

## Edit plan/README.md
~~~ old

> What was built before adoption is in
~~~
~~~ new
| 32 | Tests pin the severity 3 gaps the full mutation run left, and the modules it never mutated get a run of their own | [32-severity-3-mutation-gaps.md](32-severity-3-mutation-gaps.md) | planned | 8 left |

> What was built before adoption is in
~~~

## Edit plan/AUDIT.md
~~~ old
- owner: accepted the call miss on 2026-12-07 (`/oversight`); A6 counts as met, spec 05 complete; ADR-0042 proposed.
~~~
~~~ new
- owner: accepted the call miss on 2026-12-07 (`/oversight`); A6 counts as met, spec 05 complete; ADR-0042 proposed.

### [ ] [needs-user-call] D?mu-cap32: spec 32 has no cap on the number of tests; its measure is a closed list of 116 rows (32)
- category: engineering
- context: audit file, section "MU, full run"; plan spec 26 (26.22, A51: at most 20, MU-A to MU-O), spec 28 (A15: at most 24, MU-P to MU-Z), spec 32 (Design, A6).
- default taken: every row of five tables (116 severity 3 survivors on 89 lines) is killed by a test or recorded as equivalent with a reason; the size guard is the suite's time (at most 20 seconds added in all, measured per pull request), and one table-driven test may kill several rows of a line. Reason: a count below 89 would force rows out, a count above gives no guard; closure is checked by the rerun in 32.8. Confidence 65. To change it: give a test count and set it in A6; 32.8 counts the tests.

### [ ] [needs-user-call] D?mu-sev3-scope, D?mu-needs: which survivors spec 32 takes and what each chunk waits on (32)
- category: engineering
- context: `docs/experiments/analysis-engine-audit-2026-12-08/proofs/mu/` (`classify_full.tsv` 502 rows, `classify.py` the sample's 202, `verify_high.tsv`); plan spec 32, "How the rows were counted" and Conflicts and ordering; specs 22, 24, 25, 26.
- default taken: the 116 include the sample's 48 rows as well as the 68 of `classify_full.tsv`; the 66 severity 3 to 5 rows on a line a row of MU-A to MU-Z names are left to 26.22 and spec 28 (excluded by file and line), and one severity 4 row is dropped because the second reader showed a test catches it. A pin chunk needs another only where that chunk rewrites the quoted code (32.1 needs 24.13; 32.2 needs 24.16, 24.22, 24.25; 32.3 needs 22.2, 26.23; 32.4 needs 24.15, 24.18, 24.19, 24.26, 26.11, 33.3; 32.5 needs 25.25, 26.4); elsewhere the later chunk rebases. The run of 32.6 waits on nothing and is made on the 11 modules as they stand; a survivor on a line an open chunk rewrites is recorded as \"rewritten by NN.M\" in 32.7, which needs the chunks that rewrite a module of the batch (24.1, 24.3, 24.11, 24.12, 24.14, 24.21, 24.26, 24.27, 24.28, 26.1, 26.7, 26.8, 26.13, 26.19, 27.2, 27.3, 27.10, 31.2, 31.6, 33.1; the held 25.11 and 33.4 are never needs). D?mu-sev3-scope 80 (changes if a MU test is shown not to kill a mutant on its own line: 32.8 lists any); D?mu-needs 70 (changes if you want the pins now: drop the needs and accept the rebase). No code, no limit and no config changes; no row is a defect, so nothing is held.

### [ ] [needs-user-call] D?mu-new-batch, D?mu-new-record: the mutation run on modules never mutated (32)
- category: engineering
- context: audit file, "Not checked" (modules outside the 20); plan spec 32 chunks 32.6 and 32.7; the harness is `proofs/mu/mutator.py`.
- default taken: the run covers 11 of the 34 unmutated modules (`engine/data.py`, `fetch.py`, `options.py`, `generator.py`, `loop_log.py`, `regime.py`, `sim_gap.py`, `reconcile.py`, `envkeys.py`, `scripts/build_dashboard.py`, `scripts/loop_generate.py`); the other 23 are "Later" (network tools, the sealed-file script, modules that specs 24 and 27 rewrite). It runs on a copy with no `data/` directory, no network and no key, so it reads no price data after 2024-12-02; it is recorded in a folder of its own and the stored harness is not edited. D?mu-new-batch 60 (changes if you want every module in one run: a longer run, same command); D?mu-new-record 85.

### [ ] [needs-user-call] D?spec32-lanes: no Asap and no Held chunk in spec 32 (32)
- category: engineering
- context: plan spec 32, Design; `plan/README.md` lanes.
- default taken: 32.1 to 32.5 are independent pins, each after the spec 24, 22, 25 and 26 chunks it names; 32.6 then 32.7 for the new modules; 32.8 last, after 26.22 and 28.8. Every chunk is M. Confidence 85; changes if you want a pin chunk first: drop its needs.
~~~

## Edit plan/28-sizing-and-limit-pins.md
~~~ old
  rest, severity 3 and lower, are listed in
  `proofs/mu/classify_full.tsv` and are not chunked. A later plot
  can take `engine/grid.py` (115 survivors), `engine/trials.py`
  and `engine/metrics.py` next.
~~~
~~~ new
  rest are listed in `proofs/mu/classify_full.tsv`. Severity 3 is
  taken by spec 32 (32.1 to 32.5 pin 116 rows; 32.6 to 32.8 run 11
  never-mutated modules). Severity 1 and 2 are not chunked (spec
  32 "Later").
~~~

## Decisions
- **D?mu-cap32** · 2026-12-09 · (proposed) Spec 32 counts closure, not tests: every row of its five tables is killed or recorded as equivalent; the guard is at most 20 seconds added to the suite. *Why:* a closed list of 116 rows on 89 lines; a count would either drop rows or guard nothing. Confidence 65.
- **D?mu-sev3-scope** · 2026-12-09 · (proposed) The severity 3 rows of the sample and of `classify_full.tsv` are both taken, less the rows on a line MU-A to MU-Z name (by file and line). *Why:* a gap read as severity 3 is a gap in either file; line exclusion is the one rule a builder can apply. Confidence 80.
- **D?mu-needs** · 2026-12-09 · (proposed) A pin chunk needs another only where that chunk rewrites the code a row quotes; the 32.6 run waits on nothing and 32.7 needs the chunks that rewrite the 11 modules. *Why:* a pin on a line about to be rewritten is thrown away; elsewhere the later chunk rebases; a survey run can start now and 32.7 pins what survives the rewrites. Confidence 70.
- **D?mu-new-batch** · 2026-12-09 · (proposed) The run on never-mutated modules takes 11 of 34 (the audit's four, the dashboard builder, and six on the daily or loop path); the rest wait. *Why:* a few hours of run, a reviewable pin chunk, and no run on modules specs 24 and 27 rewrite. Confidence 60.
- **D?mu-new-record** · 2026-12-09 · (proposed) The new run is recorded in its own folder under `docs/experiments/`; the audit's stored harness and proofs are not edited. *Why:* they are the audit's record of 2026-12-08. Confidence 85.
- **D?spec32-lanes** · 2026-12-09 · (proposed) Spec 32 has no Asap chunk and none held. *Why:* every row is a missing test and the code is right; waiting costs a later break going unseen, not a wrong number today. Confidence 85.
