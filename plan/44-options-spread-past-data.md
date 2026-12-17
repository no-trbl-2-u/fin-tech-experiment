# 44 — A written spread rule is tested once on past daily bars, after the price model is checked on real spreads and the simulator learns two legs

> A costed replay of one written rule that opens debit or credit
> spreads on SPY, QQQ and IWM and holds them days to weeks, in
> two versions, on dates on or before 2024-12-02, on a virtual
> $2,000 pot with the options pot's limits, scored against SPY on
> the charter gate. Before the run, the price model is checked
> against real two-strike prices from 2024, and the simulator
> learns a two-leg order with a covered sold leg. Its attempts go
> on a list of their own. Built beside plan 43's paper stage
> (ADR-0069 item 9).

## Why

The owner chose to build the paper stage and a past-data test at
once (`docs/interview/round-19.md`; ADR-0069 item 9, Proposed).
The paper stage cannot show an edge: an AI cannot be scored on
dates it has seen, and a month of paper is a plumbing check
(`CHARTER.md` s5). A written rule on past data can be scored.

Why it needs a spec and not a run. Checked in the code and on
disk on 2026-12-17:

- **The simulator holds one bought option.** `engine/broker.py`
  refuses a sale of more than is held; `positions()`, `equity()`
  and `_settle_expired` skip any quantity below zero; there is no
  two-leg order and no cash held back for a credit spread.
- **Nothing runs options.** No strategy, runner or grid builds a
  `SimBroker` with options. Strategies return weights; a spread
  does not fit that shape.
- **The model has not been checked on a spread.** It uses one
  volatility for every strike (`config/options.yaml`, ADR-0042).
  A spread's price is the gap between two strikes' prices. The
  0025 check used one strike an expiry: calls missed by 6.65% out
  of sample.
- **No two-strike data is on disk.** `data/options/` holds one
  call and one put an expiry for SPY, Feb to Nov 2024, about 377
  contract-days. Alpaca has no option bars before Feb 2024, so
  every earlier price is the model's.
- **Per-leg fills would decide the result.** `fill_price` moves
  each leg 6.3% of its own price. On the SPY 717/722 call spread
  read 2026-12-17 (legs $14.00 and $11.22, net $2.78) that is
  $1.59 a share each way, 57% of the spread's value, where the
  quoted legs put the far side $0.125 from the net mid.
- **Strikes need unadjusted prices.** `data/verified/spy_daily.csv`
  is dividend-adjusted; the only raw SPY file starts 2023-10-02.

## Design

### Decisions made upfront (do not ask)

1. **Dates on or before 2024-12-02.** Every loader goes through
   `engine.holdout` and the tuning-bars loader. No chunk loads
   the holdout.
2. **Three ETFs only.** SPY, QQQ and IWM. Stocks need a raw
   history and a strike grid for each name; the paper stage
   trades them, this test does not (Open question 1).
3. **Raw underlying bars.** Daily bars for the three ETFs,
   2016-01-04 to 2024-12-02, fetched unadjusted into
   `data/options/raw/`, with a meta file. The older
   `data/options/spy_raw_daily.csv` (IEX, from 2023-10-02) stays
   as the 0025 check left it. None of the three split in
   that window (checked in 44.1 from Alpaca's corporate actions).
4. **The spread check comes first** (D?ost-check). Option bars
   for strike pairs are fetched for the 2024 expiries: for each
   ETF and monthly expiry, calls and puts at the money and 1, 2
   and 5 strikes either side. On every day both legs traded, the
   real spread value (the gap between the two closes) is set
   beside the model's. An experiment entry fixes the pass mark
   before the comparison: fitted on Feb to Jun, read on Jul to
   Nov, the median absolute gap of the spread value is at most
   the cost the test charges (item 6). On a miss the model
   changes before the run (ADR-0040): volatility becomes a
   straight line in moneyness, fitted on Feb to Jun only, and
   the check is read again. If it still misses, the run goes
   ahead labelled "model-priced, not evidence" and cannot pass.
5. **The simulator learns a spread** (plan 43's unit). One
   order, two legs, 1:1, at a net price, checked by
   `governor.check_spread` (43.3). The sold leg is a negative
   quantity that `positions()`, `equity()`, the settlement and
   the reconcile all count. A credit spread's width times 100 a
   contract is held back from cash. At expiry both legs settle
   at intrinsic value on the first session after it. A sold
   option with no covering leg is still refused.
6. **Costs** (D?ost-costs). A spread fills at the model's net
   mid, moved against the trader by both legs' half-widths. A
   leg's half-width is the larger of a dollar floor and a share
   of its price; both numbers come from 44.6's sample of live
   quotes on at least 3 market days and are fixed in the entry
   before the run. Fees: the four per-contract lines of
   `config/options.yaml` on each leg. The result is read at 1x
   and at 2x. `OPTION_MODEL` goes to 3 and
   `docs/specs/options-fill.md` says so. A single option's fill
   does not change.
7. **The rule** (D?ost-rule). On the last session of each week,
   for each ETF: up when the close is above its 50-day average,
   else down. Orders fill at the next session's open.
   - Version C (credit): up, sell a put near delta 0.30 and buy
     the put one width lower; down, the same with calls above.
   - Version D (debit): up, buy the call nearest the money and
     sell the call one width higher; down, the same with puts.
   - Expiry: the Friday nearest 30 days ahead, 21 to 42 days.
     Strikes on a $1 grid. Width: the widest whole dollar whose
     most possible loss for one contract fits the 5% room.
   - Exit: at half the most possible gain; at a loss of half the
     most possible loss; or 5 sessions before expiry.
   - One open spread an ETF. Contracts by plan 43's three rooms.
8. **Limits.** The options pot's: 5% a spread, 75% in open
   spreads, a 10% day stop, the 15% and 22% latches, passed in
   memory. `config/limits.yaml` is not edited.
9. **Attempts.** Two versions are two attempts, on the list
   `results/spreadtest/attempts.jsonl`, run id `O-0001`, apart
   from the daily registry and the intraday list. Cost and limit
   variants are not attempts.
10. **The gate.** The charter's three limbs against SPY through
    `engine.grid.verdict`, at 1x and 2x costs, and a Deflated
    Sharpe of at least 0.95 with N from this list.
11. **What could have been** (ADR-0069 item 12). The same run at
    other limit numbers (2.5, 5, 10% a spread; 50, 75, 90% in
    open spreads; 3, 6, 10% day stop), reported beside the
    result. It gates nothing.
12. **One run.** A guard file refuses a second real run, as
    plan 36's did. A change of rule is a new dated entry.

### Known biases (the entry repeats them)

- Before Feb 2024 every option price is the model's: no real
  chain, no real strikes, weekly expiries assumed on every
  Friday.
- One volatility for every strike prices far puts too cheaply
  and far calls too dearly, unless item 4's line is fitted.
- No dividends and no early exercise: a sold call can be
  assigned before a dividend in real trading.
- The cost comes from quotes read in 2026 on a feed whose quotes
  are indicative.

### Isolation

The run reads nothing of the paper pots and writes only under
`results/spreadtest/` and its entry. The daily trial registry
refuses its source. The paper stage reads nothing of this run.

### Owner steps (not chunks)

- Accept ADR-0069.
- Say go for the one run (44.11), as for plans 29 and 36.

### Later (not built by this spec)

- Stocks in the past-data test.
- More versions of the rule (each is an attempt).
- A paid option history.

## Contracts

- `data/options/raw/<etf>_daily.csv` and `meta.json`
  (`adjustment: raw`, `last_allowed_date: 2024-12-02`).
- `data/options/pairs/`: daily bars for each fetched contract,
  one meta file.
- `config/options.yaml`: a `spread` block (`leg_half_width_usd`,
  `leg_half_width_frac`, and the moneyness line's two numbers if
  item 4 adds it).
- `SimBroker.submit_spread(...)`; fill records with
  `net_side`, the net price, both legs and `OPTION_MODEL` 3.
- `engine/spreadtest/`: `rule.py`, `runner.py`, `score.py`,
  `attempts.py`; `scripts/spread_test_run.py`.
- `results/spreadtest/`: `attempts.jsonl`, the run's result, the
  limits table, the guard file.

## Acceptance

- **A1** Raw daily bars for SPY, QQQ and IWM, 2016-01-04 to
  2024-12-02, are in `data/options/raw/` with a meta file; the fetch
  never asks past 2024-12-02 and stops on a later bar; the
  loader refuses a mix of raw and adjusted bars; no split in the
  window, recorded with its source.
- **A2** Option bars for the strike pairs of Design item 4 are
  on disk with a meta file that counts, for each pair, the days
  both legs traded; the same date rules as A1.
- **A3** The spread check: its entry is written before the
  comparison with the pass mark; the result is recorded by ETF,
  right and width, fit months apart from check months; on a miss
  the moneyness line is fitted on the fit months only,
  `OPTION_MODEL` rises, and the check is read again.
- **A4** The simulator fills a two-leg spread as one order at a
  net price through `check_spread`, holds the sold leg as a
  negative quantity, holds back a credit's cash, and still
  refuses a sold option with no covering leg; a single option
  and a share order behave as before on their pinned cases.
- **A5** Both legs settle at expiry; equity, positions and the
  reconcile count a sold leg; a replay of a debit and a credit
  spread to expiry matches hand-worked numbers to the cent.
- **A6** The cost sample: both legs' quoted widths for the
  rule's strike picks on the three ETFs, read on at least 3
  market days and recorded with times and source; the two cost
  numbers come from it and are written into
  `config/options.yaml` before the entry.
- **A7** The net-price fill and the fees do what Design item 6
  says; `OPTION_MODEL` is 3; `docs/specs/options-fill.md` and
  `docs/specs/sim-broker.md` say what is modelled and what is
  not.
- **A8** The test's experiment entry exists before the run: the
  rule, the two versions, the window, the costs, the sizing, the
  gate, the attempt list and the known biases.
- **A9** The rule picks the expiry, strikes and width as the
  entry says and gives the same picks twice on the same bars;
  the exits fire on the day they should on hand-built cases.
- **A10** The runner replays the rule over the window into a
  daily equity curve; the scorer gives the charter verdict at 1x
  and 2x and the Deflated Sharpe; each version is written to the
  attempt list once; the limits table is produced and gates
  nothing.
- **A11** One run, recorded in the entry's Result and the
  experiments index; a guard file refuses a second; tests prove
  the run reads no paper pot, writes only its own folder and
  loads no bar after 2024-12-02.

## Open questions

Each is the owner's; the default is what the build takes.

1. **Stocks.** Default: the three ETFs only.
2. **The rule.** Default: the two versions of Design item 7. A
   version added before the run is one more attempt.
3. **A miss on the spread check.** Default: Design item 4, the
   moneyness line, then a labelled run.
4. **The limit numbers in the table.** Default: Design item 11.

## Conflicts and ordering

- 44.4 needs 43.3 (`check_spread`).
- 44.6 needs 43.6 (the quote reader).
- 44.4, 44.5 and 44.7 change `engine/broker.py` and
  `engine/options.py`, which plan 24's open chunks touch; a
  single option's behaviour is pinned by the existing tests.
- 44.11 is the one run and waits for the owner's go.

## Chunks
Measure: 11 open · 0 closed · next A12
Rough total: about 3 days of building (confidence 30).

- [ ] **44.1** Raw daily bars for SPY, QQQ and IWM to 2024-12-02 · S · closes A1 · needs —
  - A fetch script beside `scripts/fetch_option_bars.py`,
    `data/options/raw/*_daily.csv`, the meta file, tests.
- [ ] **44.2** Option bars for strike pairs of the 2024 expiries · M · closes A2 · needs 44.1
  - `scripts/fetch_option_bars.py` (a pairs mode),
    `data/options/pairs/`, tests.
- [ ] **44.3** The price model is checked on real spreads, and changed if it misses · M · closes A3 · needs 44.2, 44.6
  - A numbered entry in `docs/experiments/` written first; the
    result file in `results/`; `engine/options.py` and
    `config/options.yaml` only on a miss.
- [ ] **44.4** The simulator fills a spread as one order with a covered sold leg and held-back cash · M · closes A4 · needs 43.3
  - `engine/broker.py` (`submit_spread`), tests.
- [ ] **44.5** Both legs settle at expiry, and equity, positions and the reconcile count a sold leg · M · closes A5 · needs 44.4
  - `engine/broker.py`, `engine/reconcile.py`, tests with
    hand-worked numbers.
- [ ] **44.6** The cost sample from live two-leg quotes on three market days · S · closes A6 · needs 43.6
  - New `scripts/spread_cost_sample.py`; readings under
    `results/spreadtest/cost-sample/`; the two numbers in
    `config/options.yaml`.
- [ ] **44.7** The net-price fill, the fees and model version 3 · M · closes A7 · needs 44.5, 44.6
  - `engine/options.py`, `engine/broker.py`,
    `docs/specs/options-fill.md`, `docs/specs/sim-broker.md`,
    tests.
- [ ] **44.8** The test's experiment entry fixes the rule, versions, window, costs, sizing and gate · S · closes A8 · needs 44.3, 44.7
  - New `docs/experiments/options-spread-test-<date written>.md`
    (id O-0001), a row in the index, a test.
- [ ] **44.9** The rule: trend, expiry, strikes, width and exits · M · closes A9 · needs 44.8
  - New `engine/spreadtest/rule.py`, tests.
- [ ] **44.10** The runner, the scorer, the attempt list and the limits table · M · closes A10 · needs 44.9
  - New `engine/spreadtest/runner.py`, `score.py`, `attempts.py`,
    `scripts/spread_test_run.py`, tests.
- [ ] **44.11** The one run, its guard and its isolation tests · M · closes A11 · needs 44.10
  - The entry's Result; `results/spreadtest/`; the index row;
    `tests/test_spread_test_isolation.py`. Waits for the owner's
    go.
