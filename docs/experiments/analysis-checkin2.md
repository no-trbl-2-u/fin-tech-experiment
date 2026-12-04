# Check-in 2 analysis: why QQQ weekly 26 passed, and how much is luck
Reproduction only (registered combos, cost x1, 2016-01-04..2024-12-02, holdout untouched, all re-runs matched stored metrics). Data: `results/analysis-checkin2.json`; code: `scripts/analyze_checkin.py`. Not a decision; reference only.
## Part 1: run 0010, QQQ weekly 26, cash when out
| Measure | Value |
|---|---|
| Total return / max drawdown | 280.9% / 23.1% (SPY 245.7% / 33.8%; QQQ 404.2% / 35.0%) |
| Time in QQQ, switches | 77% of days, 23 (incl. first entry) |
| Beta, correlation vs SPY | 0.60, 0.65 |
| Beta, correlation vs QQQ | 0.54, 0.75 |
| Up / down capture vs SPY (monthly) | 0.86 / 0.64 |
| Crisis 2018-09..2019-04 (strat / SPY / QQQ) | +4.3% / +1.6% / +3.3% |
| Crisis 2020-02..2020-08 | +11.8% / +4.8% / +26.5% |
| Crisis 2022-01..2023-01 | -19.7% / -13.0% / -25.3% |
| Years with strategy ahead of SPY | 2017, 2018, 2020, 2023 (behind in 2016, 2019, 2021, 2022, 2024) |
| Gate with one year swapped for SPY's | passes if 2016, 17, 19, 21, 22, 23 or 24; FAILS if 2018 or 2020 |

- It is a part-time, lower-beta QQQ: in the market about 3 days in 4. It lost more than SPY in the 2022 window (-20% vs -13%), and its smaller max drawdown comes from other periods. It never beat QQQ itself (404%).
- The pass leans on 2018 (+9% while SPY lost 5%) and 2020 (+31%; exiting before or early in the crash). Swap either for SPY's year and the return test fails; swapping 2020 also loses the drawdown test.
- With 2022 replaced by SPY the gate still passes (290.4%, drawdown ratio 0.74, just under 0.75): 2022 is not what carries it. Confidence 75.
- The margin is thin (+35 points over SPY; drawdown ratio 0.68 vs 0.75 limit) and rests on 2 years. Confidence 70: mostly a few good exits, not a robust edge.
## Part 2: how much is luck (29 clean trials, 28 distinct curves; SPY buy-and-hold appears twice)
| Measure | Value |
|---|---|
| SPY Sharpe (annualised) | 0.88 |
| Best trial by Sharpe | 0008 SPY weekly 26: 1.08 (fails the gate) |
| Gate-passing trial, QQQ weekly 26 | Sharpe 1.01 (8th of 29; QQQ weekly 40 is 1.07) |
| Probability best trial's Sharpe beats SPY's (PSR) | 0.71 (QQQ w26: 0.64) |
| Expected best Sharpe from luck alone, N=143 / N=29 | 0.62 / 0.48 |
| Deflated Sharpe, best trial, N=143 / N=29 | 0.90 / 0.96 |
| Deflated Sharpe, QQQ w26, N=143 / N=29 | 0.87 / 0.93 |
| Probability of Backtest Overfitting (CSCV, S=16, 12,870 splits) | 0.76 (median logit -0.41) |

- Sharpe above zero is near certain (PSR 0.999); above SPY's is about 7 in 10 at best (fat tails, one 9-year sample). Confidence 70.
- DSR is high because the luck bar (0.5-0.6) sits below SPY's own 0.88: it says "better than zero after selection", not "better than SPY". Weak evidence of skill vs a passive hold. Confidence 55.
- PBO 0.76: the in-sample winner landed in the bottom half out-of-sample in about 3 splits in 4. Trials overlap heavily, so the number is rough, but it does not support picking a winner. Confidence 65.
## Caveats
- Trials are not independent, so N=143 and N=29 are bounds. PSR vs SPY ignores the correlation between the two Sharpes. CSCV drops the first 3 days (16 blocks of 140).
- `engine/grid.py` and `engine/strategies.py` had uncommitted edits by someone else (vol_target). Defaults left all stored metrics unchanged to 1e-9.

Sources: Bailey and Lopez de Prado (2014), "The Deflated Sharpe Ratio", J. of Portfolio Management; Bailey, Borwein, Lopez de Prado and Zhu (2015), "The Probability of Backtest Overfitting", J. of Computational Finance.
