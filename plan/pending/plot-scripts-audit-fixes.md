---
date: 2026-12-08
---

## Edit plan/README.md
~~~ old

> What was built before adoption is in
~~~
~~~ new
| 25 | The loop's decision path, scorecard and paper path keep what they promise, each fix behind a test that failed first | [25-loop-and-paper-path-fixes.md](25-loop-and-paper-path-fixes.md) | planned | 28 left |
| 26 | The forward simulation, the research runners and the dashboard say what they did, and tripwires watch the loop | [26-forward-sim-runners-and-tripwires.md](26-forward-sim-runners-and-tripwires.md) | planned | 26 left |

> What was built before adoption is in
~~~

## Edit plan/README.md
~~~ old

**Held** (waits on a person's word; never picked until the
~~~
~~~ new
- **25.1** · scripts audit P1-A: a second loop run on one day can change the rules with no bar
- **25.2** · scripts audit P1-A, P1-C: a change the bar refused can still be pushed and trade
- **25.3** · scripts audit P4-A: pin and measure the fixed $2,000 paper sizing (no behaviour change)

**Held** (waits on a person's word; never picked until the
~~~

## Edit plan/README.md
~~~ old
- **14.6** · needs the owner's tax rate in `config/tax.yaml` · since: 2026-12-04 · until: the file exists · max_age: 14d
~~~
~~~ new
- **14.6** · needs the owner's tax rate in `config/tax.yaml` · since: 2026-12-04 · until: the file exists · max_age: 14d
- **25.8** · Q-count: how limb 1 counts a late rule's sessions changes how hard ADR-0036 is · since: 2026-12-08 · until: the owner answers Q-count · max_age: 14d
- **25.9** · question 9: a break in the decision chain, logged with or without the bar · since: 2026-12-08 · until: the owner answers question 9 · max_age: 14d
- **25.11** · question 6 (money): paper sizing, a fixed $2,000 or a stake that compounds; answer with ADR-0046 · since: 2026-12-08 · until: the owner answers question 6 · max_age: 14d
- **25.14** · question 8: a null fragile mark and ADR-0036 limb 6 · since: 2026-12-08 · until: the owner answers question 8 · max_age: 14d
- **25.22** · question 7: which pull requests are held for the owner (supersedes ADR-0033 point 3) · since: 2026-12-08 · until: the owner answers question 7 · max_age: 14d
- **26.10** · Q-count: step-6 backtests counted in N changes how hard ADR-0036 is · since: 2026-12-08 · until: the owner answers Q-count · max_age: 14d
~~~

## Edit plan/AUDIT.md
~~~ old
- owner: accepted the call miss on 2026-12-07 (`/oversight`); A6 counts as met, spec 05 complete; ADR-0042 proposed.
~~~
~~~ new
- owner: accepted the call miss on 2026-12-07 (`/oversight`); A6 counts as met, spec 05 complete; ADR-0042 proposed.

### [ ] [needs-user-call] Question 6: is the paper $2,000 a fixed size or a stake that compounds? Answer with ADR-0046, before 24.8 (25)
- category: money
- context: audit row P4-A; ADR-0024 ("caps buying power at $2,000"); ADR-0046 (Proposed, spec 24); spec 24's open question "Order sizing on the slice" is the same question, printed once in plan spec 25, Open questions. After 24.8 a slice that lost money and still sizes at $2,000 has full buys refused.
- options, from least to most money at work: (a) capped: the lower of the slice's equity and $2,000; (b) fixed $2,000 each day, as today, and the simulator gets a fixed-dollar mode; (c) a starting stake: sizing follows the slice's equity; (d) reset or close out the paper account so it holds only $2,000.
- default taken: none. No favourite: this is about your own money (interview rules, rule 12). Chunk 25.3 pins today's sizing and measures the drift between (b) and (c); 25.11 and spec 24's 24.8 are held on it.

### [ ] [needs-user-call] Question 7: should a pull request that changes the charter, limits, an ADR, a workflow or the stop flag be held for you? (25)
- category: product
- context: audit row P4-D; ADR-0033 point 3 (hold is plot files only); plan spec 25, Open questions; chunk 10.3.
- options: (a) `plot` only, as today; (b) also `CHARTER.md`, `config/limits.yaml`, ADRs, workflows and the removal of `config/STOP`; (c) those, plus `engine/governor.py`, `engine/overfit.py` and `scripts/loop_decision.py`. For (b) and (c): a hold in `scripts/pr_hold.py`, an automatic fail in the review, or both.
- default taken: none. Recommendation (c), as both a hold and a fail: those files set what counts as evidence and what a limit measures. A new ADR you set Accepted. Chunk 25.21 pins today's answers; 25.22 is held.

### [ ] [needs-user-call] Question 8: should a rule whose fragile mark is null pass ADR-0036's "not fragile" limb? (25)
- category: product
- context: audit row P1-F; `docs/specs/loop-log.md` "Evidence bar" ("not known is never a pass"); plan spec 25, Open questions.
- options: (a) no, null fails the limb; (b) yes, as today, and the spec is reworded; (c) yes, and the forward file writes a reason beside null.
- default taken: none. Recommendation (a). Chunk 25.7 pins today's answer; 25.14 is held.

### [ ] [needs-user-call] Question 9: may a break in the decision chain be logged without the bar? (25)
- category: product
- context: audit row P1-C; `docs/specs/loop-log.md` "Not covered"; plan spec 25, Open questions.
- options: (a) no, judge it as a change from the last logged rule, through the bar; (b) no, refuse it and leave the log for you; (c) yes, as today, and the line records the break.
- default taken: none. Recommendation (a). Chunk 25.2 stops a refused change from trading whatever the answer; 25.9 is held.

### [ ] [needs-user-call] Q-count: do step-6 backtests and a late-added rule's sessions count toward ADR-0036's numbers? (25, 26)
- category: product
- context: audit rows P1-B, P1-K, P5-C; `plan/ARCHIVE.md` 18.1 ("every evaluation is counted"); the daily-loop skill's step on generated rules; plan spec 25, Open questions. Both make the bar a little harder.
- options: (a) both: step-6 backtests pass `--trials`, and sessions count from first scoring, as returns; (b) count step-6 backtests only; (c) count sessions from first scoring only; (d) neither, both written down as known limits.
- default taken: none. Recommendation (a): both are what the plan already claims. Chunk 25.7 pins today's count; 25.8 and 26.10 are held.

### [ ] [needs-user-call] Q-bar (findings question 10): should ADR-0036's evidence bar change in any way? (25)
- category: product
- context: audit rows SIM-A to SIM-E (findings file, follow-up commit): with no true edge the bar as coded logs a change in up to a quarter (rules at Sharpe 0) or a half (rules at Sharpe 0.7) of paths within 500 sessions, passes a worse rule about as often as a clone, and re-runs a 0.95 test every session; plan spec 25, Open questions; spec 21 (paired test, open plot).
- options: (a) keep ADR-0036 and accept that the rule will not change within a year; (b) answer spec 24's S3-A question with its option (a) or (b), an even harder bar; (c) answer S3-A with its option (c), so near-copies cannot pass; (d) replace limb 4, by a new ADR, with a paired test once spec 21's 21.4 reports.
- default taken: 25.4 and 25.5 are built and nothing about the bar changes. No favourite among (a) to (d): they set how much risk of a false change you accept (interview rules, rule 12). On timing only, the recommendation is to decide once 25.5 and 21.4 have reported. Also recommended: spec 24's 24.5 lands after 25.5.

### [ ] [needs-user-call] Question 11: after a first change, is a challenger compared with the rule in force? (25)
- category: product
- context: audit row SIM-C; chunk 18.8 (the day-one shadow, by design); plan spec 25, Open questions; part of Q-bar.
- options: (a) the day-one shadow, as today; (b) the rule in force, the one the challenger would replace; (c) both must be beaten.
- default taken: none; no chunk. No favourite: each sets how hard the bar is after a first change (interview rules, rule 12). Chunk 25.5 pins today's behaviour.

### [ ] [needs-user-call] Question 13: what does the charter s6 review (about March 2027) judge? (25)
- category: product
- context: `CHARTER.md` s6; audit rows SIM-A, SIM-B; plan spec 25, Open questions. By design no rule can pass the bar before about March 2027 (60 forward sessions).
- options: (a) as written: "nothing passed" leads to a re-scope; (b) the bar's power and the plumbing, not a forward pass; (c) a later date.
- default taken: none; no chunk. No favourite: it is your goal and scope (interview rules, rule 12).

### [ ] [needs-user-call] Question 15: how much of the AI allowance goes to independent checks of the code? (25)
- category: money
- context: `CHARTER.md` s3; ADR-0009; the suite let 3 of 16 planted defects through and 202 of 791 mutants survived; this audit used about 5.4 to 7.3 million subagent tokens; plan spec 25, Open questions.
- options: (a) nothing beyond `pr-review`; (b) a monthly sliced audit with planted defects; (c) a second reviewer model on every pull request that touches `engine/` or `scripts/loop_*`.
- default taken: none; no chunk. No favourite: it spends your money (interview rules, rule 12).

### [ ] [needs-user-call] Q-secrets: should a daily simulation with no Alpaca secrets end red? (26)
- category: product
- context: audit row P3-E (the known half); `docs/experiments/analysis-loop-tightening-2026-12-08.md` "Loop 2: Gaps"; plan spec 26, Open questions.
- options: (a) red; (b) green, with a failure alarm on the loop's side; (c) leave as is.
- default taken: none; no chunk. Recommendation (a). Chunk 26.3 makes a stale benchmark red whatever the answer.

### [ ] [needs-user-call] Specs 25 and 26 cover the scripts side of the 2026-12-08 audit; known rows are questions (25, 26)
- category: product
- context: plan specs 25 and 26, "Finding to chunk"; the same scope rule as spec 24 (`new` and `known in part` are chunks). Rows SIM-, X-, PL-, CR-, MU-, TW- are in the findings file from its follow-up commit; their tiers are the file's (SIM-A to SIM-D tier 1, SIM-E tier 2, SIM-F tier 4; CR-A tier 2, CR-B to CR-F tier 4; PL-A to PL-C tier 3); MU-A onward (the 15 most serious of 202 survivors of 791 mutants) are taken as tier 3 until the file gives their tiers. The P4-G late-run path is spec 24's (24.2); 25.3's A6 is split into the sell, the buy and the sizing equity. The grid cutoff plant is not a finding (an existing test catches it).
- default taken: 28 chunks in spec 25 and 26 in spec 26, every one S or M, each proving its row with a failing test first. Dropped: the P4-G retry (D?p4g-no-retry), the "a refusal counts as a run" half of P4-I (not a defect), and a reconcile caller for TW-4 (spec 24 "Later"). Merged: the `daily-sim.yml` `ls-remote` fix into 26.5; the P4-A sizing case into 25.3, reused by 26.13.

### [ ] [needs-user-call] D?spec25-lanes and D?spec26-lanes: Asap only for P1-A, P1-C and the P4-A pins (25, 26)
- category: engineering
- context: plan specs 25 and 26, Design; `plan/README.md` lanes.
- default taken: Asap 25.1, 25.2, 25.3. Held 25.8, 25.9, 25.11, 25.14, 25.22, 26.10. 26.1 (dashboard key) first in table order, before the next check-in page is built. 26.2 (replay of stored rows) recommended before spec 24's numeric chunks; move it to Asap if you want that.

### [ ] [needs-user-call] D?same-day, D?chain-check, D?results-main: how the loop's push is tied to its log (25)
- category: engineering
- context: audit rows P1-A, P1-C, P1-G; plan spec 25 chunks 25.1 and 25.2; `.claude/skills/daily-loop/SKILL.md` steps 4 and 7.
- default taken: a same-day rerun with another rule is exit 2; `loop_decision.py --check-rules` runs before the commit and on exit 2 the rule is put back; result files are counted from a worktree of `origin/main`.

### [ ] [needs-user-call] D?fresh-forward and D?future-date: a stale forward file or a future date cannot carry a change (25)
- category: engineering
- context: audit row P1-D; plan spec 25 chunk 25.12.
- default taken: a forward file older than the last session before `--date` makes every limb "not known", so a change is refused and a kept line is still logged. It refuses on missing evidence and changes no threshold. A `--date` after today's New York date is refused.

### [ ] [needs-user-call] D?pm-previous, D?fence-spellings, D?recorded-date (25)
- category: engineering
- context: audit rows P1-E, P1-H, P1-J; plan spec 25 chunks 25.13, 25.25, 25.6.
- default taken: the post-mortem compares only with the same rule's older file; the fence refuses non-ASCII names, `:` in a path part and empty stdin; a registry line records the loop's `--date`.

### [ ] [needs-user-call] D?overfit-in-use, D?pbo-ties, D?pbo-both, D?helped-note: what the scorecard shows (25)
- category: engineering
- context: audit rows P2-B, P2-C, X-B, P2-G; plan spec 25 chunks 25.15, 25.16, 25.28.
- default taken: the overfit section names the rule in use; full ties give PBO null; `pbo_le_median` is shown beside `pbo`; `helped` says it leaves out the switch's cost. None of these is in the bar.

### [ ] [needs-user-call] D?bar-sim-copy, D?bar-sim-cells, D?bar-sim-bounds, D?bar-sim-output: the evidence-bar simulation harness (25)
- category: engineering
- context: audit rows SIM-A to SIM-F; plan spec 25 chunks 25.4 and 25.5.
- default taken: a vectorised copy proven equal to `evidence()`; fixed CI cells and seed; bounds describe today's rates and are not targets; raw output in a folder `from_results_dir` does not count.

### [ ] [needs-user-call] D?pin-first and D?drift-measure: pins and a measurement before any owner answer (25)
- category: engineering
- context: audit rows P4-A, P4-D, P1-B, P1-C, P1-F; plan spec 25 chunks 25.3, 25.7, 25.21.
- default taken: today's answers are pinned in tests; the sizing drift is measured on 20 seeded synthetic paths and chooses nothing.

### [ ] [needs-user-call] D?held-symbol, D?order-final-alert, D?alert-reasons: the paper run and its alerts (25)
- category: engineering
- context: audit rows P4-B, P4-C, P4-F, P4-H, P4-L; plan spec 25 chunks 25.17, 25.18, 25.20.
- default taken: an old symbol this ledger bought is sold in full; one it never bought is left alone and noted; rejected, expired and canceled orders alert; alert reasons are fixed words.

### [ ] [needs-user-call] D?ls-remote-exit and D?heartbeat: workflow edits you merge (25, 26)
- category: engineering
- context: audit rows P4-E, P4-I; plan spec 25 chunks 25.19, 25.23; spec 26 chunk 26.5; `paper-run.yml`, `daily-sim.yml`, `heartbeat.yml`.
- default taken: only `ls-remote` exit 2 means "no branch"; any other failure stops the step. The heartbeat runs on weekdays with a 4-day limit.

### [ ] [needs-user-call] D?decision-after-guard, D?dry-readonly, D?p4g-no-retry: what a paper run writes (25)
- category: engineering
- context: audit rows X-E, X-F, P4-G; plan spec 25 chunk 25.24; spec 24 chunks 24.2 and 24.9.
- default taken: a refused run writes no decision; a dry run writes no safety notes; after a send that raised and was not received, the same signal bar is not sent again (one missed session, never a double order).

### [ ] [needs-user-call] D?fwd-stale-exit, D?fwd-notrun-shape, D?warmup-pure: what the forward simulation refuses (26)
- category: engineering
- context: audit rows P3-A, P3-E, P3-F, P3-G, P3-K; plan spec 26 chunks 26.3 and 26.4; spec 20 chunk 20.6.
- default taken: a stale benchmark ends the run red with no file; a candidate that cannot be scored is listed as not run, in 20.6's shape.

### [ ] [needs-user-call] D?sim-keep-main-config, D?sim-keep-first, D?sim-symbol-list, D?gap-day-file (26)
- category: engineering
- context: audit rows P3-B, P3-C, P3-D, P3-H; plan spec 26 chunks 26.5 to 26.7.
- default taken: main's config stays when `paper-config` lacks a file; the first forward file of a date is the record and a rerun is saved beside it; one symbol list; the gap report prices from the first file that held the session, with its costs.

### [ ] [needs-user-call] D?export-strict, D?ai-write-atomic, D?ai-next-session (26)
- category: engineering
- context: audit rows P3-I, P3-J; plan spec 26 chunks 26.14 and 26.15.
- default taken: an unmatched combination is an error; an AI decision file is written whole and only for the next session.

### [ ] [needs-user-call] D?dash-row-key, D?dash-gate-stored, D?dash-tax-grid: the check-in dashboard (26)
- category: engineering
- context: audit rows P5-A, P5-B, P5-D; plan spec 26 chunks 26.1 and 26.8.
- default taken: a row is keyed by its whole setting; the pass mark is the stored `gate_pass`; after-tax is the grid's own figure. Stored pages are not rewritten.

### [ ] [needs-user-call] D?trials-order, D?loo-gate, D?verify-end, D?cross-tol, D?cross-window, D?adj-known-only: the research runners (26)
- category: engineering
- context: audit rows P5-C, P5-E to P5-I; plan spec 26 chunks 26.9, 26.16 to 26.19.
- default taken: tries are counted before the result is written; the leave-one-year-out gate has the CVaR limb; `verify-data` never fetches past 2024-12-02; equal gaps pass and the window is compared when given; only two known, different adjustments are refused. No limit changes.

### [ ] [needs-user-call] D?crypto-clip, D?grid-repeat, D?governor-cent: three changes to simulated numbers (26)
- category: engineering
- context: audit rows X-A, X-C, X-D; plan spec 26 chunks 26.11, 26.23, 26.24; `engine/broker.py`, `engine/grid.py`, `engine/governor.py`.
- default taken: a crypto buy short of cash is clipped like an equity buy (if grid 0012's verdict flips on rerun, the chunk asks you first); a repeated grid entry is refused; the drawdown is compared at 9 decimals so an exact fall reads as exact. No limit value or threshold changes.

### [ ] [needs-user-call] D?readings-follow-code, D?pin-bite, D?replay-rows: tests and spec text, no number moves (26)
- category: engineering
- context: audit rows CR-A to CR-F, PL-A to PL-C, MU-A onward, TW-3; plan spec 26 chunks 26.2, 26.20, 26.22, 26.25.
- default taken: the specs follow the code where a clean-room build had to read it; each pin is shown red on its planted line in the pull request; three stored rows are replayed in CI.

### [ ] [needs-user-call] D?watch-thresholds, D?watch-weights, D?loop-from-main, D?readback-form: the loop's tripwires (26)
- category: engineering
- context: audit rows TW-1, TW-2, TW-5, TW-6; plan spec 26 chunks 26.12, 26.13, 26.21, 26.26.
- default taken: flags at 0.2 of limb 4 and $40 of paper gap, reported only; the forward file stores each rule's weights; the loop runs scripts from a worktree of `origin/main`; a weekly readback step. None changes a rule.
~~~

## Decisions
- **D?spec25-lanes** · 2026-12-08 · (proposed) Asap only for spec 25's P1-A, P1-C and P4-A pins (25.1 to 25.3); five chunks held on owner questions; every chunk S or M. *Why:* only those tier 1 rows reach a path that runs every day and need no owner step.
- **D?same-day** · 2026-12-08 · (proposed) On a logged date, `loop_decision.py` exits 10 only when `--after` is the last line's rule; otherwise exit 2, nothing written. *Why:* exit 10 reads "nothing to do", which is false when the rules file changed (P1-A).
- **D?chain-check** · 2026-12-08 · (proposed) `loop_decision.py --check-rules` ties `paper_rules.yaml` to the log and runs before the skill commits. *Why:* already on the allow-list; no hook is armed on the PC (P1-A, P1-C).
- **D?results-main** · 2026-12-08 · (proposed) The skill counts result files from a worktree of `origin/main` made in the same run. *Why:* the script stays free of git (P1-G).
- **D?fresh-forward** · 2026-12-08 · (proposed) A forward file older than the last session before `--date` cannot carry a change; a kept line is still logged. *Why:* it refuses on missing evidence and changes no threshold of the bar (P1-D).
- **D?future-date** · 2026-12-08 · (proposed) `--date` after today's New York date is refused by `loop_decision.py` and `loop_idea.py`. *Why:* a future line wedges the next real day (P1-D).
- **D?pm-previous** · 2026-12-08 · (proposed) The post-mortem compares only with the same rule's post-mortem from an older or equal file. *Why:* the file is information only; "nothing new" is safer than a wrong "new worst day" (P1-E).
- **D?fence-spellings** · 2026-12-08 · (proposed) The fence refuses non-ASCII names, `:` in a path part and empty stdin. *Why:* the loop's own names are plain ASCII (P1-H).
- **D?recorded-date** · 2026-12-08 · (proposed) A registry line's `recorded` is the caller's date; `loop_decision.py` passes `--date`. *Why:* the loop's date is what every other field of the day uses (P1-J).
- **D?overfit-in-use** · 2026-12-08 · (proposed) The scorecard's overfit section takes the rule in use from `rule_in_use`, the luck panel's source. *Why:* one rule in use per page (P2-B).
- **D?pbo-ties** · 2026-12-08 · (proposed) Full ties out of sample give PBO null with a note; partial ties keep today's numbers. *Why:* "not known is never a pass"; 0.0 reads as no overfitting (P2-C).
- **D?pbo-both** · 2026-12-08 · (proposed) The scorecard shows `pbo` and `pbo_le_median` side by side and changes no number. *Why:* the smallest change that shows the odd-count effect (X-B).
- **D?helped-note** · 2026-12-08 · (proposed) `helped` gets a note that it leaves out the switch's cost and tax, not an estimate. *Why:* there are no switch fills to cost (P2-G).
- **D?bar-sim-copy** · 2026-12-08 · (proposed) The bar harness runs a vectorised copy of `evidence()` proven equal to it on seeded cases. *Why:* the real function is too slow for CI at thousands of paths (SIM).
- **D?bar-sim-cells** · 2026-12-08 · (proposed) Fixed CI cells (no edge, edge, worse; K 1 and 5; N K+1 and 168; 60, 250, 500 looks) at seed 20261208. *Why:* the cells both overnight simulations agree on (SIM).
- **D?bar-sim-bounds** · 2026-12-08 · (proposed) The harness bounds describe today's rates with a 99.9% band and are not targets. *Why:* a target would set how hard ADR-0036 is, the owner's call (SIM).
- **D?bar-sim-output** · 2026-12-08 · (proposed) Harness output goes in `results/analysis-bar-sim-<date>/`. *Why:* `from_results_dir` does not count a folder into N (SIM).
- **D?pin-first** · 2026-12-08 · (proposed) Where a fix needs the owner, pins and a measurement are built now and the change is held. *Why:* the later change is then deliberate (P4-A, P4-D, P1-B, P1-C, P1-F).
- **D?drift-measure** · 2026-12-08 · (proposed) The sizing drift is measured on 20 seeded synthetic paths of 250 days and chooses nothing. *Why:* clear of real data and the holdout (P4-A).
- **D?held-symbol** · 2026-12-08 · (proposed) An old symbol this ledger bought is priced from its own bar and sold in full; one it never bought is left alone and noted. *Why:* a rule change must not stop every run (P4-B).
- **D?order-final-alert** · 2026-12-08 · (proposed) An `order_final` note rejected, expired or canceled is an `order-ended` alert. *Why:* an order counted as sent did not trade (P4-C).
- **D?alert-reasons** · 2026-12-08 · (proposed) `scripts/alerts.py` takes fixed reason words, never free text from a log. *Why:* the issue body carries only whitelisted fields (P4-F, P4-H, P4-L).
- **D?ls-remote-exit** · 2026-12-08 · (proposed) Only `git ls-remote --exit-code` exit 2 falls back as "no branch"; any other failure stops the step. *Why:* a network error must not start an empty ledger or score the wrong rules (P4-E).
- **D?heartbeat** · 2026-12-08 · (proposed) The heartbeat runs Monday to Friday with a 4-day limit. *Why:* the longest normal gap is under 4 whole days; weekly at 8 days noticed 9 to 14 days late (P4-I).
- **D?decision-after-guard** · 2026-12-08 · (proposed) The paper run writes its `decision` after the repeat guard. *Why:* a refused run is not a decision to send (X-E).
- **D?dry-readonly** · 2026-12-08 · (proposed) A dry run reads the de-risk state without writing safety notes. *Why:* a dry run writes one decision and sends nothing (X-F).
- **D?p4g-no-retry** · 2026-12-08 · (proposed) After a send that raised and was not received, the same signal bar is not sent again. *Why:* one missed session is safer than a double order; 24.2 and 24.9 close the rest of P4-G.
- **D?spec26-lanes** · 2026-12-08 · (proposed) Spec 26 has no Asap chunk; 26.1 is first in table order and 26.2 is recommended before spec 24's numeric chunks. *Why:* no spec 26 row is tier 1 on a daily path.
- **D?fwd-stale-exit** · 2026-12-08 · (proposed) A benchmark whose last bar is not the last completed session makes the forward simulation exit non-zero with no file. *Why:* a stale file named for today reads as normal (P3-E, P3-A).
- **D?fwd-notrun-shape** · 2026-12-08 · (proposed) A stock candidate that cannot be scored uses 20.6's "not run" shape. *Why:* one shape for every reader (P3-A, P3-F, P3-K).
- **D?warmup-pure** · 2026-12-08 · (proposed) "Bars a rule needs" is a pure function in `engine/warmup.py`. *Why:* `engine/paper_rules.py` is edited by three other chunks (P3-F).
- **D?sim-keep-main-config** · 2026-12-08 · (proposed) The daily-sim step keeps main's file when `paper-config` lacks it. *Why:* `> file || true` empties the file before it fails (P3-C).
- **D?sim-keep-first** · 2026-12-08 · (proposed) The first forward file of a date is the record; a rerun is saved beside it. *Why:* a decision's input must read back as it was (P3-D).
- **D?sim-symbol-list** · 2026-12-08 · (proposed) The daily-sim fetch list comes from `forward_sim.py --list-symbols`. *Why:* one source for what is scored and fetched (P3-H).
- **D?gap-day-file** · 2026-12-08 · (proposed) The gap report prices a session from the first forward file that held it, with that file's costs. *Why:* no dividend after the session has moved that open (P3-B).
- **D?export-strict** · 2026-12-08 · (proposed) `export_curves.py` treats an unmatched combination as an error. *Why:* its own text says it stops (P3-I).
- **D?ai-write-atomic** · 2026-12-08 · (proposed) An AI decision file is written beside the folder and linked in, failing if the name exists. *Why:* a half file must never reach `load_dir` (P3-J).
- **D?ai-next-session** · 2026-12-08 · (proposed) An AI decision is for the first session opening after `now`. *Why:* ADR-0034 describes one file before the next session (P3-J).
- **D?dash-row-key** · 2026-12-08 · (proposed) A dashboard row and curve are keyed by the whole combination without `cost_multiplier`. *Why:* any new dial is in the key with no template edit (P5-A).
- **D?dash-gate-stored** · 2026-12-08 · (proposed) The page's pass mark is the stored `gate_pass`. *Why:* it is the gate the grid ran, on unrounded numbers (P5-B).
- **D?dash-tax-grid** · 2026-12-08 · (proposed) The page's after-tax figure is the grid's own. *Why:* one definition (P5-D).
- **D?trials-order** · 2026-12-08 · (proposed) Registry lines are appended before the result file is written. *Why:* the other order leaves a file the rerun refuses (P5-H).
- **D?loo-gate** · 2026-12-08 · (proposed) The leave-one-year-out gate uses the grid's CVaR limb, and N is an argument. *Why:* one gate (P5-E).
- **D?verify-end** · 2026-12-08 · (proposed) `verify-data` fetches to the earlier of yesterday and 2024-12-02. *Why:* the verified file stops there and the holdout stays sealed (P5-F).
- **D?cross-tol** · 2026-12-08 · (proposed) Cross-check gaps are compared at 6 decimals. *Why:* a gap equal to the limit must pass; no limit changes (P5-G).
- **D?cross-window** · 2026-12-08 · (proposed) An optional QuantConnect window and capital are compared and block on a difference. *Why:* the same window is assumed, never checked (P5-G).
- **D?adj-known-only** · 2026-12-08 · (proposed) Loaders refuse only two known, different adjustments; a file with no meta loads. *Why:* history stays readable (P5-I).
- **D?crypto-clip** · 2026-12-08 · (proposed) A crypto buy short of cash at the open is clipped to the cash like an equity buy. *Why:* a refused buy leaves a trend rule in cash for a month (X-A).
- **D?readings-follow-code** · 2026-12-08 · (proposed) For CR-A to CR-F the spec text follows the code. *Why:* no number moves; the clean-room build matched only on the code's reading.
- **D?pin-bite** · 2026-12-08 · (proposed) A pin is proved red on its planted line in the pull request; no mutation harness in the suite. *Why:* the suite stays fast (PL, MU).
- **D?grid-repeat** · 2026-12-08 · (proposed) A repeated grid entry or dial value is refused at load. *Why:* each combination is one attempt (X-C).
- **D?governor-cent** · 2026-12-08 · (proposed) `drawdown_pct` is compared at 9 decimals; no limit or threshold changes. *Why:* an exact fall to the cent must read as exact (X-D).
- **D?replay-rows** · 2026-12-08 · (proposed) Three stored rows are replayed in CI; moved figures are listed in `tests/golden/moved.json`. *Why:* a net for numeric changes, under a minute (TW-3).
- **D?watch-thresholds** · 2026-12-08 · (proposed) Tripwire flags at 0.2 of limb 4 and $40 of paper gap; flags stop nothing. *Why:* the pre-mortem's figures (TW-1, TW-2).
- **D?watch-weights** · 2026-12-08 · (proposed) The forward file stores each rule's weights per session for the paper check. *Why:* the check must read files only (TW-2).
- **D?loop-from-main** · 2026-12-08 · (proposed) The daily loop runs its scripts from a worktree of `origin/main`. *Why:* a merged fix then runs the next day (TW-5).
- **D?readback-form** · 2026-12-08 · (proposed) The log readback is a script plus a weekly skill step. *Why:* it reads files the loop already has open (TW-6).
