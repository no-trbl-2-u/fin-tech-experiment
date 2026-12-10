# 26 — The forward simulation, the research runners and the dashboard say what they did, and tripwires watch the loop

> The defects the 2026-12-08 audit found in the forward
> simulation, the research runners, the fetch, the check-in
> dashboard and the simulated broker's edges are shown again by
> a test that fails on today's code, then fixed. Lines no test
> pins get tests, the specs say what the code does, and the
> loop gets tripwires that report drift without changing a rule.

## Why

The audit of 2026-12-08
(`docs/experiments/analysis-engine-audit-2026-12-08.md`) holds
sections P3 (the forward simulation, `sim_gap`, `export_curves`,
`ai_decision`, `daily-sim.yml`) and P5 (the research runners,
fetch, cross-check, dashboard, `verify-data.yml`): 21 rows. A
follow-up commit adds to the same findings file the sections X
(extra findings), PL (three lines no test pins, found by
planting one-line defects: the suite caught 13 of 16 plants),
CR (six clean-room readings: where a blind rebuild had to read
the code, because the spec says otherwise or says nothing),
MU (the mutation test of the suite: 791 mutants, 589 killed,
202 survived, 156 judged real gaps; the 15 most serious are filed
as rows MU-A onward) and TW (tripwires from the loop pre-mortem).
Rows with ids SIM-, CR-, PL-, X-, MU- and TW- are in that file
from the follow-up commit. This spec takes P3, P5, X-A, X-C,
X-D, PL, CR, MU and TW. Spec 25 takes P1, P2, P4, SIM and the
paper-path X rows. Spec 24 (open pull request #116) takes every
S row.

One row here is tier 1: P5-A, the check-in dashboard collapses
rules that differ in vol target, tsmom or regime into one row
and one label. It is not on a daily path, but the next check-in
page is built from grids that hold such rows.

Code references were read in the worktree on 2026-12-08. The
drafts this spec is assembled from name a proof script for each
row; none was re-run for this plot. Each chunk ports its proof
to a test and sees it fail first; the PL and MU chunks show
their pins red against the planted line in the pull request.

Learning metric this improves: whether the numbers the loop and
the check-ins rest on (the forward file, the trial count, the
dashboard, the simulator's edges) are what they say they are,
and whether drift is seen before it decides anything. It changes
no limit value, no paper rule and no threshold of the bar.

## Design

### Decisions made upfront (do not ask)

1. **Scope, prove first, no owner files:** as spec 25, items 1,
   2 and 5. A row a builder cannot reproduce (P3-D, P5-I are
   plausible only) is recorded as "not reproduced" and no code
   changes.
2. **Tripwires report, they never act.** 26.12, 26.13 and 26.26
   write a log line or a page line. None changes a rule, a
   limit or the bar.
3. **Spec text follows the code** for CR-A to CR-F
   (D85): no stored number moves. If a
   reading would move one, the owner decides.
4. **TW-4 (no caller for `engine/reconcile.py`) is not a
   chunk.** Spec 24 lists a reconcile caller under "Later"
   (S5-D, pull request 110). Until it lands, spec 25's alert
   chunks cannot raise `reconcile-mismatch`. Spec 31's 31.2
   builds it.

### Engineering decisions (logged for the owner's review)

Each is a `(proposed)` decision, numbered at settle by the
pending file, and queued as a `[needs-user-call]` row in
`plan/AUDIT.md`.

- **D64** · No Asap chunk. 26.1 (P5-A) is first in
  table order and must land before the next check-in page is
  built. 26.2 is recommended to land before spec 24's numeric
  chunks (24.13, 24.15, 24.18, 24.19, 24.22): it is the net
  that shows whether one of them moves a stored number it
  should not. Held: 26.10 (Q-count). The rest by tier. Every
  chunk is S or M.
- **D65** · P3-E, P3-A. A benchmark whose last bar
  is not the last completed XNYS session at `now` makes
  `forward_sim.py` exit non-zero and write no file. A red run
  is loud; a stale file named for today is not.
- **D66** · P3-A, P3-F, P3-K. A stock candidate
  that cannot be scored uses the "not run" shape chunk 20.6
  chose for a crypto candidate.
- **D67** · P3-F. "Bars a rule needs" is a new pure
  function in `engine/warmup.py`, so it does not collide with
  24.3, 24.4 and 20.5 in `engine/paper_rules.py`.
- **D68** · P3-C. When `paper-config` lacks
  `candidates.yaml`, `paper_rules.yaml` or `generated.yaml`, the
  checked-out file stays: the step writes to a temporary file
  and moves it only when `git show` succeeds.
- **D69** · P3-D. The first forward file of a date
  is the record. A rerun the same day goes to
  `forward/<date>.rerun-<run id>.json` beside it, and the run
  summary says whether it differs (20.1's comparison). The loop
  reads `<date>.json`.
- **D70** · P3-H. The fetch list comes from
  `forward_sim.py --list-symbols`, not inline Python in the
  workflow: one source for what is scored and what is fetched.
- **D71** · P3-B. The gap report takes a session's
  open from the earliest forward file whose `last_date` reaches
  it, and that file's `costs_used`; a file without
  `costs_used` falls back to `config/costs.yaml` and says so.
- **D72** · P3-I. A re-run combination with no
  stored match, and a stored cost-1x result with no curve, are
  errors, not skips.
- **D73** · P3-J. A decision file is written to a
  temporary file in the folder's parent and linked to its final
  name, which fails if the name exists.
- **D74** · P3-J. A decision is for the first XNYS
  session whose open is after `now`.
- **D75** · P5-A. Each dashboard row and curve has one
  key: the canonical text of the combination without
  `cost_multiplier`. Stored pages and curves files are not
  rewritten; the key is added at build time.
- **D76** · P5-B. The page's pass mark is the
  row's stored `gate_pass`; `passes()` only for a row with none.
- **D77** · P5-D. The page's after-tax figure is
  `engine.metrics.after_tax_return` on realised profit plus cash
  interest, as the grid does. Reported only (ADR-0025).
- **D78** · P5-H. Registry lines are appended before
  the result file is written; a rerun after a failed write adds
  0.
- **D79** · P5-E. The leave-one-year-out gate calls the
  same CVaR limb as `engine.grid.verdict`; N comes from
  `--attempts`, with no default.
- **D80** · P5-F. The `verify-data` fetch ends at the
  earlier of yesterday and 2024-12-02; the holdout is never
  fetched into a CI artifact.
- **D81** · P5-G. Gaps are compared after rounding each
  to 6 decimals, so a gap equal to the limit passes. It changes
  no limit in `config/crosscheck.yaml`.
- **D82** · P5-G. Optional `--qc-start`, `--qc-end`
  and `--qc-capital` are compared with the run's own; a
  difference blocks; omitted, the verdict says "window not
  compared".
- **D83** · P5-I. The loader refuses only when two
  known adjustments differ; a file with no meta is unknown and
  loads.
- **D84** · X-A. A crypto buy that costs more than the
  cash at the open is clipped to the cash, fee included, as an
  equity buy is. The builder reruns grid 0012 and logs it; if
  its gate verdict flips, the chunk stops and asks the owner.
- **D85** · CR-A to CR-F. The spec text
  follows the code; no code changes.
- **D86** · PL, MU. A pin is proved by applying its
  one-line variant by hand and showing the red run in the pull
  request; the mutation harness is not called from the suite.
- **D87** · X-C. A repeated strategy entry or dial
  value is refused at load, not deduped quietly.
- **D88** · X-D. `drawdown_pct` rounds the
  percentage to 9 decimals before it is compared, so an exact
  fall to the cent reads as exact. No limit value and no
  threshold changes: the 15% and 22% bars stay where they are.
- **D89** · TW-3. Three stored rows, one per rule type,
  on tuning windows already in the repo; moved figures are listed
  in a test file, `tests/golden/moved.json`.
- **D90** · TW-1, TW-2. A flag at 0.2 of limb 4
  between the two spreads, at 2% of the slice ($40) for the paper
  gap, and at a rule's first scored date. Flags stop nothing.
- **D91** · TW-2. The forward file stores each rule's
  target weights per session (an added field); the paper check
  reads them and does not recompute rules from bars.
- **D92** · TW-5. The loop runs its scripts from a
  throwaway worktree of `origin/main`, not by pulling the PC
  checkout.
- **D93** · TW-6. The readback is a script plus one
  weekly step of the daily-loop skill, not a new skill.

### Workflow and skill lines that change (owner merges)

Each workflow chunk proposes an edit on its branch; the owner
reads and merges it, and the chunk recomputes the blob pin of
its file in `tests/test_cloud_loop_workflows.py`.

- `daily-sim.yml`: the `paper-config` reads and the branch update
  (26.5: keep main's file, the two `ls-remote` checks, never
  overwrite a day's file); the fetch list (26.6). Chunks 19.3,
  20.2, 20.8 and spec 23's 23.3 (the BIL fetch) edit other lines; each
  recomputes the pin.
- `verify-data.yml`: the fetch's end date (26.17).

Chunks that edit `.claude/skills/daily-loop/SKILL.md` and update
its pin test `tests/test_daily_loop_skill.py`: 26.7 (step 5,
copy the day files), 26.10 (step 6, `--trials`), 26.12 (step 5,
the bar watch), 26.13 (step 5, the paper watch), 26.21 (step 1
and the `PY` lines), 26.26 (a weekly step). Spec 25 and chunk
20.3 edit the same skill; whichever lands second rebases.

### Owner steps (not chunks)

- Answer Q-count (spec 25, Open questions); then delete 26.10's
  Held line.
- Answer Q-secrets below.
- Merge the workflow edits of 26.5, 26.6 and 26.17.
- If you want the replay net in place before spec 24's numeric
  chunks, move 26.2 to the Asap lane.

### Later (not built by this spec)

- A caller for `engine/reconcile.py` (TW-4): spec 31's 31.2.
- Mutants that survive in lines an open chunk rewrites: left to
  that chunk's own tests.

## Contracts

- Stored result files, check-in pages and curves files are not
  rewritten. A rerun is a new experiment.
- Forward files already on `daily-sim` still read; the new
  `weights` field is added, no field changes.
- The trial registry's N, distinct N and effective N for stored
  lines do not change.
- No chunk loads a date after 2024-12-02 from a real price file.

## Acceptance

Each item names the rows it closes.

- **A13** When the `paper-config` branch has no `candidates.yaml`
  (or no `paper_rules.yaml`, or no `generated.yaml`), the
  checked-out file on the runner is not emptied, and the run
  scores the candidates in it. (P3-C)
- **A14** A second daily simulation for a date that already has
  a forward file on `daily-sim` leaves that file as it was; the
  new one is saved beside it under a rerun name, and the run's
  summary says whether it differs. (P3-D)
- **A15** The two branch checks in `daily-sim.yml` (the rules
  fetch and the branch update), run as written against a
  throwaway repository: branch there, used; `git ls-remote` exit
  2, the fallback; any other non-zero exit stops the job, which
  does not score `main`'s rules. (P4-E, `daily-sim.yml` half)
- **A16** The symbols the daily simulation fetches come from one
  function in `scripts/forward_sim.py`: the rule in force, the
  candidates, the generated rules, SPY, and every symbol an AI
  decision file the replay uses names. A decision naming a
  symbol no longer in the candidates still replays. (P3-H)
- **A25** The daily-loop skill's step 6 says to pass `--trials
  <paper-config>/log/trials.jsonl` to `run_backtest.py` and
  `run_grid.py`, as the owner answered Q-count; after such a
  backtest the N that `loop_decision.py --trials` reads is one
  higher. (P5-C; held)
- **A49** The daily-loop skill's first step fetches
  `origin/main` and runs every `PY scripts/...` line from a
  worktree of it, removed at the end; when the fetch fails it
  carries on from the checkout and writes "scripts from the
  checkout, not main" on the day's page. (TW-5)
- **A50** The day's page and the decision log line name the
  commit the scripts ran from. (TW-5)
- **A60** `scripts/loop_readback.py` reads the decision log, the
  registry, the post-mortem and `bar-watch.jsonl` and writes
  `<tmp>/readback.json`: kept and changed days, how often each
  limb was the one that failed, how far limb 4 was from 0.95
  over the last 20 sessions, rules tried, and days the loop did
  not run. A missing file gives a null with a note. (TW-6)
- **A61** The daily-loop skill gets one weekly step that runs it
  and puts a three-line summary on the page; a number that looks
  wrong is filed as an idea with `scripts/loop_idea.py`. Nothing
  in it changes a rule. (TW-6)

## Open questions

Each is the owner's.

- **Q-count** covers P5-C's skill half (26.10). Printed once, in
  spec 25's Open questions.
- **Q-secrets (P3-E, the known half).** Should a daily
  simulation that runs with the Alpaca secrets missing end red,
  not green with a notice?
  - (a) Red.
  - (b) Green, with a failure alarm on the loop's side.
  - (c) Leave it as it is.
  - Recommendation: (a): a green run that scored nothing reads
    as normal. The alarm design sits with the rest of
    `docs/experiments/analysis-loop-tightening-2026-12-08.md`
    "Loop 2: Gaps".
  - Default taken: none; no chunk. 26.3 makes a stale benchmark
    red whatever the answer.

## Conflicts and ordering

Cross-pull-request needs are named here and in each chunk's
sub-bullets, not in `needs` (spec 24 and specs 21 to 23 have no
chunks on `main` yet).

- **26.2 before spec 24's numeric chunks** (recommended, D64).
  Spec 24's row sits above this spec's, so in table order 24.13,
  24.15, 24.18, 24.19 and 24.22 are built first. Move 26.2 to the
  Asap lane if the net should be in place first. 26.20 is the
  same kind of net for 24.13, 24.15 and 24.27 and for spec 22's
  22.1.
- **Spec 20.** 26.4 needs 20.6 (the "not run" shape; it edits
  `simulate` and `_curve` too). 26.5 needs 20.1 (the comparison)
  and 20.8 (same workflow lines). 20.2's new time makes "the last
  completed session at now" depend on the clock (A7 pins both
  times). 20.3 puts the same freshness guard in the skill; they
  agree.
- **Spec 24.** 26.4 after 24.4 (it rewrites `candidates()`);
  26.15 after 24.4 (`scripts/ai_decision.py`); 26.9 after 24.23
  (`run_backtest.py`, `engine/trials.py`); 26.19 after 24.11,
  24.12 and 24.27 (the meta they write), reusing 24.26's
  "unadjusted" function; 26.11 after 24.18 and 24.19 (same lines
  of `engine/broker.py`; A27 keeps 24.19's $1 minimum at the
  fill); 26.25 after 24.15 and 24.19; 26.23 after 24.13 (same
  load function); 26.13 after 24.1.
- **Spec 25.** 26.12 needs 25.7 (the first scored date) and 25.12
  (stale inputs). 26.13 needs 25.3 (the pinned sizing fixture).
  26.5 and 25.19 share one `ls-remote` wrapper (D59).
- **Spec 23.** 23.2 (held) rewrites the forward runner: if it
  lands first, 26.4 and 26.13 must cover the BIL leg. 23.6 edits
  `tests/test_sim_gap.py`; 26.7 should land first or rebase.
  23.3 edits `daily-sim.yml` (the BIL fetch); 26.6's
  `--list-symbols` must include the cash symbol when 23.2 is on.
  23.3 and 26.6 land in the order the owner merges them; the
  second recomputes the pin.
- **Spec 22** adds grid keys; 26.1 keys on the whole combination,
  so they are in the row key with no change. 22.2 adds the two
  keys where `engine/grid.py` builds a strategy item; 26.23 (spec
  load) and 26.19 (the bar-file check) edit the same file. Spec
  22's row sits above this one, so 22.2 lands first and 26.23 and
  26.19 rebase on it.
- **Chunk 19.3.** `scripts/forward_sim.py` already has
  `--generated`, and `candidates()` already matches generated
  entries with `rule_key`; the rule-in-force match still uses
  `==` (P3-G, 26.4).
- **26.24 and `engine/governor.py`.** Question 7 (spec 25) asks
  whether the governor file should be held for review; 26.24 is
  not held by today's rule (ADR-0033 holds plot files only). It
  changes no threshold (see the chunk).
- **Within this spec.** 26.13 after 26.3 and 26.4 (the same entry
  loop of `scripts/forward_sim.py`); 26.6 after 26.4 (the same
  file). 26.11 after spec 24's 24.26 as well as 24.18 and 24.19
  (nearby lines of `engine/broker.py`). 26.25 after spec 24's
  24.15: A58 fails until then. Spec 24 orders 24.15 before spec
  22's 22.1 (both change `VolTarget`).
- **Specs 25 and 26 together.** 25.19 lands first and writes the
  `ls-remote` wrapper; 26.5 reuses it (26.5 needs 25.19). 25.2
  (asap) makes the worktree of `origin/main` for step 7; 26.21
  reuses that worktree for every script, so there is one worktree
  a run.

## Finding to chunk

Every P3, P5, X, PL, CR, TW and MU row this spec takes.

| Finding | Tier | Tag | Chunk |
|---|---|---|---|
| P5-A | 1 | new | 26.1 |
| P3-A | 2 | new | 26.3 (benchmark), 26.4 (candidate bars) |
| P3-B | 2 | known in part | 26.7 |
| P3-C | 2 | new | 26.5 |
| P3-D | 2 | new | 26.5 |
| P3-E | 2 | known in part | 26.3 (late bar); the no-secrets half is question Q-secrets |
| P5-B | 2 | new | 26.1 |
| P5-C | 2 | known in part | 26.9 (`--trials` on `run_backtest.py`), 26.10 (the skill line; held, Q-count) |
| P5-D | 2 | new | 26.8 |
| X-A | 2 | known in part | 26.11 |
| CR-A | 2 | known in part | 26.11 |
| TW-1 | 2 | none in the findings file | 26.12 |
| TW-2 | 2 | none in the findings file | 26.13 |
| TW-3 | 2 | none in the findings file | 26.2 |
| P3-F | 3 | known in part | 26.4 |
| P3-G | 3 | new | 26.4 |
| P3-H | 3 | known in part | 26.6 |
| P3-I | 3 | new | 26.14 |
| P3-J | 3 | known in part | 26.15 |
| P5-E | 3 | new | 26.16 |
| P5-F | 3 | new | 26.17 |
| P5-G | 3 | new | 26.18 |
| P5-H | 3 | new | 26.9 |
| P5-I | 3 | known in part | 26.19 |
| PL-A | 3 | new | 26.20 |
| PL-B | 3 | new | 26.20 |
| PL-C | 3 | new | 26.20 |
| TW-4 | 3 | none in the findings file | known: spec 24 "Later" (a caller for `engine/reconcile.py`, S5-D, pull request 110); 31.2 |
| TW-5 | 3 | none in the findings file | 26.21 |
| MU-A to MU-O | 3 | new | 26.22 |
| P3-K | 4 | new | 26.4 |
| P5-J | 4 | new | 26.8 |
| X-C | 4 | new | 26.23 |
| X-D | 4 | new | 26.24 |
| CR-B | 4 | known in part | 26.25 |
| CR-C | 4 | new | 26.25 |
| CR-D | 4 | new | 26.25 |
| CR-E | 4 | known in part | 26.25 |
| CR-F | 4 | new | 26.25 |
| TW-6 | 4 | none in the findings file | 26.26 |

26.5 also closes the `daily-sim.yml` half of P4-E, a row of spec
25. The findings file gives the TW rows no Plan tag; TW-4's
"known" is this spec's reading (spec 24 "Later").

**Tier 1 rows whose fix waits on you**

None. P5-A, the one tier 1 row here, is fixed by 26.1.

## Chunks
Measure: 9 open · 52 closed · next A62

- [ ] **26.5** The daily-sim workflow keeps main's config when the branch lacks a file, never overwrites a day's file, and stops on a failed `ls-remote` · M · closes A13, A14, A15 · needs 20.8, 25.19
  - Findings P3-C, P3-D, and P4-E's `daily-sim.yml` half (spec
    25's row). D68, D69,
    D59. The owner merges.
  - Edits `.github/workflows/daily-sim.yml` (the `paper-config`
    reads, the two `ls-remote` checks, the branch update);
    recomputes its blob pin in `tests/test_cloud_loop_workflows.py`
    and adds a shell test over each step's `run`;
    `tests/test_forward_sim.py`, `docs/specs/loop-log.md`.
  - Fails first: p3-opus `t8_workflow_git.sh` (A) and p4-opus
    `t7_ls_remote.sh` as tests; a rerun-same-day test with a fake
    `daily-sim` worktree.
- [ ] **26.6** The daily simulation fetches every symbol the AI replay needs, from one list · S · closes A16 · needs 26.5
  - Finding P3-H. D70. The owner merges.
  - `scripts/forward_sim.py` (`--list-symbols`), edits
    `.github/workflows/daily-sim.yml` (the fetch list); recomputes
    its blob pin in `tests/test_cloud_loop_workflows.py`;
    `tests/test_forward_sim.py`.
  - Fails first: p3-opus `t4_ai.py`, p3-sonnet `t4.py`.
- [ ] **26.10** The daily-loop skill tells step 6 to count the backtests it runs · S · closes A25 · needs —
  - Finding P5-C (the skill half). Held on Q-count: it moves N.
  - Edits `.claude/skills/daily-loop/SKILL.md` step 6 (pin test
    `tests/test_daily_loop_skill.py`), `tests/test_loop_decision.py`.
  - Fails first: N after one step-6 backtest with `--trials` is
    not one higher today.
- [ ] **26.21** The daily loop runs its scripts from a fresh `origin/main` and says which commit · S · closes A49, A50 · needs —
  - Finding TW-5. D92.
  - Edits `.claude/skills/daily-loop/SKILL.md` (step 1 and the
    `PY` lines; pin test `tests/test_daily_loop_skill.py`).
  - Reuses the worktree of `origin/main` that 25.2 makes for
    step 7 (25.2 is asap). The scripts are run as
    `cd <worktree> && python scripts/...`; `.claude/settings.json`
    allows `python scripts/:*`, so if that form is refused the
    chunk parks with the exact allow-list line for the owner, as
    25.2 does.
  - Fails first: step 4 has `git fetch origin main` but no
    `git worktree` words; a test asserts the worktree, its use
    for each `PY` line and its removal.
- [ ] **26.26** A weekly step reads the loop's logs back and reports what they show · M · closes A60, A61 · needs 26.21
  - Finding TW-6. D93. Reports only.
  - New `scripts/loop_readback.py` and `tests/test_loop_readback.py`,
    `docs/specs/loop-log.md`, edits
    `.claude/skills/daily-loop/SKILL.md` (a weekly step; pin test
    `tests/test_daily_loop_skill.py`).
  - Fails first: the script does not exist; the fixture logs are
    made up.
