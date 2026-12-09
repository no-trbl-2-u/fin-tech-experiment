# 23 — Idle cash sits in a T-bill fund, in the simulation and in paper

> Cash a rule is not using buys BIL, a T-bill fund, in the paper
> account, and earns BIL's return in the forward simulation. Every
> number says which cash basis it is on. Nothing here is built
> until the owner accepts ADR-0043.

## Why

The owner chose "T-bill fund in both": idle cash buys a T-bill
fund (BIL) in the paper account and earns the T-bill rate in the
simulation (owner, question dialog, round 6, 2026-12-08). That
choice is being written as ADR-0043, status PROPOSED, on branch
`interview/round-6`. It is not Accepted. **Every chunk of this
spec waits for the owner to accept it** (the Held lane carries
that; see Open questions). If the accepted text differs from this
spec, the ADR wins and the chunks are re-cut. Checked on
2026-12-08:

- **Idle cash earns nothing and it costs real return.** On the
  tuning window the rule in force (QQQ hold + 15% vol target)
  returns 2.212; with cash at the 1-month T-bill rate 2.370, a
  difference of 0.157 (rounding aside), about 14.0% to 14.6% a year
  (`docs/experiments/analysis-loop-tightening-2026-12-08.md`,
  suggestion 2). On 1926-2015 it moved SPY weekly 26 from 9.52% to
  10.71% a year, fail to pass the gate (experiment 0021, the rerun
  of 0015's rule). Even so the rule in force stays 0.087 short of
  SPY on return.
- **The simulator already has the option, off by default.** Grid
  spec key `cash_rate: <path>` (`engine/grid.py:184-186`, loaded at
  `:306-310`, passed to the broker at `:342`) credits cash held
  overnight at that day's rate (`engine/broker.py:207,244-246,357-361`,
  plan 18 chunk 18.11). A result then carries `cash_interest`
  (`engine/grid.py:399`) and `meta.cash_rate` (`:432`); a result
  without the key has neither (`docs/specs/grid.md:38-39`).
- **The rate file cannot cover the forward days.**
  `engine.data.load_rate_csv` returns no date after 2024-12-02 and
  refuses `data/forward/` and the sealed file
  (`engine/data.py:176-201`); `data/long/rf_daily.meta.json` shows
  its fetch ends 2026-09-30 and that 457 rows after 2024-12-02 were
  moved to `data/sealed/holdout.csv`. The forward simulation starts
  2026-12-03. So for forward days the rate file is not an option.
- **The forward simulation has no cash option at all.** `_run`
  builds `SimBroker(CAPITAL, limits, costs, led)` with no
  `cash_rate` (`scripts/forward_sim.py:128`). It can run several
  symbols: `_run` takes a `runner` and a `{symbol: bars}` dict,
  and baselines already use `run_multi` (`:119-129,220`).
- **The paper bot holds one symbol.**
  `paper_rules.check` accepts one US ticker (`engine/paper_rules.py:75`);
  `scripts/daily_paper_run.py` loads bars for `a.symbol` only
  (`:90,95`) and prices only that symbol (`:143`); and
  `weights_to_orders` raises "no price for X" for any symbol in the
  targets or the held positions that has no price
  (`engine/strategies.py:305-309`), so a BIL position today would
  stop the run.
- **A two-symbol strategy already exists.** `Rotate(inner, alt)`
  returns `{symbol: w, alt: 1 - w}` (`engine/strategies.py:280`),
  and the grid runs it through `run_multi` with `out`
  (`engine/grid.py:350-353`). Wrapping a rule in `Rotate(rule, "BIL")`
  is the idle-cash-in-BIL rule, in the simulation and in paper.
- **BIL can be held at Alpaca.** An asset lookup by the session
  that wrote this spec on 2026-12-08 found BIL active, tradable
  and fractionable (confidence 95; not repeated here). BIL is not in
  `config/limits.yaml` `index_etf_symbols` (line 21), so the 25%
  position cap (`max_position_pct`, ADR-0017) would refuse a large
  BIL buy; ADR-0029 is the precedent for the exemptions.
- **Spec 20 names the same missing piece.** Its "Later" section
  says `paper_rules` and `daily_paper_run` are single-symbol and
  one class, and that `weights_to_orders` raises on a held symbol
  with no price (`plan/20-crypto-forward-sim.md`, "Later (not built
  by this spec)").

Learning metric this improves: the gap between the simulator's
return and what the paper account earns on the same rule, and the
return of the rule in force.

## Design

### Decisions made upfront (do not ask)

1. **Both places, in stages** (owner, question dialog, round 6,
   2026-12-08). Stage 1 is the simulation, stage 2 is paper.
   Stage 1 can stand alone (it changes numbers, not orders).
2. **All build chunks wait for ADR-0043 to be Accepted.** The
   spec is on the Held lane (`plan/README.md`) until then. A
   chunk that touches no running behaviour still waits: the
   labelling and the paper wiring are one decision.
3. **The forward simulation uses real BIL bars, not the rate
   file.** Why: (a) the rate file cannot reach the forward days
   (Why, above); (b) paper will hold BIL, so real bars carry what
   paper gets: BIL's own price path, its dividends when the bars
   are dividend-adjusted, and the spread the sim charges on the
   BIL fill; (c) the shadow baseline and every candidate go
   through the same code as before. For **history** (backtests and
   grids) the existing `cash_rate` file stays: BIL begins in 2007,
   the Nasdaq-100 window starts in 1986, and the rate file runs from
   1926.
4. **Stored results do not move, and the basis is always named.**
   Cash-on is an explicit switch per run or per spec: the grid's
   `cash_rate` key (as today) and, new, a forward-simulation flag
   `--cash-symbol BIL`, default off. With it off, every forward
   file and grid result is byte-identical to before. With it on, a
   forward file gets a top-level `cash_basis` (`"bil"`; absent when
   off) and the scorecard prints the basis beside each return.
5. **One basis per forward run, for every entry.** The switch
   covers every entry: every candidate, the
   shadow baseline (QQQ hold + 15% vol target holds idle cash too)
   and generated rules. A run is never half on. The benchmark
   (SPY held) holds no cash and is the same on both bases.
   Because the forward file is rebuilt from 2026-12-03 each day,
   switching the basis re-bases the whole file at once; the
   daily-loop skill gets one line saying numbers logged before the
   switch date are on basis none and are not comparable
   (`.claude/skills/daily-loop/SKILL.md`).
6. **The switch is not part of a rule.** It is a run flag, not a
   key in `paper_rules.yaml`: a new rule key would change
   `loop_log.rule_key` and so count the same rule as a new rule
   in the trial registry (ADR-0036 N). The same rules on the cash
   basis are the same rules.
7. **Missing BIL bars fall back whole.** If BIL has no bar for any
   forward date, the run falls back to basis none for every entry
   and records the reason. It never scores some entries on cash and
   some off.
8. **Build the multi-symbol paper run once, for this spec and
   spec 20's stage 3.** Spec 20 lists the same single-symbol limits
   for crypto. This spec builds the part both need: a paper run that
   takes a list of symbols, loads bars for each, prices each, and
   sends the orders of every leg. It covers one asset class (BIL
   and QQQ are both `us_equity`). Spec 20's stage 3 later adds a
   class per symbol on top; it does not rebuild the list. Spec 20 is
   not edited here (open question).

### Stage 1: the simulation

- **History.** No new option: `cash_rate` already exists. A
  cross-check (chunk 23.4) runs the rule in force on 2016-01-04 to
  2024-12-02 twice, once with `cash_rate` and once with the idle
  share rotated into BIL bars (`out: BIL`, as the grid already
  allows), and reports the difference. It supports decision 3. It
  is an analysis of a registered rule, not a new rule (open
  question on whether it counts as an attempt).
- **Forward.** `scripts/forward_sim.py` runs each rule as
  `Rotate(rule, "BIL")` through `run_multi` with `{symbol, BIL}`
  feeds when the flag is on; a rule at 100% holds no BIL. BIL's
  bars come from the same fetch as the others; the scorecard's
  adjustment check (`scripts/forward_sim.py:304-306`) requires
  BIL's bars to be fetched with the same adjustment as the
  benchmark's, and dividends then count (`adjustment: all`, the
  default of `scripts/fetch_bars.py`).
- **Costs.** BIL pays the file's one spread and slippage
  (`config/costs.yaml`: 0.5 bps half-spread, measured on SPY only,
  1.0 bps slippage assumed). BIL's own spread is unmeasured. The
  60-session check (A9) is what measures it.

### Stage 2: paper

- **Holding.** The paper run is given `--cash-symbol BIL` (default
  off, behaviour unchanged when absent). It builds the rule as now,
  wraps it in `Rotate(rule, "BIL")`, loads bars for both symbols
  and prices both. The sleeve is still the virtual $2,000
  (`scripts/daily_paper_run.py:48`, ADR-0024), so the BIL leg is
  at most the unused part of it.
- **A missing BIL price drops the BIL leg only**, with the reason
  logged, and the rule's own leg still goes out; today's behaviour
  for a missing price (a raised error) would stop both.
- **Limits.** Adding BIL to `index_etf_symbols` in
  `config/limits.yaml` is an owner step (limits are the owner's).
  Without it the 25% cap refuses BIL above 25% of equity. The
  per-day order limit (`max_orders_per_day: 50`) has room: a weekly
  resize adds one BIL order beside each QQQ order.
- **Reconcile and sim-gap.** Both already work per symbol:
  `engine/reconcile.py:48,60-64` keys positions by symbol and
  `engine/sim_gap.py:55-82,164` keys the forward file's `opens` by
  symbol. What is missing is proof with two symbols and BIL's
  `opens` in the forward file (it is there once BIL is loaded,
  `scripts/forward_sim.py:332-335`). `engine/reconcile.py` has no
  caller today (the analysis, "Trade" row); that is not changed
  here.
- **Kill line**, from the analysis: after 60 sessions, if the paper
  cash sleeve earned less than zero after spread, or the extra
  orders caused refusals, the spec is killed and the paper cash
  stays idle. A9 builds the check that reads it.

### Owner steps (not chunks)

- Accept ADR-0043 (everything waits for this).
- Add BIL to `index_etf_symbols` in `config/limits.yaml`.
- Merge the workflow edits the chunks propose (`daily-sim.yml`
  fetches BIL's bars, `paper-run.yml` passes `--cash-symbol BIL`);
  `.github/workflows/` is fenced (agents.md rule 7).
- Provide the Alpaca data credentials or run the fetch of BIL's
  history if the building session has none (chunk 23.1).

## Contracts

- A forward file's existing keys keep their meaning. `cash_basis`
  is a new top-level key present only when the switch is on;
  `load_forward` and the scorecard ignore what they do not know and
  a test loads an old file.
- A grid result's keys do not change: `cash_interest` and
  `meta.cash_rate` stay the only marks of a cash-on grid.
- `Rotate(rule, "BIL")` keeps `loop_log.rule_key` of the wrapped
  rule: the flag never enters a rule's identity.

## Acceptance

- **A1** BIL daily bars, fetched with dividends counted
  (`--adjustment all`), are in `data/verified/` with a meta file
  that records the adjustment, tuning window only (to 2024-12-02,
  ADR-0039). A check reports BIL's compounded return over 2016-01-04
  to 2024-12-02 against the rate file's over the same dates, as a
  number in points a year; the default tolerance is 0.30 points
  a year (BIL's fee is about 0.14% and it holds 1 to 3 month bills).
- **A2** With the switch off, results do not move: a test shows a
  forward file built from a made-up bars folder is byte-identical to
  the file the unchanged code builds, and a grid without
  `cash_rate` gives the same rows as before.
- **A3** With `--cash-symbol BIL`, the forward simulation holds a
  rule's idle share in BIL: on made-up bars where the rule holds 0
  and BIL rises 1%, the curve rises 1% less spread; a rule at 100%
  holds no BIL; the shadow and every candidate use the same path;
  the file has `cash_basis: "bil"`.
- **A4** A forward run never mixes bases: with BIL missing a
  forward date, every entry is scored on basis none, `cash_basis`
  is absent, and the file says why, shown by a test.
- **A5** The scorecard accepts BIL's series (same adjustment as the
  benchmark's) and prints the cash basis beside each return; it
  fails closed on a series of another adjustment as it does for any
  series. The daily-loop skill says numbers before the switch date
  are on basis none.
- **A6** An analysis file reports the 2016-2024 cross-check of the
  rate file against BIL bars for the rule in force: both returns,
  the difference in points a year, and whether it is inside A1's
  tolerance.
- **A7** `daily_paper_run.py --cash-symbol BIL` holds the idle share
  in BIL: orders for both legs with prices for both; absent flag,
  the orders are exactly as before; a missing BIL price drops only
  the BIL leg with a logged reason; the sells go before the buys.
  Tests with fakes cover each. The change is a list of symbols of
  one asset class, so spec 20's stage 3 can add a class per symbol
  without rebuilding it.
- **A8** `sim_gap` and `reconcile` give the right answers on a
  made-up ledger with a QQQ fill and a BIL fill, and the forward
  file's `opens` carries BIL when BIL is loaded.
- **A9** A script reads the paper ledger and the forward file and
  reports, for the sessions it has, the BIL sleeve's return after
  spread (dividends included from the account's activity), the count
  of refused and failed orders on each leg, and one of: "too early
  (under 60 sessions)", "kill", or "not killed". A test covers each
  of the three on made-up ledgers.

## Open questions

Each is the owner's unless marked.

- ADR-0043 acceptance. Everything here waits for it. The spec says
  what the proposed text says today (BIL in paper, the T-bill rate
  in simulation); the accepted text wins.
- BIL on the position-cap exemption list in `config/limits.yaml`
  (ADR-0029 is the precedent). An owner step.
- Do cash-on reruns of registered rules count as attempts? The
  2026-12-08 analysis asked this (its question 4). Asked as spec
  33's question 1 (the plot gives no favourite). Until it is
  answered, 23.4's cross-check (A6) is an analysis file outside
  the registry and adds no attempt, which is option (a) there, and
  cash-on numbers are labelled, not registered as new rules. If
  33.5 has run, 23.4 cites its row.
- Engineering: the tolerance of 0.30 points a year in A1 is a
  default. A bigger gap would say BIL and the rate file differ more
  than fees explain.
- Engineering: `--cash-symbol` is a run flag, not a rule key
  (decision 6). A rule key would be simpler to read in the rules
  file and would make every cash-on rule a new trial.
- Engineering: dividends. BIL pays monthly. In paper they arrive as
  cash in the account, not as price; in the forward simulation they
  arrive through adjusted bars. This is not verified against the
  account's activity feed yet. A9 uses the activity feed so paper's
  number includes them; if the two differ, the sim's cash line is
  reported as off by that much.
- Engineering: a live individual account may be a cash account, and
  selling BIL to buy QQQ on the same day can use unsettled funds.
  Paper is margin and is not affected. The live venue and account
  type are not decided (ADR-0004), so nothing here depends on it.
- Engineering: BIL's spread is not measured; the sim charges the
  SPY-measured 0.5 bps half-spread. Default: use it and let A9
  measure.
- Should `plan/20-crypto-forward-sim.md`'s "Later" section point
  here for the shared multi-symbol paper run? Default: no edit to
  spec 20 under this spec; the owner or the next plot adds the
  pointer.

## Chunks
Measure: 9 open · 0 closed · next A10

Every chunk waits for ADR-0043 to be Accepted by the owner. The
whole spec is on the Held lane in `plan/README.md`; the `needs`
fields name chunks only.

- [ ] **23.1** BIL's daily bars in `data/verified`, with the check against the rate file · S · closes A1 · needs —
  - `scripts/fetch_bars.py` for BIL, `--adjustment all`; its meta;
    the clamp at 2024-12-02; the check as a small script and a test
    on made-up files. If the session has no data credentials the
    owner runs the fetch.
- [ ] **23.2** The forward simulation holds idle cash in BIL behind a flag, one basis for the whole file · L · closes A2, A3, A4 · needs 23.1
  - `scripts/forward_sim.py`: `--cash-symbol`, `Rotate` through
    `run_multi`, `cash_basis`, the fall-back, shadow and generated
    rules on the same path; `docs/specs/loop-log.md` for the new
    key.
- [ ] **23.3** The scorecard shows the cash basis and the daily-loop skill says what it means · M · closes A5 · needs 23.2
  - `scripts/loop_scorecard.py`, the series description of BIL,
    one line in `.claude/skills/daily-loop/SKILL.md` and its test;
    `daily-sim.yml` fetches BIL (owner merges).
- [ ] **23.4** The history cross-check: rate file against BIL bars on the rule in force · M · closes A6 · needs 23.1
  - Two grid specs in `docs/checkins/` (`cash_rate` on; `out: BIL`),
    run on the tuning window; the analysis file. States that no
    attempt is added, unless the owner says otherwise.
- [ ] **23.5** The paper run takes a list of symbols of one class and holds the idle share in BIL behind a flag · M · closes A7 · needs —
  - `scripts/daily_paper_run.py`, `weights_to_orders` call with a
    price per symbol, the BIL-leg-only drop, tests with fakes;
    `paper-run.yml` passes the flag (owner merges). The list is the
    part spec 20's stage 3 reuses.
- [ ] **23.6** Sim-gap and reconcile are proved with two symbols · S · closes A8 · needs 23.5
  - Tests on a made-up ledger; `opens` with BIL.
- [ ] **23.7** The 60-session check on the paper cash sleeve · M · closes A9 · needs 23.6
  - A script and tests for "too early", "kill" and "not killed";
    the owner or the daily loop reads it after 60 sessions.
