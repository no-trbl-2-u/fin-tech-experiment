---
date: 2026-12-08
---

## Edit plan/README.md
~~~ old
| 20 | Crypto rules run in the daily simulation, and the simulation runs once after 00:00 UTC | [20-crypto-forward-sim.md](20-crypto-forward-sim.md) | planned | 9 left |
~~~
~~~ new
| 20 | Crypto rules run in the daily simulation, and the simulation runs once after 00:00 UTC | [20-crypto-forward-sim.md](20-crypto-forward-sim.md) | planned | 9 left |
| 24 | The defects the 2026-12-08 engine audit found are fixed, each behind a test that failed first | [24-engine-audit-fixes.md](24-engine-audit-fixes.md) | planned | 29 left |
~~~

## Edit plan/README.md
~~~ old
needs are done):

- (none yet)
~~~
~~~ new
needs are done):

- **24.1** · engine audit S1-H: the paper run reads week-ends a session late
- **24.2** · engine audit S5-C: a second paper run repeats the order
- **24.3** · engine audit S4-A: an unread rule key trades the default rule
- **24.4** · engine audit S4-A: a repeated key or `010` in a rules file
- **24.29** · engine audit S3-A: tests pin today's two failure cases (no code change)
- **24.6** · engine audit S5-A: measure the $2,000 slice (no behaviour change)
~~~

## Edit plan/README.md
~~~ old
- **14.6** · needs the owner's tax rate in `config/tax.yaml` · since: 2026-12-04 · until: the file exists · max_age: 14d
~~~
~~~ new
- **14.6** · needs the owner's tax rate in `config/tax.yaml` · since: 2026-12-04 · until: the file exists · max_age: 14d
- **24.5** · engine audit S3-A fix: changes how hard ADR-0036 limb 4 is · since: 2026-12-08 · until: the owner answers the S3-A question · max_age: 14d
- **24.8** · changes what the paper governor measures: needs ADR-0046 Accepted and the owner's answer to the order-sizing question (spec 25 question 6) · since: 2026-12-08 · until: ADR-0046 is Accepted and question 6 is answered · max_age: 14d
~~~

## Edit plan/AUDIT.md
~~~ old
- owner: accepted the call miss on 2026-12-07 (`/oversight`); A6 counts as met, spec 05 complete; ADR-0042 proposed.
~~~
~~~ new
- owner: accepted the call miss on 2026-12-07 (`/oversight`); A6 counts as met, spec 05 complete; ADR-0042 proposed.

### [ ] [needs-user-call] ADR-0046 (in paper, the limits measure the $2,000 slice) is Proposed (24)
- category: product
- context: your answer in the question dialog of 2026-12-08 to the engine audit's S5-A; `docs/adr/0046-paper-limits-measure-the-slice.md`; plan spec 24.
- options: (a) accept it as written; (b) accept it with a different peak or tolerance; (c) reject it: the limits keep measuring the whole account.
- default taken: none. No favourite: it sets what a limit measures (interview rules, rule 12). Chunk 24.8 is in the Held lane until you set ADR-0046 Accepted and answer question 6 (spec 25). Chunk 24.6 only measures and notes the slice and is built before.

### [ ] [needs-user-call] Spec 24 covers the 42 audit rows tagged new or known in part; the 25 known rows are questions (24)
- category: product
- context: your answer of 2026-12-08; plan spec 24, "Finding to chunk" and "Open questions".
- default taken: 29 chunks (28 close audit rows; 24.7 is the latch dependency of S5-A); S4-A and S5-A are each split across two chunks by their parts; every chunk proves its row with a failing test first.

### [ ] [needs-user-call] Order sizing on the slice is the audit's question 6: see that row (spec 25) (24)
- category: money
- context: `scripts/daily_paper_run.py:142` sizes on `min(account equity, 2000)`, always $2,000 on a $100,000 account; plan spec 24, Open questions. The options are in the row "Question 6" from spec 25's pending file, printed once there.
- default taken: none. No favourite: it is about your own money (interview rules, rule 12). No chunk of spec 24 touches the sizing line; 24.8 is held on it.

### [ ] [needs-user-call] Question 2: is the 3% daily loss stop a share of the day's starting equity or of current equity? (24)
- category: money
- context: audit row S2-F (known); `docs/specs/governor.md:174`; plan spec 24, Open questions.
- options: (a) the day's starting equity; (b) current equity, as today.
- default taken: none; no chunk. No favourite: it sets what a limit measures (interview rules, rule 12).

### [ ] [needs-user-call] Question 3: should the risk-per-trade limit apply in simulation, where orders carry no stop price? (24)
- category: money
- context: audit row S2-H (known); `docs/specs/governor.md:57`, `:143`; plan spec 24, Open questions. Today the limit never binds in a backtest.
- options: (a) yes: simulated orders get a stop price and the limit is checked; (b) no, as today.
- default taken: none; no chunk. No favourite: it sets what a limit measures (interview rules, rule 12).

### [ ] [needs-user-call] Question 4: should the "holdout used once" rule be enforced in code before the holdout is opened? (24)
- category: product
- context: audit row S4-C; plan spec 24, Open questions and chunk 24.17. The row D?holdout-guards carries the engineering half (the guard is built, nothing calls it).
- options: (a) yes: the reader, when it is built, must call 24.17's guard; (b) no: the rule stays written down only.
- default taken: 24.17 builds the guard; arming a reader stays yours. No favourite: the holdout is yours to open.

### [x] [needs-user-call] Question 5: should `--now` be removed from `scripts/ai_decision.py`? (24)
- category: engineering
- context: audit row S6-A (tier 1, known); `docs/specs/ai-trader.md:51`; `plan/AUDIT.md` row 12.1; plan spec 24, Open questions. Spec 26's 26.15 adds a "first session after now" check, which `--now` still gets round.
- options: (a) remove it; (b) keep it, for a use you name.
- default taken: none; no chunk (superseded by the owner's answer below: chunk 31.1). Recommendation (a), unless you have a use: with `--now` a decision can be dated after the fact and still be scored.
- owner: answered on 2026-12-09, "Remove it (Recommended)": (a). Built as chunk 31.1 (spec 31).

### [ ] [needs-user-call] D?paper-run-order: spec 24's flag and repeat-guard chunks land before chunk 20.4 (24)
- category: engineering
- context: plan spec 24, Design; spec 20 chunk 20.4 and its A6.
- default taken: 24.1 then 24.2 in the Asap lane, before 20.4. After them, A6's "same answer at 23:43 and 01:15 UTC" holds by construction; 20.4 only moves the cron. Spec 20 is not edited; you may trim A6.

### [ ] [needs-user-call] S3-A: how should the luck limb's spread of Sharpes be set? It changes how hard ADR-0036 limb 4 is (24)
- category: product
- context: audit row S3-A; ADR-0036 limb 4; plan spec 24, Open questions, which lists the facts and options. Today the spread comes from the few forward-file rules, the challenger among them: near-copies switch the deflation off (0.79 against 0.008 at N=1000 in the proof), and a lone strong challenger raises its own bar. A spread from the N counted trials with a 1/(T-1) floor would need an annual Sharpe of about 9.2 at 60 sessions, 4.4 at 250 and 3.1 at 500 (N=154, no skew); at an effective N of 11, about 6.9, 3.3 and 2.3. The 0.95 bar and N are unchanged in every option.
- options: (a) counted trials with the floor; (b) the same at the effective N; (c) today's spread without the challenger, refusing to judge with too few unlike rules; (d) leave it as a known limit.
- default taken: none. Chunk 24.5 is held and the code stays as it is; chunk 24.29 pins today's behaviour in tests.

### [ ] [needs-user-call] D?audit-known-split: S4-D stays a question; S4-I is chunked for the registry only (24)
- category: engineering
- context: plan spec 24, Open questions; `engine/trials.py` `identity`; `docs/specs/loop-log.md` registry section.
- default taken: no chunk for S4-D (reruns with another end, capital or costs count once) or for the decision log's two-writer case.

### [ ] [needs-user-call] D?prove-or-close: a row that cannot be reproduced closes as "not reproduced" with no code change (24)
- category: engineering
- context: S6-H and S4-K have no proof script; plan spec 24, Decisions made upfront 4.
- default taken: the chunk writes the failing test first; if it cannot fail, the row is recorded as not reproduced in `docs/experiments/` and no code changes.

### [ ] [needs-user-call] D?one-bar-check: one "high below low" check for the fetch and the loader (24)
- category: engineering
- context: audit rows S6-K and S1-G; plan spec 24 chunk 24.11.
- default taken: one chunk; `engine/fetch.py` `validate_rows` and `engine/data.py` `validate_bars` share the check.

### [ ] [needs-user-call] D?lenient-history and D?rules-strict: stricter checks never make stored history unreadable (24)
- category: engineering
- context: plan spec 24 chunks 24.3, 24.4, 24.22, 24.23, 24.8; the `paper-config` branch's decision and trial lines; ledger `safety_peak` notes.
- default taken: strict where a rule or line is written or loaded from a rules file; lenient where stored history is read, with a history test per chunk. The first daily simulation after 24.3 is watched: a `paper-config` candidate with an unread key would now stop it, naming the file and line.

### [ ] [needs-user-call] D?spec24-lanes: Asap only for the tier 1 chunks that need no owner step; every chunk S or M (24)
- category: engineering
- context: plan spec 24, Design; `plan/README.md` lanes.
- default taken: Asap 24.1 to 24.4, 24.29 and 24.6; 24.8 held for ADR-0046 and 24.5 for your S3-A answer; the rest anytime in tier order.

### [ ] [needs-user-call] D?paper-next-session: the paper run's week-end and month-end flags come from the next session (24)
- category: engineering
- context: audit row S1-H; plan spec 24 chunk 24.1.
- default taken: the next XNYS session after the last bar, as the simulator does; with no calendar, the next weekday (a test names the holiday case it misses). The paper account then acts on a rescale one session earlier, matching the simulator.

### [ ] [needs-user-call] D?repeat-key: the paper repeat-order guard is keyed on the signal bar, and open orders count in sizing (24)
- category: engineering
- context: audit row S5-C; plan spec 24 chunk 24.2.
- default taken: a second run that sees the same last bar sends nothing, across 00:00 UTC and across a market holiday.

### [ ] [needs-user-call] D?slice-basis and D?slice-peak: how the slice's equity and peak are worked out (24)
- category: engineering
- context: ADR-0046; plan spec 24 chunks 24.6 and 24.8.
- default taken: slice equity is $2,000 plus its own profit and loss, rebuilt from the ledger's fills at the broker's prices; today's loss is the account's dollar change; a new `safety_peak_slice` note, old `safety_peak` notes no longer set the peak; fail closed if ledger and broker positions differ.

### [ ] [needs-user-call] D?latch-in-ledger: a halt or permanent stop must survive a fresh runner, which changes how you clear one (24)
- category: engineering
- context: scripts audit 2026-12-08: latches are files beside the ledger that `paper-run.yml` does not keep, and `Safety._scan` ignores its own `safety_latch_set` note; plan spec 24 chunk 24.7; the open row "How you clear a latched halt or permanent stop".
- default taken: a latch is set if its file is there or the ledger holds a set note with no later clear note; you clear it by deleting the file and, for the paper-run branch, by an owner-only script that appends the clear note.

### [ ] [needs-user-call] D?submit-unknown: a paper send that raised is looked up again by client order id (24)
- category: engineering
- context: audit row S5-B; plan spec 24 chunk 24.9. Not checked against the real Alpaca library.
- default taken: a note "submit outcome unknown", never a refusal; `refresh_pending` finds it or closes it as not received.

### [ ] [needs-user-call] D?bootstrap-circular and D?regime-prior-close (24)
- category: engineering
- context: audit rows S3-B and S3-E; plan spec 24 chunks 24.13 and 24.14.
- default taken: both block bootstraps wrap; stored result files are not rewritten. The post-mortem shows the regime of the close before a bad day.

### [ ] [needs-user-call] D?strategy-inputs and D?whole-share-cut (24)
- category: engineering
- context: audit rows S1-E, S1-A, S1-I, S1-B, S1-D; plan spec 24 chunks 24.15 and 24.18.
- default taken: a missing month in a look-back holds cash; `VolTarget` uses 365 periods a year for a pair; equal closes give weight 0; whole-share buys are cut to whole shares in `run` and `run_multi`; the fractional path is unchanged.

### [ ] [needs-user-call] D?sim-broker-checks: fill price, $1 minimum at the fill, no order row for a broker refusal (24)
- category: engineering
- context: audit rows S2-A, S2-B, S2-D, S2-E; plan spec 24 chunk 24.19.
- default taken: an exit under $1 is still refused, as Alpaca does; a refused order still uses a daily order slot.

### [ ] [needs-user-call] D?trial-registry: one canonical rule form, tuning lines past 2024-12-02 refused on append, a lock (24)
- category: engineering
- context: audit rows S4-F, S4-G, S4-E, S4-J, S4-I; plan spec 24 chunks 24.22 to 24.24.
- default taken: stored keys in the old spelling still read; the window check applies on append only, never to forward lines; a stale lock is reported, never removed.

### [ ] [needs-user-call] D?fetch-checks: what the daily fetch refuses and what it only warns about (24)
- category: engineering
- context: audit rows S6-K, S1-G, S6-I, S6-L, S6-M; plan spec 24 chunks 24.11 and 24.12.
- default taken: high below low refused; out-of-range rows trimmed; a forming bar dropped; gaps and a late start are warnings, so the daily fetch does not stop; data and meta written as a pair with a sha256.

### [ ] [needs-user-call] D?holdout-guards: the results guard, a "used once" guard nothing calls yet, a safe seal (24)
- category: engineering
- context: audit rows S4-B, S4-C, S4-K (the audit's question 4); plan spec 24 chunks 24.16, 24.17, 24.25.
- default taken: the "used once" guard is built as a pure function; arming a holdout reader stays yours. No test opens the sealed file.

### [ ] [needs-user-call] D?options-guards: no option bought on its expiry day for nothing; an unadjusted-bars check (24)
- category: engineering
- context: audit rows S6-G, S6-H; plan spec 24 chunk 24.26; `docs/specs/options-fill.md`.
- default taken: buys on or after expiry and fills at 0 or less refused; marks and settlement unchanged; the bars check is a pure function for the future option runner.
~~~

## Decisions
- **D?paper-run-order** · 2026-12-08 · (proposed) Spec 24's 24.1 (paper flags) then 24.2 (repeat guard) land before chunk 20.4, which then only moves the cron. *Why:* both edit `scripts/daily_paper_run.py`, and after them the flags and the guard no longer read the clock.
- **D?audit-known-split** · 2026-12-08 · (proposed) S4-D stays a question; S4-I is chunked for the registry half only. *Why:* the owner's scope keeps `known` parts as questions.
- **D?prove-or-close** · 2026-12-08 · (proposed) A finding a chunk cannot reproduce with a failing test is recorded as not reproduced in `docs/experiments/` and no code changes. *Why:* findings are reference material (ADR-0001).
- **D?one-bar-check** · 2026-12-08 · (proposed) The fetch and the loader share one "high below low" check, in one chunk. *Why:* S6-K and S1-G are the same defect at two doors.
- **D?lenient-history** · 2026-12-08 · (proposed) A stricter check never makes stored decision lines, trial lines or ledger notes unreadable; each such chunk has a history test. *Why:* one stored line turned strict would block the decision log or the registry.
- **D?rules-strict** · 2026-12-08 · (proposed) One strict reader for rules files refuses an unread key, a repeated key and a leading-zero number. *Why:* each loads today as a different rule from the one written (S4-A).
- **D?spec24-lanes** · 2026-12-08 · (proposed) Asap only for spec 24's tier 1 chunks that need no owner step; every chunk S or M. *Why:* tier 1 reaches a run that happens today.
- **D?paper-next-session** · 2026-12-08 · (proposed) The paper run's week-end and month-end flags come from the next XNYS session after the last bar, else the next weekday. *Why:* that is what the simulator does (S1-H).
- **D?repeat-key** · 2026-12-08 · (proposed) The paper repeat-order guard is keyed on the signal bar's date, and open orders count in sizing. *Why:* the same last bar is the same decision, either side of midnight UTC or a holiday (S5-C).
- **D?slice-basis** · 2026-12-08 · (proposed) The slice's equity is $2,000 plus its own profit and loss from the ledger's fills at broker prices; today's loss is the account's dollar change. *Why:* the hash-chained ledger already holds the slice's trades (ADR-0046).
- **D?slice-peak** · 2026-12-08 · (proposed) The slice's peak is a new `safety_peak_slice` note; old `safety_peak` notes no longer set it. *Why:* account-scale peaks would halt the first run.
- **D?latch-in-ledger** · 2026-12-08 · (proposed) A latch is set if its file is there or the ledger holds a set note with no later clear note. *Why:* the paper-run workflow keeps only the ledger, so a file latch is lost between runs.
- **D?submit-unknown** · 2026-12-08 · (proposed) A paper send that raised is noted as outcome unknown and looked up by client order id. *Why:* Alpaca may have taken it (S5-B).
- **D?bootstrap-circular** · 2026-12-08 · (proposed) Both block bootstraps wrap around. *Why:* every day is then drawn equally often (S3-B).
- **D?regime-prior-close** · 2026-12-08 · (proposed) The post-mortem tags a bad day with the regime of the close before it. *Why:* a day's own move cannot explain itself (S3-E).
- **D?strategy-inputs** · 2026-12-08 · (proposed) A missing month in a look-back holds cash; `VolTarget` uses 365 periods for a pair; equal closes give weight 0. *Why:* "missing data is cash" (S1-E, S1-A, S1-I).
- **D?whole-share-cut** · 2026-12-08 · (proposed) Whole-share buys are cut to whole shares in `run` and `run_multi`. *Why:* stored fractional numbers do not move (S1-B, S1-D).
- **D?sim-broker-checks** · 2026-12-08 · (proposed) The simulated broker checks the fill price and the $1 minimum at the fill, and writes an order row only past its own checks. *Why:* it matches the broker it models (S2-A, S2-B, S2-D, S2-E).
- **D?trial-registry** · 2026-12-08 · (proposed) Rules compare in one canonical form, old keys still read, tuning lines past 2024-12-02 are refused on append, and a sidecar lock guards appends. *Why:* S4-F, S4-G, S4-E, S4-J, S4-I without an unreadable registry.
- **D?fetch-checks** · 2026-12-08 · (proposed) The fetch refuses high below low, trims, drops a forming bar, warns on gaps, and writes data and meta as a pair with a hash. *Why:* the daily fetch must not stop on a vendor gap.
- **D?holdout-guards** · 2026-12-08 · (proposed) The results guard covers every span touching the holdout; a "used once" guard is built that nothing calls yet; sealing is safe to rerun. *Why:* S4-B, S4-C, S4-K; arming the holdout stays the owner's.
- **D?options-guards** · 2026-12-08 · (proposed) No option buy on or after expiry or at a price of 0; an unadjusted-bars check for the future option runner. *Why:* S6-G, S6-H, without changing the priced model.
