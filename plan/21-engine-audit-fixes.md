# 21 — The defects the 2026-12-08 engine audit found are fixed, each behind a test that failed first

> Every defect the engine audit tagged `new` or `known in
> part` is shown again by a test in `tests/` that fails on
> today's code, then fixed. The tier 1 ones go first. The
> paper loss stops and caps measure the $2,000 slice once the
> owner accepts ADR-0043.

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
   ADR-0043, written as Proposed by this plot.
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
   `docs/adr/0043-paper-limits-measure-the-slice.md`, Proposed.
   Only the owner sets it Accepted. The chunk that changes what
   the paper governor measures (21.8) waits for that, in the
   Held lane. The chunk that only measures and notes the slice
   (21.6) changes no behaviour and is built before.
3. **Prove first** (owner, 2026-12-08): each chunk ports its
   proof script to a test in `tests/` with made-up data and a
   fake client, sees it fail on today's code, then fixes. No
   real price file, no holdout, no network, no broker call.
4. **Not reproduced closes with no code.** S6-H (plausible, no
   proof script) and S4-K (no proof script) stay in chunks. The
   chunk writes the failing test first. If the test cannot be
   made to fail, the chunk records the row as "not reproduced"
   in `docs/experiments/`, with the test it tried, and changes
   no code. The same holds for any other row a builder cannot
   reproduce.

### Engineering decisions (logged for the owner's review)

Each is a `(proposed)` decision, settled into
`identity/decisions/` by the pending file, and queued as a
`[needs-user-call]` row in `plan/AUDIT.md`.

- **D?paper-run-order** · Order in `scripts/daily_paper_run.py`.
  21.1 (the week-end and month-end flags, S1-H) lands first,
  then 21.2 (the repeat-order guard, S5-C), both before chunk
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
  the owner's call. It is an open question (below). 21.29 pins
  today's two failure cases in tests whatever the answer; 21.5,
  the fix, is held until the owner answers.
- **D?audit-known-split** · S4-D (tagged `known`) stays a
  question, not a chunk, although it sits in the function 21.22
  changes (`engine/trials.py:143-145`, `identity`). S4-I is
  chunked for the registry half (21.24); its decision-log half
  is a question.
- **D?one-bar-check** · S6-K and S1-G are fixed by one "high
  below low" check, used by the fetch (`engine/fetch.py:100`,
  `validate_rows`) and the loader (`engine/data.py:109`,
  `validate_bars`): one chunk, 21.11.
- **D?lenient-history** · A stricter check never makes stored
  history unreadable. Lines already on the `paper-config`
  branch (decision lines, forward-file rules, trial lines) and
  ledger notes such as `safety_peak` must still read after any
  chunk here. Strict checks apply where a rule or line is
  written or loaded from a rules file; reading what is stored
  stays as lenient as today. Each such chunk carries a history
  test. `engine/loop_log.py:77-78` documents that an unread key
  "makes no difference", and `tests/test_strategy_table.py:110`
  pins it for stored rules.
- **D?spec21-lanes** · Asap only for chunks that close a tier 1
  row and need no owner step: 21.1 (S1-H), 21.2 (S5-C), 21.3 and
  21.4 (S4-A), 21.29 (S3-A, tests only), 21.6 (S5-A
  measurement). The rest are `anytime`, in tier order. 21.8
  (S5-A limits) is held for ADR-0043, and 21.5 (S3-A fix) for
  the owner's S3-A answer; once answered, the owner may move
  either to the Asap lane. Every chunk is S or M; anything larger was
  split. S6-A, the sixth tier 1 row, is `known` and so a
  question.
- **D?paper-next-session** · S1-H. The paper run decides "is
  this bar a week-end or month-end" from the next XNYS session
  after the last visible bar, as the simulator does
  (`engine/backtest.py:67-70`). With no calendar installed, the
  next weekday stands in, and a test names the one case it
  misses (a holiday on the last weekday of a week or month).
  `now` stops deciding the flags.
- **D?repeat-key** · S5-C. The repeat guard is keyed on the
  signal bar's date (`signal_date` in each `order` record,
  `engine/broker.py:80-83`), not on the UTC date
  (`scripts/daily_paper_run.py:72-74`). Two runs that see the
  same last bar, whether either side of 00:00 UTC or either
  side of a market holiday, refuse the second. As a second
  layer, orders still open at the broker count in the position
  used for sizing.
- **D?slice-basis** · S5-A. The slice's equity is $2,000 plus
  the slice's own profit and loss: its cash and positions are
  rebuilt from the ledger's own fills (as `engine/reconcile.py`
  does), positions valued at the broker's current price. Total
  loss is $2,000 less that equity. Today's loss stays the
  account's dollar change for the day (`last_equity` less
  `equity`), which is the slice's while the account holds only
  the slice's trades. The slice's numbers fail closed when the
  ledger's positions and the broker's differ beyond a small
  tolerance.
- **D?slice-peak** · S5-A. The slice's peak is a new ledger
  note, `safety_peak_slice`. The old `safety_peak` notes (about
  $100,000) stay in the ledger and still read, but stop setting
  the peak from the switch on; they would otherwise read as a
  98% drawdown and halt the first run.
- **D?latch-in-ledger** · A latch must outlive the runner. Found
  by the scripts audit on 2026-12-08, not one of the 42 rows:
  `engine/safety.py:41-42` reads a latch only from a file beside
  the ledger (`ledger.jsonl.latch-halt`), `paper-run.yml` loads
  and pushes only `ledger.jsonl` (lines 75-76 and 160-164), and
  `Safety._scan` (`engine/safety.py:64-79`) does not read back
  its own `safety_latch_set` note. A fresh runner with the same
  ledger buys again after a halt. It cannot bite today, since
  no halt can trip on $100,000 (S5-A); it bites as soon as 21.8
  lands, so 21.8 needs 21.7. Fix: a latch is set when its file
  is there **or** the ledger holds a `safety_latch_set` note for
  it with no later `safety_latch_cleared` note. The owner
  clears it by deleting the file on the PC (as today) and, for
  the paper-run branch, by running a new owner-only script that
  appends the clear note. How the owner clears a latch is
  already an open owner row in `plan/AUDIT.md` ("How you clear
  a latched halt or permanent stop"); this changes it, so it is
  queued.
- **D?submit-unknown** · S5-B. A send that raises writes a note
  "submit outcome unknown" under the client order id and leaves
  the order open to `refresh_pending`, which looks it up by
  client order id; not found closes it as not received. It is
  never logged as an ordinary refusal
  (`engine/alpaca_adapter.py:256-260` does that today). Not
  checked against the real Alpaca library, which is not
  installed here.
- **D?bootstrap-circular** · S3-B. Both block bootstraps
  (`engine/montecarlo.py:69-77`, `engine/metrics.py:166-190`)
  become circular: a block may start at any day and wraps to the
  start. Every day is then drawn equally often. Stored result
  files are not rewritten (spec 18's rule); a re-run is a new
  experiment.
- **D?regime-prior-close** · S3-E. The tag shown for a worst
  day and for an episode's trough is the tag of the close
  before it, the regime the day began in. `regime.tags` is
  unchanged, which matches the lag chunk 19.2 gave
  `RegimeFilter`.
- **D?strategy-inputs** · S1-E, S1-A, S1-I. A calendar month
  missing inside a trend or momentum look-back holds cash,
  counted by calendar month, not by place in the list (the
  "missing data is cash" rule of `docs/specs/strategies.md`).
  `VolTarget` takes the periods per year (252 for a stock, 365
  for a pair). A look-back of equal closes gives weight 0, not
  1. The refusal of `vol_target` on a pair (chunk 20.5) stays.
- **D?whole-share-cut** · S1-B, S1-D. In whole-share mode a buy
  is cut to the whole shares the cash pays for, in `run` and
  `run_multi` alike. The default fractional path does not
  change by a cent.
- **D?sim-broker-checks** · S2-A, S2-B, S2-D, S2-E. The
  simulated broker refuses a fill price that is not a positive
  finite number; tests the $1 minimum on the money moved at the
  fill price, a clipped buy included, and keeps refusing an exit
  under $1, as Alpaca does; and writes an `order` row only when
  its own checks pass. A refused order still uses a daily order
  slot (conservative; whether it should is the owner's, under
  S2-H's question).
- **D?rules-strict** · S4-A. One strict reader in
  `engine/paper_rules.py` for every rules file: a key the
  rule's strategy does not read is refused (the type's `keys`,
  `engine/paper_rules.py:29`, become enforced in place of the
  union `KEYS`, `:46-47`), a repeated key is refused, and a
  number with a leading zero is refused. Stored lines read
  leniently (D?lenient-history). The first daily simulation
  after 21.3 is watched: a line on `paper-config` with an
  unread key would now stop `forward_sim.candidates`, and the
  message names the file and the line.
- **D?trial-registry** · S4-F, S4-G, S4-E, S4-J, S4-I. A rule is
  compared in a canonical form (defaults spelled out, numbers
  as numbers, `reason` and other notes left out) for identity
  and the distinct key; `trials.check` accepts a stored `key`
  in the old or the new spelling, so the registry stays
  readable. A `grid`, `backtest` or `loop` line whose window
  ends after 2024-12-02 is refused on append, never on read; a
  `forward` line is not. The registry is locked while one
  writer reads and appends, with a sidecar file made by
  exclusive create; a stale lock is reported, never removed.
- **D?fetch-checks** · S6-K, S1-G, S6-I, S6-L, S6-M. A bar with
  high below low is refused; rows outside the dates asked for
  are trimmed; a bar whose session has not ended is dropped with
  a note; missing sessions and a late first bar are warnings in
  the meta file and on screen, not refusals, so the daily fetch
  does not stop. A repeated date in a stored file is an error.
  Data and meta are written as a pair through a temporary file
  and a rename, and the meta file gains `csv_sha256`.
- **D?holdout-guards** · S4-B, S4-C, S4-K. The CI guard flags a
  span that starts inside the holdout and ends after it, a
  record with only a start inside it, and a date inside it held
  in a curve or a return list. "Used once" is enforced by a pure
  guard (a record of the first use, a refusal of the second)
  that no reader calls yet: arming the holdout stays the
  owner's. `seal_file` skips a row already sealed and rewrites
  the tuning file through a temporary file and a rename. No
  test opens the sealed file.
- **D?options-guards** · S6-G, S6-H. The simulated broker
  refuses an option buy on or after its expiry date, and an
  option fill priced at 0 or less. Marks and settlement keep
  "intrinsic at expiry" (`docs/specs/options-fill.md:23`). A
  pure function says whether an underlying file is unadjusted;
  the future option runner calls it. `OPTION_MODEL` is bumped
  only if a price changes.

### How this plot is queued

- The pending format has an Asap lane entry (an `## Edit` of
  `plan/README.md`), so the six Asap chunks are queued there,
  and 21.5 and 21.8 are put in the Held lane the same way.
- `[needs-user-call]` rows are added by an `## Edit` of
  `plan/AUDIT.md` in the pending file (`plan/` is editable by
  settle). They are also listed in the pull request
  description, as `agents.md` rule 9 asks of a contributor.

### Workflow lines that change (owner merges)

`.github/workflows/` files are fenced (`agents.md` rule 7). One
chunk here proposes an edit on its branch; the owner reads and
merges it.

- `paper-run.yml:120-122`: the `persist-ledger` job runs when
  `run` sent orders and then failed (chunk 21.10). Its sha1 pin
  in `tests/test_cloud_loop_workflows.py:48` changes with it.
  Chunks 20.2 and 20.4 edit other lines of the same file; each
  recomputes the pin.

### Owner steps (not chunks)

- Read ADR-0043 and set it Accepted (or say what to change).
  Then delete 21.8's Held line, and, if you want it first,
  add it to the Asap lane.
- Answer the S3-A question below (options a to d). Then
  delete 21.5's Held line, or delete 21.5 under option (d).
- Answer the order-sizing question below before 21.8 lands, or
  accept its default.
- Merge chunk 21.10's workflow edit.
- After 21.7, the way you clear a latched halt or permanent
  stop on the paper run changes (D?latch-in-ledger).

### Later (not built by this spec)

- Whatever the owner decides on the 25 `known` rows.
- A caller for `engine/reconcile.py` (S5-D, pull request 110).
  21.21 must land before, or with, any caller; otherwise the
  check raises a false alarm of about $98,000 every run.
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

- **A1** A paper run on a Friday evening after the close reads
  the Friday bar as a week-end; on the last session of a month
  it reads a month-end; on a Wednesday evening it reads
  neither; a Thursday holiday does not make Wednesday a
  week-end. (S1-H)
- **A2** Over every session of a made-up year, the flags the
  paper run computes for a bar equal those `engine.backtest.run`
  hands the strategy for that bar (its final bar left out).
  (S1-H)
- **A3** A second `--submit` run that sees the same last bar
  sends no order, whether it starts before or after 00:00 UTC,
  and says why. (S5-C)
- **A4** A run on the evening before a market holiday, then a
  run on the holiday evening (same last bar, the first order
  still open), sends nothing the second time. (S5-C)
- **A5** An order still open at the broker counts in the
  position used for sizing, even when the ledger has no record
  of it, so the next intended order is zero. (S5-C)
- **A6** A rules file whose key the strategy does not read is
  refused, naming the key and the strategy: `trend` with
  `weeks`, `trend_weekly` with `months`, `buyhold` with
  `months`, `regimes` on any type but `regime`. (S4-A)
- **A7** A stored decision line, forward-file rule or trial line
  that holds an unread key still reads and keys to the same
  string as before. (S4-A)
- **A8** Every rule `engine/generator.py` proposes passes the
  strict check, shown for a leader of each type. (S4-A)
- **A9** A rules, candidates or generated file that repeats a
  key at one level, or writes a number with a leading zero
  (`months: 010`), is refused with a message naming the key.
  (S4-A)
- **A10** Every reader of a rules file goes through the one
  strict reader: `paper_rules.load`, `forward_sim` candidates
  and generated rules, `loop_decision`, `ai_decision`,
  `loop_generate`, `loop_archive`. A test per caller. (S4-A)
- **A11** Near-identical trial series no longer switch the
  deflation off, by the method the owner chose for S3-A; the
  0.95 bar, N and `overfit.dsr` are unchanged. (S3-A)
- **A12** The evidence bar's luck limb and the scorecard say in
  their note how the spread was set, and
  `docs/specs/loop-log.md` says so. `overfit.dsr`'s check-in 2
  tests pass unchanged. (S3-A)
- **A13** Each paper run writes one `slice_state` ledger note:
  the slice's cash, positions, equity and total loss, beside
  the account's. On an empty ledger the slice equity is $2,000
  whatever the account holds; after a $1,000 slice loss it is
  $1,000. What is traded and what is refused do not change.
  (S5-A, measurement)
- **A14** A halt or permanent stop set in one run is still set
  in the next run on a fresh runner that has only the pushed
  ledger; it lifts only after the owner's clear note.
  (dependency of S5-A, scripts audit 2026-12-08)
- **A15** In paper, with the account at $100,000 and the slice
  down $1,000 in a day, a buy is refused by the 3% daily stop; a
  slice total loss of $2,000 latches the permanent stop; 15%
  below the slice's peak de-risks and 22% halts; a non-index
  buy over 25% of slice equity is refused. The simulator's
  numbers do not change. (S5-A)
- **A16** A ledger that holds account-scale `safety_peak` notes
  does not de-risk or halt the first run on the slice basis.
  (S5-A)
- **A17** When the send call raises after Alpaca took the order,
  the next run finds it by client order id and its fills reach
  the ledger; not found, the ledger says not received. (S5-B)
- **A18** An order Alpaca rejects at once is counted as rejected,
  not pending, in the run's summary line and the ledger. (S5-H)
- **A19** When `run` fails after sending orders, `persist-ledger`
  still saves the new records; when `run` sent nothing it does
  nothing. (S5-F)
- **A20** A bar whose high is below its low is refused by the
  fetch and by the loader, naming the date or line. (S6-K, S1-G)
- **A21** A fetch returns only rows dated within the dates asked
  for, and drops a bar whose session has not ended, saying so.
  (S6-I)
- **A22** A fetch whose first bar is later than its start, or
  that misses sessions, still returns its rows and lists the
  gaps in the meta file and on screen. (S6-K)
- **A23** Reading a stored bars file with a repeated date raises,
  naming the date and both lines, so the file comparison cannot
  report a match. (S6-L)
- **A24** The data and meta files are written as a pair: a
  failure after the first leaves neither, and the meta file
  carries the data file's sha256. (S6-M)
- **A25** In the Monte Carlo replay a +20% day at the first
  return and the same day in the middle give beat rates within
  0.05 (0.06 against 0.68 today); a seeded run repeats. (S3-B)
- **A26** In the loss-basket intervals a crash day in the first
  or last 20 returns falls inside the drawn intervals as often,
  within 0.05, as the same day in the middle. (S3-B)
- **A27** A grid spec whose Monte Carlo settings the replay
  would refuse is refused when the spec loads, before any
  combination runs. (S3-G)
- **A28** A day whose own fall makes its tag `down-volatile` is
  reported in the worst days, and as an episode's trough, with
  the tag of the close before it. (S3-E)
- **A29** Trend and momentum rules hold cash when a calendar
  month inside their look-back has no bar; with no gap their
  answers are unchanged. (S1-E)
- **A30** `VolTarget` on 365-day bars gives 0.76 in the proof,
  not 0.92; every stock rule's weight is unchanged. (S1-A)
- **A31** `VolTarget` on a look-back of equal closes gives
  weight 0. (S1-I)
- **A32** The results guard flags a record that starts inside
  the holdout and ends after it, a record with only a start
  inside it, and a holdout date held in a curve or return list;
  a forward file is still not flagged. (S4-B)
- **A33** A pure "used once" guard writes a record of the first
  use and refuses a second, naming the first; nothing calls it
  yet and no test opens the sealed file. (S4-C)
- **A34** In whole-share mode a switch buy cut to the cash after
  the sells is cut to whole shares and accepted. (S1-B)
- **A35** In whole-share mode, buy-and-hold with a gap up of
  more than 0.5% at the first fill still buys that session; a
  fractional backtest's curve is unchanged to the cent. (S1-D)
- **A36** The simulated broker refuses a fill whose open is NaN,
  infinite, zero or negative, and leaves cash and positions
  untouched. (S2-B)
- **A37** The $1 minimum is tested on the money moved at the fill
  price, a buy cut to the cash at hand included. (S2-D, S2-E)
- **A38** An order the simulated broker itself refuses leaves a
  `refusal` row and no `order` row. (S2-A)
- **A39** A STOP flag that is a broken symlink, a symlink loop or
  a symlink to a folder reads as stopped; an absent flag in a
  real folder still reads as not stopped. (S2-C)
- **A40** `reconcile` of a clean slice ledger against a $100,000
  account holding the same positions reports ok, and real drift
  is still reported. (S5-E)
- **A41** One rule written with `1` and with `1.0`, or with a
  default spelled out, is one evaluation. (S4-F)
- **A42** A crypto or rotate rule's distinct key does not change
  with a `reason` field, key order or number spelling. (S4-G)
- **A43** A registry file written before 21.22 still reads, with
  the same N, distinct N and effective N. (S4-F, S4-G)
- **A44** A trend backtest records its look-back, so trend 6
  months and trend 10 months are two keys. (S4-E)
- **A45** Appending a `grid`, `backtest` or `loop` line whose
  window ends after 2024-12-02 is refused; a `forward` line is
  not; reading a stored file never applies the check. (S4-J)
- **A46** Two appends to one registry at the same moment write
  each line once. (S4-I, registry half)
- **A47** Sealing a made-up file twice, or after a failure
  between its two writes, leaves each sealed row once. (S4-K)
- **A48** The simulated broker refuses an option buy on or after
  the contract's expiry date, and an option fill priced at 0 or
  less; sells and settlement are unchanged. (S6-G)
- **A49** A pure function says whether an underlying file's meta
  is unadjusted, and refuses adjusted or unknown. (S6-H)
- **A50** A bars file whose header has the right names in another
  letter case is refused at the header, with its own message.
  (S1-J)
- **A51** The metrics refuse a start equity that is NaN, infinite,
  zero or negative. (S1-K)
- **A52** A tax file holding a very large whole number returns
  the "not readable" answer, and does not raise. (S2-J)
- **A53** A quoted `.env` value followed by a comment comes back
  without its quote marks. (S5-J)
- **A54** A weight of `10**400` in an AI decision file is a
  refused decision, not a crash of the replay. (S6-C)
- **A55** `tests/test_overfit.py` pins today's two S3-A cases,
  each with a comment naming S3-A: identical or near-identical
  trial series at N=1000 give the plain probabilistic Sharpe
  (about 0.79, proof `s3-opus/dsr_var0.py`), and a lone strong
  challenger among like rules gets a lower Deflated Sharpe than
  the same challenger judged against those rules alone. (S3-A)

## Open questions

Each is the owner's unless marked engineering. A default is
given where work could go on without the answer.

**Raised by this spec**

- **Order sizing on the slice** (S5-A, money; touches ADR-0024
  "caps buying power"). Today the run sizes on
  `min(broker.equity(), 2000)` (`scripts/daily_paper_run.py:142`),
  which is always $2,000 on a $100,000 account, so the slice's
  own gains and losses never change its size. Should sizing
  follow the slice's equity? Not decided here; 21.6 and 21.8 do
  not touch line 142. Note: after 21.8, if the slice has lost
  money and sizing stays at $2,000, a full buy exceeds 100% of
  slice equity and the governor refuses it.
- **ADR-0043**: set it Accepted, or say what to change. Until
  then 21.8 is held.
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
  - Default taken: none. 21.5 is held and the code stays as it
    is; 21.29 pins today's behaviour in tests.
- **S3-F**: should the spread also cover every rule in the
  registry? Options (a) and (b) above would answer it. Written down: `docs/specs/loop-log.md:1180`.
- **S4-D**: should a rerun under the same id with a different
  end, capital or costs count as a new try? It sits in the
  function 21.22 changes (`engine/trials.py:143-145`). Written
  down: `docs/specs/loop-log.md`, registry section; pull
  request 110.
- **S4-I, decision-log half**: should `loop_log.append` take the
  registry's lock (21.24) too? Written down:
  `docs/specs/loop-log.md:140`.
- **S4-C**: the audit's question 4. Default: the guard is built
  (21.17) but nothing calls it; arming a holdout reader stays
  yours.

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
- S6-A (tier 1): should `--now` be removed from
  `scripts/ai_decision.py` (audit question 5)?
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
| S1-H | 1 | new | 21.1 |
| S5-C | 1 | new | 21.2 |
| S4-A | 1 | known in part | 21.3 (unread key), 21.4 (repeated key, leading zero) |
| S3-A | 1 | new | 21.29 (tests pin today's behaviour), 21.5 (fix, held) |
| S5-A | 1 | known in part | 21.6 (measure, no behaviour change), 21.8 (limits) |
| S5-B | 2 | new | 21.9 |
| S5-F | 2 | new | 21.10 |
| S6-K | 2 | new | 21.11 |
| S6-L | 2 | new | 21.12 |
| S3-B | 2 | new | 21.13 |
| S3-E | 2 | new | 21.14 |
| S1-E | 2 | new | 21.15 |
| S4-B | 2 | new | 21.16 |
| S4-C | 2 | known in part | 21.17 |
| S1-G | 3 | new | 21.11 |
| S6-I | 3 | new | 21.11 |
| S6-M | 3 | new | 21.12 |
| S1-A | 3 | new | 21.15 |
| S1-I | 3 | new | 21.15 |
| S1-B | 3 | new | 21.18 |
| S1-D | 3 | new | 21.18 |
| S2-A | 3 | new | 21.19 |
| S2-B | 3 | new | 21.19 |
| S2-C | 3 | new | 21.20 |
| S5-E | 3 | new | 21.21 |
| S4-F | 3 | new | 21.22 |
| S4-G | 3 | new | 21.22 |
| S4-E | 3 | new | 21.23 |
| S4-J | 3 | new | 21.23 |
| S4-I | 3 | known in part | 21.24 (registry half) |
| S4-K | 3 | new | 21.25 |
| S6-G | 3 | known in part | 21.26 |
| S6-H | 3 | new | 21.26 |
| S3-G | 4 | new | 21.13 |
| S5-H | 4 | new | 21.9 |
| S2-D | 4 | new | 21.19 |
| S2-E | 4 | new | 21.19 |
| S1-J | 4 | new | 21.27 |
| S1-K | 4 | new | 21.27 |
| S2-J | 4 | new | 21.28 |
| S5-J | 4 | new | 21.28 |
| S6-C | 4 | new | 21.28 |

21.7 closes no audit row: it is the latch dependency of S5-A
found by the scripts audit (D?latch-in-ledger).

## Chunks
Measure: 55 open · 0 closed · next A56

- [ ] **21.1** The paper run reads a week-end or month-end on the same session as the simulator · S · closes A1, A2 · needs —
  - Finding S1-H. Asap.
  - `scripts/daily_paper_run.py` (`week_end_flag`,
    `month_end_flag`, `:59-69`, their call at `:112-113`), a
    next-session lookup on `SessionClock` in `engine/data.py`,
    `tests/test_daily_paper_run.py`, `docs/specs/daily-run.md`.
  - Fails first: proof `h_paper_flag_lag.py` as a test.
  - Logs the change in `docs/experiments/` (the paper account
    acts on a rescale one session earlier; the rule is not
    changed).
- [ ] **21.2** A second paper run for the same signal bar sends nothing, after midnight UTC or a holiday · M · closes A3, A4, A5 · needs 21.1
  - Finding S5-C. Asap.
  - `scripts/daily_paper_run.py:72-74`, `:158-160` (guard keyed
    on the signal bar), `engine/alpaca_adapter.py:193-194`
    (positions add open orders), `tests/test_daily_paper_run.py`,
    `tests/test_alpaca_adapter.py`, `docs/specs/daily-run.md`,
    `docs/specs/alpaca-adapter.md`.
  - Fails first: proofs `s5-opus/s3_double_order.py` and
    `s5-sonnet/t5_dup.py`; a holiday case on a fake clock.
- [ ] **21.3** A rules file with a key its strategy does not read is refused, and stored history still reads · M · closes A6, A7, A8 · needs —
  - Finding S4-A (unread key). Asap.
  - `engine/paper_rules.py:46-47`, `:65-90` (per-type keys),
    `engine/loop_log.py:59-68` (lenient on read),
    `tests/test_paper_rules.py`, `tests/test_strategy_table.py`,
    `tests/test_generator.py`, `docs/specs/strategies.md`.
  - Fails first: proof `s4-opus/t4_rules.py`.
  - Lands before 20.5, which edits the same `check`.
- [ ] **21.4** A repeated key or a leading-zero number in a rules file is refused, in every reader · M · closes A9, A10 · needs 21.3
  - Finding S4-A (repeated key, `010`). Asap.
  - One strict reader in `engine/paper_rules.py:92-94`, used by
    `scripts/forward_sim.py:96-109`, `scripts/loop_decision.py:73`,
    `scripts/ai_decision.py:44`, `scripts/loop_generate.py:120`,
    `scripts/loop_archive.py:87`, `:149`; their tests.
  - Fails first: proofs `s4-opus/t4_rules.py`, `s4-sonnet/t3.py`.
- [ ] **21.5** The luck test cannot fall back to an undeflated Sharpe when the compared rules move together · M · closes A11, A12 · needs 21.29
  - Finding S3-A. Held until the owner answers the S3-A
    question; built to the option chosen. Under option (d) the
    chunk is deleted and 21.29's tests stay.
  - `engine/overfit.py:60-76`, `scripts/loop_decision.py:197-206`,
    `scripts/loop_scorecard.py:784-807`, `tests/test_overfit.py`
    (21.29's pins flip), `tests/test_evidence_bar.py`,
    `tests/test_loop_scorecard.py`, `docs/specs/loop-log.md`.
- [ ] **21.6** The paper run measures the $2,000 slice and notes it, with no change to what is traded · M · closes A13 · needs 21.2
  - Finding S5-A (measurement only). Asap. D?slice-basis.
  - A new pure `engine/slice.py`, a note from
    `scripts/daily_paper_run.py`, `tests/test_slice.py`,
    `docs/specs/alpaca-adapter.md`. Does not touch
    `_gov_state`'s answer or line 142's sizing.
  - Fails first: proof `s5-sonnet/t1_scale.py` (slice loss reads
    0 today).
- [ ] **21.7** A halt or permanent stop set in one paper run is still set on a fresh runner · S · closes A14 · needs —
  - No audit row: the scripts-audit dependency of S5-A
    (D?latch-in-ledger). Anytime, but before 21.8.
  - `engine/safety.py:41-42`, `:64-79`, a new owner-only clear
    script in `scripts/`, `tests/test_safety.py`,
    `tests/test_halt_drill.py`, `docs/specs/governor.md`.
  - Fails first: a halt latched, the latch file removed (a fresh
    runner), the next buy is sent.
- [ ] **21.8** In paper, the governor and the safety layer read the slice, so the stops and caps can fire · M · closes A15, A16 · needs 21.6, 21.7
  - Finding S5-A. Held until the owner sets ADR-0043 Accepted.
    D?slice-peak.
  - `engine/alpaca_adapter.py:207-217` (`_gov_state` hands in
    the slice), `engine/safety.py` (the slice peak note),
    `tests/test_alpaca_adapter.py`, `tests/test_safety.py`,
    `tests/test_halt_drill.py`, `docs/specs/governor.md`
    ("Numbers"), `docs/specs/alpaca-adapter.md`. Does not edit
    `config/limits.yaml`, `engine/governor.py` or the sizing at
    `scripts/daily_paper_run.py:142`.
  - Fails first: proofs `s5-opus/s1_scaling.py` and
    `s5-sonnet/t1_scale.py`.
- [ ] **21.9** A send that failed is looked up again, and an order Alpaca rejects at once counts as rejected · M · closes A17, A18 · needs 21.2
  - Findings S5-B, S5-H. D?submit-unknown.
  - `engine/alpaca_adapter.py:256-272`, `:275-350`,
    `scripts/daily_paper_run.py` (summary line), their tests,
    `docs/specs/alpaca-adapter.md`.
  - Fails first: proofs `s5-opus/s2_ambiguous_submit.py`,
    `s5-sonnet/t2_timeout.py`, `s5-sonnet/t9_rej.py`.
- [ ] **21.10** A paper run that fails after sending still saves its ledger records · S · closes A19 · needs —
  - Finding S5-F (plausible: the test is the proof).
  - `.github/workflows/paper-run.yml:120-122` and the pin at
    `tests/test_cloud_loop_workflows.py:48`. The owner merges it.
- [ ] **21.11** Fetched and loaded bars are checked for high below low, trimmed to the dates asked, and gaps are reported · M · closes A20, A21, A22 · needs —
  - Findings S6-K, S1-G, S6-I. D?one-bar-check, D?fetch-checks.
  - `engine/fetch.py:100-145`, `engine/data.py:109-125`,
    `scripts/fetch_bars.py`, `tests/test_fetch.py`,
    `tests/test_data.py`, `docs/specs/fetch.md`,
    `docs/specs/data-clock-gate.md`.
  - Fails first: proofs `s6-sonnet/fetch_t.py`,
    `s6-opus/fetch_check.py`, `pilot-sonnet/t6.py`.
- [ ] **21.12** A repeated date in a bars file is an error, and data and meta are written as a pair · S · closes A23, A24 · needs 21.11
  - Findings S6-L, S6-M.
  - `engine/fetch.py:164-207`, `tests/test_fetch.py`,
    `docs/specs/fetch.md`.
  - Fails first: proofs `s6-opus/cmp_dup.py`,
    `s6-sonnet/fetch_t.py`.
- [ ] **21.13** Block bootstraps draw every day equally often, and a bad Monte Carlo setting is refused at load · M · closes A25, A26, A27 · needs —
  - Findings S3-B, S3-G. D?bootstrap-circular.
  - `engine/montecarlo.py:62-77`, `engine/metrics.py:166-190`,
    `engine/grid.py:171-175`, `tests/test_montecarlo.py`,
    `tests/test_loss_basket.py`, `tests/test_grid.py`,
    `docs/specs/grid.md`, `docs/specs/backtest-metrics.md`.
  - Fails first: proofs `s3-opus/mc2.py`, `s3-sonnet/a.py`,
    `s3-opus/misc.py`.
- [ ] **21.14** The post-mortem labels a bad day with the regime it began in · S · closes A28 · needs —
  - Finding S3-E. D?regime-prior-close.
  - `engine/regime.py:40-61`, `scripts/loop_postmortem.py`,
    `tests/test_postmortem.py`, `docs/specs/loop-log.md`.
  - Fails first: proof `s3-sonnet/b.py`.
- [ ] **21.15** Trend, momentum and vol-target rules handle a missing month, a 365-day year and a flat series · M · closes A29, A30, A31 · needs —
  - Findings S1-E, S1-A, S1-I. D?strategy-inputs.
  - `engine/strategies.py:101-109`, `:188`, `:245-271`, where
    `VolTarget` is built (`engine/paper_rules.py`,
    `engine/grid.py`, `engine/baselines.py`),
    `tests/test_strategies.py`, `docs/specs/strategies.md`.
  - Fails first: proofs `pilot-opus/f5_tsmom_gap.py`,
    `pilot-opus/f1_voltarget_crypto.py`, `pilot-haiku/edges.py`.
- [ ] **21.16** The results guard catches every span that touches the holdout · S · closes A32 · needs —
  - Finding S4-B. D?holdout-guards.
  - `engine/holdout.py:137-167`, `tests/test_results_holdout.py`.
  - Fails first: proofs `s4-opus/t3_holdout.py`, `s4-sonnet/t2.py`.
- [ ] **21.17** A "used once" guard keeps a record of the first use and refuses a second · S · closes A33 · needs 21.16
  - Finding S4-C (the record and the refusal; the reader stays
    the owner's). D?holdout-guards.
  - `engine/holdout.py`, `tests/test_holdout.py`. No test opens
    the sealed file.
  - Fails first: the guard does not exist, so the test fails on
    import.
- [ ] **21.18** Whole-share backtests buy after a gap up and after a switch · M · closes A34, A35 · needs —
  - Findings S1-B, S1-D. D?whole-share-cut.
  - `engine/backtest.py` (`run`, `run_multi`, `:89-150`),
    `tests/test_backtest.py`, `docs/specs/sim-broker.md`.
  - Fails first: proofs `pilot-opus/f2_runmulti_wholeshare_cut.py`,
    `pilot-opus/f4_no_retry_gap.py`.
- [ ] **21.19** The simulated broker checks the fill price and the $1 minimum at the fill, and logs an order row only for an order it tries · M · closes A36, A37, A38 · needs —
  - Findings S2-A, S2-B, S2-D, S2-E. D?sim-broker-checks.
  - `engine/broker.py:391-398`, `:422-423`, `:454-469`,
    `tests/test_broker.py`, `docs/specs/sim-broker.md`,
    `docs/specs/governor.md`.
  - Fails first: proofs `s2-sonnet/t1.py`, `s2-sonnet/t2.py`,
    `s2-opus/t1_broker.py`, `s2-opus/t2.py`, `s2-sonnet/t3.py`.
- [ ] **21.20** A broken symlink at the STOP path stops the run · S · closes A39 · needs —
  - Finding S2-C. Restores the bearings rule "the stop flag fails
    closed on every OS".
  - `engine/stop.py:25-37`, a stop flag test,
    `docs/specs/stop-flag.md`.
  - Fails first: proofs `s2-opus/t3.py`, `s2-sonnet/t5.py`.
- [ ] **21.21** `reconcile` compares the slice ledger with the broker with no false $98,000 gap · S · closes A40 · needs 21.6
  - Finding S5-E.
  - `engine/reconcile.py:32-69`, `tests/test_reconcile.py`,
    `docs/specs/reconcile.md`.
  - Fails first: proof `s5-sonnet/t4_reconcile.py`.
- [ ] **21.22** One rule written two ways is one try, and a crypto or rotate rule has one key · M · closes A41, A42, A43 · needs —
  - Findings S4-F, S4-G. D?trial-registry. S4-D (a question)
    sits in the same `identity` function.
  - `engine/trials.py:55-73`, `:101-145`, `tests/test_trials.py`,
    `docs/specs/loop-log.md`.
  - Fails first: proofs `s4-opus/t1_trials.py`, `s4-opus/t8_key.py`.
- [ ] **21.23** A trend backtest records its look-back, and a tuning line past 2024-12-02 is refused on append · S · closes A44, A45 · needs 21.22
  - Findings S4-E, S4-J.
  - `scripts/run_backtest.py:157-167`, `engine/trials.py`
    (`from_backtest`, `append`), their tests.
  - Fails first: proofs `s4-opus/t1_trials.py`, `s4-sonnet/t1.py`.
- [ ] **21.24** Two writers at once never double a registry line · S · closes A46 · needs 21.23
  - Finding S4-I (registry half).
  - `engine/trials.py:181-193`, `tests/test_trials.py`,
    `docs/specs/loop-log.md`.
  - Fails first: proof `s4-opus/t5_looplog.py`.
- [ ] **21.25** Sealing twice, or after a failure, never duplicates sealed rows · S · closes A47 · needs 21.17
  - Finding S4-K (no proof script: the test is the proof; not
    reproduced closes with no code).
  - `engine/holdout.py:90-111`, `scripts/seal_holdout.py:60-79`,
    `tests/test_holdout.py`, made-up files only.
- [ ] **21.26** No option is bought for nothing on its expiry day, and option runs can refuse adjusted bars · S · closes A48, A49 · needs —
  - Findings S6-G, S6-H (plausible: not reproduced closes with
    no code). D?options-guards.
  - `engine/broker.py:440-442`, `engine/options.py`,
    `tests/test_options_expiry.py`, `docs/specs/options-fill.md`.
  - Fails first: proofs `s6-opus/opt_check.py`,
    `s6-sonnet/opt_t.py`.
- [ ] **21.27** A wrong-case header and a bad start equity are refused with a clear message · S · closes A50, A51 · needs 21.11
  - Findings S1-J, S1-K.
  - `engine/data.py:138-146`, `engine/metrics.py:46-92`,
    `tests/test_data.py`, `tests/test_metrics.py`.
  - Fails first: proof `pilot-haiku/run_timing_data.py`; S1-K
    has no proof script (the test is the proof).
- [ ] **21.28** A huge number in a tax or AI decision file and a quoted `.env` value are read as promised · S · closes A52, A53, A54 · needs —
  - Findings S2-J, S5-J, S6-C.
  - `engine/tax.py:39`, `engine/envkeys.py:41-48`,
    `engine/ai_trader.py:133`, `tests/test_tax.py`,
    `tests/test_envkeys.py`, `tests/test_ai_trader.py`.
  - Fails first: proofs `s2-opus/t3.py`, `s5-opus/s4_checks.py`,
    `s6-sonnet/ai_t2.py`.
- [ ] **21.29** Tests pin the two cases in which the luck test fails today · S · closes A55 · needs —
  - Finding S3-A (tests only, no code change). Asap.
  - `tests/test_overfit.py`: asserts today's answers, each with a
    comment naming S3-A and saying the owner's answer changes
    the test. Port of proof `s3-opus/dsr_var0.py` plus a
    made-up lone-challenger case.
