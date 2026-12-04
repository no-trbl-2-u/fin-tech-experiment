# 15 — Published simple rules as baselines to beat

> The best-known simple strategies run as fixed candidates in
> the forward simulation, so any rule the loop picks is judged
> against them as well as against SPY.

## Why

Research (`research/pitch-sweep-2026-12-04/`, topics 22 to
28): the 200-day trend rule, volatility targeting, dual
momentum, Bitcoin trend and option selling each have published
support, and each is called a baseline, not an edge: results
are often gross of costs, in-sample, or weaker after
publication. Options wait on spec 05.

Checked 2026-12-04 (`engine/strategies.py`,
`engine/paper_rules.py`, `engine/backtest.py`,
`scripts/forward_sim.py`, `scripts/loop_scorecard.py`,
`.github/workflows/daily-sim.yml`, `config/limits.yaml`):

- Built: `BuyAndHold`, `TrendSMA` (month-end closes, 10
  months by default), `TrendSMAWeekly`, `TSMOM` (12-month
  time-series momentum), `VolTarget` (a wrapper: target 0.15,
  21 sessions, steps of 0.25, never above 1) and `Rotate`
  (hold another symbol when the rule says cash).
  `engine.backtest.run_multi` runs a rule over several
  symbols. Dual momentum is not built.
- No rule looks at a 200-day average of daily closes. The
  trend rules use month-end or week-end closes.
- The forward simulation scores one-symbol US equity rules
  only. `paper_rules.check` takes one ticker of capitals;
  `forward_sim._curve` calls `engine.backtest.run`. It has no
  path for a rule over several symbols or for crypto.
- The daily simulation on GitHub fetches SPY, the rule in
  use's symbol and the candidates' symbols, as US equities,
  from 2025-01-01. It refuses a symbol with anything but
  capitals, so `BTC/USD` cannot be fetched by it as written.
  That leaves about 480 sessions before the first forward
  day, enough for a 200-day or a 12-month signal.
- `scripts/loop_scorecard.py` (`load_forward`) reads every row
  of the forward file's `results` as a paper rule through
  `engine.loop_log.rule_key`. A baseline that is not a paper
  rule cannot sit in `results` without breaking it.
- `config/limits.yaml` caps a position at 25% of equity
  except for SPY, VOO, VTI, IVV, QQQ, IWM and IEF, and for
  BTC/USD and ETH/USD as crypto. A full-weight baseline in
  any other symbol is refused by the governor.
- Nothing marks a result "baseline", and the scorecard
  compares the rule in use with SPY and with the rule it
  replaced only.
- `config/candidates.yaml` already holds two rules close to
  the baselines (SPY held with a 15% volatility target; SPY
  weekly trend). They are the daily loop's and may change.

## Design

- **Fixed, never tuned.** Each baseline uses the parameters its
  source published. The daily loop may not change them, so
  they add no attempts.
- **A list in code.** `engine/baselines.py` holds `BASELINES`,
  a tuple of four fixed entries, each with an `id`, a label,
  its symbols, its asset class and its parameters, and
  `build(id)`, which returns the strategy. The list is not
  read from `config/candidates.yaml` or any other file the
  daily loop edits, so no edit there can change a baseline or
  drop one. `scripts/forward_sim.py` takes no flag that
  changes the list.
- **The four:**
  - `spy-trend`: SPY, the trend rule on month-end closes,
    `TrendSMA`, with the month count the source publishes
    (the code's note names Faber and 10 months, about 200
    trading days). No new class.
  - `spy-vol-target`: SPY held, scaled by `VolTarget`.
  - `dual-momentum`: among SPY, QQQ and IWM, hold the one with
    the highest return over the look-back the source
    publishes, if that return passes the source's test for
    being worth holding; otherwise hold IEF. A new class,
    `DualMomentum`, run by `run_multi`.
  - `btc-trend`: BTC/USD as crypto, held when the latest
    completed daily close is above the average of the last
    200 daily closes, else cash. A new class,
    `TrendSMADaily(symbol, days=200)`.
- **Where a source cannot be followed.** Leverage is not
  allowed and the symbols are the ones the limits exempt, so
  some published details cannot be used as written (a
  volatility target above full weight; a universe with
  foreign shares or Treasury bills). Each such departure is
  written beside the citation in `docs/specs/strategies.md`.
  The choice is made once, when built, and then pinned by a
  test.
- **In the forward file.** A new top-level `baselines` list,
  apart from `results`: for each baseline its `id`, `label`,
  `symbols`, `parameters`, `status`, and when it ran its
  `total_return`, `max_drawdown`, `fills`, `refusals` and
  `curve` on the benchmark curve's dates, with the same $2,000
  start, limits and costs as every candidate. `status` is
  `ran`, `no bars` when a symbol's file is not in
  `--bars-dir` or does not reach back far enough, or `not
  built` for an id whose strategy has not shipped yet. A baseline
  that cannot run never stops the candidates from being
  scored.
- **Labelled.** The forward table and scorecard mark them
  "baseline", and say whether the rule in use beats each. The
  scorecard gains a `baselines` section: for each baseline
  its label, its return over the forward days, the rule in
  use's return over the same days, and `ahead` (true, false,
  or null with the reason when the baseline has no bars, no
  rule is in use, or there are no forward days). An added
  section; `schema` stays 2.
- **Leverage and option selling are left out**: leverage is
  not allowed by the limits, and options wait on spec 05.

Decisions made upfront (do not ask):

- Each baseline's source and parameters are looked up and
  cited in `docs/specs/strategies.md` when built, not written
  from memory. The citation gives the author, the title, the
  link opened and the date it was read. A parameter with no
  source that could be opened is marked "no source opened;
  the figure is the plan's" and is not given a citation.
- Tests on the tuning window only; the holdout stays sealed.
  In practice: made-up bars, or files in `data/` cut at
  2024-12-02. Nothing loads 2024-12-03 to 2026-12-02.
- No chunk edits `config/candidates.yaml`,
  `config/paper_rules.yaml`, `config/limits.yaml`, a workflow
  or `.claude/settings.json`, or pushes `paper-config`,
  `paper-ledger` or `daily-sim`. The baselines reach the
  forward simulation through the list in code.
- The daily loop may still run, as its own rule, a rule with
  the same settings as a baseline. It is then a row in
  `results` like any other, and the baseline keeps its own
  row in `baselines`.
- A baseline is never the rule in use: `current` does not
  appear in `baselines`, and the luck panel is not about one.
- A beat of a baseline is worded like a beat of SPY: "ahead"
  or "behind" so far, and no beat is claimed while the
  scorecard claims none of SPY (`docs/specs/loop-log.md`).
- BTC/USD trades every day; its curve is kept on the
  benchmark's session dates only, as `engine/grid.py` does.
- Paper simulation only. No baseline sends an order to a
  broker, and none trades ANT.

## Contracts

- `engine/paper_rules.py` allowed values; a baseline is marked
  so the loop cannot select or edit it as its own rule:
  `paper_rules.check` refuses a `baseline` key (it refuses
  every unknown key today), in the rules file and in a
  candidate.
- The forward file's `results` rows stay paper rules, so
  `scripts/loop_scorecard.py` and `engine.loop_log.rule_key`
  read them as before. `baselines` is added beside them.
- `docs/specs/strategies.md` and `docs/specs/loop-log.md`,
  updated in the same pull request as the code.

## Acceptance

- **A1** Dual momentum exists as a strategy with tests and a
  cited source.
- **A2** The four baselines run in the forward simulation with
  published parameters, marked "baseline", and code refuses a
  change to them by the daily loop.
- **A3** The scorecard says whether the rule in use beats each
  baseline.

## Open questions

- The daily simulation on GitHub does not fetch IEF or IWM
  unless a candidate names them, and cannot fetch BTC/USD at
  all. So `dual-momentum` and `btc-trend` read `no bars` in
  the daily forward file until the fetch changes. Fetching
  IEF and IWM takes a candidate entry, which is the daily
  loop's to add. Fetching BTC/USD takes an edit to
  `.github/workflows/daily-sim.yml`, which no chunk may make.
  Default: nothing is changed by a chunk; the two baselines
  are proven on made-up bars and show `no bars`, in words, in
  the daily table until the owner changes the workflow.

## Chunks
Measure: 3 open · 0 closed · next A4

- [ ] **15.1** The two SPY baselines run in the forward
  simulation, marked "baseline", from a fixed list in code · M
  · partial A2 · needs —
  - Contract first: `engine/baselines.py` (`BASELINES`,
    `build`) and the forward file's `baselines` list, as in
    Design, written into `docs/specs/strategies.md` and
    `docs/specs/loop-log.md`. The list holds all four ids;
    `dual-momentum` and `btc-trend` answer `status: "not
    built"` until 15.3.
  - `spy-trend` and `spy-vol-target` are built from classes
    that exist. Their sources are opened and cited when built;
    each departure from the source is written beside it.
  - `scripts/forward_sim.py` scores them with the candidates'
    capital, limits and costs. `results`, `benchmark_curve`
    and every other existing field are byte for byte the same
    for the same inputs (a test).
  - Refusing a change: a test pins each baseline's parameters
    to the values in `docs/specs/strategies.md`; a rules file
    or a candidate with a `baseline` key is refused; the list
    is the same whatever `--candidates` and `--rules` hold,
    an empty candidates file included.
  - Tests on made-up bars only: no network, no broker call,
    no holdout bar. A baseline whose bars are missing or too
    short reads `no bars` and the run still exits 0.
- [ ] **15.2** Dual momentum exists as a strategy, with its
  source cited · M · closes A1 · needs —
  - `engine/strategies.py`: `DualMomentum`, with
    `target_weights(bars, ctx)` like every other rule. It
    reads completed month-end closes only (as `TrendSMA`
    does), so a signal never uses a bar that is still
    running. Weights are 0 or 1 and sum to at most 1.
  - The look-back, the test for holding the winner and how
    often it trades are the source's, opened and cited in
    `docs/specs/strategies.md` when built. The symbols are a
    constructor argument; the spec lists what the source used
    and what this repo can hold.
  - Tests in `tests/test_strategies.py` on made-up bars: picks
    the stronger symbol; goes to the out symbol when none
    passes; too little history is cash; a running month does
    not move the signal; ties and a missing symbol are handled
    and tested. One test runs it through
    `engine.backtest.run_multi` with the simulated broker.
  - Not added to `engine/paper_rules.py`: the daily loop
    cannot select it as its own rule.
- [ ] **15.3** Dual momentum and the Bitcoin trend rule run in
  the forward simulation as baselines · M · closes A2 · needs
  15.1, 15.2
  - `engine/strategies.py`: `TrendSMADaily(symbol, days=200)`,
    with tests. Its source is looked up; if none that can be
    opened publishes 200 days for Bitcoin, the spec says so in
    those words.
  - `scripts/forward_sim.py`: a several-symbol baseline runs
    through `run_multi`; `btc-trend` loads `BTC/USD` as crypto
    and its curve is cut to the benchmark's dates. The bars
    file name for a symbol with `/` is fixed here and written
    in `docs/specs/loop-log.md`.
  - `dual-momentum` uses SPY, QQQ and IWM with IEF as the out
    symbol, all exempt from the position cap in
    `config/limits.yaml`. A test runs it under the real limits
    file and shows no refusal for size.
  - Tests give all four baselines made-up bars and show each
    `ran`; with the crypto file or IEF missing, that baseline
    reads `no bars` and the others still run.
  - `.github/workflows/daily-sim.yml` and
    `config/candidates.yaml` are not edited. Queue the fetch
    gap (Open questions) as a `[needs-user-call]` row in
    `plan/AUDIT.md`.
- [ ] **15.4** The scorecard and the daily table say whether
  the rule in use is ahead of each baseline · M · closes A3 ·
  needs 15.1
  - `scripts/loop_scorecard.py`: the `baselines` section as in
    Design. Returns are ratios of curve points over the same
    days, never `total_return` copied across, and never a
    price level (`plan/bearings.md`).
  - A forward file with no `baselines` key (every file before
    15.1) gives an empty section and no error.
  - `ahead` is null, never false, when a baseline has no bars
    or is not built, when no rule or more than one is marked
    in use, and with no forward days. Under 20 forward days
    the section carries the scorecard's `too_few_days`.
  - `.claude/skills/daily-loop/SKILL.md`: the log page and the
    dashboard mark each baseline "baseline", show it beside
    the candidates, and say ahead, behind or not known for
    each. `tests/test_daily_loop_skill.py` covers it.
  - Tests in `tests/test_loop_scorecard.py` on made-up forward
    dicts. `docs/specs/loop-log.md` is updated in the same
    pull request.
