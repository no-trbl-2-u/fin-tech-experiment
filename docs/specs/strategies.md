# Spec: control strategies and order runner

Code: `engine/strategies.py`. Status: draft. These are the two controls (ROADMAP build order step 5), not a chosen strategy.

## What it does

- A strategy has `target_weights(bars, ctx) -> {symbol: weight}`. `bars` is what the clock gate showed. `ctx.is_month_end` says the latest visible bar is the last session of its month (calendar knowledge from the runner).
- `BuyAndHold(symbol)`: weight 1.0.
- `TrendSMA(symbol, months=10)` (Faber rule): at a month-end close, hold (1.0) if the close is strictly above the average of the last `months` month-end closes (itself included), else cash (0.0). Fewer than `months` completed month-ends means cash. The signal is read from the last completed month-end, so it changes only at month-ends and the trade happens at the next session's open. A month still running does not count. Month-end = the last bar of the calendar month in the data (a missing final session uses the last available bar). A calendar month with no bar at all inside the `months` look-back is cash (`TSMOM`: between the two closes it compares); the look-back is counted in calendar months, not in places in the list (D30).
- `TSMOM(symbol, months=12)` (26.25, D85; the rule had no text before; written from the code): `TSMOM(symbol, months=12)` holds (1.0) when the latest completed month-end close is strictly above the close `months` calendar months earlier, else cash (0.0); too few month-ends is cash, and a calendar month with no bar inside the look-back is cash. Equal closes are cash. The signal is read from the last completed month-end, as `TrendSMA` reads it, so it changes only at month-ends. Tests: `tests/test_spec_readings.py::test_a58_tsmom_is_strictly_above_the_close_months_calendar_months_earlier_else_cash` and `test_a58_the_engine_and_the_calendar_reading_agree_with_and_without_a_missing_month`.
- `VolTarget(inner, target, lookback, step, periods=252)` annualises the daily volatility with `periods` bars a year: 252 for a stock, 365 for a pair (`periods_per_year`, used where `VolTarget` is built in `engine/paper_rules.py`, `engine/grid.py` and `engine/baselines.py`). A look-back of equal closes (zero volatility) gives weight 0, not 1 (D30).
- `weights_to_orders` turns weights into orders (sells first), sized from last close x (1 + buffer), buffer 0.005 plus, in the backtest, the broker's modelled costs (`SimBroker.sizing_buffer`), so a small gap up or the costs do not overspend cash. Default is FRACTIONAL (ADR-0023 D12): qty rounded down to 6 decimals; an order under $1 notional is skipped and reported (`on_skip`, logger warning, and a ledger `note` "order skipped" in the backtest); target 0 sells the exact held qty (unless under $1). `fractional=False` gives the old whole-share sizing. `asset_class` is stamped on each order (crypto is always fractional). Weights must be in [0, 1] and sum to at most 1: no shorts, no leverage.
- The two roundings and the price (26.25, D85; written from the code, no number moves). The target quantity is rounded down to 6 decimals, then the difference from the held quantity is rounded down to 6 decimals again. Holding 17.53088 and a target that works out at 13.154712503 gives a sell of 4.376168, not 4.376167 (rounding the difference alone). The price handed to the governor is the last close, not the sizing price, so the position cap is judged at the last close. The quantity is sized at last close x (1 + buffer), and the order carries the last close as `est_price` (`docs/specs/governor.md`, "What equity and price the rules see"). Tests: `tests/test_spec_readings.py::test_a56_the_target_is_floored_to_6_decimals_then_the_difference_is_floored_again`, `test_a57_the_order_carries_the_last_close_not_the_sizing_price`, `test_a57_the_position_cap_is_judged_at_the_last_close_not_the_sizing_price`.
- The backtest trades only when the target weights change, not to rebalance drift.

## Dual momentum (`DualMomentum`), a published baseline

Plan 15, chunk 15.2. A fixed baseline to beat, not a chosen strategy. It is not in `engine/paper_rules.py` or `config/candidates.yaml`: the daily loop cannot select or tune it. Since chunk 15.3 the forward simulation runs it as the `dual-momentum` baseline ("Baselines" below). It has not been run on real bars on a scheduled day: at 21:23 UTC (the daily simulation's hour until chunk 20.2) the day's BTC/USD bar is not complete (00:00 UTC), so the entry read `no bars`; the simulation now runs at 00:10 UTC, Tuesday to Saturday, and the entry reads `ran` (`docs/specs/loop-log.md`, "The daily simulation fetches the baselines' bars"; chunk 17.4).

`DualMomentum(risky, out, months=12)`, run by `engine.backtest.run_multi`. The baseline uses `risky=("SPY", "QQQ", "IWM")`, `out="IEF"` (the plan's symbols).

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
| Risky symbols SPY, QQQ, IWM; out symbol IEF | Constructor arguments | No source opened; the figure is the plan's (spec 15 (complete; `plan/bearings.md`)). |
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

## Daily trend (`TrendSMADaily`), a published baseline

Plan 15, chunk 15.3. A fixed baseline to beat, not a chosen strategy. It is not in `engine/paper_rules.py` or `config/candidates.yaml`: the daily loop cannot select or tune it. The forward simulation runs it on BTC/USD as the `btc-trend` baseline ("Baselines" below). It has not been run on real bars.

`TrendSMADaily(symbol, days=200)`, run by `engine.backtest.run` with `asset_class="crypto"` for BTC/USD.

### The rules as built

1. **When.** At every close. The signal is read from the latest bar the clock gate shows, and the trade happens at the next bar's open. For crypto a daily bar covers 00:00 to 24:00 UTC and the next bar opens at the same instant (`engine/data.py`).
2. **The average.** The simple average of the symbol's last `days` daily closes, the latest one included. `days` is 200 by default. Every bar of the symbol counts as a day, so for crypto weekends and holidays count.
3. **Hold or cash.** Weight 1.0 when the latest close is strictly above that average, else 0.0. A close equal to the average is cash.
4. **Too little history is cash.** With fewer than `days` closes the weight is 0.0.
5. **Shape.** One symbol in the answer. It reads no month-end or week-end flag, and bars of other symbols are ignored.

### Source opened

Read 2026-12-04.

- Opened: Wojciech Maciejewski, "Two Out of Three Crosses Fail. Here's What the 200-Day Line Is Good For.", CoinPaprika, 2026-10-26. <https://coinpaprika.com/education/bitcoin-200-day-moving-average-backtest>
- What it publishes: a rule that holds Bitcoin while its price is above the average of the last 200 daily prices and sits in cash while it is below, switching at the next day's price, with 0.1% charged on every switch, on CoinPaprika's daily prices from July 2014 to October 2026. So 200 days for Bitcoin is the source's figure. The article's own verdict on the rule is mixed: it reports many short-lived crosses, and it calls its dollar results an illustration, not prices that could have been traded.
- It is an article by a data site, not a paper in a journal. No peer-reviewed source that could be opened publishes 200 days for Bitcoin: Rozario, Holt, West and Ng, "A Decade of Evidence of Trend Following Investing in Cryptocurrencies" (arXiv 2009.12155, opened at <https://ar5iv.labs.arxiv.org/html/2009.12155>) tests pairs of moving averages on hourly prices, not a 200-day line.
- Would not open: <https://seekingalpha.com/article/4678880-bitcoin-strategy-using-200-day-simple-moving-average> (HTTP 403). Gerritsen, Bouri, Ramezanifar and Roubaud, "The profitability of technical trading rules in the Bitcoin market" (Finance Research Letters 34, 2020) was found by search only; its text was not opened and nothing here rests on it.

| Parameter | Value here | Source |
|---|---|---|
| `days` | 200 | Maciejewski 2026 |
| Held above the average, cash below | As rule 3 | Maciejewski 2026 |
| Trade at the next bar | As rule 1 | Maciejewski 2026 ("switched at the next day's price") |
| The latest close is one of the 200; equal to the average is cash; too little history is cash | As rules 2, 3 and 4 | No source opened; the choice is this build's. |

### Where this departs from the source

1. **Daily closes, not daily average prices.** The source's daily price is the average price of the day, which is smoother than a close. Here the bar's close is used, as every other rule here does.
2. **At the average.** The source counts a day "on or above the line" as a cross. Here a close equal to the average is cash, as with `TrendSMA`.
3. **Costs.** The source charges 0.1% a switch. Here each fill pays the crypto costs of the costs file (fee, half spread and slippage), and the order goes through the governor like any rule's.
4. **Prices.** The source uses CoinPaprika's prices. Here the bars are whatever the bars file holds; a fetched file is Alpaca's BTC/USD.
5. **Cash earns nothing**, as in the source.

### Tests (`tests/test_strategies.py`, made-up bars only)

- `test_daily_trend_default_is_200_days`.
- Hold above, cash below, cash at equality: `test_daily_trend_holds_when_the_latest_close_is_above_the_average_and_cash_below`, `test_daily_trend_equal_to_the_average_is_cash`.
- The average: `test_daily_trend_the_latest_close_is_one_of_the_closes_averaged`, `test_daily_trend_reads_every_daily_close_weekends_included_and_only_the_last_days`.
- `test_daily_trend_is_cash_until_there_are_enough_closes`, `test_daily_trend_does_not_wait_for_a_month_end_or_a_week_end`, `test_daily_trend_ignores_other_symbols_and_validates_days`.
- Through the backtest as crypto, the buy at the bar after the signal: `test_daily_trend_through_the_backtest_buys_at_the_next_bar_after_the_signal`.
- `test_daily_trend_is_not_a_rule_the_daily_loop_can_select`.

## Regime filter (`RegimeFilter`, paper type `regime`)

Plan 19, chunk 19.2. `RegimeFilter(symbol, regimes)` holds the symbol (weight 1.0) only while the price-only regime tag of the symbol's own closes is one of `regimes`, else cash. The tag is `engine.regime`'s, unchanged: trend `up` when the close is at or above the mean of the last 20 closes, else `down`; `volatile` when the annualised spread of the last 20 daily returns is at least 0.20, else `calm`. Here the benchmark the tag reads is the traded symbol itself, not SPY.

- `regimes` is a non-empty list of distinct tags from `up-calm`, `up-volatile`, `down-calm`, `down-volatile`, in any order (the label and `rule_key` sort it). It has no default: a `regime` rule without it is a `RulesError`.
- No look-ahead: the tag is that of the latest visible close, so the weight decided at the close of day t-1, and held through day t (the trade is at day t's open), comes from closes up to t-1 only. A price on day t cannot change the position held on day t.
- `unknown` (fewer than 21 closes, the warm-up) is cash. It reads no month-end or week-end flag, so the signal can change on any session.
- It reads only the last 21 closes of the symbol, which give the same tag as `engine.regime.tags` on the whole series (tested equal).
- Tests (`tests/test_regime_filter.py`, made-up bars): the tag equals `engine.regime.tags` at every day; warm-up is cash; holds only in the set; reads only its own symbol; a crash at day t's close leaves the fills and shares through day t unchanged and moves the position from day t+1; `check`, `build`, `label` and the key, whatever the order of `regimes`.

## How a type is added

The paper rules (`engine/paper_rules.py`) name a strategy type by a word in `strategy:`. Every type is one entry in one table there, `TABLE`: the name, a builder (rules to a strategy object), a label (the words after the symbol, for example `trend 10m`) and the keys of its own that it reads (`months`, `weeks`). `STRATEGIES`, `check`, `build` and `label` all read that table, so a type cannot be allowed in one place and missing in another. A name that is not in the table is a `RulesError` in `check`, `build` and `label`; it never trades as some other type. A rules file with a key its type does not read (`weeks` on `trend`, `months` on `trend_weekly` or `buyhold`, `regimes` on any type but `regime`) is a `RulesError` in `check`, naming the key and the type (24.3); stored decision lines, forward-file rules and trial lines are read with `check(..., strict=False)`, so an old line with such a key still reads and keys to the same string.

The five entries today: `buyhold` (`BuyAndHold`, label `hold`, no keys), `trend` (`TrendSMA`, `months`, default 10), `tsmom` (`TSMOM`, `months`, default 12), `trend_weekly` (`TrendSMAWeekly`, `weeks`, default 40), `regime` (`RegimeFilter`, `regimes`, required, label `regime ` and the tags sorted and joined by `+`, for example `regime up-calm+up-volatile`; plan 19, chunk 19.2). `vol_target` is not a type: it wraps any of them (`VolTarget`).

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
- 24.15 (D30): `test_tsmom_holds_cash_when_a_month_in_the_lookback_has_no_bar`, `test_trend_holds_cash_when_a_month_in_the_window_has_no_bar`, `test_vol_target_periods_per_year_for_a_365_day_series`, `test_periods_per_year_by_symbol`, `test_vol_target_of_equal_closes_is_zero_weight`.
- `test_trend_buys_next_open_after_third_month_end_and_only_after_month_ends`.
- Runner: fractional default (6-decimal round-down, under-$1 skip reported, exact liquidation), `fractional=False` whole shares, asset_class stamped, sells first, rejects leverage, shorts, NaN.

## Baselines: published simple rules, fixed (plan 15)

Code: `engine/baselines.py`. A baseline is a well-known simple rule run beside the daily loop's candidates in the forward simulation, so a rule the loop picks is judged against it as well as against SPY. Each is a baseline to beat, not an edge: published results are often before costs, on the years the rule was fitted to, or weaker after publication (`research/pitch-sweep-2026-12-04/`, reference only).

### The fixed list

`BASELINES` is a tuple of four entries, in this order. `tests/test_baselines.py` reads this table and fails if it and the code differ, and also holds the built baselines' figures written out a third time.

| id | label | symbols | asset class | parameters | built |
|---|---|---|---|---|---|
| `spy-trend` | SPY 10-month trend | SPY | us_equity | `{"months": 10}` | yes |
| `spy-vol-target` | SPY volatility target 15% | SPY | us_equity | `{"target": 0.15, "lookback": 21, "step": 0.25, "max_weight": 1.0}` | yes |
| `dual-momentum` | Dual momentum SPY, QQQ, IWM or IEF | SPY, QQQ, IWM, IEF | us_equity | `{"months": 12}` | yes |
| `btc-trend` | BTC/USD 200-day trend | BTC/USD | crypto | `{"days": 200}` | yes |

- Each entry has `id`, `label`, `symbols` (a tuple), `asset_class`, `parameters` (read-only) and `built`. An entry cannot be changed in place.
- `build(id)` returns the strategy: `TrendSMA("SPY", 10)` for `spy-trend`, `VolTarget(BuyAndHold("SPY"), target=0.15, lookback=21, step=0.25)` for `spy-vol-target`, `DualMomentum(("SPY", "QQQ", "IWM"), "IEF", months=12)` for `dual-momentum` (the last symbol of the entry is the out symbol; it is never wrapped in `VolTarget` or `Rotate`) and `TrendSMADaily("BTC/USD", 200)` for `btc-trend`. It raises `KeyError` for an id not in the list.
- All four are built since chunk 15.3. `NotBuilt` is still raised, by `build` and by `history_gap`, for an entry whose `built` is false: none today, and the forward file's `not built` status stays for an id added to the list before its strategy.
- `history_gap(id, bars, start)` says whether a symbol's bars reach back far enough for the rule to have a signal on day `start`: `None`, or one line saying what is missing. `spy-trend` needs 10 calendar months with a bar, each before the month `start` is in. `spy-vol-target` needs 22 closes (`lookback` + 1) in ISO weeks before the week `start` is in. Bars of the running month or week do not count, because the rules do not read them. `dual-momentum` needs, for each of SPY, QQQ and IWM, a bar in the month before the month `start` is in and a bar in the month 12 months before that one, and for IEF a bar in the first of the two: for the first forward day, 2026-12-03, that is November 2026 and November 2025, about 13 months of bars. The line names the first symbol and month missing, in the entry's order. Nothing between the two months is checked, because the rule reads nothing there. `btc-trend` needs 200 daily closes of BTC/USD dated before `start`.

### Never tuned, and not the daily loop's

- The module reads no file, no flag and no setting. `config/candidates.yaml` and `config/paper_rules.yaml` cannot change a baseline or drop one, and `scripts/forward_sim.py` takes no flag that changes the list.
- A baseline is not a paper rule. `engine.paper_rules.check` refuses a `baseline` key in the rules file and in a candidate (it refuses every key it does not know, and `baseline` is not one it knows), and no baseline id is a strategy name there. So the loop cannot pick a baseline as its own rule by id, and cannot mark a rule as one.
- The daily loop may still run, as its own rule, a rule with the same settings as a baseline. That rule is then a row in the forward file's `results` like any other, and the baseline keeps its own row in `baselines`.
- A change to a figure in the table is a change to the code, this table and the test together, in a pull request the owner merges. Because the figures are fixed, a baseline adds no attempt to the count of rules tried.

### Sources, and where each baseline departs from its source

Read on 2026-12-04. "Opened" means the page or file was fetched and read on that date.

**`spy-trend`.** Mebane T. Faber, "A Quantitative Approach to Tactical Asset Allocation" (working paper May 2006; The Journal of Wealth Management, Spring 2007; the copy read is the February 2013 update, 70 pages).

- Opened: <https://mebfaber.com/wp-content/uploads/2016/05/SSRN-id962461.pdf> (the paper) and <https://mebfaber.com/timing-model/> (the author's page on the model).
- Would not open: <https://papers.ssrn.com/sol3/papers.cfm?abstract_id=962461> (the SSRN page; HTTP 403).
- What the source publishes (pages 21 and 22 of the copy read): buy when the monthly price is above the 10-month simple moving average; sell and move to cash when it is below. The model is updated once a month, on the last day of the month, and prices during the month are ignored. Entry and exit are at the close on the day of the signal. Every series is a total return series, dividends included. Cash earns the 90-day Treasury bill rate. Taxes, commissions and slippage are left out. The author says he chose 10 months to be representative and because it is closest to the 200-day average (page 57).
- `months = 10`: the source's figure.
- Departures:
  - The source tests the S&P 500 total return index from 1901. This baseline holds SPY, a fund that tracks it, and counts dividends only when the bars were fetched with an adjustment that includes them (the forward file's `series` says which).
  - Cash earns nothing here. The source's cash earns the Treasury bill rate, so the source's rule does better than this one in months spent out of the market.
  - The trade is at the next session's open, with the simulated broker's costs, not at the signal day's close with no costs.
  - A month-end close equal to the average means cash here. The source's two rules do not say what happens at equality.
  - The source runs the rule on five asset classes, each a fifth of the portfolio. Only the US stocks leg is used.
  - The month-end is the last bar of the month in the data (see `TrendSMA` above).

**`spy-vol-target`.** Alan Moreira and Tyler Muir, "Volatility Managed Portfolios", NBER Working Paper 22208 (April 2016, revised June 2016).

- Opened: <https://www.nber.org/papers/w22208> (the abstract page) and <https://www.nber.org/system/files/working_papers/w22208/w22208.pdf> (the working paper, 57 pages).
- Not opened: the version published in The Journal of Finance in 2017, which `engine/strategies.py` names. The figures below are the working paper's.
- What the source publishes (sections 2.2, 3.2 and 3.3, Tables 4 and 5): each month, hold the market portfolio with a weight of `c` divided by the previous month's realised variance, the variance measured on that month's daily returns (22 days in the paper's formula). `c` is one constant, chosen so the managed portfolio has the same standard deviation as buy and hold over the whole sample. The weight is re-set once a month and is above 1 in calm months (leverage). The paper also reports variants that trade less: dividing by volatility in place of variance, and capping the weight at 1 ("no leverage") or 1.5.
- Departures:
  - `max_weight = 1.0`: the weight never goes above 1, because leverage is not allowed here (`config/limits.yaml`, the weights rule above). This is the paper's "no leverage" variant, which the paper reports with a lower alpha than the unconstrained rule. `VolTarget` has no setting for this; it is how the class works, and `build` refuses any other figure.
  - `target = 0.15`: no source opened; the figure is the plan's. The paper has no fixed volatility target: its `c` is fitted over the whole sample, which a rule running forward cannot know. Here the weight is 0.15 divided by realised volatility, per year.
  - The weight is divided by volatility, not variance. The paper lists this as a variant (Table 4), not its main rule.
  - `lookback = 21`: no source opened; the figure is the plan's. The paper measures the previous calendar month (22 days in its formula); here it is the 21 daily returns ending at the last completed week.
  - `step = 0.25`: no source opened; the figure is the plan's. The weight is rounded down to a multiple of 0.25 so it changes rarely. The paper does not round.
  - The weight is re-read at each week-end, not once a month.
  - The paper scales the excess return of the whole US market (Kenneth French's market factor). This baseline holds SPY, and its cash earns nothing.
  - The trade is at the next session's open, with the simulated broker's costs.

**`dual-momentum`.** Gary Antonacci's dual momentum. The sources opened, each parameter's source and every departure are in "Dual momentum (`DualMomentum`), a published baseline" above. `months = 12` is the look-back the summaries opened give; the symbols are the plan's.

**`btc-trend`.** The 200-day line on Bitcoin. The source opened, each parameter's source and every departure are in "Daily trend (`TrendSMADaily`), a published baseline" above. `days = 200` is the source's figure.

### In the forward simulation

`scripts/forward_sim.py` scores the list with the same $2,000 start, limits file and costs file as every candidate, and writes it to the forward file's top-level `baselines` list. The contract of that list is in `docs/specs/loop-log.md`, "Baselines in the forward file".

- `dual-momentum` runs over SPY, QQQ, IWM and IEF through `engine.backtest.run_multi`, SPY first. Under `config/limits.yaml` as it stands all four are exempt from the 25% position cap (`index_etf_symbols`), so its full-weight orders are not refused for size; a test runs it under that file, read only.
- `btc-trend` loads BTC/USD as crypto from `<bars-dir>/BTC_USD.csv`, runs on every calendar day, and its curve is then cut to the benchmark's dates. BTC/USD is exempt from the position cap too (`crypto_exempt_symbols`).
- **On the daily simulation on GitHub these two read `no bars` today.** `.github/workflows/daily-sim.yml` fetches SPY, the rule in use's symbol and the candidates' symbols, as US equities. It fetches IWM and IEF only when a candidate names them, and it cannot fetch BTC/USD at all: it refuses a symbol that is not all capitals and fetches every symbol as a US equity, and nothing writes `data/forward/BTC_USD.csv`. This chunk changed neither the workflow nor `config/candidates.yaml`. Both baselines are proven on made-up bars only, and stay `no bars` on real runs until the owner changes the fetch. One more thing stands in the way of `btc-trend` after that: the workflow ran at 21:23 UTC (until chunk 20.2 moved it to 00:10 UTC, Tuesday to Saturday), and the day's BTC/USD bar is complete at 00:00 UTC, so at the old run time the last session had no completed BTC/USD bar and the entry read `no bars` ("Baselines in the forward file", `status`).

### Not covered (baselines)

- The daily simulation fetching IWM, IEF or BTC/USD for the baselines, and a run late enough for the day's BTC/USD bar to be complete: the owner's call (spec 15 (complete; `plan/bearings.md`), "Open questions").
- Which price series a baseline's bars came from. The forward file does not say; a BTC/USD file has no dividend adjustment.
- Whether the rule in use is ahead of each baseline: the scorecard's `baselines` section and the daily table, chunk 15.4.
- Leverage and option selling as baselines: leverage is not allowed by the limits, and options wait on spec 05.
- A backtest of any baseline on real bars. None was run for this chunk.

### Tests (`tests/test_baselines.py`, `tests/test_forward_sim.py`, `tests/test_paper_rules.py`)

Made-up bars only: no network, no broker call, nothing dated in the holdout loaded from a file.

- The list: `test_the_list_is_four_fixed_entries_in_a_fixed_order`, `test_symbols_and_asset_classes`, `test_an_entry_cannot_be_changed_in_place`, `test_the_list_is_read_from_no_file`.
- Parameters pinned: `test_each_built_baseline_has_its_published_parameters`, `test_the_spec_table_and_the_code_say_the_same_thing`, `test_build_returns_the_strategy_with_the_pinned_parameters`, `test_the_volatility_target_never_holds_more_than_full_weight`.
- Not built and unknown ids: `test_an_id_whose_strategy_has_not_shipped_is_not_built` (an entry marked not built, added for the test), `test_an_unknown_id_is_refused`.
- Not a paper rule: `test_a_baseline_is_not_a_paper_rule`; in `tests/test_paper_rules.py`, `test_a_baseline_key_is_refused_in_a_rule_and_in_a_rules_file`.
- History: `test_trend_needs_ten_months_before_the_month_of_the_first_forward_day`, `test_volatility_target_needs_22_closes_in_weeks_before_the_first_forward_week`, `test_history_gap_ignores_other_symbols_and_refuses_unknown_ids`, `test_dual_momentum_needs_both_ends_of_the_look_back_for_each_risky_symbol_and_the_out_symbol_now`, `test_dual_momentum_with_no_gap_has_a_signal_on_the_first_forward_day`, `test_bitcoin_trend_needs_200_daily_closes_before_the_first_forward_day`.
- In the forward simulation: see `docs/specs/loop-log.md`, "Baselines in the forward file".
