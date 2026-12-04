# 14 — The simulator tells the truth about costs

> Simulated results include what trading really costs, and the
> gap between simulation and paper is measured every day.

## Why

Research (`research/pitch-sweep-2026-12-04/`): Alpaca paper
fills skip slippage, queue position and fees, so paper results
run optimistic (topic 30). Short-term gains are taxed as
income, which raises the bar against buy-and-hold (topic 29).
Published edges often vanish once real costs are applied
(topics 23, 25). A second engine catches implementation
errors (topic 43). Specs 04 (paper matches the simulator) and
06 (QuantConnect re-run) cover two parts of this and stay as
they are.

Checked 2026-12-04 (`engine/broker.py`, `engine/grid.py`,
`engine/metrics.py`, `engine/reconcile.py`,
`scripts/forward_sim.py`, `scripts/run_backtest.py`,
`scripts/loop_scorecard.py`, `config/costs.yaml`):

- The simulated broker models spread, slippage, a flat
  commission and a crypto taker fee (`docs/specs/sim-broker.md`).
  A buy fills at the session's open x (1 + (half spread +
  slippage) in basis points), a sell at open x (1 - ...).
- `docs/specs/sim-broker.md` says every source in
  `config/costs.yaml` is "TBD". That is stale: the file gives
  a measured half spread (0.5, SPY quotes, 2026-12-04), a
  sourced commission and crypto fee, and marks slippage and
  the crypto spread as assumptions.
- No gap report exists. `engine/reconcile.py` compares cash
  and positions between the ledger and the broker, never
  prices. A paper `fill` record holds the price paid and a
  `client_order_id`; its `order` record holds `signal_date`
  and `est_price`. Neither holds the session's open.
- Doubled costs exist for grids only, and only when asked.
  `engine/grid.py` has a `cost_multiplier` dial that scales
  `half_spread_bps`, `slippage_bps` and `commission_usd`. It
  does not scale the `crypto:` section, so on a crypto grid
  the dial changes nothing. Registered grids 0003 to 0006 and
  0008 ran it at 1, 2 and 4 on SPY; grids 0009 to 0016 ran it
  at 1 only, the crypto grid 0012 included, so no registered
  number rests on the crypto gap. `scripts/forward_sim.py`
  and `scripts/run_backtest.py` run at one cost level, and no
  result carries a "fragile" mark.
- After-tax figures exist for grids and backtests, not for
  the forward simulation. `engine.metrics.after_tax_return`
  and `SimBroker.tax_report()` are built. ADR-0025 point 2
  (Accepted) makes the rate a dial starting at 24%, and that
  number is `short_term_tax_rate` in `config/costs.yaml`. The
  forward file has no realised gain and no after-tax field.
- No output names the cost values it used.
  `scripts/run_backtest.py` records the path of the costs
  file only.
- Dividends. Checked 2026-12-04: this spec said "shared with
  spec 08 chunk 08.4". That chunk shipped on 2026-12-04: the
  forward file names each price series and whether it counts
  dividends, and the scorecard claims no beat without them
  (`docs/specs/loop-log.md`, "Price series"). Nothing is left
  for this spec.

## Design

- **Daily gap report.** For each paper fill, the price the
  simulator would have assumed against the price paper gave,
  and the running total of the difference.
  - `scripts/forward_sim.py` adds a top-level `opens` to the
    forward file: for each symbol it loaded, `[date, open]`
    for each forward day. It is read from the bars already
    loaded; nothing is fetched.
  - `engine/sim_gap.py`, `gap(ledger_records, opens, costs)`:
    for each `fill` record whose `broker` is the Alpaca
    adapter's, find its `order` record by `client_order_id`.
    The simulated price is the open of the first session after
    the order's `signal_date`, moved by the half spread and
    slippage of the order's asset class, as `SimBroker.submit`
    does. One row a fill: symbol, side, qty, session date,
    open, simulated price, paper price, `gap_bps`, `gap_usd`.
    `gap_usd` is (paper price - simulated price) x qty for a
    buy, and the opposite sign for a sell, so a positive gap
    means paper cost more than the simulator assumed. The
    report ends with the sum of `gap_usd`, the count of fills
    compared and the count left out.
  - A fill with no matching order, no `signal_date`, or no
    open for its session is listed with the reason and left
    out of the total. It is never counted as zero.
  - `scripts/sim_gap.py --ledger <file> --forward <file>
    --costs config/costs.yaml --out <file>`. Exit 0 with a
    report, exit 2 on input it cannot read.
  - The daily loop runs it on the PC after it reads the paper
    ledger (`.claude/skills/daily-loop/SKILL.md`, step 3), and
    shows the rows and the total in the day's log page and on
    the dashboard. No workflow changes.
  - The report says in words what it is: paper against the
    simulator. Alpaca paper fills leave out slippage and fees
    (research topic 30), so it does not measure live costs.
- **Cost sweep.** Every forward and backtest result is also
  shown at double the assumed costs. A rule that beats SPY
  only at the base cost is marked "fragile".
  - `engine.broker.scale_costs(costs, multiplier)` returns a
    copy with `half_spread_bps`, `slippage_bps` and
    `commission_usd` scaled, and, in the `crypto:` section,
    `half_spread_bps`, `slippage_bps` and both fees. The tax
    rate is not scaled. `engine/grid.py` uses it in place of
    its own loop.
  - Each result gains `stressed`: `cost_multiplier` (2),
    `total_return`, `max_drawdown` and whether it beats the
    benchmark, from a second run of the same rule at doubled
    costs. It gains `fragile`: true when the rule beats the
    benchmark's return at base costs and not at doubled costs,
    false when it beats at both, null when it does not beat at
    base costs.
  - The benchmark in each comparison is the one that runner
    already uses. In the forward simulation it is SPY held,
    run through the same engine at the same cost level. In
    `scripts/run_backtest.py` and the grid it is the
    frictionless curve.
  - In a grid the doubled run is a field of each result, not
    a new combination: `attempt_count` and `grid_size` do not
    change (ADR-0011). It doubles that combination's own
    costs.
  - Each output names the costs it used: `costs_used` (the
    values as loaded, after the combination's own multiplier)
    and `cost_model`, an integer from `engine.broker.COST_MODEL`
    that starts at 1 and is raised by any later change to how
    costs are applied.
- **After-tax line.** The forward table shows each candidate
  after short-term tax at a stated rate, beside SPY held.
  - `scripts/forward_sim.py` adds `realised_pnl`,
    `start_equity` and `end_equity` to each result and to the
    benchmark, the grid's field names. No rate is needed for
    these.
  - `engine/tax.py`, `load_rate(path)`: reads
    `short_term_tax_rate` from `config/tax.yaml`, a number
    from 0 to 1. A missing file is "no rate". A file that is
    there but wrong (not a mapping, no such key, text, out of
    range) is "no rate" with the reason.
  - `config/tax.example.yaml` documents the file. Its value is
    a placeholder that `load_rate` refuses, not a number. The
    owner copies it to `config/tax.yaml` and writes the rate.
    No chunk creates `config/tax.yaml` or writes a rate.
  - `scripts/loop_scorecard.py --tax <file>` (optional) adds
    an `after_tax` section: the rate, and for each rule in the
    forward file and for the benchmark the return before and
    after tax, by `engine.metrics.after_tax_return` (ADR-0025:
    net realised gains only, open positions untaxed, losses
    give no credit). With no rate the section holds a null
    rate and the reason, and no figures. An added section;
    `schema` stays 2.
  - The daily loop passes `--tax config/tax.yaml` and shows
    the line, with the rate, in the log page and on the
    dashboard. With no rate the line is left out and the page
    says the rate is not set.
- **Dividends.** Done by chunk 08.4 (see Why).

Decisions made upfront (do not ask):

- No paid data. No change to the cost numbers themselves here:
  measured costs are the owner's (`plan/README.md`).
  `config/costs.yaml` is not edited by any chunk.
- Base-cost numbers do not move. The sweep and the tax fields
  only add fields; a test in each chunk shows the fields that
  existed before are unchanged for the same inputs.
- No file in `results/` or `docs/experiments/` is rewritten.
  Registered results keep the numbers they have; they carry
  no `stressed`, `costs_used` or `cost_model`, and readers
  treat the absence as "not known", never as "not fragile".
- `scale_costs` scales the crypto section, which the grid's
  dial did not. This changes what a crypto grid gives at a
  multiplier other than 1. No registered grid ran one; the
  chunk says so in `docs/specs/grid.md` and in
  `docs/experiments/`.
- The forward file's and the scorecard's existing fields keep
  their names and meaning. New fields are added only.
- The forward rate never falls back to the 24% in
  `config/costs.yaml`. That number stays the dial default for
  grids and the check-in dashboard (ADR-0025).
- The tax rate is read from the file and written to files. It
  is never asked for, repeated or summarised in chat.
- Tests use made-up bars, ledgers and rates: no network, no
  broker call, no bar from the holdout (2024-12-03 to
  2026-12-02). Nothing loads that window.
- No chunk edits `config/limits.yaml`, `config/paper_rules.yaml`,
  `config/candidates.yaml`, a workflow or
  `.claude/settings.json`, or pushes `paper-config`,
  `paper-ledger` or `daily-sim`.

## Contracts

- `docs/specs/sim-broker.md`, `docs/specs/backtest-metrics.md`,
  `docs/specs/grid.md`, `docs/specs/loop-log.md`. A chunk that
  changes a component updates its file in the same pull
  request.
- The forward file: `scripts/forward_sim.py`'s output, read by
  `scripts/loop_scorecard.py` (`load_forward`). Fields are
  added, never renamed.
- `SimBroker.submit`'s price rule is the definition of "the
  price the simulator would have assumed".

## Acceptance

- **A1** A daily report gives the simulated-versus-paper price
  gap per fill and in total.
- **A2** Results are shown at base and doubled costs, with a
  "fragile" mark, covered by tests.
- **A3** The forward table has an after-tax line at a stated
  rate.

## Open questions

- Which tax rate should the after-tax line use? The owner's
  own rate is private and is not asked for in chat. The owner
  said on 2026-12-04 that it goes in a config file. Default:
  `config/tax.yaml`, which the owner creates from
  `config/tax.example.yaml`; until then the line is left out.
- Is `config/tax.yaml` committed, or kept on the PC only? The
  scorecard runs on the PC and reads the file either way, but
  the log page on `paper-config` states the rate. Default:
  the owner commits it; the repo is private. If it should stay
  off GitHub, the log page must not state the rate, and A3's
  "stated" needs the owner's word.
- Should the forward line use ADR-0025's 24% until the owner's
  file exists? Default: no. The line is left out.

## Chunks
Measure: 3 open · 0 closed · next A4

- [ ] **14.1** A gap report prices each paper fill as the
  simulator would have · M · partial A1 · needs —
  - Contract first: `engine/sim_gap.py` `gap(...)`, the row
    fields and the sign of `gap_usd` as in Design, written
    into a new `docs/specs/sim-gap.md`.
  - `scripts/forward_sim.py` writes `opens`. Existing fields
    are byte for byte the same for the same inputs (a test).
    `docs/specs/loop-log.md` notes the added field.
  - `scripts/sim_gap.py` as in Design. A new runner: add it to
    the CLI list in `plan/bearings.md` through the pending
    close.
  - Tests on a made-up ledger and made-up opens: a buy and a
    sell with a hand-computed gap; a crypto fill uses the
    crypto costs; a fill with no order, no `signal_date` or no
    open is listed with its reason and left out of the total;
    simulated fills (no `broker` field) are ignored; an empty
    ledger gives an empty report and exit 0.
  - Read only. It imports no broker client, sends nothing and
    does not touch `engine/alpaca_adapter.py`.
- [ ] **14.2** The daily loop shows the gap per fill and in
  total each day · S · closes A1 · needs 14.1
  - `.claude/skills/daily-loop/SKILL.md`: run
    `scripts/sim_gap.py` on the fetched paper ledger and the
    day's forward file; the log page and the dashboard show
    the rows, the total, the fills left out and the sentence
    that this is paper against the simulator, not live costs.
    A non-zero exit is "no gap report today", never an older
    report.
  - `tests/test_daily_loop_skill.py` covers the new step.
  - The chunk edits the skill file on `main` only. It does not
    push `paper-config` and does not run the loop.
  - The total is information. It changes no cost number:
    `config/costs.yaml` is not edited.
- [ ] **14.3** The forward simulation shows each rule at base
  and doubled costs and marks the fragile ones · M · partial A2
  · needs —
  - `engine.broker.scale_costs` and `COST_MODEL`;
    `scripts/forward_sim.py` adds `stressed` and `fragile` to
    each result, and `costs_used` and `cost_model` at the top.
  - The benchmark is re-run at doubled costs for the doubled
    comparison.
  - Tests on made-up bars: a rule that trades often and leads
    by less than its doubled costs is `fragile: true`; a rule
    that leads at both is false; a rule behind at base is
    null; every field that existed before is unchanged.
  - `docs/specs/sim-broker.md` (the helper, the version, and
    the stale "every source there is TBD" sentence) and
    `docs/specs/loop-log.md` are updated in the same pull
    request. The daily loop's skill shows "fragile" beside a
    rule's forward result.
  - One entry in `docs/experiments/` says what changed and
    that no earlier number moved.
- [ ] **14.4** Backtests and grids show doubled costs and the
  fragile mark · M · closes A2 · needs 14.3
  - `scripts/run_backtest.py` and `engine/grid.py`: `stressed`
    and `fragile` in each result, `costs_used` and
    `cost_model` in the output. `engine/grid.py` calls
    `scale_costs`.
  - `attempt_count` and `grid_size` are unchanged for the same
    spec (a test). The doubled run is not an attempt.
  - Tests run on made-up bars or on tuning-window files
    already in `data/`, never past 2024-12-02. The grid's own
    holdout check still runs on the doubled run.
  - No file in `results/` is rewritten and no registered grid
    is re-run by this chunk.
  - The crypto-section change is stated in `docs/specs/grid.md`
    and in the `docs/experiments/` entry, with the list of
    registered grids checked (none ran a crypto multiplier
    other than 1).
  - `docs/specs/backtest-metrics.md` and `docs/specs/grid.md`
    are updated in the same pull request.
  - `scripts/build_dashboard.py` and the check-in template are
    not changed here.
- [ ] **14.5** The scorecard works out after-tax returns from
  a rate in a file · M · partial A3 · needs —
  - `scripts/forward_sim.py` adds `realised_pnl`,
    `start_equity` and `end_equity`; `engine/tax.py`
    `load_rate`; `config/tax.example.yaml` with a placeholder;
    `scripts/loop_scorecard.py --tax`.
  - Tests use a made-up rate in a temporary file. No chunk
    writes a real rate, and no test or log prints one from
    `config/tax.yaml`.
  - Cases: a hand-computed after-tax return for a rule with a
    realised gain; a rule with a realised loss gets no credit;
    SPY held is the same before and after tax; no file, the
    example file as it ships, and a rate above 1 each give a
    null rate with a reason and no figures; without `--tax`
    the scorecard is byte for byte what it was.
  - `docs/specs/loop-log.md` (the forward fields and the
    `after_tax` section) and `docs/specs/sim-broker.md` (which
    rate is used where) are updated in the same pull request.
- [ ] **14.6** The forward table shows the after-tax line at
  the owner's rate · S · closes A3 · needs 14.5
  - waits on the owner: the tax rate in `config/tax.yaml`.
    The owner creates the file; no chunk writes the rate.
  - `.claude/skills/daily-loop/SKILL.md`: pass
    `--tax config/tax.yaml`; the log page and the dashboard
    show each rule and SPY held before and after tax and name
    the rate; with no rate the line is left out and the page
    says the rate is not set. The chat report never repeats
    the rate.
  - `tests/test_daily_loop_skill.py` covers the step.
  - Closed when one day's log page shows the line from the
    owner's file. The chunk does not push `paper-config`: the
    daily loop does, on its own run.
