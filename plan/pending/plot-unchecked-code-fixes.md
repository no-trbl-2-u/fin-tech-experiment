---
date: 2026-12-08
---

## Edit plan/README.md
~~~ old

> What was built before adoption is in
~~~
~~~ new
| 27 | The code no pass had read keeps what it promises, and the bar is measured past its first change | [27-unchecked-code-and-bar-process.md](27-unchecked-code-and-bar-process.md) | planned | 13 left |

> What was built before adoption is in
~~~

## Edit plan/AUDIT.md
~~~ old
- owner: accepted the call miss on 2026-12-07 (`/oversight`); A6 counts as met, spec 05 complete; ADR-0042 proposed.
~~~
~~~ new
- owner: accepted the call miss on 2026-12-07 (`/oversight`); A6 counts as met, spec 05 complete; ADR-0042 proposed.

### [ ] [needs-user-call] Spec 27 covers the audit's third pass: the 17 U rows and BD-J; the bar is measured, not changed (27)
- category: product
- context: `docs/experiments/analysis-engine-audit-2026-12-08.md` sections U and BD; plan spec 27, "Finding to chunk"; the same scope rule as specs 24 to 26 (`new` and `known in part` are chunks). No row is tier 1.
- default taken: 13 chunks, every one S or M except 27.1 (L), each proving its row with a failing test first. Not chunked: U3-A (spec 20's 20.2 and its A3 close it) and the 11 tier 3 BD rows (designs not built; evidence for Q-bar). BD-J gets a measuring chunk (27.1); any change to the bar after a first change stays with Q-bar and question 11 (spec 25). No new owner question and no new ADR.

### [ ] [needs-user-call] D?spec27-lanes: no Asap and no Held chunk in spec 27 (27)
- category: engineering
- context: plan spec 27, Design; `plan/README.md` lanes.
- default taken: the tier 2 chunks first in table order (27.1 to 27.6), then tier 3, then tier 4. Confidence 80; changes if you want 27.4 (the pull-request hold) first: move it to Asap.

### [ ] [needs-user-call] D?bar-sim-process: how the bar is simulated past its first change (27)
- category: engineering
- context: audit row BD-J; plan spec 27 chunk 27.1; spec 25 chunks 25.4 and 25.5.
- default taken: 25.4's harness gets a process mode; at most one change a session, to the passing challenger with the largest limb 4 value; the replaced rule rejoins; limb 5 against the day-one shadow as coded; N fixed or growing. Readings, not rules; bounds describe today's rates and are not targets. Confidence 75; changes if the daily-loop skill picks among passing challengers another way (the builder checks `.claude/skills/daily-loop/SKILL.md` first).

### [ ] [needs-user-call] D?gen-one-window, D?gen-min-window, D?gen-guards: the generator's inputs (27)
- category: engineering
- context: audit rows U4-A, U4-B, U4-C, U4-D; plan spec 27 chunks 27.2 and 27.3; `scripts/loop_generate.py`, `engine/generator.py`.
- default taken: every proposal of a run is scored on one common window (N may grow, never shrinks; with today's default files a mixed run is scored 1990-01-02 to 2015-12-31, the SPY file's end, so QQQ rules lose 2016 to 2024); the window must hold at least `PERIODS` (252) sessions, a builder default; `--trials` is required and no output file may be an input. D?gen-one-window 60 (changes if you want each symbol scored on its own history and ranked separately, or the defaults pointed at `data/verified/spy_daily.csv` and `qqq_daily.csv`); D?gen-min-window 65 (changes if you name another floor; a rule with a long look-back sits in cash at the start of the window, which the floor does not add); D?gen-guards 90 (changes if a caller runs the generator without a registry on purpose).

### [ ] [needs-user-call] D?hold-chunk-lines, D?review-merge-base, D?review-one-head: the pull-request hold (27)
- category: engineering
- context: audit rows U5-D, U5-E, U5-F; ADR-0033 point 3; plan spec 27 chunks 27.4 and 27.5; question 7 (spec 25) is a separate question about which files are held.
- default taken: the chunk section ends at the first line that is not a chunk line (open or ticked), a sub-bullet, the Measure line or blank, so any text after it is held; the old text is read at the merge base of `compare/<base.ref>...<head>`; the head is read again after the files and texts, and a moved head holds. Only stricter, never looser. 27.5 also edits `.claude/skills/pr-review/SKILL.md` step 5, a skill line the owner merges. D?hold-chunk-lines 75 (changes if a real chunk list holds a line this reads as outside; it then holds, never passes); D?review-merge-base 70 (changes if `base.sha` is shown to be always the merge base; the compare call is then redundant); D?review-one-head 85 (changes if one request can pin the head).

### [ ] [needs-user-call] D?archive-whole, D?archive-once, D?ledger-empty, D?reconcile-nan: what the loop's files refuse (27)
- category: engineering
- context: audit rows U5-A, U5-B, U5-C, U3-C; plan spec 27 chunks 27.7, 27.8 and 27.10.
- default taken: the archive is written whole through a rename; a rule already archived is not archived again; an empty incoming ledger over a stored one is refused; a NaN from the broker is a difference, never a match. D?archive-whole 90 (changes if the archive grows too large to rewrite each day); D?archive-once 80 (changes if a meta key in `generated.yaml` is ever meant to be there); D?ledger-empty 85 (changes if a normal paper run can write an empty ledger); D?reconcile-nan 90 (changes if the broker API sends NaN for a normal "none").

### [ ] [needs-user-call] D?opt-spy-start, D?occ-one-key, D?multi-one-clock, D?crypto-dd-all-days: the simulator's edges (27)
- category: engineering
- context: audit rows U2-B, U2-A, U1-A, U3-B; plan spec 27 chunks 27.6, 27.11, 27.12 and 27.9.
- default taken: the option fetch starts 61 closes before the first window (no fetch, no refit, no config value moves); one option contract is one position in every spelling; `run_multi` refuses feeds on two clocks; a crypto entry reports its all-days drawdown beside `max_drawdown`, which the bar still reads. D?opt-spy-start 80 (changes if the free plan's IEX history does not reach that far back); D?occ-one-key 85 (changes if Alpaca reports option positions in the padded form); D?multi-one-clock 80 (changes if a mixed stock and crypto run needs feeds on two clocks); D?crypto-dd-all-days 75 (which figure a bar reads for a crypto rule is for stage 3 of spec 20).
~~~

## Decisions
- **D?spec27-lanes** · 2026-12-08 · (proposed) Spec 27 has no Asap and no Held chunk; tier 2 chunks first in table order. *Why:* no row is tier 1 and no fix waits on money, limits, scope or the bar. Confidence 80.
- **D?bar-sim-process** · 2026-12-08 · (proposed) The bar harness gets a process mode with stated readings: one change a session, the largest limb 4 value wins, the replaced rule rejoins, limb 5 as coded. *Why:* BD-J's figures come from one such reading; a pinned copy shows today's rates past the first change without moving the bar (BD-J). Confidence 75.
- **D?gen-one-window** · 2026-12-08 · (proposed) All proposals of one generator run are scored on one common window. *Why:* a Sharpe ranking across different windows lets a short lucky window take the day's places (U4-A). With today's default files a run holding SPY and QQQ is scored to 2015-12-31, not 2024-12-02. Confidence 60.
- **D?gen-min-window** · 2026-12-08 · (proposed) The generator's common window holds at least 252 sessions. *Why:* a 2-point window was scored and registered (U4-C); a builder default, no spec names one; the floor is the `PERIODS` constant of `engine/generator.py`. Confidence 65.
- **D?gen-guards** · 2026-12-08 · (proposed) `loop_generate.py` requires `--trials` and refuses an output file that is an input. *Why:* the docstring and the spec say every scored rule is counted and the candidates file is never edited (U4-B, U4-D). Confidence 90.
- **D?hold-chunk-lines** · 2026-12-08 · (proposed) The `## Chunks` section ends at the first line that is not a chunk line, a sub-bullet, the Measure line or blank. *Why:* fails toward hold, as ADR-0033 point 3 asks (U5-D). Confidence 75.
- **D?review-merge-base** · 2026-12-08 · (proposed) The review reads a spec's old text at the compare call's merge base. *Why:* the file list is a diff from that commit, not from `base.sha` (U5-F). Confidence 70.
- **D?review-one-head** · 2026-12-08 · (proposed) The review reads the head first, the files and texts after it, and the pull request again at the end; it holds if the head moved. *Why:* a newer file list must not be judged on older texts (U5-E); the file list cannot be pinned to a sha. Confidence 85.
- **D?opt-spy-start** · 2026-12-08 · (proposed) The option fetch's SPY start is worked out from the largest fitted window. *Why:* 54 closes cannot give a 60-day volatility (U2-B). Confidence 80.
- **D?archive-whole** · 2026-12-08 · (proposed) The archive is written whole through a temporary file and a rename. *Why:* a failed append left half an entry and stopped every later run (U5-A). Confidence 90.
- **D?archive-once** · 2026-12-08 · (proposed) A rule already in the archive is not archived again, and a stray key is a message. *Why:* a kill between the two writes doubled an entry; a meta key raised a traceback (U5-B). Confidence 80.
- **D?ledger-empty** · 2026-12-08 · (proposed) An empty incoming ledger over a stored one is refused, exit 1. *Why:* damage must not read as a green no-op (U5-C). Confidence 85.
- **D?crypto-dd-all-days** · 2026-12-08 · (proposed) A crypto forward entry reports its drawdown over every calendar day beside `max_drawdown`. *Why:* a weekend fall that recovers by Monday is lost today; reporting it moves no bar input (U3-B). Confidence 75.
- **D?reconcile-nan** · 2026-12-08 · (proposed) A NaN broker figure is a reconcile difference; a bad tolerance raises. *Why:* a NaN compared false read as a match (U3-C). Confidence 90.
- **D?occ-one-key** · 2026-12-08 · (proposed) The simulated broker and the governor key an option by its compact OCC form. *Why:* the spec says the two spellings are one contract (U2-A). Confidence 85.
- **D?multi-one-clock** · 2026-12-08 · (proposed) `run_multi` refuses a session whose bars do not share one `known_at`. *Why:* a later feed's close reached the sizing equity; every caller today shares one clock (U1-A). Confidence 80.
