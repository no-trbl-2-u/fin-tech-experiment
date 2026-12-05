# Spec: control strategies and order runner

Code: `engine/strategies.py`. Status: draft. These are the two controls (ROADMAP build order step 5), not a chosen strategy.

## What it does

- A strategy has `target_weights(bars, ctx) -> {symbol: weight}`. `bars` is what the clock gate showed. `ctx.is_month_end` says the latest visible bar is the last session of its month (calendar knowledge from the runner).
- `BuyAndHold(symbol)`: weight 1.0.
- `TrendSMA(symbol, months=10)` (Faber rule): at a month-end close, hold (1.0) if the close is strictly above the average of the last `months` month-end closes (itself included), else cash (0.0). Fewer than `months` completed month-ends means cash. The signal is read from the last completed month-end, so it changes only at month-ends and the trade happens at the next session's open. A month still running does not count. Month-end = the last bar of the calendar month in the data (a missing final session uses the last available bar).
- `weights_to_orders` turns weights into orders (sells first), sized from last close x (1 + buffer), buffer 0.005 plus, in the backtest, the broker's modelled costs (`SimBroker.sizing_buffer`), so a small gap up or the costs do not overspend cash. Default is FRACTIONAL (ADR-0023 D12): qty rounded down to 6 decimals; an order under $1 notional is skipped and reported (`on_skip`, logger warning, and a ledger `note` "order skipped" in the backtest); target 0 sells the exact held qty (unless under $1). `fractional=False` gives the old whole-share sizing. `asset_class` is stamped on each order (crypto is always fractional). Weights must be in [0, 1] and sum to at most 1: no shorts, no leverage.
- The backtest trades only when the target weights change, not to rebalance drift.

## Dual momentum (`DualMomentum`), a published baseline

Plan 15, chunk 15.2. A fixed baseline to beat, not a chosen strategy. It is not in `engine/paper_rules.py` or `config/candidates.yaml`: the daily loop cannot select or tune it. Nothing runs it yet; plan 15.3 wires it into the forward simulation. It has not been run on real bars.

`DualMomentum(risky, out, months=12)`, run by `engine.backtest.run_multi`. The baseline will use `risky=("SPY", "QQQ", "IWM")`, `out="IEF"` (the plan's symbols).

### The rules as built

1. **When.** The signal is read from the last completed month-end, as `TrendSMA` does. It changes only at a month-end and the trade happens at the next session's open. A month still running does not count.
2. **Look-back.** Each risky symbol's return is its month-end close divided by its month-end close `months` calendar months earlier, minus 1. `months` is 12 by default. No month is skipped. Closes are the adjusted closes the data layer gives, so dividends count.
3. **Relative momentum.** The risky symbol with the highest return is the winner. On an exact tie the symbol listed first in `risky` wins.
4. **Absolute momentum.** The winner is held (weight 1.0) only if its return is strictly above zero. A return of exactly zero does not pass.
5. **When it does not pass.** The `out` symbol is held (weight 1.0). The out symbol's own return plays no part.
6. **Missing data is cash.** Every weight is 0.0 unless each risky symbol has a close in the latest completed month and in the month `months` earlier, and the out symbol has a bar in the latest completed month. So with too little history the answer is cash, and a symbol with no bars never leaves the rule ranking the rest. A gap between the two ends of the look-back does not matter. (`run_multi` itself stops with `DataError` when a symbol has no bar on a session.)
7. **Shape.** Every symbol is always in the answer, in the order `risky` then `out`. Weights are 0.0 or 1.0 and sum to at most 1. The orders go through `weights_to_orders`, the broker and the governor like any other rule's.

### Sources opened

All read 2026-12-04. The method is Gary Antonacci's: the paper "Risk Premia Harvesting Through Dual Momentum" (first circulated 2012) and the book "Dual Momentum Investing" (2014), whose "Global Equities Momentum" model is the one usually meant. **Neither the paper, the book nor the author's site could be opened** (the paper's SSRN page, a mirror of its PDF and optimalmomentum.com all refused the fetch). What follows rests on three summaries by other writers.

| Source | What it confirmed |
|---|---|
| Steve LeCompte, "Melding Momentum, Diversification and Absolute Return", CXO Advisory, 2012-04-23, a summary of the paper. https://www.cxoadvisory.com/momentum-investing/melding-momentum-diversification-and-absolute-return/ | Look-back of 12 months on total returns, no skip month, looked at again every month. A pair's winner that has not beaten Treasury bills over the 12 months is replaced by Treasury bills. |
| Steve LeCompte, "A Few Notes on Dual Momentum Investing", CXO Advisory, 2014-10-14, notes on the book. https://www.cxoadvisory.com/momentum-investing/a-few-notes-on-dual-momentum-investing | Relative momentum between the S&P 500 and ACWI ex-U.S.; absolute momentum is the same comparison against Treasury bills, used as a trend filter; monthly; bonds "such as the Barclays U.S. Aggregate Bond Index" when it fails. |
| Ben Carlson, "My Thoughts on Gary Antonacci's Dual Momentum", A Wealth of Common Sense, 2015-07-08. https://awealthofcommonsense.com/my-thoughts-on-gary-antonaccis-dual-momentum/ | 12-month returns of U.S. stocks, international stocks and Treasury bills; the better stock index is held if it also beat bills; a bond fund when bills beat stocks; checked once a month. |

Each parameter, and where it comes from:

| Parameter | Value here | Source |
|---|---|---|
| Look-back | 12 months, no skip month | LeCompte 2012; Carlson 2015 |
| How often | Monthly | All three |
| Relative momentum | Highest look-back return among the risky symbols | LeCompte 2014; Carlson 2015 (two risky assets there, three here) |
| Absolute momentum test | Winner's return strictly above zero | Departure 2 below. The published test is against Treasury bills (all three). |
| Held when the test fails | The out symbol | LeCompte 2014; Carlson 2015 (aggregate bonds there, IEF here) |
| Risky symbols SPY, QQQ, IWM; out symbol IEF | Constructor arguments | No source opened; the figure is the plan's (`plan/15-baselines.md`). |
| Tie goes to the symbol listed first; exactly zero does not pass; missing data is cash | As rules 3, 4 and 6 | No source opened; the choice is this build's. |

### Where this departs from the published method

1. **The symbols.** Published: U.S. stocks (S&P 500), stocks outside the U.S. (ACWI ex-U.S.) and aggregate U.S. bonds. Here: SPY, QQQ and IWM, with IEF when out. Why: the plan fixes these, because they are the symbols `config/limits.yaml` exempts from the position cap, and `data/verified/` holds no foreign-share or aggregate-bond fund. All three risky symbols are U.S. stock indexes that move together, so the relative step chooses among large companies, technology-heavy large companies and small companies, not between the U.S. and the rest of the world. IEF is 7 to 10 year Treasuries only, with no corporate or mortgage bonds.
2. **Zero in place of the Treasury-bill return.** Published: the winner must beat the 12-month return of Treasury bills. Here: it must be above zero. Why: a rule here sees only the bars the clock gate shows it, and no bill series reaches it that way. The repo has no bill fund's bars. It does hold a one-month bill rate, `data/long/rf_daily.csv`, but that file is not in bar format, does not go through the clock gate, ended at 2026-09-30 when fetched on 2026-12-04 (it is published late, so the newest months a forward run needs are not there), and is not among the files the daily simulation fetches. Feeding it in would take a second data path with its own clock rule; that is a change for the owner to ask for, not this chunk's. Effect: when bill rates are above zero, this version stays in stocks in some months the published rule would leave (a winner that gained less than bills). Comparing against the out symbol's return instead was not chosen: bills are not a bond fund, and no source opened uses the bond fund as the bar.
3. **Three risky symbols, the test on the winner.** The published model has two stock indexes. The summaries opened describe the test as the winner against bills; whether the book applies it to the S&P 500 first could not be checked, since the book was not opened. Here the winner of the three is tested.
4. **Month-end closes of adjusted prices from daily bars**, and the trade at the next session's open. The sources use monthly total-return index data and do not say when the trade is made. A month whose true last session is missing from the data uses its last available bar.
5. **Costs and limits.** Orders are sized, charged and checked like any rule's here. The published results are on index data.

### Tests (`tests/test_strategies.py`, `tests/test_backtest.py`, made-up bars only)

- Picks the strongest by return, not by price level; default look-back 12.
- Goes to the out symbol when the winner is below zero, and at exactly zero; the out symbol's return plays no part.
- A tie goes to the symbol listed first.
- Too little history is cash. A missing symbol (risky or out), or a missing month at either end of the look-back, is cash; a gap in the middle is not.
- A running month does not move the signal; mid-month closes are not read; the look-back counts calendar months across a year-end.
- Weights are 0 or 1, sum to at most 1, and do not depend on bar order; bad arguments are refused.
- Through `run_multi` with the simulated broker: buys at the next open after the fourth month-end, switches to the out symbol, signals only at month-ends; the governor refuses its orders as it would any rule's; bars after a decision cannot change it; two runs give the same result; a missing bar for one symbol stops the run.
- `engine/paper_rules.py` does not name it.

## How a type is added

The paper rules (`engine/paper_rules.py`) name a strategy type by a word in `strategy:`. Every type is one entry in one table there, `TABLE`: the name, a builder (rules to a strategy object), a label (the words after the symbol, for example `trend 10m`) and the keys of its own that it reads (`months`, `weeks`). `STRATEGIES`, `check`, `build` and `label` all read that table, so a type cannot be allowed in one place and missing in another. A name that is not in the table is a `RulesError` in `check`, `build` and `label`; it never trades as some other type.

The four entries today: `buyhold` (`BuyAndHold`, label `hold`, no keys), `trend` (`TrendSMA`, `months`, default 10), `tsmom` (`TSMOM`, `months`, default 12), `trend_weekly` (`TrendSMAWeekly`, `weeks`, default 40). `vol_target` is not a type: it wraps any of them (`VolTarget`).

A new type arrives as a promoted idea with its own spec (`plan/`), never straight from the daily loop. Its build chunk does four things:

1. **The table entry.** One `StrategyType(build, label, keys)` line in `TABLE`. The label must read every key the builder reads, each with the same default, because `engine.loop_log.rule_key` matches rules by the label: two rules that trade differently must not share one. A key that is not yet in `KEYS` also needs its range check in `check`.
2. **The test.** `tests/test_strategy_table.py` runs over every name in the table with no edit: `check` accepts it, `build` returns a strategy, `label` and `rule_key` give a string, and `scripts/forward_sim.simulate` scores it on made-up bars through `SimBroker`, so the governor checks its orders as it does any rule's. The type's own behaviour (when it holds, when it is in cash) gets tests of its own beside the strategy class.
3. **The spec entry.** The strategy under "What it does" above, and its table entry in the list in this section.
4. **The count.** A rule of a type never used before is a new rule tried: the daily loop counts it in `--new-rules-tried` (`.claude/skills/daily-loop/SKILL.md`, step 7), and the luck panel shows the total (`docs/specs/loop-log.md`).

Not changed by a table entry: `engine/grid.py` keeps its own list of types, and `config/limits.yaml`, the governor and the holdout are out of a type's reach.

## Not covered

Signal-day trading, any tuning (every parameter change is a new experiment entry, ADR-0011).

## Tests that prove it (`tests/test_strategies.py`, `tests/test_backtest.py`)

- Trend: hold above SMA, cash below, cash at equality, cash until enough month-ends, uses month-end closes and not mid-month closes, a running month does not move the signal, ignores other symbols, validates `months`.
- `test_trend_buys_next_open_after_third_month_end_and_only_after_month_ends`.
- Runner: fractional default (6-decimal round-down, under-$1 skip reported, exact liquidation), `fractional=False` whole shares, asset_class stamped, sells first, rejects leverage, shorts, NaN.
