# Ambiguities chosen in the blind build (phase 1)

Line refs are to the spec files under docs/specs/ and config/.

A1. Starting cash for a backtest: no spec gives one for run_backtest. Chose $2,000 (ADR-0024 paper size; strategies.md:218 forward sim uses $2,000).
A2. Sizing equity: `weights_to_orders` sizes from "last close x (1+buffer)" (strategies.md:10) but does not say which equity. Chose broker equity marked at the signal day's close.
A3. Sizing buffer = 0.005 + (half_spread + slippage)/1e4 for equities (+ taker fee for crypto); commission not added (it is $0 anyway).
A4. Target qty for a partial weight: target = w x equity / (close x (1+buffer)); order qty = |target - held| rounded DOWN to 6 decimals, sells and buys alike. Target 0 sells exact held qty.
A5. `est_price` passed to the governor = close x (1+buffer) (the sizing price), not the fill open.
A6. Month-end closes are the last bar of each calendar month in the visible bars; the running month is counted only when ctx.is_month_end is true for the latest bar.
A7. is_month_end / is_week_end for bar D come from bar D+1's date (grid.md:17 says so for weeks); for the final bar of the data both are False (its orders are dropped anyway).
A8. TrendSMAWeekly: same as TrendSMA on ISO-week last-bar closes, strict >, fewer than `weeks` completed weeks = cash.
A9. TSMOM (strategies.md:131 names it, no rule text anywhere): month-end close / month-end close `months` calendar months earlier - 1 > 0 -> 1.0, else 0.0; a missing month at either end = cash (copied from DualMomentum rules 2, 4, 6).
A10. VolTarget weight = base weight x min(1, floor((target / vol)/step) x step); vol = sample sd (n-1) of 21 close-to-close daily returns x sqrt(252).
A11. VolTarget "21 daily returns ending at the last completed week" (strategies.md:206): at a week-end bar the current week counts as completed; otherwise bars of the running ISO week are excluded. Fewer than 22 closes = weight 0 (cash), matching history_gap's 22 closes (strategies.md:170).
A12. Paper rule `vol_target: 0.15` uses lookback 21 and step 0.25 (the baseline's figures); config/paper_rules.yaml gives only the target. Vol of exactly 0 -> scale 1.
A13. "Trades only when the target weights change" (strategies.md:11): compare the full weight dict with the previous day's (exact float equality). Previous weights updated even when orders are refused (backtest-metrics.md:7 "not retried").
A14. Governor in simulation: no Safety, so rules 5a/5b/5c (latches, de-risk, halt) are inactive; no stop_price, so rules 9/10 inactive. Active: 2, 3, 4, 5, 6, 7, 8, 11.
A15. Session-start equity (daily loss stop) = equity at begin_session using the marks of the previous close (no re-mark at the open). Equity during submission likewise uses previous-close marks.
A16. Order of broker checks: round qty down -> under-$1 refusal (notional at est_price) -> signal-date check -> governor -> cash/shares check at the fill price. A buy whose cost exceeds cash is rejected whole (no partial fill, no shrinking).
A17. orders_today counts governor-passed orders, including ones then rejected for cash (governor.md "Where it is called from" table).
A18. Benchmark = start_cash x close_t / close_first over the same dates (frictionless, invested at the first close).
A19. Total return / CAGR are computed on the equity curve from its first point (first session close) to last; CAGR exponent 365.25 / calendar days between first and last date.
A20. Sharpe (not in backtest-metrics.md; defined in loop-log.md:1298): mean / sample sd of daily returns x sqrt(252), no risk-free rate; null when sd = 0.
A21. Volatility uses sample sd (n-1) (backtest-metrics.md:11 says "sample sd").
A22. Max drawdown is measured from the curve's first point, peaks include the first point.
A23. CVaR95: k = ceil(0.05 x n) worst daily returns, mean, sign flipped. 21-day: overlapping eq[i+21]/eq[i]-1; null when the curve has 21 points or fewer.
A24. Ulcer over all points (including the first, drawdown 0); time under water counts consecutive points strictly below the running peak.
A25. Calmar = CAGR / max drawdown; null when max drawdown is 0.
A26. Positions rounded to 9 decimals after each fill; cash never rounded.
A27. Realised P&L on average cost including buy fees in the cost basis and sell fees deducted (reporting only).
A28. Window = all bars given (no warmup); orders still pending after the last session are dropped.
A29. Equity on a day = cash + qty x that day's close (marked after fills).
A30. Weights of the first decision are compared to "no previous weights", so the first decision always counts as a change (for a cash rule it produces no order).
