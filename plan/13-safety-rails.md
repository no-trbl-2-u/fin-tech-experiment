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
  `cumulative_loss_usd`. Not built.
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
  owner clears it. Needs the owner's answer first (below).
  Nothing more is designed here.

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
- **A2** The hold rule answers `hold` for each order-path file,
  shown by tests.
- **A3** `docs/specs/governor.md` maps each pre-trade check to
  a rule or to "missing".
- **A4** A test proves a set STOP flag lets no order through a
  full paper run.

## Open questions

- Should the permanent stop latch, as ADR-0005's "stops for
  good" reads? Money and limits are the owner's: no default.
  The owner answered "Not sure yet" on 2026-12-04. A1 is not
  built until answered. How the owner clears the latch is
  part of the same answer.
- Holding order-path changes widens ADR-0033's "plot only".
  The owner's call. Default: not built until the owner agrees.
- If order-path changes are held, do they carry the `plot`
  label or a label of their own? A new label is a GitHub
  setting only the owner makes. Default: the `plot` label.

## Chunks
Measure: 4 open · 0 closed · next A5

- [ ] **13.1** The governor spec maps each pre-trade check to a
  rule or to "missing" · S · closes A3 · needs —
  - Docs only: a "Pre-trade checks" section in
    `docs/specs/governor.md`. No rule, limit key or code
    changes, except the comment in `engine/governor.py` that
    calls ADR-0017 "Proposed" (`governor.md`, difference 11):
    it is Accepted. `config/limits.yaml` is not edited, its
    comments included.
  - The checks are taken from a source opened and cited in
    the section when built, with the date it was read.
  - Each row names a rule number from the "Rules" table, a
    broker-side check with its spec file, or "missing". A
    check a rule covers only in part says which part.
  - Each "missing" row is queued for the owner as one
    `[needs-user-call]` row in `plan/AUDIT.md`, through the
    pending close. Nothing is built for it.
- [ ] **13.2** A set, unreadable or empty stop path lets no
  order through a full paper run · M · closes A4 · needs —
  - `tests/test_halt_drill.py`, made-up bars and the fake
    clients only: no network, no broker call, no real order.
    The flag and the ledger live in a temporary folder.
  - Cases, each with `--submit`: flag set before the run; flag
    path whose parent is missing, and whose parent is a file;
    every lookup raising a permission error; a directory at
    the flag path; the flag created after the first of two
    orders (the second is refused by the adapter with source
    `stop`); `--stop-path ""`. In each, the fake trading
    client receives no order after the flag counts as set.
  - `engine/stop.py`: `is_stopped("")` returns `True`.
    `engine.stop` gets its own cases in the same test file.
  - Comments corrected in `engine/stop.py` and
    `engine/alpaca_adapter.py`: ADR-0022 chose the kill
    switch, and the flag has three readers. No behaviour of
    the adapter changes.
  - `docs/specs/stop-flag.md` (difference 8 closed, the tests
    list, differences 1 and 2) and
    `docs/specs/alpaca-adapter.md` (the "Building block only"
    sentence) are updated in the same pull request.
  - The empty-path change is the builder's engineering call
    under the standing decision in `plan/bearings.md`: log it
    as a `[needs-user-call]` row in `plan/AUDIT.md`.
- [ ] **13.3** The hold rule holds a pull request that touches
  an order-path file · S · closes A2 · needs —
  - waits on the owner: whether order-path changes are held
    for the owner, which widens ADR-0033 point 3. Not built
    until the owner agrees.
  - `scripts/pr_hold.py`: the five paths in Design, matched
    after `normalise_path`, any status, a rename or copy from
    or to one included. Tests in `tests/test_pr_hold.py` with
    made-up file lists: one test for each path, and near
    misses stay `auto`.
  - `docs/specs/pr-hold.md` and the hold step of
    `.claude/skills/pr-review/SKILL.md` are updated in the
    same pull request.
  - This chunk's own pull request changes none of the five
    paths.
- [ ] **13.4** The permanent stop, once hit, stays hit across
  runs until the owner clears it · M · closes A1 · needs —
  - waits on the owner: whether the permanent stop latches.
    The owner answered "Not sure yet" on 2026-12-04. Money and
    limits are the owner's; there is no default.
  - Built only as the owner's answer says. Design above gives
    all that is decided: a record in the ledger, and the
    owner clears it.
  - `check` stays pure (Contracts). `config/limits.yaml` is
    not edited. `docs/specs/governor.md` (difference 1) is
    updated in the same pull request.
  - Tests on made-up ledgers and the simulated broker only.
