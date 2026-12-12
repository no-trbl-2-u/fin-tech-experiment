# The real-money rules of ADR-0064, run on simulated tracks (2026-12-12)

Reference material, not a decision. No rule was tried and no attempt was added. Tuning window only: every loader was the clamped one, last bar 2024-12-02. No holdout bar was loaded.

The scripts ran in a cloud session's scratch folder and are **not stored in the repo**. The numbers below cannot be re-made from the repo as it stands. The method is given so they can be rebuilt.

## What was asked

ADR-0064 (Proposed) sets a track stop, a track end, a monthly $800 top-up test and a gate for the two AI tracks. Three questions:

1. Which fires first on a falling live track: the 22% halt of ADR-0038 or the track stop at 25% below the money put in?
2. How often does the top-up test pay a track that has no edge?
3. How often does the AI tracks' gate pass a track that has no skill?

## Method

**ETF track.** Daily returns of the rule in force (QQQ hold, 15% volatility target) and of SPY, from the engine with `config/costs.yaml`, 2016-01-04 to 2024-12-02 (2,243 days). A second window, 1987-01-02 to 2015-12-31, uses the long files (`data/long/`). Twins of the rule in force: "no edge" is the same series with its mean lead over SPY removed; "loses 3% a year" and "beats 3% a year" shift that by 3% a year. Stationary block bootstrap, mean block 21 days, the track and SPY drawn on the same days, 36 months of 21 days. 10,000 paths for the rules as written; 4,000 for the other top-up tests.

**AI tracks.** No past-data test of the AI exists (ADR-0049), so each trade is drawn from an assumed mix, in units of R (the money risked on the trade): a stop at -1R in 45% of trades, a 2R target in 21%, a time exit in 34%. That shape is `results/intraday/report-I-0001.json` (ORB-05-2R, 3,121 trades). The mix is tilted to give a chosen mean before costs: 0 ("no skill"), +0.25R, +0.50R. Sizes and limits are the repo's: 0.5% risk, a 50% position cap, the 3% daily stop, the 15% de-risk, the 22% halt. Costs: stocks 30 bps a round trip (`config/intraday_costs.yaml`, assumed there, not measured); crypto 70 bps (`config/costs.yaml`). Stop distances: stocks a median of 209 bps (the four picks of 2026-12-11); crypto a median of 250 bps (`results/intraday/report-I-0002.json`). Stocks 4 trades a day, crypto 1. Trades are independent. SPY months are real calendar months, 2016-02 to 2024-11. 6,000 paths a case.

**Gate condition 3** ("return shortfall inside the tracking-error interval") has no formula in the repo. Assumed here: SPY's return minus the track's over the month is at most 1.96 x the standard deviation of the daily difference x the square root of the days.

## Results

### 1. The halt fires before the track stop

In every case run, the track stop at 25% below the money put in fired in 0% of paths within 12 months, and the track end in 0%. The 22% halt, latched, fired first: on a fresh $2,000 it is at $1,560, the track stop at $1,500. With no skill, the stock track was halted in 98% of paths within 12 months (median loss $442) and the crypto track in 91%. The track stop fired only when the halt was cleared each month.

The code agrees: the halt is checked from the peak (`engine/safety.py`, `engine/governor.py`); nothing in the code knows the money put in.

### 2. The top-up test

The test as written (ADR-0064 item 8), ETF track, 2016 to 2024:

| Track | Months passed, real history | Months passed, bootstrap | Top-ups a year | Mean 12-month profit | Same deposits in SPY |
|---|---|---|---|---|---|
| Rule in force | 50 of 107 (47%) | 48% | 5.3 | $601 | $663 |
| No edge | 51 of 107 (48%) | 51% | 5.6 | $690 | $679 |
| Loses 3% a year | 49 of 107 (46%) | 44% | 4.9 | $443 | $634 |

The "safe enough" half failed in 0 of 107 real months and in under 0.2% of bootstrap months. Money added by a top-up earned 5.6% to 8.0% over 12 months against SPY's 7.9% to 8.3% on the same dollars.

Other tests, share of months passed (bootstrap, 2016 to 2024; the 1987 to 2015 window in brackets):

| Test | Loses 3% a year | No edge | Beats 3% a year | Beats 6% a year |
|---|---|---|---|---|
| Beat SPY last month (as written) | 46% (45%) | 51% (49%) | 55% (53%) | 60% (57%) |
| Beat SPY over the last 3 months | 44% (42%) | 51% (49%) | 58% (56%) | 66% (62%) |
| Beat SPY over the last 6 months | 42% (41%) | 52% (50%) | 62% (59%) | 71% (68%) |
| Beat SPY over the last 12 months | 39% (38%) | 53% (51%) | 67% (63%) | 78% (74%) |
| Beat SPY 3 months in a row | 10% (9%) | 13% (11%) | 17% (15%) | 21% (19%) |
| Beat SPY last month and ahead of SPY since the start | 22% (21%) | 32% (30%) | 43% (39%) | 51% (48%) |

No monthly test separates a 3%-a-year edge from none by more than 14 points.

### 3. The AI tracks' gate

Share of paths that pass the gate at least once (paper pot, latches kept across months):

| Gate | Stock, no skill | Stock, +0.25R | Stock, +0.50R | Crypto, no skill | Crypto, +0.25R | Crypto, +0.50R |
|---|---|---|---|---|---|---|
| Paper bar, month 1 | 8% | 26% | 46% | 14% | 26% | 39% |
| Paper bar, within 3 months | 30% | 52% | 79% | 35% | 53% | 70% |
| Paper bar, within 6 months | 51% | 75% | 92% | 67% | 77% | 87% |
| Paper bar 2 months in a row, within 6 | 17% | 35% | 60% | 29% | 36% | 51% |
| Paper bar and the pot at or above $2,000 at that month's end, within 6 | 4% | 71% | 92% | 2% | 29% | 83% |

After costs the mean trade is -0.16R (stock, no skill), +0.09R (stock, +0.25R), -0.33R (crypto, no skill), -0.09R (crypto, +0.25R). So the crypto track at +0.25R before costs still loses after costs, and the last row passes it less often for that reason. The drawdown condition fails 86% to 92% of no-skill months; a pot that does not trade passes it.

## What was checked, and what was not

- A second agent rebuilt, with its own code: the 50, 51 and 49 of 107; the 0 of 107; the halt before the stop; the mean trade after costs; the month-1 gate figures. All matched within 1 point.
- Not rebuilt: the bootstrap stop odds and top-up dollars; the 1987 to 2015 window; the tables of other top-up tests and other gates (section 2, second table; section 3, rows 3 to 5).
- The AI numbers rest on the assumed trade mix, on independent trades and on four real round trips for the stop distances. They show how the rules behave, not what the AI will earn.
- A "month" is 21 trading days in the bootstrap. The ETF tables are for the ETF track's series only.
