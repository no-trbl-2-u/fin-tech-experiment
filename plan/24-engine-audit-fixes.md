# 24 — The defects the 2026-12-08 engine audit found are fixed, each behind a test that failed first

> Every defect the engine audit tagged `new` or `known in
> part` is shown again by a test in `tests/` that fails on
> today's code, then fixed. The tier 1 ones go first. The
> paper loss stops and caps measure the $2,000 slice once the
> owner accepts ADR-0046.

## Why

The engine audit of 2026-12-08
(`docs/experiments/analysis-engine-audit-2026-12-08.md`) cut
`engine/` into six slices, had each read by two or three
reviewers who could not see each other, and kept a finding as
**confirmed** only when a script with a hand-known answer
printed the wrong output. It found 67 defects: 6 in tier 1
(they reach a run that happens today and can change what is
traded, what counts as evidence, or whether a limit fires), 23
in tier 2, 23 in tier 3 and 15 in tier 4. No open chunk removes
any of them.

The owner decided on 2026-12-08 (question dialog):

1. Every finding whose Plan column reads `new` (37) or `known
   in part` (5) becomes work in a chunk. The 25 rows that are
   fully `known` are not chunks; they are listed under Open
   questions with where each is already written down.
2. S5-A: in paper, the governor and the safety layer measure
   the virtual $2,000 slice, not the $100,000 account. This is
   ADR-0046, written as Proposed by this plot.
3. The findings are reference material (ADR-0001). A chunk
   proves its defect again with a failing test before it fixes
   it.

Checked in the worktree on 2026-12-08: the five tier 1 proofs
behind this spec's Asap chunks print the wrong answer today
(`h_paper_flag_lag.py`: the paper run reads Friday as no
week-end, the simulator as a week-end; `s3-opus/dsr_var0.py`:
0.79 at N=1000 with identical trials; `s4-opus/t4_rules.py`:
`trend` with `weeks: 26` trades trend 10 months and `months:
010` loads as 8; `s5-opus/s1_scaling.py`: a $1,000 loss in a day
sends the next buy; `s5-opus/s3_double_order.py`: two runs send
the same order twice). Every code reference below was read in
the worktree; where the audit's line numbers have moved, this
spec gives today's.

Learning metric this improves: whether the numbers the loop
rests on (the paper account, the evidence bar, the trial count,
the backtests) are what they say they are. It changes no limit
value and no paper rule.

## Design

### Decisions made upfront (do not ask)

1. **Scope** (owner, question dialog, 2026-12-08): the 42 rows
   tagged `new` or `known in part` are chunks; the 25 `known`
   rows are questions (owner decision 1 above).
2. **S5-A basis** (owner, question dialog, 2026-12-08): in
   paper the governor and the safety layer measure the $2,000
   slice: equity, daily loss, total loss, drawdown and position
   caps. Limit values do not change. Written as
   `docs/adr/0046-paper-limits-measure-the-slice.md`, Proposed.
   Only the owner sets it Accepted. The chunk that changes what
   the paper governor measures (24.8) waits for that, in the
   Held lane. The chunk that only measures and notes the slice
   (24.6) changes no behaviour and is built before.
3. **Prove first** (owner, 2026-12-08): each chunk ports its
   proof script to a test in `tests/` with made-up data and a
   fake client, sees it fail on today's code, then fixes. No
   real price file, no holdout, no network, no broker call.
4. **Not reproduced closes with no code.** S6-H (plausible, no
   proof script) stays in a chunk. The
   chunk writes the failing test first. If the test cannot be
   made to fail, the chunk records the row as "not reproduced"
   in `docs/experiments/`, with the test it tried, and changes
   no code. The same holds for any other row a builder cannot
   reproduce.

### Engineering decisions (logged for the owner's review)

Each is a `(proposed)` decision, settled into
`identity/decisions/` by the pending file, and queued as a
`[needs-user-call]` row in `plan/AUDIT.md`.

- **D15** · Order in `scripts/daily_paper_run.py`.
  24.1 (the week-end and month-end flags, S1-H) lands first,
  then 24.2 (the repeat-order guard, S5-C), both before chunk
  20.4. They are in the Asap lane, so `/next` builds them before
  20.4 (which waits on 20.1 to 20.3). After them, the flags no
  longer read the clock and the guard is keyed on the signal
  bar, so the "same answer at 23:43 UTC and at 01:15 UTC" part
  of spec 20's A6 holds by construction. 20.4 must then only
  move the cron and pin the times in its test; it must not put
  a clock date back into `week_end_flag`, `month_end_flag` or
  the repeat guard. This spec does not edit `plan/20-*.md`: the
  overlap is named here for the owner, who may trim A6.
- **S3-A is not decided here.** How the luck limb's spread of
  Sharpes is fixed changes how hard ADR-0036's bar is, which is
  the owner's call. It is an open question (below). 24.29 pins
  today's two failure cases in tests whatever the answer; 24.5,
  the fix, is held until the owner answers.
- **D16** · S4-D (tagged `known`) stays a
  question, not a chunk, although it sits in the function 24.22
  changes (`engine/trials.py:143-145`, `identity`). S4-I is
  chunked for the registry half (24.24); its decision-log half
  is a question.
- **D18** · S6-K and S1-G are fixed by one "high
  below low" check, used by the fetch (`engine/fetch.py:100`,
  `validate_rows`) and the loader (`engine/data.py:109`,
  `validate_bars`): one chunk, 24.11.
- **D19** · A stricter check never makes stored
  history unreadable. Lines already on the `paper-config`
  branch (decision lines, forward-file rules, trial lines) and
  ledger notes such as `safety_peak` must still read after any
  chunk here. Strict checks apply where a rule or line is
  written or loaded from a rules file; reading what is stored
  stays as lenient as today. Each such chunk carries a history
  test. `engine/loop_log.py:77-78` documents that an unread key
  "makes no difference", and `tests/test_strategy_table.py:110`
  pins it for stored rules.
- **D21** · Asap only for chunks that close a tier 1
  row and need no owner step: 24.1 (S1-H), 24.2 (S5-C), 24.3 and
  24.4 (S4-A), 24.29 (S3-A, tests only), 24.6 (S5-A
  measurement). The rest are `anytime`, in tier order. 24.8
  (S5-A limits) is held for ADR-0046, and 24.5 (S3-A fix) for
  the owner's S3-A answer; once answered, the owner may move
  either to the Asap lane. Every chunk is S or M; anything larger was
  split. S6-A, the sixth tier 1 row, is `known` and so a
  question (answered 2026-12-09: chunk 31.1 of spec 31).
- **D22** · S1-H. The paper run decides "is
  this bar a week-end or month-end" from the next XNYS session
  after the last visible bar, as the simulator does
  (`engine/backtest.py:67-70`). With no calendar installed, the
  next weekday stands in, and a test names the one case it
  misses (a holiday on the last weekday of a week or month).
  `now` stops deciding the flags.
- **D23** · S5-C. The repeat guard is keyed on the
  signal bar's date (`signal_date` in each `order` record,
  `engine/broker.py:80-83`), not on the UTC date
  (`scripts/daily_paper_run.py:72-74`). Two runs that see the
  same last bar, whether either side of 00:00 UTC or either
  side of a market holiday, refuse the second. As a second
  layer, orders still open at the broker count in the position
  used for sizing.
- **D24** · S5-A. The slice's equity is $2,000 plus
  the slice's own profit and loss: its cash and positions are
  rebuilt from the ledger's own fills (as `engine/reconcile.py`
  does), positions valued at the broker's current price. Total
  loss is $2,000 less that equity. Today's loss stays the
  account's dollar change for the day (`last_equity` less
  `equity`), which is the slice's while the account holds only
  the slice's trades. The slice's numbers fail closed when the
  ledger's positions and the broker's differ beyond a small
  tolerance.
- **D25** · S5-A. The slice's peak is a new ledger
  note, `safety_peak_slice`. The old `safety_peak` notes (about
  $100,000) stay in the ledger and still read, but stop setting
  the peak from the switch on; they would otherwise read as a
  98% drawdown and halt the first run.
- **D26** · A latch must outlive the runner. Found
  by the scripts audit on 2026-12-08, not one of the 42 rows:
  `engine/safety.py:41-42` reads a latch only from a file beside
  the ledger (`ledger.jsonl.latch-halt`), `paper-run.yml` loads
  and pushes only `ledger.jsonl` (lines 75-76 and 160-164), and
  `Safety._scan` (`engine/safety.py:64-79`) does not read back
  its own `safety_latch_set` note. A fresh runner with the same
  ledger buys again after a halt. It cannot bite today, since
  no halt can trip on $100,000 (S5-A); it bites as soon as 24.8
  lands, so 24.8 needs 24.7. Fix: a latch is set when its file
  is there **or** the ledger holds a `safety_latch_set` note for
  it with no later `safety_latch_cleared` note. The owner
  clears it by deleting the file on the PC (as today) and, for
  the paper-run branch, by running a new owner-only script that
  appends the clear note. How the owner clears a latch is
  already an open owner row in `plan/AUDIT.md` ("How you clear
  a latched halt or permanent stop"); this changes it, so it is
  queued.
- **D27** · S5-B. A send that raises writes a note
  "submit outcome unknown" under the client order id and leaves
  the order open to `refresh_pending`, which looks it up by
  client order id; not found closes it as not received. It is
  never logged as an ordinary refusal
  (`engine/alpaca_adapter.py:256-260` does that today). Not
  checked against the real Alpaca library, which is not
  installed here.
- **D28** · S3-B. Both block bootstraps
  (`engine/montecarlo.py:69-77`, `engine/metrics.py:166-190`)
  become circular: a block may start at any day and wraps to the
  start. Every day is then drawn equally often. Stored result
  files are not rewritten (spec 18's rule); a re-run is a new
  experiment.
- **D29** · S3-E. The tag shown for a worst
  day and for an episode's trough is the tag of the close
  before it, the regime the day began in. `regime.tags` is
  unchanged, which matches the lag chunk 19.2 gave
  `RegimeFilter`.
- **D30** · S1-E, S1-A, S1-I. A calendar month
  missing inside a trend or momentum look-back holds cash,
  counted by calendar month, not by place in the list (the
  "missing data is cash" rule of `docs/specs/strategies.md`).
  `VolTarget` takes the periods per year (252 for a stock, 365
  for a pair). A look-back of equal closes gives weight 0, not
  1. The refusal of `vol_target` on a pair (chunk 20.5) stays.
- **D31** · S1-B, S1-D. In whole-share mode a buy
  is cut to the whole shares the cash pays for, in `run` and
  `run_multi` alike. The default fractional path does not
  change by a cent.
- **D32** · S2-A, S2-B, S2-D, S2-E. The
  simulated broker refuses a fill price that is not a positive
  finite number; tests the $1 minimum on the money moved at the
  fill price, a clipped buy included, and keeps refusing an exit
  under $1, as Alpaca does; and writes an `order` row only when
  its own checks pass. A refused order still uses a daily order
  slot (conservative; whether it should is the owner's, under
  S2-H's question).
- **D20** · S4-A. One strict reader in
  `engine/paper_rules.py` for every rules file: a key the
  rule's strategy does not read is refused (the type's `keys`,
  `engine/paper_rules.py:29`, become enforced in place of the
  union `KEYS`, `:46-47`), a repeated key is refused, and a
  number with a leading zero is refused. Stored lines read
  leniently (D19). The first daily simulation
  after 24.3 is watched: a line on `paper-config` with an
  unread key would now stop `forward_sim.candidates`, and the
  message names the file and the line.
- **D33** · S4-F, S4-G, S4-E, S4-J, S4-I. A rule is
  compared in a canonical form (defaults spelled out, numbers
  as numbers, `reason` and other notes left out) for identity
  and the distinct key; `trials.check` accepts a stored `key`
  in the old or the new spelling, so the registry stays
  readable. A `grid`, `backtest` or `loop` line whose window
  ends after 2024-12-02 is refused on append, never on read; a
  `forward` line is not. The registry is locked while one
  writer reads and appends, with a sidecar file made by
  exclusive create; a stale lock is reported, never removed.
- **D34** · S6-K, S1-G, S6-I, S6-L, S6-M. A bar with
  high below low is refused; rows outside the dates asked for
  are trimmed; a bar whose session has not ended is dropped with
  a note; missing sessions and a late first bar are warnings in
  the meta file and on screen, not refusals, so the daily fetch
  does not stop. A repeated date in a stored file is an error.
  Data and meta are written as a pair through a temporary file
  and a rename, and the meta file gains `csv_sha256`.
- **D35** · S4-B, S4-C, S4-K. The CI guard flags a
  span that starts inside the holdout and ends after it, a
  record with only a start inside it, and a date inside it held
  in a curve or a return list. "Used once" is enforced by a pure
  guard (a record of the first use, a refusal of the second)
  that no reader calls yet: arming the holdout stays the
  owner's. `seal_file` skips a row already sealed and rewrites
  the tuning file through a temporary file and a rename. No
  test opens the sealed file.
- **D36** · S6-G, S6-H. The simulated broker
  refuses an option buy on or after its expiry date, and an
  option fill priced at 0 or less. Marks and settlement keep
  "intrinsic at expiry" (`docs/specs/options-fill.md:23`). A
  pure function says whether an underlying file is unadjusted;
  the future option runner calls it. `OPTION_MODEL` is bumped
  only if a price changes.

### How this plot is queued

- The pending format has an Asap lane entry (an `## Edit` of
  `plan/README.md`), so the six Asap chunks are queued there,
  and 24.5 and 24.8 are put in the Held lane the same way.
- `[needs-user-call]` rows are added by an `## Edit` of
  `plan/AUDIT.md` in the pending file (`plan/` is editable by
  settle). They are also listed in the pull request
  description, as `agents.md` rule 9 asks of a contributor.

### Workflow lines that change (owner merges)

`.github/workflows/` files are fenced (`agents.md` rule 7). One
chunk here proposes an edit on its branch; the owner reads and
merges it.

- `paper-run.yml:120-122`: the `persist-ledger` job runs when
  `run` sent orders and then failed (chunk 24.10). Its sha1 pin
  in `tests/test_cloud_loop_workflows.py:48` changes with it.
  Chunk 20.4 edits another line of the same file (the cron) and
  recomputes the pin; spec 25's 25.20 edits it after 24.10.

### Order against specs 20, 22, 25 and 26

Specs 25 and 26 are a separate plot (`plot/scripts-audit-fixes`)
and edit some of the same functions. Spec 24's chunks land first
unless a line below says otherwise; the later chunk rebases.

- `scripts/daily_paper_run.py`, the run function: 24.1, 24.2 and
  24.9 first, then spec 25's 25.17, 25.24 and 25.11 (held), in
  that order.
- `engine/safety.py`: 24.7 first, then 25.24 and 25.26; 24.8
  (held) rebases on what has landed.
- `engine/overfit.py`, `scripts/loop_decision.py`,
  `scripts/loop_scorecard.py`: 24.29 first, then 25.10 and 25.15;
  24.5 (held) lands after 25.15 and, if the owner agrees, after
  25.5.
- `engine/trials.py`: 24.22 to 24.24, then 25.6; 24.23, then
  26.9.
- `scripts/loop_postmortem.py`: 24.14, then 25.13.
- `.github/workflows/paper-run.yml`: 24.10, then 25.20.
- `load_rule` and the rules readers: 24.3 and 24.4 against 25.1
  and 25.2 have no logical order; the second rebases. 26.4 and
  26.15 come after 24.4.
- `engine/broker.py`: 24.18, 24.19, then 24.26, then 26.11.
- `engine/grid.py`, the spec load: 24.13, then 26.23.
- Bars and meta: 24.11, 24.12 and 24.27, then 26.19.
- `engine/strategies.py`: 24.15 first, then 26.25 (its A58 fails
  until 24.15). 24.15 and spec 22's 22.1 both change `VolTarget`:
  24.15 lands first.
- Within this spec: 24.9 lands before the held 24.8 (both edit
  `engine/alpaca_adapter.py`); 24.19 before 24.26 (nearby lines
  of `engine/broker.py`).
- The pending file anchors on spec 20's row, so
  `plot-crypto-forward-sim.md` settles first; settle takes
  pending files by date, then name, which already does that.

### Owner steps (not chunks)

- Read ADR-0046 and set it Accepted (or say what to change),
  and answer question 6. Then delete 24.8's Held line, and, if you want it first,
  add it to the Asap lane.
- Answer the S3-A question below (options a to d). Then
  delete 24.5's Held line, or delete 24.5 under option (d).
- Answer the order-sizing question (spec 25's question 6)
  before 24.8 lands. It has no default.
- Merge chunk 24.10's workflow edit.
- After 24.7, the way you clear a latched halt or permanent
  stop on the paper run changes (D26).

### Later (not built by this spec)

- Whatever the owner decides on the 25 `known` rows.
- A caller for `engine/reconcile.py` (S5-D): spec 31's 31.2,
  which needs 24.21 (otherwise the check raises a false alarm of
  about $98,000 every run).
- Wiring the "used once" guard to a holdout reader: the reader
  does not exist and is the owner's to arm.

## Contracts

- `overfit.dsr` and its check-in 2 pins do not change. Only the
  variance `dsr_of` is given changes, and only upward.
- The paper ledger stays append-only and hash-chained. New note
  names are added (`safety_peak_slice`, `slice_state`,
  `safety_latch_cleared`, "submit outcome unknown"); no old
  record's meaning changes, and an old ledger still verifies and
  reads.
- `log/trials.jsonl` lines written before this spec still read
  with the same N, distinct N and effective N.
- Decision lines and forward-file rules already stored still
  read and key to the same string.
- No chunk edits `config/limits.yaml`, `config/paper_rules.yaml`
  or `config/candidates.yaml`, or pushes `paper-config`,
  `paper-ledger` or `daily-sim`.

## Acceptance

Each item names the audit rows it closes.

- **A11** Near-identical trial series no longer switch the
  deflation off, by the method the owner chose for S3-A; the
  0.95 bar, N and `overfit.dsr` are unchanged. (S3-A)
- **A12** The evidence bar's luck limb and the scorecard say in
  their note how the spread was set, and
  `docs/specs/loop-log.md` says so. `overfit.dsr`'s check-in 2
  tests pass unchanged. (S3-A)
- **A15** In paper, with the account at $100,000 and the slice
  down $1,000 in a day, a buy is refused by the 3% daily stop.
  (S5-A)
- **A58** In paper, a slice total loss of $2,000 latches the
  permanent stop. (S5-A)
- **A59** In paper, slice equity 15% below the slice's peak
  de-risks. (S5-A)
- **A60** In paper, slice equity 22% below the slice's peak
  halts. (S5-A)
- **A61** In paper, a non-index buy over 25% of slice equity is
  refused; a backtest of the same rule gives the same numbers as
  before 24.8. (S5-A)
- **A16** A ledger that holds account-scale `safety_peak` notes
  does not de-risk or halt the first run on the slice basis.
  (S5-A)
- **A19** When `run` fails after sending orders, `persist-ledger`
  still saves the new records; when `run` sent nothing it does
  nothing. (S5-F)

## Open questions

Each is the owner's unless marked engineering. A default is
given where work could go on without the answer.

**Raised by this spec**

- **Order sizing on the slice** (S5-A, money). This is the
  audit's question 6, printed once with its options in spec 25
  (pull request of `plot/scripts-audit-fixes`). No favourite: it
  is about your own money (interview rules, rule 12). Today the
  run sizes on `min(broker.equity(), 2000)`
  (`scripts/daily_paper_run.py:142`), always $2,000 on a
  $100,000 account; 24.6 and 24.8 do not touch that line. After
  24.8, a slice that has lost money and still sizes at $2,000
  has full buys refused: the position cap exempt from the 25%
  rule is 100% of equity, and $1,990 is over the slice's
  equity. 24.8 is held on this answer and on ADR-0046.
- **ADR-0046** (in paper, the limits measure the $2,000 slice).
  - (a) Accept it as written.
  - (b) Accept it with a different peak or tolerance.
  - (c) Reject it: the limits keep measuring the whole account.
  - No favourite: it sets what a limit measures (interview
    rules, rule 12). The audit's S5-A row shows no paper stop
    can fire today. Until you answer, 24.8 is held.
- **S3-A: how should the luck limb's spread of Sharpes be set?**
  (changes how hard ADR-0036 limb 4 is). In every option below
  the 0.95 bar and N are unchanged.
  - *Today* (`scripts/loop_decision.py:197-206`,
    `engine/overfit.py:60-76`): the spread comes from the few
    rules in the forward file, the challenger among them. Two
    failure cases: near-copies of one rule have almost no spread,
    so the expected best Sharpe by luck is 0 and the bar is the
    plain probabilistic Sharpe whatever N is (0.79 against 0.008
    at N=1000 in the proof); and a lone strong challenger among
    weak rules widens the spread itself, so it raises its own bar.
  - *What a spread from the N counted trials with a 1/(T-1)
    floor would require* (no skew, worked from `engine/overfit.py`
    on 2026-12-08): at N=154, an annual Sharpe of about 9.2 at 60
    sessions, 4.4 at 250 and 3.1 at 500. At an effective N of 11
    (the 2026-12-05 audit's figure, `plan/18-audit-fixes.md`;
    today's effective N needs the real registry and is not
    computed): about 6.9, 3.3 and 2.3.
  - (a) Spread from the counted trials, with the 1/(T-1) floor.
    Near-copies: fixed. Lone challenger: its own weight in the
    spread is small. The bar becomes the first figures above: in
    practice no change passes in the first year.
  - (b) As (a), deflating for the effective number of
    independent trials instead of the raw count. Near-copies:
    fixed. Lone challenger: as (a). The bar is the second figures
    above, still out of reach for a year or more.
  - (c) Keep today's spread, leave the challenger out of it, and
    refuse to judge (limb not passed) when the forward file has
    fewer than a stated number of unlike rules. Near-copies: the
    limb fails closed instead of passing undeflated. Lone
    challenger: fixed. The bar stays near today's for a varied
    forward file; S3-F's understated spread remains.
  - (d) Leave the code and accept S3-A as a known limit.
    Neither case is fixed.
  - Default taken: none. 24.5 is held and the code stays as it
    is; 24.29 pins today's behaviour in tests.
- **S3-F**: should the spread also cover every rule in the
  registry? Options (a) and (b) above would answer it. Written down: `docs/specs/loop-log.md:1180`.
- **S4-D**: should a rerun under the same id with a different
  end, capital or costs count as a new try? It sits in the
  function 24.22 changes (`engine/trials.py:143-145`). Written
  down: `docs/specs/loop-log.md`, registry section; pull
  request 110.
- **S4-I, decision-log half**: should `loop_log.append` take the
  registry's lock (24.24) too? Written down:
  `docs/specs/loop-log.md:140`.
- **Question 2 (S2-F, a limit).** Is the 3% daily loss stop a
  share of the day's starting equity or of current equity?
  - (a) The day's starting equity.
  - (b) Current equity, as today (`docs/specs/governor.md:174`).
  - No favourite: it sets what a limit measures (interview
    rules, rule 12). After a loss, (b) stops a little later than
    (a). Default taken: none; no chunk.
- **Question 3 (S2-H, a limit).** Should the risk-per-trade limit
  apply in simulation, where orders carry no stop price?
  - (a) Yes: simulated orders get a stop price, and the limit is
    checked.
  - (b) No, as today (`docs/specs/governor.md:57`).
  - No favourite: it sets what a limit measures (interview
    rules, rule 12). Today the limit never binds in a backtest.
    Default taken: none; no chunk.
- **Question 4 (S4-C).** Should the "holdout used once" rule be
  enforced in code before the holdout is opened?
  - (a) Yes: the reader, when it is built, must call 24.17's
    guard.
  - (b) No: the rule stays written down only.
  - No favourite: the holdout is yours to open (CLAUDE.md).
    Default taken: 24.17 builds the guard and nothing calls it
    (D35 carries that part); arming a reader stays
    yours.
- **Question 5 (S6-A, tier 1).** Should `--now` be removed from
  `scripts/ai_decision.py`, or is there a use for it?
  - (a) Remove it.
  - (b) Keep it, for a use you name.
  - Recommendation: (a), unless you have a use: with `--now` a
    writer can date a decision at any time, so the replay can
    score a decision made after the fact. This is an engineering
    question about the evidence, not a limit. Default taken:
    none; no chunk (superseded by the answer below: chunk 31.1).
    Spec 26's 26.15 adds a "first session after
    now" check, which `--now` still gets round.
  - owner: (a) remove it, answered 2026-12-09; chunk 31.1.

**Tier 1 rows whose fix waits on you**

| Row | What the chunks do now | Question that unblocks the fix |
|---|---|---|
| S3-A | 24.29 pins today's two cases | the S3-A question (24.5) |
| S5-A | 24.6 measures and notes the slice; 24.7 keeps a latch | ADR-0046 and question 6 (24.8) |
| S6-A | chunk 31.1 (spec 31) removes `--now` | question 5, answered 2026-12-09: remove it |

**The 25 rows tagged `known` (no chunk)**

Simulator and statistics:
- S1-F: the benchmark holds no cash buffer. `docs/specs/strategies.md:10`.
- S1-C: a curve that never falls ranks last on Calmar.
  `docs/specs/backtest-metrics.md:24`, `:27`.
- S1-L: Calmar uses calendar days, its interval bar count.
  `docs/specs/backtest-metrics.md:24`, `:26`.
- S3-F: see above. `docs/specs/loop-log.md:1180`.
- S3-C: the Monte Carlo pass rate tests two limbs of three.
  `docs/specs/grid.md:9`.
- S3-D: "fragile" tests only total return at 2x costs.
  `plan/AUDIT.md` rows 14.3 and 14.4.

Execution and the paper path:
- S2-F: the daily stop is a share of current equity, not the
  day's start (audit question 2). `docs/specs/governor.md:174`.
- S2-H: no stop price, so no risk-per-trade check in simulation
  (audit question 3). `docs/specs/governor.md:57`, `:143`.
- S2-I: one tax rate on the whole-run net. `docs/specs/grid.md:13`;
  chunk 14.6 puts it on the forward table.
- S2-G: the order cap also blocks a de-risking sell.
  `docs/specs/governor.md:58`.
- S5-D: `reconcile` has no caller. Pull request 110.
- S5-G: two ledger objects on one file; `verify` catches it.
  `docs/specs/ledger.md:46`.
- S5-I: the gap report prices a late order at the first session.
  `plan/AUDIT.md` row 14.1.

Registry, holdout, data, options and the AI trader:
- S4-D: see above.
- S4-H: a forward line keeps first-seen returns. Pull request 110.
- S4-L: a full-width ticker passes the block list by name.
  `plan/AUDIT.md` row 02.4.
- S4-M: the idea screen misses "hold-out".
  `docs/specs/idea-record.md:92`.
- S4-N: the "engine changed" mark leaves out `config/`.
  `plan/notes.md` 18.9.
- S6-A (tier 1): question 5 above.
  `docs/specs/ai-trader.md:51`; `plan/AUDIT.md` row 12.1.
- S6-B: the replay does not check a decision's symbols.
  `plan/AUDIT.md` row 12.3.
- S6-E: the AI trader counts as one rule tried. ADR-0034.
- S6-F: no dividends or early exercise in the option model.
  ADR-0042; `docs/specs/options-fill.md:19`.
- S6-J: the bar writer accepts dates after 2024-12-02 into any
  path. `docs/specs/fetch.md:15`.
- S6-D: the replay drops a bad decision; the loader refuses the
  log. `plan/AUDIT.md` rows 12.1, 12.2.
- S6-N: weights may sum to 1 plus one part in a billion.
  `docs/specs/ai-trader.md:40`.

## Finding to chunk

The 42 rows in scope, each in one chunk, except S4-A, S5-A and
S3-A, whose parts are split across two chunks as noted.

| Finding | Tier | Tag | Chunk |
|---|---|---|---|
| S1-H | 1 | new | 24.1 |
| S5-C | 1 | new | 24.2 |
| S4-A | 1 | known in part | 24.3 (unread key), 24.4 (repeated key, leading zero) |
| S3-A | 1 | new | 24.29 (tests pin today's behaviour), 24.5 (fix, held) |
| S5-A | 1 | known in part | 24.6 (measure, no behaviour change), 24.8 (limits) |
| S5-B | 2 | new | 24.9 |
| S5-F | 2 | new | 24.10 |
| S6-K | 2 | new | 24.11 |
| S6-L | 2 | new | 24.12 |
| S3-B | 2 | new | 24.13 |
| S3-E | 2 | new | 24.14 |
| S1-E | 2 | new | 24.15 |
| S4-B | 2 | new | 24.16 |
| S4-C | 2 | known in part | 24.17 |
| S1-G | 3 | new | 24.11 |
| S6-I | 3 | new | 24.11 |
| S6-M | 3 | new | 24.12 |
| S1-A | 3 | new | 24.15 |
| S1-I | 3 | new | 24.15 |
| S1-B | 3 | new | 24.18 |
| S1-D | 3 | new | 24.18 |
| S2-A | 3 | new | 24.19 |
| S2-B | 3 | new | 24.19 |
| S2-C | 3 | new | 24.20 |
| S5-E | 3 | new | 24.21 |
| S4-F | 3 | new | 24.22 |
| S4-G | 3 | new | 24.22 |
| S4-E | 3 | new | 24.23 |
| S4-J | 3 | new | 24.23 |
| S4-I | 3 | known in part | 24.24 (registry half) |
| S4-K | 3 | new | 24.25 |
| S6-G | 3 | known in part | 24.26 |
| S6-H | 3 | new | 24.26 |
| S3-G | 4 | new | 24.13 |
| S5-H | 4 | new | 24.9 |
| S2-D | 4 | new | 24.19 |
| S2-E | 4 | new | 24.19 |
| S1-J | 4 | new | 24.27 |
| S1-K | 4 | new | 24.27 |
| S2-J | 4 | new | 24.28 |
| S5-J | 4 | new | 24.28 |
| S6-C | 4 | new | 24.28 |

24.7 closes no audit row: it is the latch dependency of S5-A
found by the scripts audit (D26).

## Chunks
Measure: 9 open · 53 closed · next A63

- [ ] **24.5** The luck test cannot fall back to an undeflated Sharpe when the compared rules move together · M · closes A11, A12 · needs —
  - Finding S3-A. Held until the owner answers the S3-A
    question; built to the option chosen. Under option (d) the
    chunk is deleted and 24.29's tests stay. 24.29 was numbered
    later; ids are not reused.
  - Lands after spec 25's 25.15 and, if the owner agrees, 25.5.
  - `engine/overfit.py:60-76`, `scripts/loop_decision.py:197-206`,
    `scripts/loop_scorecard.py:784-807`, `tests/test_overfit.py`
    (24.29's pins flip), `tests/test_evidence_bar.py`,
    `tests/test_loop_scorecard.py`, `docs/specs/loop-log.md`.
- [ ] **24.8** In paper, the governor and the safety layer read the slice, so the stops and caps can fire · M · closes A15, A16, A58, A59, A60, A61 · needs —
  - Finding S5-A. Held until the owner sets ADR-0046 Accepted and
    answers question 6 (spec 25). After 24.9.
    D25.
  - `engine/alpaca_adapter.py:207-217` (`_gov_state` hands in
    the slice), `engine/safety.py` (the slice peak note),
    `tests/test_alpaca_adapter.py`, `tests/test_safety.py`,
    `tests/test_halt_drill.py`, `docs/specs/governor.md`
    ("Numbers"), `docs/specs/alpaca-adapter.md`. Does not edit
    `config/limits.yaml`, `engine/governor.py` or the sizing at
    `scripts/daily_paper_run.py:142`.
  - Fails first: proofs `s5-opus/s1_scaling.py` and
    `s5-sonnet/t1_scale.py`.
- [ ] **24.10** A paper run that fails after sending still saves its ledger records · S · closes A19 · needs —
  - Finding S5-F (confirmed by reading in the scripts audit;
    proofs `p4-sonnet/t9.py`, `p4-opus/t3_alerts.py`).
  - `.github/workflows/paper-run.yml:120-122` and the pin at
    `tests/test_cloud_loop_workflows.py:48`. The owner merges it.
