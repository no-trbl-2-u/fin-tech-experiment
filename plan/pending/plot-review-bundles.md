---
date: 2026-12-10
---

## Add plan/24-engine-audit-fixes.md
~~~ acceptance
- **A?gov-exact** The governor's money limits compare exact amounts, so an
  order exactly at a limit passes and one a cent over is refused whatever the
  float noise. Both sides of each money comparison in `engine/governor.py`
  (the planned loss against `risk_per_trade_pct`, the daily stop, the order
  cap, the position cap and its de-risk form) are rounded to a millionth of a
  dollar before they are compared, the way `drawdown_pct` rounds. A test: an
  entry of 3.00, a stop of 2.90 and 100 shares is a planned loss of $10.00 and
  passes on a $10.00 limit; the same order at 100.01 shares is refused; and one
  case at the exact limit passes for each of the other four comparisons.
~~~
~~~ chunks
- [ ] **24.?gov-exact** The governor's money limits are compared exactly, so an order at the limit is not refused by float noise · S · closes A?gov-exact · needs —
  - Found while building 29.6 (footgun `governor-float-risk` in
    `plan/pending/29.6.md` on branch `pkg/29-costs`). Confirmed on main:
    `3.0 - 2.9` is `0.10000000000000009`, so `100 * |3.00 - 2.90|` is
    `10.000000000000009` and is refused against `10000 * 0.1 / 100`.
    About 3% of cent-priced cases at 0.5% risk. The same float product sits
    in the daily stop, the order cap, the position cap and the de-risk cap.
  - `engine/governor.py`, `tests/test_governor.py`. The refusal text does
    not change. Decision `D?gov-exact-money`.
  - Fails first: the 3.00 / 2.90 / 100 case on a $10,000 equity at
    `risk_per_trade_pct` 0.1 is refused today.
~~~

## Add plan/25-loop-and-paper-path-fixes.md
~~~ acceptance
- **A?sell-lookup** When the paper run's follow-up of earlier orders had a
  lookup error (`FollowUp.errors` is not empty), a symbol with an order the
  ledger holds no final outcome for is left alone: the run sizes no order in
  it, buy or sell, says so in its output, and a held-ledger sell is never
  sized from a net that the failed lookup could have made stale. Symbols
  without such an order trade as before. A test with a client whose order
  lookup raises and a ledger with an unsettled sell: no order is placed in
  that symbol and the output names it.
~~~
~~~ chunks
- [ ] **25.?sell-lookup** The paper run leaves a symbol alone when the lookup of its earlier order failed · M · closes A?sell-lookup · needs —
  - Review finding on PR 155 (M, KEEP). Confirmed on main: the run calls
    `broker.refresh_pending(...)` and drops the returned `FollowUp`, so its
    `errors` are never read; a stale net can license a sell of shares the
    broker no longer holds.
  - `scripts/daily_paper_run.py`, `engine/alpaca_adapter.py` (a way to
    name the symbols with an unsettled ledger order),
    `tests/test_daily_paper_run.py`, `tests/test_alpaca_adapter.py`.
  - Do it before any chunk that reads `scripts/daily_paper_run.py` for the
    reconcile note (the review's bundle B2 waits on an owner call).
  - Fails first: the unsettled-sell test places a sell today.
~~~

## Add plan/31-loop-plumbing.md
~~~ acceptance
- **A?digest-stale** The loop digest does not keep a stale scorecard as
  today's: when the scorecard's forward `last_date` is before the last US
  session before `--date`, `scripts/loop_digest.py` exits 2 and writes no
  line, saying how far behind it is. A `--date` that is not an ISO date
  (`20261214`) is refused by `scripts/loop_scorecard.py` and by
  `scripts/loop_decision.py`'s stale check, which compares only parsed dates.
  A test per script.
~~~
~~~ chunks
- [ ] **31.?digest-stale** The loop digest refuses a stale scorecard and the scripts refuse a date that is not ISO · S · closes A?digest-stale · needs —
  - Review findings on PR 174 (M2, KEEP) and PR 156 (a, d, NICE).
    Confirmed: `scripts/loop_digest.py` never reads the forward
    `last_date`; `_stale` in `scripts/loop_decision.py` compares the
    text of `last_date`; `scripts/loop_scorecard.py` takes `--date`
    without a round trip through `date.fromisoformat`.
  - `scripts/loop_digest.py`, `scripts/loop_decision.py`,
    `scripts/loop_scorecard.py` and their tests. The write outside the
    `try` in `loop_digest.py` (PR 174 M1) is caught the same way in the
    same edit.
  - Fails first: a digest of a scorecard whose `last_date` is a week
    old is written today.
~~~

## Add plan/27-unchecked-code-and-bar-process.md
~~~ acceptance
- **A?window-shared** `common_window` in `scripts/loop_generate.py` scores
  every rule on the dates all the feeds have in common: the first and last day
  are taken from the intersection of the feeds' date sets, not from each
  feed's own first and last bar. A test with two feeds whose first or last
  bars differ and whose days in between differ: the window starts and ends
  on a date both have.
- **A?adj-check** `scripts/loop_generate.py` (and the forward and paired
  paths that read the same files) call `check_one_adjustment` on the files
  they read, so a raw and an adjusted file in one run are refused with the
  grid's message (exit 2), as `engine/grid.py` does. A test with one of each.
~~~
~~~ chunks
- [ ] **27.?window-shared** The generator scores on dates the feeds share and refuses a mix of raw and adjusted files · M · closes A?window-shared, A?adj-check · needs —
  - Review findings on PR 159 (M, KEEP; L1), on 26gap-a and PR 169 (L2),
    NICE. Confirmed on main: `common_window` takes `min`/`max` per feed
    (`scripts/loop_generate.py`), and only `engine/grid.py` calls
    `check_one_adjustment`.
  - `scripts/loop_generate.py`, `scripts/paired_paths.py`,
    `scripts/forward_sim.py`, `tests/test_loop_generate.py`. The four
    check mutants the 27.12 tests let survive (PR 159 L1) get a test each.
  - The default CSVs ending in 2015 and the skill's `--csv` step stay
    the owner's call (D96); this chunk does not touch
    `.claude/skills/daily-loop/SKILL.md`.
  - Fails first: two feeds with different first bars give the later
    first bar today and a day one feed lacks; a raw-plus-adjusted pair
    is read without a refusal.
~~~

## Add plan/26-forward-sim-runners-and-tripwires.md
~~~ acceptance
- **A?doc-qbar** The bar-sim analysis, the sizing-drift note and its script,
  `plan/bearings.md` and `docs/specs/ai-trader.md` say what the code and the
  recorded runs show: the analysis gives each table cell's gap to Bailey and
  de Prado's figure in standard errors and does not call the whole table
  within sampling error; the sizing note's attempt number and buffer
  sentence match the README and the backtest's code.
- **A?warm-hole** A rule whose symbol's bars have a hole inside the history it
  reads (a missing month for `trend` or `tsmom`, a missing week for
  `trend_weekly`) is listed as not run by `engine/warmup.py`, not scored as a
  0.0 return: `gap` checks each period the rule reads, not only the first bar.
  A test per rule kind with a one-month or one-week hole; a feed without a hole
  gives `None` as before.
~~~
~~~ chunks
- [ ] **26.?warm-hole** The warm-up check sees a hole inside the history, not only a late first bar · S · closes A?warm-hole · needs —
  - Review finding on PR 167 (M, KEEP). Confirmed on main:
    `engine/warmup.py` `_months` and `_weeks` compare only the first
    bar, so a month with no bar inside the history makes the strategy
    answer cash and the forward score reads 0.0.
  - `engine/warmup.py`, `tests/test_warmup.py`. The wording of the
    new line is the owner's call (AUDIT row); the builder's wording
    stands until it is answered.
  - Fails first: a `trend` rule with a hole in the third month gives
    `None` today.
- [ ] **26.?doc-qbar** The bar-sim analysis states how far its figures are from Bailey and de Prado's, and the sizing notes' numbers agree · S · closes A?doc-qbar · needs —
  - Review findings on PR 176 (M1, KEEP), 25.3 (a, b), PR 161 (L4),
    PR 170 (a), NICE. Documents only; no code. In
    `docs/experiments/analysis-bar-sim-process-2026-12-09.md` the line
    "gives BD's figures to within what 1,000 paths a cell can read"
    sits over a table whose K 5, 0.9 row reads 14.5% against 11% for
    one change by 1,260 days; the builder computes each cell's standard
    error and says which cells are within two of BD's figure and
    which are not. This informs the owner's bar question, so the
    chunk changes no number and no verdict.
  - Also `docs/experiments/0029-sizing-drift-synthetic.md` (attempt 165
    against the README's 171, and the same-buffer sentence that the
    backtest's `broker.sizing_buffer` contradicts), `scripts/sizing_drift.py`
    (that sentence's docstring), `plan/bearings.md` (the bare
    `analyze_checkin` line that exits 2) and `docs/specs/ai-trader.md`
    (the "cannot be written earlier" line, true for the CLI only).
    `plan/bearings.md` is a shared plan file, so its edit goes in
    this chunk's own pending close.
  - Fails first: none (documents); `scripts/plan-check.mjs` and the
    docs tests stay green.
~~~

## Add plan/28-sizing-and-limit-pins.md
~~~ acceptance
- **A?pin-open-mark** The tests that pin the simulator's reading of the spec
  can fail on the reading they pin: the A55 open-mark test uses a day whose
  open differs from its close by a different amount from the gap (so a
  mutant that marks at the close dies), the strategies spec and the code
  agree on the TSMOM default look-back (the spec's text says what the code
  does), `docs/specs/sim-broker.md` states that interest comes before the
  equity mark and that `today_loss` is floored, `docs/specs/governor.md` rules
  4 and 8 say the option quantity is summed over spellings, and a test fails
  when the ledger branch's size check `> 0` becomes `> 1`.
~~~
~~~ chunks
- [ ] **28.?pin-open-mark** The A55 open-mark test fails on a close mark, and the spec text and size check it reads are pinned · S · closes A?pin-open-mark · needs —
  - Review findings on PR 171 (M1, KEEP; M2, L1), 27.11 and PR 159 (L3),
    NICE. Confirmed on main: `tests/test_spec_readings.py`
    `_gap_broker` builds day 1 with `closes=[open_px]`, so marking at
    the open and at the close are the same number.
  - `tests/test_spec_readings.py`, `tests/test_ledger_branch.py`,
    `docs/specs/strategies.md`, `docs/specs/sim-broker.md`,
    `docs/specs/governor.md`. The spec text follows the code
    (`engine/strategies.py` default 10), not the other way.
  - Fails first: the A55 test run with the held shares marked at the
    close passes today.
~~~

## Edit plan/README.md
~~~ old
- **25.3** · scripts audit P4-A: pin and measure the fixed $2,000 paper sizing (no behaviour change)
~~~
~~~ new
- **25.3** · scripts audit P4-A: pin and measure the fixed $2,000 paper sizing (no behaviour change)
- **24.?gov-exact** · plot finding on 29.6: the governor's money limits compare exact amounts
~~~

## Decisions
- **D?gov-exact-money** · 2026-12-10 · The governor rounds both sides of each money comparison to six decimals (a millionth of a dollar) before it compares, the way `drawdown_pct` rounds to nine; it does not round to the cent. *Why:* an order exactly at a limit must pass whatever the float noise, and an order a cent over must still be refused; rounding to the cent would pass $10.004 on a $10.00 limit.

## Edit plan/AUDIT.md
~~~ old
- default taken: the "used once" guard is built as a pure function; arming a holdout reader stays yours. No test opens the sealed file.
~~~
~~~ new
- default taken: the "used once" guard is built as a pure function; arming a holdout reader stays yours. No test opens the sealed file.

### [ ] [needs-user-call] D?gov-exact-money: the governor compares money to a millionth of a dollar (24)
- category: engineering
- context: chunk 24.?gov-exact; `engine/governor.py`. A planned loss of exactly the limit (3.00 entry, 2.90 stop, 100 shares, $10.00 on a $10.00 limit) is refused today by float noise, about 3% of cent-priced cases at 0.5% risk. The fix changes which paper orders pass only at the exact limit (they now pass); no order more than a millionth of a dollar over a limit is let through.
- default taken: rounded to six decimals on both sides, not to the cent. Your call: that, or the cent.

### [ ] [needs-user-call] A trial's identity ignores the end of its window (PR 161 M2)
- category: engineering
- context: `engine/trials.py` (`from_backtest`): two runs of one rule that differ only in `window.end` count as one trial, so the number of trials N is undercounted and the Deflated Sharpe is more lenient than it should be. Found in the review of PR 161; not fixed because a new identity changes the registry's keys and every stored count.
- default taken: nothing changed; the identity stays as it is. Your call: add `window.end` to the identity (a one-time recount), or keep it and say why.

### [ ] [needs-user-call] 28.7 A13 names `main~1` and the protected list lacks `main`
- category: engineering
- context: spec 28's A13 (`plan/28-sizing-and-limit-pins.md`) lists `main~1` and `origin/main^{commit}` as protected spellings, but `PROTECTED_BRANCHES` in `scripts/loop_fence.py` is `paper-ledger`, `paper-config`, `daily-sim` (ADR-0032 point 4), so the fence rightly does not refuse `main`. Chunk 28.7 used protected names instead (its pending decision `D?mu-y-protected-names-only`). Wording only; no code change is needed.
- default taken: nothing changed; A13's text keeps the two `main` spellings. Your call: reword A13 to the protected names, or leave it.

### [ ] [needs-user-call] The luck panel's "paper's figure" for the strict PBO has no source (PR 160 L1)
- category: product
- context: `scripts/loop_scorecard.py`, the overfit section. The panel calls a number "the paper's figure" for the strict probability of backtest overfitting, and no file in `research/` gives it.
- default taken: nothing changed. Your call: name the source, or drop the phrase.

### [ ] [needs-user-call] The live paper ledger has fills but no starting-cash note (PR 175 M1)
- category: money
- context: `origin/paper-ledger` holds two fills and no `starting_cash` note, and its one reconcile record reads "cannot reconcile"; `scripts/daily_paper_run.py` writes the note only when the ledger has no fill, so every run reports a mismatch. Two remedies: a note whose cash is back-computed from the fills and the broker's cash, or a new note kind that rebases the reconcile. Either writes to the live ledger or changes what reconcile reads, so it is yours.
- default taken: nothing written; the reconcile report stays a report and no run stops.

### [ ] [needs-user-call] Wording of the warm-up hole line (PR 167)
- category: engineering
- context: chunk 26.?warm-hole; `engine/warmup.py`. The line that lists a rule as not run for a hole inside its history needs a sentence; the builder's wording is "bars too short, no bar in <month>".
- default taken: the builder's wording stands.
~~~
