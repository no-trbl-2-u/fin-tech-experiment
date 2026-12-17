# Experiment register

Every backtest or paper run and every rule change is logged here (ADR-0030: no pre-registration, no attempt cap; the attempt count is still reported). Rule changes in the daily loop also need the ADR-0036 evidence bar. Entries 0001-0016 were written before their runs under the earlier rule.

## How it works

1. Copy `0000-template.md` to `NNNN-short-name.md` (next free four-digit number). Fill in everything above "Result". Do this before the run.
2. Run with `scripts/run_backtest.py ... --experiment NNNN`. The script refuses to run if the file does not exist or its status is not `shakedown` or `counts`. It checks that the file exists, not that the window you run matches the one you wrote: keep them the same.
3. After the run, fill in "Result" with the numbers. Never change the hypothesis, metric, pass/fail numbers or window after seeing a result. A changed idea is a new entry, and it raises the attempt count.

## Fields

| Field | Meaning |
|---|---|
| id | Four digits, matches the file name. |
| date written | When the entry was written (must be before the run). |
| hypothesis | One sentence that can be wrong. |
| metric | Exactly what is measured, over which dates, against which benchmark (ADR-0007: SPY or VOO, same dates). |
| pass/fail numbers | The numbers that decide it, written as numbers. Before the charter, there are none to take from it: say so, and the entry stays `shakedown`. |
| data window | Tuning window and holdout window, with dates (ADR-0011: the newest data is held back and used once). |
| attempt count so far | How many asset-and-strategy tries (including this one and all failures and tuning tries) before the result is read. |
| status | `shakedown` (plumbing check, counts for nothing; the only valid status until the charter exists) or `counts` (pass/fail numbers come from the signed charter). |
| result | Filled in after the run. |

From ADR-0030, new entries default to `counts`. `shakedown` is for plumbing checks.

## Index

| id | What | Status | Result |
|---|---|---|---|
| 0001 | Shakedown, SPY buy-and-hold | shakedown | plumbing only |
| 0002 | Shakedown, SPY trend 10 | shakedown | plumbing only |
| 0003 | SPY trend grid | counts | fail, confounded by order cap on sells |
| 0004 | Re-run, sells exempt | counts | fail, confounded by order cap on re-entry |
| 0005 | Re-run, cap 100% of equity | counts | fail, partly confounded by short-cash buys |
| 0006 | Re-run, clean | counts | fail; best trend 6: 159.5% vs SPY 245.7%, drop ratio 0.47 |
| 0007 | Paper control, SPY buy-and-hold | counts | running once the owner sets the repo variables |
| 0008 | SPY weekly trend grid | shakedown (owner may promote) | fail; best weekly 26: 175.7% vs SPY 245.7%, drop ratio 0.59 |
| 0009 | QQQ, IWM grid | shakedown | fail, confounded: 25% position cap refused every buy |
| 0010 | QQQ, IWM re-run (ADR-0029) | shakedown | tuning-window pass: QQQ weekly 26, 280.9% vs SPY 245.7%, drop ratio 0.68; fails after tax |
| 0011 | Bonds when out (IEF), SPY and QQQ | shakedown | confounded: switch-day buys refused (fixed after); QQQ weekly 26 > IEF still passed, 370.6%, ratio 0.69 |
| 0012 | BTC, ETH | shakedown | fail: drawdowns 1.6x-3.2x SPY's |
| 0013 | 0011 clean re-run (check-in 3 budget) | shakedown | fail: the 0011 pass was the bug; best QQQ > IEF ratio 0.85-0.92 |
| 0014 | Rules from research: vol targeting, TSMOM 12, weekly 26 + vol targeting | shakedown | fail: vol targeting Sharpe 1.04-1.09 vs SPY 0.88 but return short |
| 0015 | SPY weekly 26 on US market 1926-2015, unchanged | shakedown | fail (narrow): 9.5%/yr vs 9.7%; fails every decade since 1980 |
| 0016 | QQQ settings on Nasdaq-100 1986-2015, unchanged | shakedown | QQQ weekly 26 does not replicate (drawdown 58%); QQQ hold +vt15 passes before tax |
| 0017 | Daily self-improving paper loop (ADR-0030) | counts | running; log on the `paper-config` branch |
| 0018 | Forward simulation: each rule also run at doubled costs, with a fragile mark (plan 14, chunk 14.3) | shakedown | a change to what is reported; no run, no new attempt, no earlier number moved |
| 0019 | Grids and backtests: each result also run at doubled costs, with a fragile mark; the grid's cost dial now scales crypto costs too (plan 14, chunk 14.4) | shakedown | a change to what is reported; no run, no new attempt, no registered number moved |
| 0020 | Daily loss stop 10% -> 3% (ADR-0038) | shakedown | a limit change; no run, no new attempt |
| 0021 | 0015 re-run: cash at the T-bill rate, one-year warmup (plan 18, 18.11) | shakedown | pass: 10.7%/yr vs 9.6%, drop ratio 0.49; was fail (return); cash interest moved it |
| 0022 | 0016 re-run: both legs price only (S&P 500 price benchmark), cash at the T-bill rate, warmup (18.11) | shakedown | QQQ weekly 26 still fails (drawdown 0.96x); weekly 26 +vt15 now passes (only against the price-only benchmark); hold +vt15 passes, now also after tax |
| 0023 | QuantConnect cross-check, SPY buy-and-hold control (plan 06; no new attempt) | shakedown | ours 14.87%/yr, drop 33.74%; QuantConnect's waits on the owner's run (06.3) |
| 0024 | Option model against Alpaca's free option bars, Feb-Nov 2024 expiries (plan 05.5; no new attempt) | shakedown | model misses by more than the spread: median gap +12.5% (calls +18.2%, puts -0.1%), 21% of days inside the half spread; volatility input to change before option tests |
| 0025 | Volatility premium for the option model: fit Feb-Jun 2024 expiries, check Jul-Nov (plan 05.6; no new attempt) | shakedown | 60 days + 1.425 vol points chosen on Feb-Jun; Jul-Nov calls -6.65%, puts -0.66% (A6 misses on calls by 0.35 pts; was 35.5% worst); 0024 had run at rate 0 |
| 0026 | QQQ hold with a vol target of 18%, 20%, 22%, 2016-2024 (owner round 6, 2026-12-08; pair with 0027) | counts | return and drop limbs pass for 18% and 20% (drop ratio 0.688), 22% fails drop (0.785); all three fail the CVaR limb (0.82-0.93); none fragile |
| 0027 | The same three values on the Nasdaq-100 1987-2015, price only, cash at T-bill (as 0022) | shakedown | only 18% passes the return and drop limbs (drop ratio 0.649); all three fail the CVaR limb (0.78-0.90); none fragile |
| 0028 | QQQ hold +vt15 resized monthly and in steps of 0.5, both windows (turnover dial, plan 22; owner round 6, 2026-12-08) | counts | V1 (monthly, 0.25) survives the kill line in window 1 only (+0.0785 before-tax, drop ratio 0.596) and is killed in window 2 (-3.46); V2 and V3 killed in both; nothing adopted |
| 0029 | Sizing drift: fixed $2,000 against the simulator's compounding slice, 20 seeded synthetic paths (plan 25, chunk 25.3; no new attempt, nothing adopted) | shakedown | measurement only: orders on ~239 of 250 days fixed against 1 compounding (buy-and-hold); drawdown gap -0.1 pp on base paths, +20.2 pp with three 30% falls |
| analysis-bar-sim-2026-12-09 | The evidence bar as coded, measured by a seeded simulation (plan 25, chunks 25.4 and 25.5; reference, no new attempt, no rule tried) | analysis | with no edge the bar logs a change in 23% to 35% of paths by 250 and 500 sessions (one candidate, N as coded) and 10% to 18% at N=168; an edge of 1.0 against 0.7 passes in 31% by 250 (13% at N=168); a worse rule passes 0.85 times as often as a clone; ADR-0036 and the bar unchanged; `docs/experiments/analysis-bar-sim-2026-12-09.md`, `results/analysis-bar-sim-2026-12-09/` |
| analysis-bar-sim-process-2026-12-09 | The evidence bar as coded, run session after session past its first change (plan 27, chunk 27.1, finding BD-J; reference, no new attempt, no rule tried) | analysis | with no edge the bar keeps changing rule: 1.4 to 17.0 changes per path by 1,260 sessions, 67% to 73% of paths change at N as coded and 23% to 66% at N=168, $0.55 to $6.80 a year on $2,000; the audit's generator gives BD Tables 6 and 7 back (4.71 to 15.72; 73.2%, 61.9% at N=168); upper bounds; ADR-0036 and the bar unchanged, a change is the owner's (Q-bar); `docs/experiments/analysis-bar-sim-process-2026-12-09.md`, `results/analysis-bar-sim-2026-12-09/process/` |
| analysis-paired-test-2026-12-10 | The paired challenger-against-incumbent test, measured on no-edge and known-edge synthetic paths (plan 21 chunk 21.4 with plan 30; reference, no new attempt, no rule tried; reduced run: 600 no-edge and 100 edge paths a cell) | analysis | with the look boundary at m = 7 the test changes rule in 3% to 6% of no-edge paths by 60 to 504 sessions against 5% to 33% for today's limb 4; Memmel's Sharpe difference passes the 0.075 check on the point estimate; 80% power within 504 sessions needs a yearly Sharpe lead of about 1.2 to 1.3, so spec 21's 2%, 5% and 10% edges are out of reach; ADR-0036 and limb 4 unchanged, replacing it is the owner's call by a new ADR; `docs/experiments/analysis-paired-test-2026-12-10.md`, `results/paired-measure-2026-12-10/` |
| analysis-real-money-rules-2026-12-12 | The real-money rules of ADR-0064 (Proposed) run on simulated tracks: the track stop, the top-up test, the AI tracks' gate (owner rounds 15 and 16; reference, no new attempt, no rule tried; session scripts not stored) | analysis | the 22% halt fires before a stop at 25% below the money put in in every path; the top-up test passes a no-edge ETF track in 51 of 107 months (the rule in force 50, a 3%-a-year loser 49); the paper bar alone passes a no-skill AI track within 6 months in 51% (stock) and 67% (crypto) of paths, 4% and 2% with the pot not below $2,000; AI numbers rest on an assumed trade mix; `docs/experiments/analysis-real-money-rules-2026-12-12.md` |
| I-0001 (intraday-orb-test-2026-12-08) | Opening-range day-trading rule on past 5-minute SIP bars, six versions, virtual $2,000 (plan 29, ADR-0047; its 6 attempts are on the separate intraday list, not in the count below) | counts (intraday list only) | **fail**, all six: return -6.6% to -21.8% at 1x and about -22% at 2x against SPY +258.8% (2016-02-02 to 2024-12-02); Deflated Sharpe 0.000 to 0.041 against 0.95; +78% to +116% under plain costs, still under SPY |
| I-0002 (intraday-crypto-test-2026-12-11) | Range-breakout day-trading rule on past 5-minute crypto bars over a 24-hour UTC day, six versions, virtual $2,000 (plan 36, ADR-0054; its 6 attempts go on the separate intraday list, not in the count below) | counts (intraday list only) | fails (run 2026-12-11: all six versions fail at 1x and 2x; SPY +69.41%, BTC held +185.80%) |
| DT-0001 (daytrade-paper-stage-2026-12-10) | The AI day-trader paper stage on its own $2,000 pot: a scheduled Claude session follows the day-trader-skill pack's steps on live IEX prices, news and filings and sends bracket paper orders only through `scripts/daytrade_order.py`; a flatten job closes the day (spec 35, ADR-0048, ADR-0049; a paper run, no attempt on any list, plumbing and gross-failure check only) | paper run, plumbing check (day-trading paper list only) | pending: no session has run; the dry session and the first session with orders each wait on the owner's word |
| CDT-0001 (crypto-paper-stage-2026-12-11) | The AI crypto day-trader paper stage on its own $2,000 pot: a scheduled Claude session 13:00 to 21:00 UTC trades long `<COIN>/USD` with a market buy and a resting stop-limit, sold at the target by the session and flattened from 23:55 UTC, only through `scripts/crypto_order.py` (spec 37, ADR-0056; a paper run, no attempt on any list, plumbing and gross-failure check only; SPY decides, BTC held beside) | paper run, plumbing check (crypto day-trading paper list only) | dry session run 2026-12-11; first live paper session the same evening (no setup, no order); see the Result |
| OSP-0001 (options-spread-paper-stage-2026-12-17) | The AI options spread paper stage on its own $2,000 pot: a scheduled Claude session each market day, 10:00 to 15:30 New York, opens debit and credit spreads as one two-leg limit order and closes them by date, only through `scripts/spread_order.py` and `scripts/spread_guard.py` (spec 43, ADR-0069 Proposed; a paper run, no attempt on any list, plumbing and gross-failure check only; SPY decides) | paper run, plumbing check (options spread paper list only) | not run; no option paper order before ADR-0069 is accepted and the owner says go; see the Result |

Attempt count: 171 (165 plus 0028, 6 new rows over two windows; the two reference rows are reruns of stored rules; owner round 6, 2026-12-08). Before 0028: 165 (159 plus 0026 and 0027, 3 each). Check-in 2 used 50 of 50; check-in 3 has used 22 (0013-0016, 0021, 0022); which check-in budget 0026 and 0027 draw on is the owner's call. Holdout (2024-12-03 to 2026-12-02): untouched by 0003-0016, 0021, 0022, 0026 and 0027. Not untouched by 0001 and 0002: their result files (`results/0001-buyhold.json`, `results/0002-trend.json`) span 2016-01-04 to 2026-12-02, so SPY buy-and-hold and SPY 10-month trend are exposed (ADR-0039). Do not use those two as evidence. The holdout stays valid for other finalists. Analyses (no new attempts): `analysis-checkin2.md`; `analysis-audit-2026-12-05.md` (audit of the analysis, 2026-12-05; no runs, no new attempts); `analysis-loop-tightening-2026-12-08.md` (where the return leaks and where the two loops are open, 2026-12-08; reruns of registered rules only, no new attempts); `analysis-engine-audit-2026-12-08.md` (defects in `engine/` and `scripts/` found by independent reviewers, 2026-12-08; hand-built data only, no new attempts); `analysis-paired-test-2026-12-10.md` (the paired test on synthetic paths, 2026-12-10; no rule tried, no new attempts); `analysis-real-money-rules-2026-12-12.md` (the real-money rules of ADR-0064 on simulated tracks, 2026-12-12; no rule tried, no new attempts).
