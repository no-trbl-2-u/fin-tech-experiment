---
date: 2026-12-09
---

## Edit plan/README.md
~~~ old

> What was built before adoption is in
~~~
~~~ new
| 31 | The loop's plumbing checks itself: the paper run reconciles with the broker, a missed run raises an issue, the loop keeps what it learns, and `--now` is gone | [31-loop-plumbing.md](31-loop-plumbing.md) | planned | 7 left |

> What was built before adoption is in
~~~

## Edit plan/AUDIT.md
~~~ old
- owner: accepted the call miss on 2026-12-07 (`/oversight`); A6 counts as met, spec 05 complete; ADR-0042 proposed.
~~~
~~~ new
- owner: accepted the call miss on 2026-12-07 (`/oversight`); A6 counts as met, spec 05 complete; ADR-0042 proposed.

### [ ] [needs-user-call] D?spec31-lanes: no Asap and no Held chunk in spec 31; `--now` goes first in the spec (31)
- category: engineering
- context: plan spec 31; audit row S6-A (tier 1) and your answer of 2026-12-09 to spec 24's question 5 ("Remove it (Recommended)"), which is built as 31.1.
- default taken: 31.1 (remove `--now`) is first in the spec, then the reconcile caller (31.2), the two alarms (31.3, 31.4) and the learning log (31.5 to 31.7). No Asap line: the audit's re-test reaches S6-A only by breaking the skill's written rule, and spec 24's pending file already edits the Asap line. 31.1 is S and needs nothing; you may move it to the Asap lane. Confidence 70. 31.3 and 31.4 edit workflow files, which are yours to merge; they are not held.

### [ ] [needs-user-call] D?reconcile-caller, D?reconcile-start, D?reconcile-tolerance, D?fill-count: how the paper run checks itself against the broker (31)
- category: engineering
- context: audit rows S5-D and TW-4; plan spec 31, chunk 31.2 (needs 24.21 and 27.10); `docs/specs/reconcile.md`; ADR-0013, ADR-0037, ADR-0024.
- default taken: the paper run calls `reconcile` after `refresh_pending` and before it sizes orders, on dry and submit runs once a starting-cash note exists; a mismatch is a ledger record that the existing alert job turns into an issue, never a stop (75). The first submit run writes the $2,000 starting-cash note when the ledger has no note and no fill (80). Cash tolerance $1.00, quantity tolerance as `reconcile` has it (60). The daily page shows two counts, each beside the 30 of ADR-0037: the ledger's `fill` records of `alpaca_paper` (the rows `sim_gap` prices) and the distinct orders; which one the stage 3 gate reads is your question 1 below, with no default (80 that showing both is right). Spec 24 and spec 26 keep "Later" lines for a reconcile caller; this plot's pending file rewrites them to point at 31.2. A dry run's `reconcile` record is a report, not a safety note, so 25.24's read-only rule does not stop it. Whether a mismatch should block the next order is yours and is not built.

### [ ] [needs-user-call] D?alarm-where, D?alarm-age, D?alarm-verify-data: failure and missed-run alarms for the scheduled runs (31)
- category: engineering
- context: the analysis of 2026-12-08, Loop 1 "Repeat" and Loop 2; `docs/specs/daily-run.md` "Not covered"; plan spec 31, chunks 31.3 and 31.4; chunks 25.20 and 25.23 cover the paper run.
- default taken: one added job `alert` in `.github/workflows/daily-sim.yml` for a failed or cancelled run, and one added job `watch` in `.github/workflows/heartbeat.yml` for a day without a `daily-sim` result or a PC loop decision. No new workflow file: `tests/test_cloud_loop_workflows.py` allows only the loop's three beyond the five existing (80). An issue opens when the newest record is older than 4 days, not at exactly 4; the title carries no day count, so one issue is commented on each run (65). With the heartbeat at 14:17 UTC on weekdays, a run missed on a Tuesday after a Monday record is noticed the next Monday, about 6 days later at worst. The `alert` job is written between `sim` and `persist` in `daily-sim.yml`, so the test's hash of the `persist` slice does not change. `verify-data.yml` is manual only, so it gets no alarm (75). Both workflow edits are yours to merge; GitHub Actions and issues only, no new secret.

### [ ] [needs-user-call] Question 1: which count does the stage 3 gate read: fill records, distinct orders, or both? (31)
- category: product
- context: `CHARTER.md` s5 stage 3; ADR-0037 point 1 ("at least 30 paper fills"); plan spec 31, D?fill-count and chunk 31.2. A partial fill of an order is its own `fill` record, so 30 fill records can be fewer than 30 orders. Spec 31 builds the page line; spec 33's text defers this question to spec 31.
- options: (a) fill records of broker `alpaca_paper`, each partial fill counted; (b) distinct orders with at least one such fill; (c) both must reach 30.
- default taken: none. No favourite: it sets how much paper evidence stands before real money (rule 12). 31.2 shows both counts beside the 30 and gates nothing, so it waits for no answer.

### [ ] [needs-user-call] D?digest-keep, D?expected-form, D?limbs-on-kept, D?readback-sections: what the loop keeps to learn from (31)
- category: engineering
- context: the analysis of 2026-12-08, Loop 1 "Learn"; plan spec 31, chunks 31.5 to 31.7; spec 26's 26.12 and 26.26; ADR-0030, ADR-0036.
- default taken: one digest line a day in `log/scorecard.jsonl`, the scorecard's own numbers copied (70). An optional prediction on any decision line (`claim`, `horizon_sessions`, `confidence`), checked later with the scorecard's own return rule; it gates nothing (60). Limb values are not copied onto `kept` lines: 26.12 already writes them for every rule to `log/bar-watch.jsonl` (75). 26.26's weekly readback gains the prediction check, a post-mortem by regime tag and the digest's trend, with no new script (70). No rule, limit or bar threshold changes and no attempt is added.
~~~

## Decisions
- **D?spec31-lanes** · 2026-12-09 · (proposed) Spec 31 has no Asap and no Held chunk; 31.1 (remove `--now`) is first in the spec. *Why:* S6-A is reached only by breaking a written rule, and the Asap line is already edited by spec 24's pending file. Confidence 70.
- **D?reconcile-caller** · 2026-12-09 · (proposed) The paper run calls `reconcile` after `refresh_pending` and before sizing, on dry and submit runs once a starting-cash note exists; a mismatch is a `reconcile` record the alert job reports, never a stop. *Why:* the run already holds the broker, `alerts.py` already reads the record, and blocking an order would be a limit-like rule that is the owner's. Confidence 75.
- **D?reconcile-start** · 2026-12-09 · (proposed) The first submit run writes a $2,000 starting-cash note (broker `alpaca_paper`) when the ledger has no such note and no fill; a ledger with fills and no note is a mismatch. *Why:* a note written after fills would hide them (ADR-0024). Confidence 80.
- **D?reconcile-tolerance** · 2026-12-09 · (proposed) The caller's cash tolerance is $1.00 and its quantity tolerance is `reconcile`'s default. *Why:* nine-decimal fills against cents of cash drift by cents over 30 fills; a missed fill is hundreds of dollars; it sizes a report, not a limit. Confidence 60.
- **D?fill-count** · 2026-12-09 · (proposed) The daily page shows the ledger's `fill` records of `alpaca_paper` and the distinct orders among them, each beside the 30 of ADR-0037; it decides only what the page shows. Which count the stage 3 gate reads is the owner's (question 1, no favourite). *Why:* the reading sets how much paper evidence stands before real money, which is not a report size. Confidence 80 that showing both is right.
- **D?alarm-where** · 2026-12-09 · (proposed) The `daily-sim` failure alarm is an added job in `daily-sim.yml`; the missed-run checks are an added job in `heartbeat.yml`; no new workflow file. *Why:* the cloud-loop tests allow no fourth workflow file and an added job needs only a pin and one job-set test. Confidence 80.
- **D?alarm-age** · 2026-12-09 · (proposed) A missed-run issue opens when the newest record is older than 4 days, not when it is 4 days old; the daily-sim record is the `daily-sim` branch's newest commit time and the loop's is the date of the last decision line, taken as the end of that day. *Why:* 25.23's rule; it clears a three-day holiday weekend and notices a dead run within a week (about 6 days at worst: a Monday record is read at 23:59:59, 3.6 days old on Friday at 14:17 UTC, 6.6 days old the next Monday). Confidence 65.
- **D?alarm-verify-data** · 2026-12-09 · (proposed) `verify-data.yml` gets no alarm. *Why:* its only trigger is `workflow_dispatch`, so the person who starts it is watching it. Confidence 75.
- **D?digest-keep** · 2026-12-09 · (proposed) The loop keeps one digest line a day of the scorecard in `log/scorecard.jsonl`, values copied and nothing recomputed. *Why:* the scorecard file is deleted each run; a digest is read in one pass and cannot disagree with the forward files. Confidence 70.
- **D?expected-form** · 2026-12-09 · (proposed) A decision line may carry `expected`: `claim` (`beats_before` or `beats_benchmark`), `horizon_sessions` (1 to 252) and `confidence` (0 to 100), checked with the scorecard's return rule; it gates nothing. *Why:* a free-text expectation cannot be checked later. Confidence 60.
- **D?limbs-on-kept** · 2026-12-09 · (proposed) The bar's limb values are not copied onto `kept` lines. *Why:* 26.12's `log/bar-watch.jsonl` holds them for every rule, and a second copy could disagree. Confidence 75.
- **D?readback-sections** · 2026-12-09 · (proposed) Spec 26's weekly readback gains the prediction check, a post-mortem by regime tag and the digest's trend, in the same script. *Why:* 26.26 reads the post-mortem but reports nothing from it. Confidence 70.

## Edit plan/24-engine-audit-fixes.md
~~~ old
  split. S6-A, the sixth tier 1 row, is `known` and so a
  question.
~~~
~~~ new
  split. S6-A, the sixth tier 1 row, is `known` and so a
  question (answered 2026-12-09: chunk 31.1 of spec 31).
~~~

## Edit plan/24-engine-audit-fixes.md
~~~ old
    question about the evidence, not a limit. Default taken:
    none; no chunk. Spec 26's 26.15 adds a "first session after
    now" check, which `--now` still gets round.
~~~
~~~ new
    question about the evidence, not a limit. Default taken:
    none; no chunk (superseded by the answer below: chunk 31.1).
    Spec 26's 26.15 adds a "first session after
    now" check, which `--now` still gets round.
  - owner: (a) remove it, answered 2026-12-09; chunk 31.1.
~~~

## Edit plan/24-engine-audit-fixes.md
~~~ old
| S6-A | no chunk | question 5 |
~~~
~~~ new
| S6-A | chunk 31.1 (spec 31) removes `--now` | question 5, answered 2026-12-09: remove it |
~~~

## Edit plan/24-engine-audit-fixes.md
~~~ old
- A caller for `engine/reconcile.py` (S5-D, pull request 110).
  24.21 must land before, or with, any caller; otherwise the
  check raises a false alarm of about $98,000 every run.
~~~
~~~ new
- A caller for `engine/reconcile.py` (S5-D): spec 31's 31.2,
  which needs 24.21 (otherwise the check raises a false alarm of
  about $98,000 every run).
~~~

## Edit plan/26-forward-sim-runners-and-tripwires.md
~~~ old
   (S5-D, pull request 110). Until it lands, spec 25's alert
   chunks cannot raise `reconcile-mismatch`.
~~~
~~~ new
   (S5-D, pull request 110). Until it lands, spec 25's alert
   chunks cannot raise `reconcile-mismatch`. Spec 31's 31.2
   builds it.
~~~

## Edit plan/26-forward-sim-runners-and-tripwires.md
~~~ old
- A caller for `engine/reconcile.py` (TW-4): spec 24 "Later".
~~~
~~~ new
- A caller for `engine/reconcile.py` (TW-4): spec 31's 31.2.
~~~

## Edit plan/26-forward-sim-runners-and-tripwires.md
~~~ old
| TW-4 | 3 | none in the findings file | known: spec 24 "Later" (a caller for `engine/reconcile.py`, S5-D, pull request 110) |
~~~
~~~ new
| TW-4 | 3 | none in the findings file | known: spec 24 "Later" (a caller for `engine/reconcile.py`, S5-D, pull request 110); 31.2 |
~~~
