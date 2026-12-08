# 27 — The code no pass had read keeps what it promises, and the bar is measured past its first change

> The defects the 2026-12-08 audit's third pass found in code
> that no earlier pass had read (the generator, the archive, the
> pull-request hold and its input, the ledger branch, reconcile,
> options, `run_multi` and the crypto baseline) are shown again
> by a test that fails on today's code, then fixed. The evidence
> bar's behaviour after a first change is measured and pinned,
> and the bar does not move.

## Why

The audit of 2026-12-08
(`docs/experiments/analysis-engine-audit-2026-12-08.md`) gained
two sections in its third pass. Section U ("code not checked
before") holds 17 rows, U1-A to U5-F, from five pieces of code
the earlier passes listed under "Not checked", each read by two
new reviewers. Section BD ("what limb 4 could become, measured")
holds 12 rows; 11 are about designs that are not built (tier 3,
for the owner's Q-bar), and one, BD-J, is about today's bar:
with no edge it keeps changing rule after the first change, and
the SIM section ran the first change only. This spec takes the
17 U rows and BD-J. Specs 24, 25 and 26 take the earlier rows.

No row here is tier 1. Six are tier 2: BD-J, U2-B, U3-A, U4-A,
U5-D and U5-F. U3-A is already closed by spec 20 (see "Finding
to chunk"). U5-D and U5-F reach every pull request the review
reads, and U4-A reaches the generator step of every daily loop.

Code references were read in the worktree on 2026-12-08. Each
row names its proof under
`docs/experiments/analysis-engine-audit-2026-12-08/proofs/`
(`unchecked/` for U, `bd/r2/` for BD-J); none was re-run for
this plot. They are not in `run_all.sh`;
`proofs/unchecked/README.md` says how to run one. One line
reference in the findings file is stale: U5-C's
`engine/ledger_branch.py:172-174` is at `:50-51` today (the file
has 80 lines).

Learning metric this improves: whether the numbers the loop and
the review rest on (the generator's ranking, the hold answer,
the archive, the stored ledger, the bar's change rate) are what
they say they are. It changes no limit value, no paper rule and
no threshold of the bar.

## Design

### Decisions made upfront (do not ask)

1. **Scope, prove first, no owner files:** as spec 25, items 1,
   2 and 5. A row a builder cannot reproduce is recorded as "not
   reproduced" in `docs/experiments/` and no code changes. U5-E
   rests on a fake `gh`, and U5-F has no script; each is proved
   on a fake `gh` first.
2. **No chunk changes how hard ADR-0036's bar is.** 27.1
   measures the bar after a first change and pins today's rates;
   any change to the bar is Q-bar (spec 25, Open questions), and
   a second change's comparison is question 11 there. No design
   for limb 4 is proposed here.
3. **Stored files are not rewritten.** The forward files on
   `daily-sim`, the archive and `generated.yaml` on
   `paper-config`, the trial registry and the paper ledger are
   read as they are. A new field is added only where an
   acceptance item says so (A17).
4. **No option config value moves.** 27.6 fixes how far back
   SPY is fetched; it does not run a fetch or refit
   `config/options.yaml`. A refit is a new experiment (Later).
5. **The 11 tier 3 BD rows are not chunks.** They describe
   designs that are not built; they are evidence for Q-bar.

### Engineering decisions (logged for the owner's review)

Each is a `(proposed)` decision, numbered at settle by the
pending file, and queued as a `[needs-user-call]` row in
`plan/AUDIT.md`. Each gives a confidence (0 to 100) and what
would change it.

- **D?spec27-lanes** · No Asap chunk and no Held chunk: no row
  is tier 1, and no fix waits on a choice about money, limits,
  scope or the bar. The tier 2 chunks come first in table order
  (27.1 to 27.6), then tier 3, then tier 4. Every chunk is S or
  M, but 27.1, which is L. Confidence 80; changes if the owner wants 27.4 (the hold)
  before the rest, in which case it moves to the Asap lane.
- **D?bar-sim-process** · BD-J. 25.4's harness gets a process
  mode: each session every challenger is judged by the copy of
  `evidence()` against the rule in force; at most one change a
  session, to the passing challenger with the largest limb 4
  value; the replaced rule rejoins as a challenger; limb 5 stays
  against the day-one shadow, as coded; N is fixed (K+1, 168) or
  grows as the registry would. These are readings of the loop,
  written as such in the experiment file, not rules. Bounds are
  descriptive, as D?bar-sim-bounds; output goes where
  D?bar-sim-output says. Confidence 75; changes if the skill
  picks among passing challengers another way, which the
  builder checks in `.claude/skills/daily-loop/SKILL.md` first.
- **D?gen-one-window** · U4-A. All proposals of one generator
  run are scored on one window: from the later of `--start` and
  the latest first bar among their symbols, to the earliest last
  bar. The log line and the registry line carry it. N may grow
  (a rule scored before on another window is a new evaluation);
  it never shrinks. Every rule re-scored on the new window adds a
  registry line, so N rises at the next look; no threshold of the
  bar moves. With today's default files a run that holds both
  symbols is scored on 1990-01-02 to 2015-12-31, so QQQ rules
  lose 2016 to 2024; the log line says so. Confidence 60; changes
  if the owner wants each symbol scored on its own history and
  ranked separately, or the defaults pointed at
  `data/verified/spy_daily.csv` and `qqq_daily.csv` (2016-01-04
  to 2024-12-02, the window the gate uses).
- **D?gen-min-window** · U4-C. The common window must hold at
  least 252 sessions (one year; the `PERIODS` constant of
  `engine/generator.py`, not a second literal); a shorter one is
  exit 2 with nothing written and no registry line. A builder
  default: no spec names a floor today. Confidence 65; changes if
  the owner names another floor. A rule with a long look-back sits
  in cash at the start of a window that begins at the latest
  first bar; the floor does not add that warm-up.
- **D?gen-guards** · U4-B, U4-D. `--trials` is required, and
  `--generated`, `--log` and `--trials` must each be a file
  other than the rules, the candidates and the archive, compared
  by resolved path. The skill already passes fixed, distinct
  paths, so its run does not change. Confidence 90; changes if
  a caller is found that runs the generator without a registry
  on purpose.
- **D?hold-chunk-lines** · U5-D. The `## Chunks` section is the
  run of lines that are blank, the Measure line, a chunk line
  (`- [ ] **` or `- [x] **`), or indented by at least two spaces and not a
  Markdown heading (`#` to `######` after up to three spaces) or
  an HTML heading. The first other line ends it, so text after
  the chunks is outside and compared. A non-heading, non-indented
  line before the first chunk line is part of the section (a
  preamble), as in specs 19 and 23. This fails toward hold, as
  ADR-0033 point 3 asks; `docs/specs/pr-hold.md` says it.
  Confidence 75; changes if a real chunk list holds a line this
  reads as outside (it then holds, never passes).
- **D?review-merge-base** · U5-F. The old text of a spec is read
  at the merge base GitHub's compare call names
  (`compare/<base.ref>...<head sha>`, `merge_base_commit`; the
  branch name, URL-quoted, never `base.sha`, whose merge base with
  the head is itself), the commit the file list is a diff from,
  not at `base.sha`. Confidence 70:
  GitHub's `base.sha` behaviour could not be checked offline;
  the merge base is right either way. Changes if `base.sha` is
  shown to be always the merge base (the compare call is then
  redundant).
- **D?review-one-head** · U5-E. The head sha is read first; the
  file list and both texts are read after it, and the pull request
  is read again at the end; a head that moved is a hold with the
  reason (the file list cannot be pinned to a sha).
  Confidence 85; changes if GitHub's contents call can be pinned
  to the head in one request.
- **D?opt-spy-start** · U2-B. `SPY_START` is worked out from the
  first contract's first window day and the largest of
  `FIT_WINDOWS` (61 closes before it, on the XNYS calendar), not
  typed. The config comment and `docs/specs/options-fill.md` say
  what the fetched history allows. Confidence 80; changes if the
  free plan's IEX history does not reach that far back.
- **D?archive-whole** · U5-A. The archive is written whole
  (old text plus the new entries) through a temporary file and a
  rename, as `generated.yaml` already is, never appended. A
  failed write leaves the archive as it was. Confidence 90;
  changes if the archive grows too large to rewrite each day.
- **D?archive-once** · U5-B. A generated rule whose key is
  already in the archive leaves `generated.yaml` with no second
  archive entry, and the output says so; a generated entry with a
  key that is not a trading key is exit 2 with its name.
  Confidence 80; changes if a meta key in `generated.yaml` is
  ever meant to be there.
- **D?ledger-empty** · U5-C. An empty incoming ledger with a
  non-empty stored one is refused (exit 1, "new ledger is
  empty"), as a shorter ledger is; both empty stays "no new
  records". The workflow's exit 1 path already refuses, so no
  workflow line changes. Confidence 85; changes if a normal
  paper run can write an empty ledger.
- **D?crypto-dd-all-days** · U3-B. A crypto entry of the forward
  file (the `btc-trend` baseline, and a candidate once 20.6 runs
  one) gains `max_drawdown_all_days`, from its curve before the
  cut to the benchmark's dates. `max_drawdown`, which the
  scorecard and the bar read, stays as today. Reported only.
  Confidence 75; which figure a bar reads for a crypto rule is
  for stage 3 of spec 20 (Later).
- **D?reconcile-nan** · U3-C. A broker cash or quantity that is
  not a finite number is a difference ("not a number"), never
  equal; a tolerance that is not a finite number at or above 0
  raises `ValueError`. Confidence 90; changes if the broker API
  is found to send NaN for a normal "none".
- **D?occ-one-key** · U2-A. The simulated broker keys an option
  position by the compact OCC form (`engine.options.parse_occ`),
  so the padded and compact spellings are one position; the
  governor reads the held quantity the same way. A fill records
  the compact form. Confidence 85; changes if Alpaca reports
  option positions in the padded form, which 27.11's builder
  checks in `docs/` before choosing the stored spelling.
- **D?multi-one-clock** · U1-A. `run_multi` refuses, before any
  order, a session whose bars do not all share one `known_at`,
  naming the symbol and the date. Every caller today shares one
  clock, so no run changes. Marking a later feed at its last
  visible close is not built. Confidence 80; changes if a mixed
  stock and crypto run (spec 20, stage 3) needs feeds on two
  clocks.

### Workflow and skill lines that change (owner merges)

No workflow line and no `.claude/settings.json` line changes.
One skill line does:

- `.claude/skills/pr-review/SKILL.md` step 5 ("full text on the
  base and head commits"): 27.5 words it as the merge base and
  the head. The skill file is not fenced but is pinned by
  `tests/test_pr_review_skill.py`, which 27.5 updates. Order on
  this file: 25.22 (steps 4 and 5), then 27.5.

27.3 makes `--trials` required; the daily-loop skill
already passes it (step 5). 27.8 refuses through the persist
step's existing exit 1 path in `paper-run.yml`.

### Owner steps (not chunks)

- Review the `[needs-user-call]` rows of this spec in
  `plan/AUDIT.md`.
- Merge 27.5's edit of `.claude/skills/pr-review/SKILL.md` step 5.
- When answering Q-bar (spec 25), read 27.1's figures beside
  25.5's: 25.5 measures the first change, 27.1 the changes after
  it.

### Later (not built by this spec)

- A refit of the option volatility window on the longer SPY
  history (experiment 0025 again): a new experiment, with a
  fetch.
- Whether a bar reads `max_drawdown_all_days` for a crypto rule:
  spec 20, stage 3. `engine/grid.py` cuts a crypto curve the same
  way; a grid re-run is a new experiment.
- Marking a `run_multi` feed on a later clock at its last
  visible close (U1-A), if stage 3 needs it.
- Any change to the bar after the first change: Q-bar and
  question 11 (spec 25).

## Contracts

- Stored result files, forward files, `generated.yaml`, the
  archive, the trial registry and the paper ledger still read.
  The forward file gains `max_drawdown_all_days` on crypto
  entries only; no field changes.
- `overfit.dsr`, the 0.95 bar, N and every limb's threshold do
  not change. The trial registry's N for stored lines does not
  change.
- No chunk edits `config/limits.yaml`, `config/paper_rules.yaml`,
  `config/candidates.yaml` or `config/options.yaml`'s values, or
  pushes `paper-config`, `paper-ledger` or `daily-sim`.
- No chunk loads a date after 2024-12-02 from a real price file,
  calls the network or a broker.

## Acceptance

Each item names the rows it closes.

- **A1** `scripts/bar_sim.py` has a process mode that runs the
  bar as coded session after session over a whole path, with the
  readings of D?bar-sim-process. A test shows its copy of
  `evidence()` equal to the real one, limb by limb, on seeded
  cases after a first and a second logged change: the dwell and
  budget limbs counted from the last change, limb 5 against the
  day-one shadow, and the replaced rule back among the
  challengers. (BD-J)
- **A2** At the CI seed, `tests/test_bar_sim.py` checks, cell by
  cell (no edge; K 5 at correlation 0.5 and 0.9; N of K+1 and
  168; and, at 0.9, a registry that grows by one rule every 20
  sessions up to 60, late rules back-filled as P1-B says today),
  that the mean changes per path and the share of paths with two
  or more changes by 500 sessions (the share with any change, in
  the growing cell) are inside stated bounds; the
  copy with the 0.95 bar at 0.90 lands outside them. The CI
  cells run in under 30 seconds. (BD-J, measured and pinned; the
  bar is unchanged)
- **A3** `docs/experiments/analysis-bar-sim-process-<date>.md`
  reports the full run to 1,260 sessions (seed, paths, cells,
  intervals; changes per path, share of paths with 0, 1, 2 and
  3 or more changes, and the cost a year at 0.10% of $2,000 a
  change) beside the findings file's BD Tables 6 and 7 (Table 6: 4.58 to
  15.26 changes per path by 1,260; Table 7: 50.5 to 86.2% of
  paths with any change by 1,260, 64.4% at N = 168 back-filled),
  says the figures are upper bounds as SIM-A's are, that ADR-0036
  stands, that a change to the bar is the owner's (Q-bar), and
  that no rule was tried and the attempt count does not move.
  Raw output is under `results/analysis-bar-sim-<date>/`;
  `docs/specs/loop-log.md` "Evidence bar" names the process mode.
  (BD-J, record)
- **A4** Every proposal of one generator run is scored on one
  window, from the later of `--start` and the latest first bar
  of their symbols to the earliest last bar; with a QQQ file that
  starts on 2023-09-01 and an SPY file from 2022-06-01 (both over
  252 sessions long, so 27.3's floor does not refuse), every
  kept rule and every registry line shows the same window. (U4-A)
- **A5** The generator prints the common window, and
  `docs/specs/loop-log.md` "Generated rules" says how it is
  chosen; with one symbol, the window is as today. (U4-A)
- **A6** `scripts/loop_generate.py` without `--trials` exits 2
  and writes nothing. (U4-D)
- **A7** `--generated`, `--log` or `--trials` naming the rules
  file, the candidates file or the archive, in any spelling of
  the same path, exits 2 and leaves every file byte for byte.
  (U4-B)
- **A8** A common window under 252 sessions, `--start` on the
  last tuning bar included, exits 2 with a message, no traceback,
  nothing written and no registry line. (U4-C)
- **A9** In a modified spec, a section after `## Chunks` that
  starts with an indented heading (` ## X`), a setext heading, a
  bare `##` or `<h2>`, or any line that is not a chunk line, a
  sub-bullet, the Measure line or blank, gives `hold`. (U5-D)
- **A10** An edit to chunk lines (open or ticked), their
  sub-bullets and the Measure line still gives `auto`; every case
  in `tests/test_pr_hold.py` passes unchanged except
  `test_a_subheading_stays_inside_the_chunks_section`, which is
  changed to say a `###` line ends the section (a modified spec
  that adds one after the chunks gives `hold`); any pin of 25.21
  that flips is named in the pull request; and
  `docs/specs/pr-hold.md` states the section's end as
  D?hold-chunk-lines does, and drops "A `###` heading stays
  inside it". (U5-D)
- **A11** With a fake `gh` whose `base.sha` is older than the
  merge base, a pull request that reverts a design change made
  on `main` between the two gives `hold`; the old text is read
  at the `merge_base_commit` of `compare/<base.ref>...<head>`; the
  compare is made only when a spec is modified. (U5-F)
- **A12** With a fake `gh` whose head moves between the first
  read and the file list, the answer is `hold` with a reason that
  names both heads; the pull request is read again after the file
  list and the texts, and a head that moved is `hold`. (U5-E)
- **A13** `SPY_START` leaves at least 61 XNYS closes before the
  first contract's first window day, shown by a test on the
  calendar; on a synthetic fetched set, `observations` with
  `FIT_WINDOWS` keeps every contract day that `windows=(20,)`
  keeps; the comment in `config/options.yaml` and
  `docs/specs/options-fill.md` say what the history allows. No
  fetch is run and no config value changes. (U2-B)
- **A14** A failed or partial write of the archive leaves it byte
  for byte as it was, the message says so, and the next run
  exits 0 or 10, not 2. (U5-A)
- **A15** A rule found in both `generated.yaml` and the archive is
  taken out of `generated.yaml` with no second archive entry; a
  generated entry with a key such as `set_on` exits 2 with the
  key named, not a traceback. (U5-B)
- **A16** An empty incoming ledger with a non-empty stored one
  is refused with exit 1; an empty incoming with no stored ledger
  is still exit 3, "no new records"; every existing case of
  `tests/test_ledger_branch.py` passes. (U5-C)
- **A17** A crypto entry of the forward file carries
  `max_drawdown_all_days`, worked out on its curve before the cut
  to the benchmark's dates: a weekend fall that recovers by
  Monday shows there (0.104 against 0.005 in the proof) and not in
  `max_drawdown`. A stock entry has no such field. (U3-B)
- **A18** The scorecard and `loop_decision.py` read
  `max_drawdown` as before, shown by a test; `docs/specs/loop-log.md`
  describes the new field as reported only. (U3-B)
- **A19** `reconcile` with a broker cash of NaN or infinity, or a
  broker quantity of NaN, gives `ok=False` with a difference
  whose `broker` and `diff` are null and whose `item` text says
  "not a finite number", also with `record=True` (the default; the
  ledger refuses NaN); a tolerance of NaN or below 0 raises
  `ValueError`; `docs/specs/reconcile.md` says so. (U3-C)
- **A20** In `SimBroker`, a contract bought in the padded OCC
  form can be sold in the compact form, and three spellings of
  one contract are one position. (U2-A)
- **A21** The governor's held quantity and position cap see one
  contract across its spellings: the proof's 6 contracts and
  $2,400 against a cap of about $1,000 are refused past the cap.
  `docs/specs/options-fill.md` names the key form. (U2-A)
- **A22** `run_multi` refuses a session whose bars do not share
  one `known_at`, naming the symbol and the date, before any
  order; every existing `run_multi` test and the forward
  simulation's baselines give the same curves as before. (U1-A)
- **A23** The `engine/regime.py` docstring says "unknown" until
  there are 21 closes (`VOL_DAYS` returns need `VOL_DAYS` + 1
  closes), as the code and the spec say; a test pins that a
  20-close curve tags its last day unknown and a 21-close curve
  does not. (U3-D)

## Open questions

Each is the owner's.

- **Q-bar** covers BD-J's change half: whether the bar should be
  harder after a first change. Printed once, in spec 25's Open
  questions. 27.1's figures are evidence for it.
- **Question 11** (a second change compared with the rule in
  force or the day-one shadow) is part of Q-bar. Printed once, in
  spec 25.

No new owner question: no row here needs a choice about money,
limits, scope or the bar beyond those two.

## Conflicts and ordering

Specs 20 to 26 are on `main`, so cross-spec needs are in each
chunk's `needs`.

- **Spec 25.** 27.1 needs 25.5 (the harness and its bounds) and
  writes its own experiment file beside 25.5's. 27.4 needs 25.21
  (pins of today's hold answers); 25.22 (held on question 7)
  edits the same file and rebases on 27.4. 27.5 needs 25.27 (the
  error lines of `scripts/pr_review_input.py`). 27.8 and 25.26
  both test the ledger branch; 25.26 changes no code there.
- **Question 7 and P4-D.** 27.4 edits `scripts/pr_hold.py`,
  which today's hold rule does not hold (ADR-0033 point 3 holds
  plot files only). It makes the hold stricter, never looser.
- **Spec 21.** 21.3 builds a paired-test harness with its own
  equality test against `loop_decision.evidence`. 27.1 extends
  25.4's copy, not 21.3's; the two stay separate files.
- **Spec 20.** U3-A is 20.2's A3. 27.9 needs 20.6, so the field
  covers a crypto candidate as well as the baseline; it comes
  after 26.4 (the same entry loop of `scripts/forward_sim.py`).
  23.2 (held) rewrites the forward runner; if it lands first,
  27.9 rebases.
- **Spec 24.** 27.10 needs 24.21 (same function of
  `engine/reconcile.py`). 27.11 needs 24.26 (the option lines of
  `engine/broker.py`), 24.19 and 26.11 (nearby lines), and lands
  after 24.18; 24.8 and 26.24 edit `engine/governor.py`
  elsewhere. 27.13 needs 24.14 (`engine/regime.py`).
- **Spec 23.** 23.2 and 23.5 run two symbols on one clock (SPY
  or the rule's symbol and BIL); A22 does not refuse them.
- **Within this spec.** 27.3 after 27.2 (the same `main` of
  `scripts/loop_generate.py`; A8's floor is on the window 27.2
  sets).

## Finding to chunk

The 17 U rows and BD-J.

| Finding | Tier | Tag | Chunk |
|---|---|---|---|
| BD-J | 2 | new | 27.1 (measure and pin); any change to the bar: question Q-bar (spec 25) |
| U3-A | 2 | known | Not chunked: spec 20's 20.2 moves the run to 00:10 UTC, and its A3 shows `btc-trend` ran; the workflow already fetches BTC/USD |
| U2-B | 2 | new | 27.6 |
| U5-D | 2 | new | 27.4 |
| U4-A | 2 | new | 27.2 |
| U5-F | 2 | new | 27.5 |
| U1-A | 3 | new | 27.12 |
| U2-A | 3 | new | 27.11 |
| U3-B | 3 | known in part | 27.9 |
| U3-C | 3 | new | 27.10 |
| U4-D | 3 | new | 27.3 |
| U5-A | 3 | new | 27.7 |
| U5-C | 3 | new | 27.8 |
| U5-E | 3 | new | 27.5 |
| U3-D | 4 | new | 27.13 |
| U4-B | 4 | new | 27.3 |
| U4-C | 4 | new | 27.3 |
| U5-B | 4 | new | 27.7 |

The 11 tier 3 BD rows (BD-A to BD-I, BD-K, BD-L) are about
designs that are not built and are not chunks (Decisions made
upfront, item 5).

**Tier 1 rows whose fix waits on you**

None. No row here is tier 1.

## Chunks
Measure: 23 open · 0 closed · next A24

- [ ] **27.1** The bar as coded is simulated past its first change, and its change rate is pinned · L · closes A1, A2, A3 · needs 25.5
  - Finding BD-J. D?bar-sim-process, and spec 25's
    D?bar-sim-copy, D?bar-sim-bounds, D?bar-sim-output. Measures,
    changes nothing.
  - `scripts/bar_sim.py` (a process mode), `tests/test_bar_sim.py`,
    `results/analysis-bar-sim-<date>/`,
    `docs/experiments/analysis-bar-sim-process-<date>.md` and its
    index line in `docs/experiments/README.md`,
    `docs/specs/loop-log.md`.
  - Fails first: the process mode does not exist; the equality
    test on a second logged change and the 0.90 copy are the
    proof. Port the readings of `bd/r2/eng.py`, `run1.py` and
    `run2.py`, not their designs F1 to F4.
- [ ] **27.2** The generator scores every proposal of a run on one window · M · closes A4, A5 · needs —
  - Finding U4-A (reach known: the default SPY file ends 2015-12-31
    and the QQQ file 2024-12-02, and the skill passes no `--csv`,
    so SPY proposals are scored to 2015 and QQQ ones to 2024
    today). D?gen-one-window.
  - `engine/generator.py` (`score`), `scripts/loop_generate.py`
    (`main`), `tests/test_generator.py`,
    `tests/test_loop_generate.py`, `docs/specs/loop-log.md`.
  - Fails first: proof `unchecked/U4-s/t_window2.py` (with
    `t_e2e.py`): the 3 kept rules are QQQ on 2024-09-02 to
    2024-12-02 while the SPY rule ran from 2023-06-01.
- [ ] **27.3** The generator refuses a run with no registry, an output file that is an input, or a window too short · S · closes A6, A7, A8 · needs 27.2
  - Findings U4-D, U4-B, U4-C. D?gen-guards, D?gen-min-window.
  - `scripts/loop_generate.py` (`parser`, `main`),
    `tests/test_loop_generate.py`, `docs/specs/loop-log.md`.
  - Fails first: `unchecked/U4-o/run2.sh` after `run1.sh` (10
    scored, 3 kept, 0 registry lines), `unchecked/U4-s/t_alias.py`
    (`candidates.yaml` grows from 2 lines to 5),
    `unchecked/U4-s/t_short.py` (`MetricsError` traceback).
- [ ] **27.4** A spec edit after the chunk list is held, whatever heading starts it · S · closes A9, A10 · needs 25.21
  - Finding U5-D. D?hold-chunk-lines. Makes the hold stricter
    only.
  - `scripts/pr_hold.py` (`_outside_chunks`), `tests/test_pr_hold.py`,
    `docs/specs/pr-hold.md`.
  - Fails first: `unchecked/U5-o/s5_pr_hold.py` and
    `unchecked/U5-s/t_hold.py`: an indented heading, a setext
    heading and `<h2>` after the chunks give `auto` today.
  - A new test reads every `plan/NN-*.md` and checks that deleting
    or ticking each chunk line gives `auto`.
- [ ] **27.5** The review reads a spec's old text at the merge base and every file at one head · S · closes A11, A12 · needs 25.27
  - Findings U5-F (plausible: proved on a fake `gh` first), U5-E.
    D?review-merge-base, D?review-one-head.
  - `scripts/pr_review_input.py` (`hold_input`),
    `tests/test_pr_review_input.py`, `docs/specs/pr-review.md`,
    `.claude/skills/pr-review/SKILL.md` step 5 and its pin test
    `tests/test_pr_review_skill.py` (owner merges).
  - The compare is made only when a spec is modified. `FakeGh` in
    `tests/test_pr_review_input.py` gains a compare answer; the
    test at `:166-169` that pins `ref=BASE` moves to the merge
    base. Step 5 of the skill ("full text on the base and head
    commits") is edited to say merge base, and is listed under
    "Workflow and skill lines that change".
  - Fails first: a fake `gh` whose second `pulls/<n>` read
    returns another head (`t_pri.py` case D's fake returns one
    head always, so it cannot fail first); a fake `gh`
    with `base.sha` older than the merge base (U5-F has no
    script; `unchecked/U5-o/s6_pr_review_input.py` shows the
    comparison is `base.sha` against the head).
- [ ] **27.6** The option fetch starts early enough for the longest volatility window it fits · S · closes A13 · needs —
  - Finding U2-B. D?opt-spy-start. No fetch, no refit, no config
    value changes.
  - `scripts/fetch_option_bars.py` (`SPY_START`, the
    `FIT_WINDOWS` comment), the comment in `config/options.yaml`,
    `tests/test_fetch_option_bars.py`,
    `docs/specs/options-fill.md`.
  - Fails first: `unchecked/U2-o/t3_obs.py` and `t2_fetch.py`: 54
    closes before the first window day; 13 observations at
    `FIT_WINDOWS` against 20 at `(20,)`.
- [ ] **27.7** The archive is written whole, a rule is archived once, and a bad entry is a message · M · closes A14, A15 · needs —
  - Findings U5-A, U5-B. D?archive-whole, D?archive-once.
  - `scripts/loop_archive.py` (`main`, `_append`),
    `tests/test_loop_archive.py`, `docs/specs/loop-log.md`.
  - Fails first: `unchecked/U5-s/t_arc.py` cases 9 (a partial
    append leaves half an entry) and 3, 4 (archived twice; an
    `ArchiveError` traceback).
- [ ] **27.8** An empty incoming ledger is refused, not read as nothing new · S · closes A16 · needs —
  - Finding U5-C. D?ledger-empty. No workflow line changes.
  - `engine/ledger_branch.py` (`prepare_update`, `:50-51`),
    `tests/test_ledger_branch.py`, `docs/specs/fetch.md` (the
    ledger branch's section).
  - Fails first: `unchecked/U5-s/t_lb2.py` and `t_lb.py`: "B empty
    new: (False, 'no new records') exit 3".
- [ ] **27.9** A crypto entry of the forward file also reports its drawdown over every calendar day · S · closes A17, A18 · needs 20.6, 26.4
  - Finding U3-B. D?crypto-dd-all-days. Reported only.
  - `scripts/forward_sim.py` (`score_baselines` and 20.6's
    candidate path), `tests/test_forward_sim.py`,
    `docs/specs/loop-log.md`.
  - Fails first: `unchecked/U3-s/t5_fwd.py` and
    `unchecked/U3-o/t5_weekend_dd.py`: 0.104 against 0.005 (S),
    0.082 against 0.0035 (O); the field does not exist.
- [ ] **27.10** `reconcile` never reads a NaN as a match · S · closes A19 · needs 24.21
  - Finding U3-C. D?reconcile-nan. No caller today (S5-D).
  - `engine/reconcile.py` (`reconcile`), `tests/test_reconcile.py`,
    `docs/specs/reconcile.md`.
  - Fails first: `unchecked/U3-o/t3_reconcile.py` and
    `unchecked/U3-s/t4_stop_recon.py`: "broker cash NaN:
    Report(ok=True, differences=[] ...)"; the test runs with
    record=True and False.
- [ ] **27.11** One option contract is one position, whatever its spelling · M · closes A20, A21 · needs 24.26, 24.19, 26.11
  - Finding U2-A. D?occ-one-key. No runner sends an option order
    today. After 24.18 (nearby lines of `engine/broker.py`); 24.19
    and 26.11 are in `needs`. The `_options` set, the expiry
    settlement (`engine/broker.py:258-272`) and `_marks` use the
    same key.
  - `engine/broker.py` (`submit`, the position keys),
    `engine/governor.py` (the held quantity, `:194`),
    `tests/test_options_fill.py`, `tests/test_governor.py`,
    `docs/specs/options-fill.md`.
  - Fails first: `unchecked/U2-o/t1_broker.py`, `t4_cap.py` and
    `unchecked/U2-s/t2.py`: padded bought, compact sell refused;
    6 contracts and $2,400 against a cap of about $1,000.
- [ ] **27.12** `run_multi` refuses feeds on different clocks instead of sizing on a bar not yet known · S · closes A22 · needs —
  - Finding U1-A. D?multi-one-clock. No run changes today.
  - `engine/backtest.py` (`run_multi`), `tests/test_backtest.py`,
    `docs/specs/backtest-metrics.md`.
  - Fails first: `unchecked/U1-o/t_multi.py` (T5): a buy sized at
    198.51 shares where visible data gives about 99.
- [ ] **27.13** The regime module's docstring says 21 closes, as the code and the spec do · S · closes A23 · needs 24.14
  - Finding U3-D. Wording only.
  - `engine/regime.py` (module docstring),
    `tests/test_postmortem.py` (which 24.14 also edits).
  - Pins only: the code is right, so the pin is green on today's
    code; it fails if the docstring's 20 were ever made the code's.
