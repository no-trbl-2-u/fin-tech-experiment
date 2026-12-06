# 13 — Safety rails before any real money

> The stops, the kill switch and the release gate that a live
> adapter will lean on exist and are tested, while everything
> is still paper.

## Why

Research (`research/pitch-sweep-2026-12-04/`, topics 33, 34,
37, 39, 40): the worst automated-trading failures came from
releases and missing limits, not from strategy, and those are
in the builder's control. Checked 2026-12-04
(`docs/specs/governor.md` and `docs/specs/stop-flag.md`,
"Differences from the ADRs"; `engine/governor.py`,
`engine/stop.py`, `scripts/pr_hold.py`,
`scripts/daily_paper_run.py` and their tests):

- The permanent stop does not latch. ADR-0005 says the
  experiment "stops for good"; today buys resume if the
  account recovers (`governor.md`, difference 1). `check`
  reads no file and keeps no memory; each broker hands it
  `cumulative_loss_usd`. Not built. The owner answered on
  2026-12-06 (ADR-0038): it latches.
- The runtime limits are too loose to bind. The 10% daily stop
  is 20 times the 0.5% per-trade risk and cannot bind on
  SPY or QQQ; the per-trade check is dead code; nothing acts
  on a fall from the equity peak (audit 2026-12-05,
  `docs/experiments/analysis-audit-2026-12-05.md`). ADR-0038
  sets a daily loss stop of 3%, a de-risk at 15% below peak and
  a halt at 22% below peak.
- The kill switch is chosen. Checked 2026-12-04: this spec
  said the design was not chosen. ADR-0022 (Accepted) chose
  disabling the workflow in GitHub, and `CHARTER.md` s4 adds
  the `config/STOP` flag. The comments in `engine/stop.py` and
  `engine/alpaca_adapter.py`, and `docs/specs/alpaca-adapter.md`,
  still say "not chosen" and name the wrong readers
  (`stop-flag.md`, differences 1 and 2). The flag has three
  readers: the adapter, the daily run and the alerts script.
- Nothing stops a change to order-placing code from merging
  by itself: `scripts/pr_hold.py` holds plots only (ADR-0033,
  Proposed). Two things stand in the way today and neither is
  a hold. The review fails a real-money path and a change to
  `config/limits.yaml` (`.claude/skills/pr-review/SKILL.md`).
  The cloud loop's fence (`scripts/loop_fence.py`) refuses the
  paths in ADR-0032 point 4, and no order-path file is among
  them.
- The stop flag has one hole. `is_stopped("")` answers "not
  stopped", so `--stop-path ""` switches the check off for a
  run and its adapter (`stop-flag.md`, difference 8). The
  standing decision in `plan/bearings.md` says the flag reads
  "not stopped" only when it is absent and its parent is a
  real directory.
- Part of the halt drill exists.
  `tests/test_daily_paper_run.py::test_stop_flag_blocks_submit_but_not_dry_run`
  proves a set flag makes `--submit` exit 2 with nothing sent.
  `tests/test_alpaca_adapter.py::test_stop_flag_refuses_new_orders`
  proves the adapter refuses. Not tested (`stop-flag.md`,
  "Tests that prove it"): the daily run when the flag cannot
  be checked, a flag set between two orders of one run, a
  directory at the flag path, and the empty path.
- No table maps pre-trade checks to governor rules.
  `governor.md` lists 11 rules, and neither broker passes a
  `stop_price`, so rules 9 and 10 cannot fire today.

This spec builds what is already decided. It does not build
the live adapter (`CHARTER.md` s9: the owner's ADR).

## Design

- **Pre-trade checks.** A section "Pre-trade checks" in
  `docs/specs/governor.md`: one row for each check a broker
  runs before sending an order (size, price, credit,
  duplicates, and any other the source lists), naming the
  governor rule number that covers it, the broker-side check
  that covers it (`docs/specs/sim-broker.md`,
  `docs/specs/alpaca-adapter.md`, `docs/specs/daily-run.md`),
  or "missing". The list of checks comes from a source looked
  up and cited when the chunk is built (research topic 34
  names the SEC's market access rule FAQ and FINRA's 2026
  report), not from memory. The table describes; it adds no
  rule and no limit key.
- **Halt drill.** `tests/test_halt_drill.py` runs
  `scripts/daily_paper_run.py` end to end through its `run`
  entry point with the fake clients of
  `tests/test_daily_paper_run.py`, and proves that no order
  reaches the fake trading client when the flag is set before
  the run, when it cannot be checked (parent missing, parent a
  file, permission error), when a directory sits at the flag
  path, when it is set between two orders of one run (the
  adapter checks on every `submit`), and when the path is
  empty.
- **The empty path fails closed.** `is_stopped("")` answers
  `True`. This follows the standing decision in
  `plan/bearings.md`; it can only refuse more. No caller
  passes `""` by default.
- **Release gate.** A pull request that changes a file able to
  place or refuse an order (`engine/governor.py`,
  `engine/stop.py`, `engine/alpaca_adapter.py`,
  `engine/broker.py`, `scripts/daily_paper_run.py`) is held
  for the owner, like a plot. In code: a fourth rule in
  `scripts/pr_hold.py` (`_holds`), any status, a rename from
  or to such a path included. Needs the owner's answer first
  (below).
- **Latch.** Once the permanent stop is hit, a record in the
  ledger keeps the governor refusing opening orders until the
  owner clears it. The owner answered yes (ADR-0038, 2026-12-06).
  The halt below latches the same way, through the same record.
- **Daily loss stop (ADR-0038).** A loss of 3% of equity in a
  day blocks new buys. Sells are always allowed. The next
  session starts clean.
- **De-risk (ADR-0038).** At 15% below the equity peak the run
  cuts exposure to 50% of the rule's target (ADR-0038's
  words), and holds that until equity
  is back within 10% of the peak. The peak comes from the
  ledger, never from the model.
- **Halt (ADR-0038).** At 22% below the peak, all buys are
  blocked and the halt latches until the owner clears it.
  Sells stay allowed.

Decisions made upfront (do not ask):

- `config/limits.yaml` is read, never edited.
- The drill is a test. It sends nothing, calls no network and
  no broker, and uses a temporary folder for the flag and the
  ledger. Never `config/STOP` itself.
- The drill pins nothing the owner has still to rule on: that
  a stopped run does no follow-up and writes no ledger record
  (`stop-flag.md`, differences 6 and 7) stays untested.
- A "missing" row in the pre-trade table is not built by this
  spec. A new limit is the owner's.
- No workflow, `.claude/settings.json` or file under `config/`
  is edited by any chunk here.

## Contracts

- `docs/specs/governor.md`, `docs/specs/stop-flag.md`,
  `docs/specs/pr-hold.md`. A chunk that changes one of the
  components updates its file in the same pull request.
- `engine.governor.check(order, account_state, limits)` stays
  a pure function: no file, no network, no memory.
- `engine.stop.is_stopped(path)` returns `True` or `False` and
  never raises.
- `scripts/pr_hold.py`: stdin a JSON list, stdout `hold` or
  `auto`, exit 0 for both, exit 2 on bad input.

## Acceptance

- **A1** After the permanent stop is hit, opening orders stay
  refused across runs until the owner clears the latch, shown
  by a test.
- **A5** The 3% daily loss stop is proven at the owner's value:
  a test reads the real `config/limits.yaml` and shows a 3%
  loss blocks new buys and lets sells through, and
  `docs/specs/governor.md` names ADR-0038.
- **A6** At 15% below the equity peak the exposure is cut to
  50% and stays cut until equity is within 10% of the peak,
  shown by a test.
- **A7** At 22% below the peak all buys are blocked across runs
  until the owner clears the halt, shown by a test.

## Open questions

- Holding order-path changes: the owner said no on
  2026-12-04 and dropped chunk 13.3 on 2026-12-05.
- How does the owner clear a latch? Default: delete the latch
  record's file on the PC (the way `config/STOP` is cleared),
  never a command the loop can run. An engineering call,
  logged in `plan/AUDIT.md` as `[needs-user-call]` (ADR-0031).

## Chunks
Measure: 4 open · 3 closed · next A8

- [ ] **13.4** The permanent stop, once hit, stays hit across runs until the owner clears it · M · closes A1 · needs —
  - The owner answered on 2026-12-06 (ADR-0038): it latches.
  - Design above gives what is decided: a record in the
    ledger, and the owner clears it.
  - `check` stays pure (Contracts). `docs/specs/governor.md`
    (difference 1) is updated in the same pull request.
  - Tests on made-up ledgers and the simulated broker only.
- [ ] **13.5** The 3% daily loss stop is proven at the owner's value · S · closes A5 · needs —
  - The stop is already enforced: `engine/governor.py` reads
    `daily_loss_stop_pct` and refuses opening orders past it,
    and ADR-0038 set the value to 3 on 2026-12-06. Nothing new
    is built in the governor.
  - Adds a test that reads the real `config/limits.yaml` (the
    value is 3; a 3% loss blocks a buy, a sell passes), so a
    later edit of the value cannot go unnoticed. The chunk
    edits no config.
  - Updates `docs/specs/governor.md`, which still quotes
    ADR-0017's 10%.
- [ ] **13.6** At 15% below the equity peak the exposure is cut to 50% · M · closes A6 · needs 13.4
  - The equity peak is kept in the ledger's head record
    (`<ledger>.head`), so `check` stays pure and gets the peak
    in `account_state`.
  - Back to normal only when equity is within 10% of the peak.
  - Tests on made-up ledgers only.
- [ ] **13.7** At 22% below the peak all buys are blocked until the owner clears it · M · closes A7 · needs 13.4, 13.6
  - Latches through the record of 13.4. Sells stay allowed.
  - The halt drill (`tests/test_halt_drill.py`) covers it too.
