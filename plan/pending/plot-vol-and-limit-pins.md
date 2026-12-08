---
date: 2026-12-08
---

## Edit plan/README.md
~~~ old

> What was built before adoption is in
~~~
~~~ new
| 28 | Tests pin the vol target, the trim, the loss figure and the caps the full mutation run left loose | [28-sizing-and-limit-pins.md](28-sizing-and-limit-pins.md) | planned | 8 left |

> What was built before adoption is in
~~~

## Edit plan/26-forward-sim-runners-and-tripwires.md
~~~ old
- **A51** Tests pin the MU rows of the findings file (MU-A
  onward), at most 20, each named after its
~~~
~~~ new
- **A51** Tests pin the MU rows of the findings file (MU-A
  to MU-O; spec 28 takes MU-P to MU-Z), at most 20, each named after its
~~~

## Edit plan/26-forward-sim-runners-and-tripwires.md
~~~ old
| MU-A onward | 3 | new | 26.22 |
~~~
~~~ new
| MU-A to MU-O | 3 | new | 26.22 |
~~~

## Edit plan/26-forward-sim-runners-and-tripwires.md
~~~ old
  - Findings MU-A onward (the 15 most serious of 202 survivors
~~~
~~~ new
  - Findings MU-A to MU-O (the 15 most serious of 202 survivors
~~~

## Edit plan/AUDIT.md
~~~ old
- owner: accepted the call miss on 2026-12-07 (`/oversight`); A6 counts as met, spec 05 complete; ADR-0042 proposed.
~~~
~~~ new
- owner: accepted the call miss on 2026-12-07 (`/oversight`); A6 counts as met, spec 05 complete; ADR-0042 proposed.

### [ ] [needs-user-call] D?mu-cap: spec 26's "at most 20" survivor tests keeps to MU-A to MU-O; spec 28 has its own cap of 24 (26, 28)
- category: engineering
- context: audit file, section "MU, full run" (rows MU-P to MU-Z; "Whether to raise the cap or add a chunk is an engineering choice for a later plot"); plan spec 26 chunk 26.22 and A51; plan spec 28, Design.
- default taken: A51 is reworded to "MU-A to MU-O". Spec 28's 11 rows are outside that count and have at most 24 new tests of their own (about 20 are planned). Reason: the 20 was set from a sample for the 15 rows of the sample; a shared 20 leaves the six tier 2 rows of spec 28 no room. The cap is a size guard, not a target. Confidence 70. To change it: raise or lower the number in spec 28's A15, or fold the rows back into 26.22.

### [ ] [needs-user-call] D?spec28-lanes, D?mu-v-dial, D?mu-group: how spec 28 is ordered, grouped and what its order-cap test uses (28)
- category: engineering
- context: audit rows MU-P to MU-Z; plan spec 28 (all 11 rows are missing tests, the code is right in each); `config/limits.yaml` is not read by a new test and not changed.
- default taken: no Asap chunk and none held; tier 2 chunks 28.1 to 28.4 first, then 28.5 to 28.7, then the rerun 28.8. MU-V's test sets `max_order_pct` to 5 inside the test; the dial's value is the owner's (ADR-0027) and spec 28 proposes none. MU-S (the daily loss figure) is only pinned: the code matches `docs/specs/governor.md`, `docs/specs/alpaca-adapter.md` and ADR-0038, so nothing is held. If a test is red on today's code, the chunk parks and asks you.
~~~

## Decisions
- **D?mu-cap** · 2026-12-08 · (proposed) Spec 26's cap of 20 survivor tests covers MU-A to MU-O; spec 28's MU-P to MU-Z have their own cap of 24 new tests. *Why:* the 20 came from a sample of 15 rows; a shared cap would starve the six tier 2 rows. Confidence 70.
- **D?spec28-lanes** · 2026-12-08 · (proposed) Spec 28 has no Asap chunk and none held; tier 2 chunks first, the rerun last. *Why:* every row is a missing test and the code is right; waiting costs a later break going unseen, not a wrong number.
- **D?mu-v-dial** · 2026-12-08 · (proposed) The test for MU-V sets `max_order_pct` to 5 in its own limits and reads no config; no value is proposed for the owner's dial. *Why:* the cap is redundant at 100% (ADR-0027) and the dial is the owner's.
- **D?mu-group** · 2026-12-08 · (proposed) The 11 MU rows are grouped into seven test chunks and one rerun chunk by module and outcome. *Why:* one outcome each, as spec 26 grouped MU-A onward.
