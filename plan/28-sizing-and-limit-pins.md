# 28 — Tests pin the vol target, the trim, the loss figure and the caps the full mutation run left loose

> The full mutation run found 11 more places where a wrong
> one-line change to the code would pass every test (rows MU-P to
> MU-Z). Six of them size or refuse an order on a path that runs
> every day. In every row the code is right today; nothing pins
> it. Each row gets a test that is green on today's code and red
> under the quoted mutant. No code changes, no limit changes.

## Why

The audit of 2026-12-08
(`docs/experiments/analysis-engine-audit-2026-12-08.md`),
section "MU, full run (added 2026-12-08, after the third pass)":
3,203 one-line change points, 704 survived, 458 read as real
gaps. A second reader attacked the 27 highest ratings. The 21
that were new make rows MU-P to MU-Z. Spec 26's chunk 26.22
covers MU-A to MU-O and caps its tests at 20; that cap was set
from the sample, and the file says plainly that it no longer
covers the top of the list.

Tier 2 rows (the line sizes or refuses an order, or feeds a
figure the bar or a limit reads, on a path that runs today):
MU-P (the vol target's arithmetic), MU-Q (the sign of a partial
sell), MU-R (the simulated broker's average cost after a
partial sell), MU-S (today's loss figure, which feeds the daily
loss stop), MU-T (the weekly trend's mid-week trim) and MU-V
(the `max_order_pct` cap). Tier 3 rows: MU-U (the registry's
return series and clusters), MU-W (the forward file's drawdown
mark), MU-X (which forward results are peers of limb 4), MU-Y
(two refusals of the pull-request fence) and MU-Z (two lines no
run reaches).

I read each row whole, opened the code at its `file:line` in
the worktree on 2026-12-08, and read the survivors behind it in
`docs/experiments/analysis-engine-audit-2026-12-08/proofs/mu/`
(`full_run.tsv`, `classify_full.tsv`, `verify_high.tsv`,
`top_gaps_full.md`). Result: **all 11 rows are missing tests.
The code is right in every one.** Details are in "Finding to
chunk". So every chunk here is tests only.

One row touches a limit input: MU-S (`engine/alpaca_adapter.py:213`)
feeds the daily loss stop on the paper account. The code agrees
with `docs/specs/governor.md` (the `today_loss_usd` row of the
inputs table: "Alpaca's `last_equity` minus equity, never below
0"), `docs/specs/alpaca-adapter.md` (line 10) and ADR-0038. There
is one correct reading and the code already follows it, so there
is nothing to hold.

Learning metric this improves: whether the vol target and the
two limits that guard the paper account would be noticed if a
later change broke them. It changes no limit value, no paper
rule and no threshold of the bar.

## Design

### Decisions made upfront (do not ask)

1. **Tests only.** No chunk 28.1 to 28.7 edits a file under
   `engine/` or `scripts/`. A test that is red on today's code
   means the row was a real defect after all: the builder stops,
   keeps the red run, does not change code, and the chunk is
   parked on a `[needs-user-call]` row naming the line. A limit
   input is never changed on a builder's reading.
2. **Each test is shown red.** As spec 26 (D?pin-bite): the
   builder applies the quoted one-line change by hand to a copy
   or the working tree, shows the red run in the pull request,
   and puts the line back. The mutation harness is not called
   from the suite.
3. **Tests name their row.** A test's name ends or starts with
   its row id (`test_mu_p_...`), so the next reader finds the
   mutant it kills.
4. **Some survivors are equivalent or harmless and are not
   chased.** Four are named so a builder does not waste a
   session:
   `engine/strategies.py:321` with `/` for `*` and with `>=` for
   `>` (dividing by -1 equals multiplying by -1; at a diff of 0
   the delta is 0 either way), and `scripts/loop_fence.py:281`
   with `maxsplit` 0 for 1 (the first part is the same). A shift
   of every return by a constant (`engine/strategies.py:268`,
   `-1` to `+1`) is also harmless: the sample standard deviation
   does not move.

### Engineering decisions (logged for the owner's review)

Each is a `(proposed)` decision, numbered at settle by the
pending file, and queued as a `[needs-user-call]` row in
`plan/AUDIT.md`.

- **D?mu-cap** · Spec 26's "at most 20" survivor tests
  (26.22, A51) keeps its meaning for MU-A to MU-O. Spec 28's
  rows MU-P to MU-Z are outside that count and have their own
  cap: at most 24 new tests in all of spec 28 (A15). The pending
  file rewords A51 and the "Finding to chunk" row of spec 26 to
  say "MU-A to MU-O". Reason: the 20 was set from a sample, for
  the 15 rows of the sample; 15 rows need about 15 to 20 tests,
  so a shared 20 would leave the six tier 2 rows of this spec
  with no room, or force 26.22 to drop its own. Eleven rows
  here need 20 tests as planned (one to five a row), so 24 leaves
  four spare. The cap is a size guard, not a target: it keeps
  the suite fast and the review small. Raising it later is one
  more plot. Confidence 70 (the number is a judgement; the
  split is not).
- **D?spec28-lanes** · No Asap chunk, none held. Chunks 28.1 to
  28.4 (tier 2) come first, in that order, then 28.5 to 28.7
  (tier 3), then 28.8 (the rerun). Every chunk is S or M. Reason:
  no row is a defect; the harm of waiting is a later break going
  unseen, not a wrong number today. Confidence 85.
- **D?mu-v-dial** · MU-V. The new test sets `max_order_pct` to
  5 inside the test's own limits dict. It does not read
  `config/limits.yaml` and no file under `config/` changes. At
  today's dial of 100% the position cap is as strict, so the
  order cap cannot fire on the real file; the test pins the code
  for the day the owner lowers the dial. What the dial should be
  is the owner's (ADR-0027); this spec proposes no value.
  Confidence 90.
- **D?mu-group** · The rows are grouped by the module or
  outcome they pin, as spec 26 grouped MU-A onward: MU-P with
  MU-T (both read the last completed week), MU-Q with MU-R (a
  holding trimmed in parts: the order, then the book), MU-S with
  the adapter half of MU-Z (two figures the adapter works out),
  MU-V with the governor half of MU-Z (two size caps), MU-W with
  MU-X (what a forward file says and who counts as a peer).
  Confidence 75.

### Workflow and skill lines that change (owner merges)

None. No chunk edits a workflow, a skill or a config file.

### Owner steps (not chunks)

None.

### Later (not built by this spec)

- The other real gaps of the full run: 458 survivors are read as
  real gaps. The 26 rows MU-A to MU-Z take the worst of them
  (those read at severity 4 or 5, less the ones a second reader
  found to be the same line as an earlier row, or wrong). The
  rest, severity 3 and lower, are listed in
  `proofs/mu/classify_full.tsv` and are not chunked. A later plot
  can take `engine/grid.py` (115 survivors), `engine/trials.py`
  and `engine/metrics.py` next.
- Spec 24's 24.15 changes `VolTarget` for a flat series
  (`vol <= 0`). 28.1 pins moving prices only and leaves the flat
  series alone, as 26.20 does.

## Contracts

- No stored result file, forward file, registry line or limit
  changes. `config/limits.yaml` is read by no new test.
- Each test is green on today's code and red under its quoted
  mutant.
- A test uses hand-worked figures written as numbers in the
  test, with the working in a comment. It never recomputes the
  expected value with the code under test.
- No test reads a holdout date or a real price file. Tests that
  need a calendar do not depend on `exchange_calendars` (the
  seven forward-simulation tests that need holidays fail in a
  bare container; the new ones must not).

## Acceptance

Each item names the rows it closes.

- **A1** `VolTarget.scale` is pinned on prices that move. On 22
  closes that alternate +1% and -1% (21 returns, sample
  volatility 0.162481 at 252 days), a target of 0.1625 gives
  weight 1.0, 0.162 gives 0.75 and 0.16 gives 0.75; the
  scale with exactly 21 closes is 0.0 and with 22 it is not.
  Each of these changes fails at least one case: 365 for 252,
  `n + 1` or `n` for `n - 1`, `r + mean` for `r - mean`, the
  returns starting at index 0, the look-back window one bar
  longer or shorter. (MU-P)
- **A2** On a day that is not a week-end, `VolTarget.scale` equals
  the scale of the same bars cut at the last completed week, and
  differs from the scale with the running week in (a large move
  inside the running week makes the two differ); on a week-end it
  uses the whole week. Inverting the week-end test, never
  trimming, or a week key of three parts fails. (MU-P)
- **A3** `TrendSMAWeekly` with 3 weeks, mid-week, week-end closes
  `[10, 12, 14]` and a running fourth week at 30, gives weight
  1.0 (it used `[10, 12, 14]`); dropping two weeks gives cash.
  The same bars on a week-end use `[12, 14, 30]` and give 1.0.
  (MU-T)
- **A4** `weights_to_orders({"SPY": 0.5}, {"SPY": 9}, 1000.0,
  {"SPY": 100.0}, d, buffer=0)` returns one sell of exactly 4
  shares. A buy of the same size still returns one buy. (MU-Q)
- **A5** A `SimBroker` run that buys 10, sells 4 and sells 6
  does not raise; the realised profit after each sell and in all
  equals a hand sum on the average cost; after the last sell the
  holding has no average cost, and a later buy of the same symbol
  starts a new one. A buy 10, sell 4, buy 2, sell 8 gives the
  hand figure too. (MU-R)
- **A6** `AlpacaPaperBroker` with a stop of 5% of equity, a fake
  account with equity 9,400 and `last_equity` 10,000 (a 6% fall)
  refuses an opening buy with "daily loss stop reached"; with
  `last_equity` 9,700 (a 3% fall) it allows it; with `last_equity`
  equal to equity or below it, the state's `today_loss_usd` is
  exactly 0.0, not 1 and not a sum. (MU-S)
- **A7** An order 2 minutes old with a 30-minute limit is not in
  `refresh_pending(30, now).stale` and is not cancelled by
  `cancel_stale(30, now)`; one 45 minutes old is both. (MU-Z, the
  age line)
- **A8** With `max_order_pct` 5, equity 10,000 and
  `max_position_pct` high enough that it cannot fire, a buy of
  notional 600 is refused with "order notional exceeds
  max_order_pct of equity", 500 is allowed, and a sell that only
  reduces a position of 600 is allowed. The dial is set inside
  the test. (MU-V)
- **A9** A `us_option` buy whose quantity x price x 100 is over
  `max_position_pct` of equity is refused with "resulting
  position exceeds max_position_pct of equity", and one just
  under is allowed; the held quantity is counted. Dividing by the
  multiplier, or 1 for 0 in `eq <= 0`, fails.
  (MU-Z, the position cap)
- **A10** `returns_from_curve([["2026-01-02", 100], ["2026-01-05",
  110]])` is `[["2026-01-05", 0.1]]`, and a three-point curve
  gives the hand returns. `correlation` of two hand series (one
  rising, one alternating, over `MIN_OVERLAP` dates) equals the
  hand value and is not 1. `clusters` of four series (two
  near-identical pairs, the pairs uncorrelated with each other)
  gives the two pairs; of three series (a pair and a third
  correlated with the pair at a known level) gives the hand
  grouping. (MU-U)
- **A11** A forward entry's `drawdown_ok` is true when its
  `max_drawdown` is at most 0.75 of the benchmark's, false above
  it (0.8 of it, 0.7 of it), true at exactly 0.75 (0.375 against
  0.5), and `None` when the benchmark's drawdown is 0. The
  `GATE_DD` constant is 0.75. (MU-W)
- **A12** A forward file that holds a result of kind `ai_trader`
  with a curve gives the same Deflated Sharpe peer value
  (`limbs["deflated_sharpe"]["value"]`) as the same file without
  it. (MU-X)
- **A13** `loop_fence.main` returns 2 (bad input), not 0, when
  `git diff` fails and `rev-parse` and `merge-base` succeed. A base
  or head of `main~1`, `origin/main^{commit}` or `paper-config~2`
  is refused as a protected branch (group 4). (MU-Y)
- **A14** The harness re-run on `engine/strategies.py`,
  `engine/broker.py`, `engine/alpaca_adapter.py`,
  `engine/governor.py`, `engine/trials.py`,
  `scripts/forward_sim.py`, `scripts/loop_decision.py` and
  `scripts/loop_fence.py` shows every mutant named in a chunk of
  this spec killed, except the equivalent ones in decision 4. The
  survivor counts of the eight modules (58, 76, 35, 33, 61, 49,
  37, 30 in the full run) fall; the experiment file lists each
  count before and after and gives a reason for every named line
  that still survives. (all rows)
- **A15** Spec 28 adds at most 24 tests in all, each named after
  its row id, and `git diff` of chunks 28.1 to 28.7 shows no
  change under `engine/`, `scripts/` or `config/`. (D?mu-cap,
  D?mu-v-dial)

## Open questions

None for the owner. The one engineering question (the cap) is
decided above as D?mu-cap and queued for review. Whether the
order-size dial should stay at 100% is the owner's (ADR-0027);
this spec does not ask it.

## Conflicts and ordering

- **Within this spec.** 28.1 to 28.4 first (tier 2), in that
  order; 28.5 to 28.7 are independent of each other and of
  28.1 to 28.4. 28.8 needs all seven. 28.1 and 28.2 both add
  tests to `tests/test_strategies.py`; the second to land
  rebases. No other two chunks share a test file.
- **Spec 26.** 26.20 pins the vol-target rounding
  (`tests/test_strategies.py`, plant 8) and 26.22 pins MU-A to
  MU-O in other lines of `engine/governor.py`, `engine/broker.py`,
  `engine/alpaca_adapter.py`, `scripts/loop_decision.py` and
  `engine/safety.py`. None of its mutants is on a line spec 28
  names. Whichever lands second rebases. 28.1's tests should not
  duplicate 26.20's rounding case; if 26.20 has landed, 28.1 adds
  its cases beside it.
- **Spec 24 and spec 22.** 24.15 changes `VolTarget` for a flat
  series and spec 22's 22.1 adds a dial to `VolTarget`; 28.1
  uses moving prices and the same constructor arguments as
  today's tests, so both still pass. Neither spec is a need.

## Finding to chunk

Every row of the findings file's full-run table (MU-P to MU-Z)
is below. "Kind" says whether a surviving change is only a
missing test (the code is right, nothing pins it) or shows a
defect in the code. I read the code at the line and the
survivors in `full_run.tsv`.

| Finding | Tier | Kind | Chunk |
|---|---|---|---|
| MU-P | 2 | Missing test. `engine/strategies.py:261-270` is right; 16 changes survive; the file reads 13 as real gaps and 3 as harmless (constant shifts of the returns at `:268`, and others). | 28.1 |
| MU-Q | 2 | Missing test. `:321` is right. `-1` to `-0` survives; `/` for `*` and `>=` for `>` survive too and are equivalent. | 28.2 |
| MU-R | 2 | Missing test. `engine/broker.py:482` is right (the average cost is dropped at zero shares). | 28.2 |
| MU-S | 2 | Missing test. `engine/alpaca_adapter.py:213` matches `docs/specs/governor.md`, `docs/specs/alpaca-adapter.md` and ADR-0038. Nothing held: there is one reading and the code follows it. | 28.3 |
| MU-T | 2 | Missing test. `engine/strategies.py:134` is right (one running week dropped). | 28.1 |
| MU-U | 3 | Missing test. `engine/trials.py:87`, `:203`, `:227` are right; six changes survive. | 28.5 |
| MU-V | 2 | Missing test. `engine/governor.py:231` is right; redundant at today's dial of 100% (the position cap is as strict), so the test sets its own dial. | 28.4 |
| MU-W | 3 | Missing test. `scripts/forward_sim.py:81` and `:243` are right; the field is only reported. | 28.6 |
| MU-X | 3 | Missing test. `scripts/loop_decision.py:170` is right (`and`). | 28.6 |
| MU-Y | 3 | Missing test. `scripts/loop_fence.py:257` and `:281` are right. `maxsplit` 0 for 1 at `:281` is equivalent; the `or` for `and` is not. | 28.7 |
| MU-Z | 3 | Missing test, in two halves. `engine/alpaca_adapter.py:305` (the age) is right and needs a flag the workflow does not pass; `engine/governor.py:242` (position cap for options) is right and no option is traded. | 28.3 (age), 28.4 (options) |

Nothing here is a defect in the code. The tier column is the
findings file's.

**Tier 1 rows whose fix waits on you**

None.

## Chunks
Measure: 15 open · 0 closed · next A16

- [ ] **28.1** The vol target's arithmetic and the last-completed-week rule are pinned, for the vol target and the weekly trend · M · closes A1, A2, A3 · needs —
  - Findings MU-P, MU-T (tier 2, missing tests). D?pin-bite
    (spec 26), D?mu-cap. Tests only.
  - `tests/test_strategies.py`. Names: `test_mu_p_*`, `test_mu_t_*`.
  - Worked figures for A1 (the builder recomputes them by hand
    and writes the working in a comment): closes 100, then
    alternately times 1.01 and times 0.99, 22 closes in all;
    21 returns, sample sd 0.0102353, volatility
    0.162481 (252 days). Targets 0.1625, 0.162 and 0.16 give
    weights 1.0, 0.75 and 0.75; volatility at 365 days (0.19555)
    gives 0.75 at 0.1625; `n + 1` in the divisor gives 1.0 at
    0.16; the returns starting at index 0 gives 1.0 at 0.162.
    Three targets are needed because no one target is near an
    edge for all the mutants. Add the exact-length cases (21
    closes gives 0.0).
  - A2: a series whose last week holds a big move; mid-week scale
    equals the scale of the bars cut at the previous Friday and
    differs from the scale with the week in.
  - A3: `weekly_bars([10, 12, 14, 30])`, weeks 3, not a
    week-end, weight 1.0.
  - Fails first, against these mutants (`full_run.tsv`):
    `engine/strategies.py:261` `not ctx.is_week_end` to
    `ctx.is_week_end`; `:262` and `:263` `isocalendar()[:2]`
    to `[:3]`; `:263` `==` to `!=`; `:268` `range` start
    1 to 0; `:270` 252 to 365, `len(rets) - 1` to `+ 1` and to
    `- 0`, `r - mean` to `r + mean`; `:134` `ends[:-1]` to
    `ends[:-2]`. Not chased: `:268` the constant shift
    (harmless), `:263` `end > 0` to `end >= 0` (only an
    IndexError with all history in one week; one test may take it).
- [ ] **28.2** A holding trimmed in parts is sized as a sell and booked on its average cost · S · closes A4, A5 · needs —
  - Findings MU-Q, MU-R (tier 2, missing tests). D?pin-bite.
    Tests only.
  - `tests/test_strategies.py` (`test_mu_q_*`),
    `tests/test_broker.py` (`test_mu_r_*`).
  - Fails first: `engine/strategies.py:321` `-1` to `-0` (the
    sell is skipped: its size is 0); `engine/broker.py:482`
    `== 0` to `!= 0` (average cost dropped while shares remain:
    the second sell raises `KeyError`). Hand sum for A5: buy 10
    at a price, sell 4, sell 6, realised profit per sell and in
    all, with the fee and spread the existing broker tests use.
  - Not chased: `engine/strategies.py:321` `/` for `*` and `>=`
    for `>`, equivalent (decision 4). `engine/broker.py:481`
    (9 to 10 decimals) survives as well; this chunk may take it
    but does not need to.
- [ ] **28.3** Today's loss figure from the account and the age of a waiting order are pinned in the Alpaca adapter · S · closes A6, A7 · needs —
  - Findings MU-S (tier 2), MU-Z age half (tier 3). Missing
    tests; the code is right and follows `docs/specs/governor.md`,
    `docs/specs/alpaca-adapter.md` and ADR-0038. D?pin-bite.
    Tests only. Do not change the figure: if a test is red on
    today's code, stop (decision 1).
  - `tests/test_alpaca_adapter.py` (`test_mu_s_*`, `test_mu_z_*`),
    using the fake account's `last_equity` (the fake client
    already takes it) and the `now` argument of
    `refresh_pending` and `cancel_stale`.
  - Fails first: `engine/alpaca_adapter.py:213` `last_equity -
    eq` to `last_equity + eq` (every opening order refused) and
    `0.0` to `1` in `max(0.0, ...)` (a loss of at least 1 with
    no fall: the test reads the state's `today_loss_usd`);
    `:305` `/ 60.0` to `* 60.0` and `60.0` to `61.0` (any order
    over a second old counts as stale: the 2-minute order with a
    30-minute limit).
  - A silent version that understates the loss is the one that
    matters (the stop would not fire); the 6% and 3% cases pin
    both sides of a 5% stop.
- [ ] **28.4** The order-size cap as a share of equity, and the position cap for an option, are pinned in the governor · S · closes A8, A9 · needs —
  - Findings MU-V (tier 2), MU-Z options half (tier 3). Missing
    tests. D?mu-v-dial, D?pin-bite. Tests only.
  - `tests/test_governor.py` (`test_mu_v_*`, `test_mu_z_*`).
    `limits(max_order_pct=5, max_position_pct=100)` inside the
    test; the file's `limits()` helper already removes
    `max_order_usd` when `max_order_pct` is given. Nothing reads
    `config/limits.yaml` for the new dial, and the file does not
    change.
  - Fails first: `engine/governor.py:231` `/ 100` to `* 100` (the
    cap never fires: 600 against a cap of 500 is allowed);
    `:242` `* mult` to `/ mult` and `eq <= 0` to `eq <= 1` (an
    account of 1 dollar buying 10 cents is refused). `eq <= 0`
    to `eq < 0` is equivalent (an account of 0 is refused by the
    second clause anyway) and is not chased. The option test uses an
    option symbol the file already uses (`SPY261218C00100000`)
    and a limits dict that allows `us_option`.
  - The order cap is redundant at 100% (the position cap is as
    strict), so on the real file the test pins nothing the
    suite did not; that is the point of setting its own dial.
- [ ] **28.5** The registry's return series, correlation and clusters are pinned on hand figures · S · closes A10 · needs —
  - Finding MU-U (tier 3, missing tests). D?pin-bite. Tests
    only.
  - `tests/test_trials.py` (`test_mu_u_*`).
  - Fails first: `engine/trials.py:87` `b / a - 1` to `b / a + 1`,
    to `b * a - 1`, and the `- 1` to `- 0`; `:203` `p[0]` to
    `p[1]` (every pair correlates at 1); `:227` the length
    product `*` to `/` and the sum `/` to `*`. The two `:227`
    mutants only differ when a cluster has two or more members,
    so the cluster test needs two pairs, not three singletons.
- [ ] **28.6** A forward entry's drawdown mark and the peer set of limb 4 are pinned · S · closes A11, A12 · needs —
  - Findings MU-W, MU-X (tier 3, missing tests). D?pin-bite.
    Tests only. The new tests must not need `exchange_calendars`.
  - `tests/test_forward_sim.py` (`test_mu_w_*`, through the
    function that holds `:243`, `_result`),
    `tests/test_evidence_bar.py` (`test_mu_x_*`; its `forward()`
    helper builds the file).
  - Fails first: `scripts/forward_sim.py:81` 0.75 to 1.75;
    `:243` `*` to `/` and `<=` to `<` (a drawdown of exactly
    0.75 of the benchmark's: 0.375 against 0.5, exact in binary);
    `scripts/loop_decision.py:170` `and` to `or` (a result of
    kind `ai_trader` joins the peers). The mark is reported only;
    no limb of the bar reads it, so no limb changes.
- [ ] **28.7** The pull-request fence refuses a failed `git diff` and a protected name with a suffix · S · closes A13 · needs —
  - Finding MU-Y (tier 3, missing tests). D?pin-bite. Tests
    only.
  - `tests/test_loop_fence.py` (`test_mu_y_*`); the file already
    fakes `GIT` for its other tests.
  - Fails first: `scripts/loop_fence.py:257` `raise` to `pass`
    (a failed `git diff` reads as no changes); `:281` `or` to
    `and` (`main~1` and `origin/main^{commit}` are not refused).
    Not chased: `:281` `maxsplit` 1 to 0 (equivalent).
- [ ] **28.8** The mutation run is repeated on the eight modules and records what now survives · S · closes A14, A15 · needs 28.1, 28.2, 28.3, 28.4, 28.5, 28.6, 28.7
  - Finding MU-P to MU-Z. D?mu-cap.
  - Follows `docs/experiments/analysis-engine-audit-2026-12-08/proofs/mu/README.md`:
    a work folder outside the checkout, `mutator.py enumerate`,
    then `mutator.py run --only <module>` for `engine/strategies.py`,
    `engine/broker.py`, `engine/alpaca_adapter.py`,
    `engine/governor.py`, `engine/trials.py`,
    `scripts/forward_sim.py`, `scripts/loop_decision.py` and
    `scripts/loop_fence.py`. Reads files and runs copies; the
    checkout is not touched.
  - Writes one new file in `docs/experiments/` (the next free
    name, `analysis-mutation-rerun-spec28-<date>.md`) with: what
    changed, why, the result (CLAUDE.md, "Every run is logged"):
    per module, survivors before (58, 76, 35, 33, 61, 49, 37,
    30) and after; every mutant the chunks named, killed or not;
    a reason for each that still survives (an equivalent mutant
    from decision 4, or a line the tests cannot reach). It also
    updates the findings file's MU section (rows MU-P to MU-Z
    marked pinned) as 26.22 does for MU-A to MU-O. Counts the
    tests spec 28 added and checks A15.
  - Fails first: the experiment file does not exist.
