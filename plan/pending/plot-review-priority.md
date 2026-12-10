---
date: 2026-12-10
---

## Add plan/24-engine-audit-fixes.md
~~~ acceptance
- **A?occ-ascii** An option contract has one key whatever digits it was
  written with: `_OCC` in `engine/governor.py` and `_OCC_PARTS` in
  `engine/options.py` match ASCII digits only (`[0-9]`, and `re.ASCII`
  where a class is left), so a symbol with full-width or other Unicode
  digits is refused by `parse_occ` and `compact_occ`, never kept as a
  second key. A test: `AAPL` with full-width digits for the date and
  strike is refused by the governor and by `parse_occ`, and the position
  cap counts a held ASCII contract and the same contract written with
  full-width digits as one or refuses the second.
~~~
~~~ chunks
- [ ] **24.?occ-ascii** The option symbol patterns match ASCII digits only, so one contract is one key · S · closes A?occ-ascii · needs —
  - Review finding on PR 173 (M1). Confirmed on main: `compact_occ` of
    `AAPL` + full-width `240123` + `C00150000` returns the symbol
    unchanged, so the same contract can sit under two position keys and
    the per-position cap can be passed.
  - `engine/governor.py` (`_OCC`), `engine/options.py` (`_OCC_PARTS`),
    `tests/test_governor.py`, `tests/test_options_*.py`.
  - Fails first: the full-width symbol is accepted by `parse_occ` and
    matches `_OCC`; two spellings of one contract give two keys.
~~~

## Add plan/26-forward-sim-runners-and-tripwires.md
~~~ acceptance
- **A?clip-end** The crypto clip in `engine/broker.py` always ends: the
  step-down loop after the cash clip works in whole units of `QTY_SCALE`
  (or is bounded to a few steps) and refuses with "insufficient cash"
  rather than spin. A test with a cash balance of 3e10 and a price of 1
  returns inside a second, and a sub-cent coin case (a price of 1e-5
  with a fee) fills the cash and never costs more than it.
- **A?wt-pin** The test of a weekly rule's weights (A32) can fail: its
  fixture makes the weekly rule flip across a week end, and it asserts
  that `changed` is not empty and that every change falls on a week-end
  date. A second test runs a crypto candidate and asserts that its
  `weights` are cut to the benchmark's dates, one entry per benchmark
  date and none on a crypto-only date.
~~~
~~~ chunks
- [ ] **26.?clip-end** The crypto buy clip terminates at any cash size and is tested on a sub-cent coin · S · closes A?clip-end · needs —
  - Review finding on PR 166 (M1). Confirmed: for `afford` of 2e10,
    `round(afford - 1e-6, 6) == afford`, so the `while` in the crypto
    branch of `submit` never leaves. Chunk 26.11 wrote the loop.
  - `engine/broker.py`, `tests/test_broker.py`.
  - Fails first: a 3e10 cash buy of a price-1 coin hangs (run under a
    timeout); the sub-cent case is the check that the new step does not
    overshoot the cash.
- [ ] **26.?wt-pin** The weekly weights test fails when the rule never flips, and crypto weights are tested · M · closes A?wt-pin · needs —
  - Review findings on PR 183 (M1, M2).
  - `tests/test_forward_sim.py`, `scripts/forward_sim.py` only if the
    crypto test finds the cut wrong (then fix it and say so).
  - Today `test_a32_a_weekly_rule_changes_its_weights_on_a_week_end_only`
    passes with `changed == []`: the fixture's closes never move a
    weekly rule. The new fixture has closes that turn a 4-week trend
    off and on; the crypto fixture uses a crypto candidate with 7-day
    bars and the stock benchmark's dates.
  - Fails first: the existing test with `assert changed` added.
~~~

## Add plan/32-severity-3-mutation-gaps.md
~~~ acceptance
- **A?avg-last** A position sold down to exactly one share keeps its
  average cost: a test sells down to one share, then sells that share,
  and the second sell fills with its profit booked on the average cost
  and no `KeyError`. It is red under `engine/broker.py` `== 0` changed
  to `== 1` (the row the 28.8 rerun left open). The code is right as it
  stands; no fix.
- **A?refuse-lines** The refusal and `raise` lines that no test runs in
  the eight modules of 28.8 (`engine/strategies.py`, `engine/broker.py`,
  `engine/alpaca_adapter.py`, `engine/governor.py`, `engine/trials.py`,
  `scripts/forward_sim.py`, `scripts/loop_decision.py`,
  `scripts/loop_fence.py`) each have a test that reaches the line and
  asserts the refusal (the exit code, the error text or the `refused`
  record), red under the line's removal. The builder lists the lines
  from a line-coverage run of the suite over the 28.8 survivor lines
  (`docs/experiments/analysis-mutation-rerun-spec28-2026-12-09.md`, 52
  survivors on unexecuted lines at the time), and a line that cannot be
  reached from a public entry point is recorded as dead code with its
  reason, not tested through a private call.
~~~
~~~ chunks
- [ ] **32.?avg-last** A sale of the last share keeps the average cost: the `== 0` of the broker is pinned · S · closes A?avg-last · needs —
  - `tests/test_broker.py`, name `test_mu_r2_*`. Tests only (A10).
  - Fails first: the test, run with `== 0` changed to `== 1`, raises
    `KeyError` at the second sell.
- [ ] **32.?refuse-a** The refusal lines no test ran in the broker, the Alpaca adapter, the strategies, the governor and the registry are tested · M · closes A?refuse-lines · needs —
  - Five modules; about 31 survivors in the 28.8 note (14 in
    `engine/trials.py`, 12 in `engine/broker.py`, 3 in
    `engine/alpaca_adapter.py`, 2 in `engine/strategies.py`, none
    noted in `engine/governor.py`). One parametrized refusal test per
    module; the chunk is M, not S, for the reading of each line.
  - `tests/test_trials.py`, `tests/test_broker.py`,
    `tests/test_alpaca_adapter.py`, `tests/test_strategies.py`,
    `tests/test_governor.py`. Tests only (A10, A11).
  - Fails first: each new test is red when its `raise` or `return` is
    removed (run by hand on the changed line; the 32.8 rerun is the
    measure).
- [ ] **32.?refuse-b** The refusal lines no test ran in the forward simulation and the two loop scripts are tested · M · closes A?refuse-lines · needs —
  - Three modules; about 21 survivors in the 28.8 note (11 in
    `scripts/loop_fence.py`, 5 in `scripts/loop_decision.py`, 5 in
    `scripts/forward_sim.py`). The tests call each script's `main` with
    bad arguments and read the exit code.
  - `tests/test_loop_fence.py`, `tests/test_loop_decision.py`,
    `tests/test_forward_sim.py`. Tests only (A10, A11).
  - Fails first: as 32.?refuse-a.
~~~

## Edit plan/32-severity-3-mutation-gaps.md
~~~ old
  - Findings: the rows of 32.6's `classify.tsv` read at severity 3
    or higher (none is behind a MU line: these modules have no MU
~~~
~~~ new
  - Findings: the rows of 32.6's `classify.tsv` read at severity 3
    or higher, with these rows taken at severity 3 though the table
    says 2: `engine/data.py` #44, #76 and #124 (the `ClockGate`
    strictly-ascending `known_at` guard, lines 296-298 today: removing
    it lets bars with a later `known_at` before an earlier one through
    the one door strategy code sees bars by, a look-ahead door), and
    `engine/options.py` #32, #93 and #94 (the `annual_rate` check, a
    NaN, infinite or bool rate carried into every simulated option
    price; the builder re-reads it: severity 3 unless a later check
    already refuses a NaN price) (none is behind a MU line: these modules have no MU
~~~

## Edit plan/32-severity-3-mutation-gaps.md
~~~ old
· closes A6, A9, A10, A11 · needs 32.1, 32.2, 32.3, 32.4, 32.5, 32.7, 26.22, 28.8
~~~
~~~ new
· closes A6, A9, A10, A11 · needs 32.1, 32.2, 32.3, 32.4, 32.5, 32.7, 26.22, 28.8, 32.?avg-last, 32.?refuse-a, 32.?refuse-b
~~~

## Edit plan/README.md
~~~ old
- **25.3** · scripts audit P4-A: pin and measure the fixed $2,000 paper sizing (no behaviour change)
~~~
~~~ new
- **25.3** · scripts audit P4-A: pin and measure the fixed $2,000 paper sizing (no behaviour change)
- **24.?occ-ascii** · review PR 173 M1: the option symbol patterns match ASCII digits only
- **26.?clip-end** · review PR 166 M1: the crypto buy clip always terminates
- **32.?avg-last** · review finding: pin the broker's last-share average cost (28.8 left it open)
- **26.?wt-pin** · review PR 183 M1, M2: the weekly weights test can fail, and crypto weights are tested
- **32.?refuse-a** · review finding: test the refusal lines no test ran, broker, adapter, strategies, governor, trials
- **32.?refuse-b** · review finding: test the refusal lines no test ran, forward sim and the two loop scripts
~~~

## Decisions
- **D?occ-ascii** · 2026-12-10 · (proposed) An option symbol with a non-ASCII digit is refused, not folded to ASCII. *Why:* folding would make a second spelling of one contract legal and change what the owner's block list compares; refusing only refuses more. *Would change it:* a broker feed that sends full-width digits.
- **D?clip-step** · 2026-12-10 · (proposed) The crypto clip steps down in whole `QTY_SCALE` units (integer arithmetic) and gives up with "insufficient cash" after a small fixed number of steps. *Why:* a float step of 1e-6 is lost above about 1.7e10 units, and a loop must not depend on float noise. *Would change it:* a case where one step is not enough.
- **D?refuse-dead** · 2026-12-10 · (proposed) A refusal line no public entry point can reach is recorded as dead code in the pull request, not tested through a private call, and not deleted by a test chunk (spec 32 A10). *Why:* tests-only chunks change no code under `engine/`. *Would change it:* the owner asking for the dead lines to go.

## Edit plan/AUDIT.md
~~~ old
- default taken: built as described; each choice only refuses more. The ANT gaps in the "Eight smaller gaps" row above are closed by this chunk.
~~~
~~~ new
- default taken: built as described; each choice only refuses more. The ANT gaps in the "Eight smaller gaps" row above are closed by this chunk.

### [ ] [needs-user-call] D?occ-ascii, D?clip-step: two review fixes chosen by the plot (24.?occ-ascii, 26.?clip-end)
- category: engineering
- context: PR 173 M1 (full-width digits split one option contract into two keys) and PR 166 M1 (the crypto clip loop never ends above about 1.7e10 units).
- options: for the symbol, refuse non-ASCII digits or fold them to ASCII; for the clip, integer steps with a bound or a closed form.
- default taken: refuse; integer steps with a bound. Confidence 85: both only refuse more and change no figure for an ordinary order.
~~~
