# Intraday experiment I-0001: opening-range breakout on 5-minute bars, against SPY (past data only)

- id: I-0001 (the first entry on the separate intraday list; it takes no number of the daily register)
- date written: 2026-12-08, before any intraday data is fetched or seen
- status: not run. Nothing is built yet: plan spec 29 builds it, held until ADR-0047 is Accepted.
- law: ADR-0047 (Proposed, the owner's answers of 2026-12-08)
- grid size: 6 versions, 6 attempts on the intraday list
- attempt count so far: intraday list 0 before this run, 6 after it. The daily count (165, `docs/experiments/README.md`) does not move and is not summed with this one (ADR-0047 term 3).
- source of the idea: `docs/experiments/analysis-day-trader-skill-2026-12-08.md`, section 4, the 7-point protocol
- where the rule comes from: a plain-words reading of the day-trader-skill pack at commit `3d0f4ef6986f4984b7c6bd46f7ff4f87744c3abd` (paths `TH/...` below). Their files were read as untrusted text. Nothing was run, installed, imported or copied. What is tested is our reading of their rule, not their pack.

Everything above "Result" is fixed now. It is not changed after the first run. A changed rule, dial, scan or pass mark is a new dated entry with new attempt lines.

## Hypothesis

At least one of six versions of a long-only opening-range breakout rule, traded on the top 3 stocks of a mechanical morning scan, beats SPY buy-and-hold after costs on the charter gate (all three limbs, at 1x and at 2x costs) over the same dates before 2024-12-03, and still clears a Deflated Sharpe of 0.95 with the six attempts counted.

No confidence is stated: no favourite is given on a scope question (interview rule 12). For a prior, their own printed example averaged -0.062 R a trade before costs over 33 trades (`TH/trader-timemachine/SKILL.md:129-130`).

## The rule in plain words

Each trading day, for each of the day's 3 scanned stocks:

1. The opening range is the first L minutes of the session (L = 5, 15 or 30). Its high is the highest high and its low the lowest low of the 5-minute bars in it.
2. The trigger is the first 5-minute bar after the range whose close is above the range high. The trigger bar must close at or after 09:45 and at or before 15:30 New York time. A bar that closes above the high before 09:45 does not count; a later bar may still trigger.
3. Entry is a buy at the open of the next 5-minute bar after the trigger bar closes.
4. The stop is the midpoint of the opening range, rounded down to the cent. If the entry open is at or below the stop, there is no trade. If the stop is less than 0.05% of the entry price below it, there is no trade.
5. The target is the entry price plus T times the risk (entry minus stop), with T = 1 or 2.
6. The trade ends at the stop, at the target, or at the open of the 15:55 bar, whichever comes first.
7. One trade per stock per day. Long only.

### Every free choice, set

"Theirs" is the default the pack writes down, with the file and line. "Ours" is what this test uses.

| # | Choice | Theirs | Source (theirs) | Ours |
|---|---|---|---|---|
| 1 | Bar size | 5 minutes | `TH/trader-entry/entry.py:921`; `TH/trader-timemachine/timemachine.py:85` | 5 minutes |
| 2 | Opening range length | 15 minutes | `entry.py:920`; `TH/trader-scanner/scan.py:1062`; `timemachine.py:926` | grid dial: 5, 15, 30 |
| 3 | Range high and low | highest high, lowest low of the range bars | `entry.py:482-487` | same |
| 4 | Trigger | first completed bar that closes above the range high | `entry.py:501-512`; `scan.py:629-643` | same |
| 5 | Earliest trigger close | 09:45 | `entry.py:71`, `:504` | same |
| 6 | Latest trigger close | 15:30, moved earlier by the same amount on a 1:00 pm close | `entry.py:71`, `:397-405`, `:441` | same (12:30 on a 1:00 pm close) |
| 7 | Volume confirmation on the trigger bar | off (no minimum multiple) | `entry.py:409`, `:508`, `:923` | off |
| 8 | Entry price | the trigger bar's close, in their replay | `timemachine.py:463` | the next bar's open |
| 9 | Stop | opening-range midpoint, rounded down to the cent | `TH/trader-exit/exit.py:283-286`, `:305`, `:710` | same |
| 10 | Stop too tight | refused below 0.05% of the price | `exit.py:59`, `:313-318` | same: no trade |
| 11 | Target | 2R in the plan tool; 1R in their printed example | `exit.py:711`; `exit.py:7`; `timemachine/SKILL.md:129-130` | grid dial: 1R, 2R |
| 12 | Stop and target inside one bar | the stop is counted | `timemachine.py:471-476` | same |
| 13 | Bar opens beyond the stop | fills at the stop price (the replay checks the low only) | `timemachine.py:471-473`, `:478` | fills at that bar's open |
| 14 | Bar opens beyond the target | fills at the target | `timemachine.py:474-476`, `:478` | fills at the target |
| 15 | Flat time | 15:55 | `exit.py:57`, `:712`; `TH/trader-budget/size.py:76` | the open of the 15:55 bar (12:55 on a 1:00 pm close) |
| 16 | Neither stop nor target in their replay | the close of the `--until` bar, 16:00 by default | `timemachine.py:477-479`, `:931` | rule 15 |
| 17 | Side | buy only | `exit.py:709`; `size.py:320-321` | long only (`CHARTER.md` s2) |
| 18 | Trades per stock per day | the first trigger only | `timemachine.py:460` | same |
| 19 | Trades per day | at most 3 | `size.py:70` | at most 3 (the top 3 of the scan) |
| 20 | Reward to risk floor | 1.0 | `size.py:72`, `:398` | not needed: every target is 1R or more |
| 21 | Sizing | whole shares: the least of a $50 loss over the risk a share, 75% of the budget, a $4,000 order and the cash less a 10% buffer | `size.py:62-80`, `:358-383` | from the stop distance; see "Sizing" |
| 22 | Minimum price | $5 | `scan.py:1059`, `:1061` | $5, on the prior close |
| 23 | Minimum volume | 1,000,000 shares (daily scan); none (opening-range scan) | `scan.py:1059`, `:1061` | a dollar-volume floor on IEX; see "The morning scan" |
| 24 | Which stock | candidates ranked by price times volume so far, top 200 confirmed; then the person picks one chart after reading the news (`/trader-news`) | `scan.py:705-716`; `trader-scanner/SKILL.md:148-152` | the mechanical scan below; no person, no news |
| 25 | Gap | not computed: their scanner has no gap field | `scan.py:542-737` | ranks the scan |
| 26 | Universe | today's Nasdaq Trader lists, common stock only, ETFs and test issues dropped | `scan.py:400-480` | see "The universe" |
| 27 | Data | Yahoo 5-minute bars (unofficial) | `scan.py:83`, `:279` | Alpaca IEX 5-minute and daily bars |
| 28 | Calendar | holidays typed in for 2026 and 2027 | `scan.py:96-123` | XNYS from `exchange_calendars` |

Their pick step uses news and a person's judgement (row 24). ADR-0012 stands (prices only), so our scan uses price and volume only, and no one picks.

## The grid

Two dials vary: the range length L and the target T. Everything else is fixed by the table above.

| Version | Range length L | Target T | Attempt |
|---|---|---|---|
| ORB-05-1R | 5 minutes | 1R | 1 |
| ORB-05-2R | 5 minutes | 2R | 2 |
| ORB-15-1R | 15 minutes | 1R | 3 |
| ORB-15-2R | 15 minutes | 2R | 4 |
| ORB-30-1R | 30 minutes | 1R | 5 |
| ORB-30-2R | 30 minutes | 2R | 6 |

Why these two dials (engineering decision `D?orb-grid-dials`, confidence 60, queued as `[needs-user-call]`): they are the two numbers their tools expose as the main settings of this rule, each with a written default (rows 2 and 11), and the owner was shown "3 range lengths x 2 targets" as the example. The stop rule is held at their default (the midpoint) so that each version differs from its neighbour in one number. 15 minutes is their default and 5 and 30 bracket it. 2R is their plan default and 1R their printed example.

No version may be added after the first run without a new dated entry and new attempt lines. The cost runs at 2x are not versions: they are the same six rules (the registry leaves the cost dial out of a rule's key, `engine/trials.py:36`, and the intraday list does the same).

## The morning scan (price and volume only)

The scan is the same for all six versions, so they trade the same stocks on the same days. It never reads a bar that starts at or after 09:35.

Stage 1, before the open, from daily bars that end on the prior session:

- Keep a stock of the universe if it has at least 20 prior daily bars, its prior close is at least $5, and the median over the 20 prior sessions of close times volume (IEX) is at least $1,000,000.
- Its gap is today's IEX daily open over the prior IEX close, minus 1 (split-adjusted). Keep gaps above 0.
- Take the 20 largest gaps. Ties: the symbol in A to Z order.

Stage 2, at 09:35, from the 09:30 to 09:35 bar of each of those 20:

- Drop a stock with no 09:30 bar.
- The gap is recomputed from the 09:30 bar's open.
- Relative volume is the 09:30 bar's IEX volume over one 78th of the stock's 20-session average daily IEX volume (the size of an average 5-minute bar).
- Rank by gap (largest first) and by relative volume (largest first). The score is the sum of the two ranks; the lowest score wins.
- Ties: the larger gap, then the symbol in A to Z order.
- Take the top 3. If fewer than 3 remain, take those.

Blocked symbols in `config/limits.yaml` (ANT) are never taken.

Thin IEX volume:

- In the scan: volume is only ever compared with the same stock's own IEX volume (relative volume), or used as a floor on IEX dollar volume. No stock is ranked by its raw IEX volume against another's. Confidence 55 that this removes most of the IEX skew; it cannot remove the noise of a thin first bar.
- In fills: a version trades a scanned stock only if every bar of its own opening range is present; otherwise that stock is skipped for that version that day, the slot is not refilled, and the skip is counted. After entry, a missing bar has no price, so nothing fills in it; the next bar that exists is checked with the gap rules (rows 13 and 14). If the 15:55 bar is missing, the trade exits at the close of the last bar before it.
- No filter uses anything known only at the day's end (such as how many bars the day had). That would choose days by their future.

Engineering decisions `D?orb-scan` (the two stages, the 20, the rank sum, the 3; confidence 50) and `D?orb-tradable` (the $5 and $1,000,000 floors, the missing-bar rules; confidence 50), both queued as `[needs-user-call]`.

## The universe, and its bias

Free data has no point-in-time list of listed stocks. A list drawn today looks ahead: it holds only the names that survived to today.

What the repo has: no dated constituent or symbol list. `data/verified/` holds six daily files (SPY, QQQ, IWM, IEF, BTC/USD, ETH/USD); `data/long/` holds index series; `research/raw/29-historical-price-data.md:26-27,44` says free sources are survivorship-biased and that delisted names need a paid source. `docs/specs/data-clock-gate.md:27` lists survivorship as not covered.

What Alpaca's free asset list can give: today's assets, active and inactive, with symbol, exchange, class and status, and no listing or delisting dates. Whether its inactive list covers names delisted between 2016 and 2024, and whether bars are served for them, is not known (confidence 50). Chunk 29.3 checks it on five names delisted in that span and records the answer.

The rule (engineering decision `D?orb-universe`, confidence 45, queued as `[needs-user-call]`): the universe is Alpaca's asset list, active and inactive, class `us_equity`, listed on NYSE, NASDAQ or AMEX, plain tickers only, drawn once, frozen with its date and hash. A stock is in a day's scan only if it has daily bars before that day (stage 1). ARCA and BATS listings are left out to drop most ETFs, as their pack drops ETFs; ETFs listed on NASDAQ or NYSE stay in.

The bias that remains:

- Names delisted before Alpaca recorded them, or with no bars at Alpaca, are missing. Many such names fell hard before they left. A long-only rule that never meets them looks better than it would have been. Direction: the result is too high. Size: not known (confidence 55 on the direction; for trades flat every night the size is likely smaller than for a buy-and-hold rule).
- A ticker reused by a second company, or renamed, may join two histories. Direction: not known.
- Some ETFs remain. Direction: not known.

This bias is stated in the result. It is one reason the default reading of a pass is "evidence for a later decision", not a real-money pass (ADR-0047).

## Data

- Source: Alpaca market data, free Basic plan, `feed=iex` given explicitly. 5-minute bars for the 20 stage-1 names of each day; daily bars for the universe. Adjustment: split only, so share counts and gaps are not distorted by splits (engineering decision `D?orb-adjust`, confidence 70). SPY's daily bars for the benchmark come from `data/verified/spy_daily.csv` (adjustment `all`), as in the daily grids.
- Window: 2016-01-04, or the first session the intake finds 5-minute IEX bars for SPY if later, to 2024-12-02. The Basic plan says history since 2016 (`docs/experiments/analysis-day-trader-skill-2026-12-08/sources.md` item 4, confidence 90); the intake records the real first date. The first 20 sessions are warm-up for the scan and are not scored.
- Holdout: 2024-12-03 to 2026-12-02 stays sealed (ADR-0039). No bar after 2024-12-02 is requested; the intake refuses such a request before any call is made. No real data after 2024-12-02 is loaded or named as an input.
- Size of the fetch: daily bars, about U x 2,240 rows, where U is the universe (not counted yet; likely 10,000 to 15,000 names with inactive ones), so about 20 to 35 million rows; 5-minute bars, 20 names x about 2,240 days x 78 bars, about 3.5 million bars. At Alpaca's 200 calls a minute and up to 10,000 bars a page, about 2,000 to 4,000 calls: roughly 15 to 40 minutes. The files are a few hundred megabytes, so they are kept out of git, in `data/intraday/`, with a manifest of hashes committed under `results/intraday/`.
- Where it runs: the owner's machine (ADR-0014 allows heavy runs there), where the Alpaca paper keys already live in `.env` and are read by name only (`engine/envkeys.py`). Engineering decision `D?orb-where-run`, confidence 65. No workflow file is added.
- Feed: IEX, as `CHARTER.md` s3 names it. Whether Alpaca's free historical SIP bars (older than 15 minutes) may be used instead is an owner question (question 5); the paper-only entitlement to IEX (`sources.md` item 4) is one of the facts behind it.

## Fills and costs

- Entry at the open of the bar after the trigger bar closes. Not the trigger bar's close, which is what their replay does (`timemachine.py:463`).
- Stop and target are checked bar by bar after entry. If one bar reaches both, the stop is taken first. A bar that opens below the stop fills at its open. A bar that opens above the target fills at the target. Otherwise the stop fills at the stop and the target at the target.
- Flat at the open of the 15:55 bar (12:55 on a 1:00 pm close).
- Every fill pays costs. `config/costs.yaml` was measured on SPY quotes only (0.5 bps half spread) and assumes 1 bp of slippage (`config/costs.yaml:5-10`). It does not describe a stock that gapped up, in its first hour, on IEX bars. Engineering decision `D?orb-costs` (confidence 40, queued as `[needs-user-call]`): each fill pays the larger of the `costs.yaml` equity costs and a stated intraday assumption of 10 bps half spread plus 5 bps slippage. The assumption lives in its own file, `config/intraday_costs.yaml`, marked ASSUMPTION, not measured. `config/costs.yaml` is not edited.
- The gate is read at 1x and at 2x of those costs. A third run at the plain `costs.yaml` values (1x) is reported for comparison only.
- Cash earns nothing, as in the 2016-2024 daily grids (for example `0026-qqq-hold-vol-target-18-22-etf-window.md`). A version with cash at the T-bill rate (`data/long/rf_daily.csv`) is reported beside, not gated (engineering decision `D?orb-cash-zero`, confidence 60).

## Sizing

From the stop distance, on a virtual account, in whole shares (their default, `size.py:77`):

- shares = the whole number below (equity x risk per trade) / (entry - stop);
- then cut to the position cap of `config/limits.yaml` (25% of equity for a stock, `CHARTER.md` s4, ADR-0017) and to the cash on hand;
- 0 shares means no trade, counted.

Each order carries its stop and passes `engine/governor.py` with `config/limits.yaml` unchanged (risk per trade at most 0.5% of equity, the 3% daily loss stop, the de-risk and halt levels of ADR-0038, at most 50 orders a day). A refusal is counted, never retried. Engineering decision `D?orb-sizing`, confidence 60.

Two values are the owner's (interview rule 12; no favourite):

- The virtual account size (question 1). ADR-0024's virtual $2,000 is the daily paper slice inside the Alpaca paper account. It sets the paper size for the daily work, not for a separate past-data test, so it does not bind here by itself; the owner may choose it.
- The risk per trade (question 2). `CHARTER.md` s4 fixes a ceiling of 0.5% of equity; the value at or under it is the owner's.

Chunk 29.10 (the run) waits for both answers.

## Benchmark

SPY buy-and-hold over the same dates, with the same starting money, from `data/verified/spy_daily.csv` (ADR-0007, ADR-0018). The strategy's equity is taken at each session's close; it is flat every night, so its equity is its cash. Both curves cover identical dates (`engine/metrics.py:72-74`).

## Pass/fail numbers (fixed now)

The charter gate (`CHARTER.md` s1; ADR-0019, ADR-0035), computed by `engine.grid.verdict` on the daily curves, after costs, over the same dates as SPY:

- Return limb: total return at least SPY's (0 points behind).
- Drop limb: max drawdown at most 0.75 x SPY's.
- CVaR limb: CVaR95 of daily returns at most 0.75 x SPY's.

A version passes if it passes all three limbs at 1x costs and at 2x costs, and its Deflated Sharpe Ratio is at least 0.95.

- The count correction: `engine.overfit.dsr_of` on the version's daily returns at 1x costs, with N the number of lines on the intraday attempt list when the result is read (6 for this entry), and the spread of Sharpes taken from the six versions. The daily registry's N is not used and not changed. The 0.95 is the value ADR-0036 uses for a daily rule change (engineering decision `D?orb-dsr-bar`, confidence 55, queued as `[needs-user-call]`: the owner asked for the count to be corrected for, and this is the repo's own correction).
- The experiment passes if at least one of the six versions passes. Each version is read; none is chosen as a "best" one. What follows a pass is the owner's (ADR-0047 term 6).
- Fail: no version passes. A limb or a Deflated Sharpe that cannot be computed (for example, too few trades for a Sharpe) is a fail: not known is never a pass.
- Read once. The numbers are written into "Result" once. A rerun after a defect is found is a new dated entry, and its lines are added to the intraday list again.
- A pass is not a pass of the charter gate for real-money purposes unless a later ADR says so (ADR-0047; question 4).

## Reported beside the gate (not gated)

Per version, at 1x and 2x: trades; trades by outcome (target, stop, flat by time, gap through stop); win rate; average R per trade with a 90% bootstrap interval; exposure (share of session minutes with a position open); turnover (dollars traded over average equity, per year); cost share (costs over gross profit and loss); a table by calendar year (return, SPY's return, drawdown, trades); intraday max drawdown (from 5-minute marks); after-tax return at 24% (`CHARTER.md` s3, ADR-0025); the cash-at-T-bill variant; the counts of skips (no 09:30 bar, missing range bar, stop too tight, entry at or below stop, 0 shares, governor refusal, daily stop, halt).

## The pattern day trader rule (an outside fact, checked on the web on 2026-12-08)

Until 2026 a real margin account under $25,000 was limited to 3 day trades in 5 business days (FINRA Rule 4210). A scout agent checked its status on 2026-12-08 (web sources only; reference material, not a decision):

| Fact | Source | Confidence |
|---|---|---|
| FINRA filed SR-FINRA-2025-017; the SEC approved it on 2026-04-14 (Release 34-105226) | https://www.sec.gov/rule-release/34-105226 | 95 |
| In force from 2026-06-04; firms may phase it in until 2027-10-20 | FINRA Regulatory Notice 26-10, https://www.finra.org/rules-guidance/notices/26-10 | 92 |
| The day-trade count, the "pattern day trader" label and the $25,000 minimum are removed; an intraday margin standard replaces them; an unmet intraday deficit freezes new borrowing for 90 days | the same notice | 80 |
| Alpaca applies the new rule on live accounts since 2026-06-04 | https://alpaca.markets/blog/finra-retires-the-pdt-rule-introducing-alpacas-new-intraday-margin-framework/ | 85 |
| Whether Alpaca paper accounts follow the new rule | not confirmed | 20 |
| Whether cash-account settlement limits changed | not confirmed | 30 |

This agrees with the repo's research file (`docs/experiments/analysis-day-trader-skill-2026-12-08/sources.md` item 3). It is checked again before any real-money reading, because the first live stake is $500 (ADR-0006) and the new intraday margin rule has its own limits.

It does not change this past-data test, unless the owner wants the replay to obey the old cap of 3 day trades in 5 business days. That is question 3, with no favourite. Until it is answered the run waits.

## Owner questions this entry depends on

Numbered as in plan spec 29. No favourite on any of them (interview rule 12).

1. The virtual account size for the replay.
2. The risk per trade, at or under the charter's 0.5% ceiling.
3. Whether the replay obeys a cap of 3 day trades in 5 business days.
4. Whether a pass here can count as charter stage 1 for a later real-money choice. (Does not hold the run.)
5. IEX only, or Alpaca's free historical SIP bars.

## Known biases (written before the run)

- Survivorship in the universe (above): likely too high, size not known.
- IEX is about 2.5% of market volume (`docs/ACCOUNT-FACTS.md:62-63`). IEX highs and lows can miss prints on the full tape, so a stop or target touched on the tape may not show. Direction: not known. The 2x cost run is the only sensitivity.
- The cost assumption is a guess (confidence 40). The 2x run brackets it upward only.
- The scan, the floors and the rank rule are ours. Their pack leaves the pick to a person who reads news. This tests our reading of the rule.
- Bars are 5 minutes, so the order of a stop and a target inside one bar is not known. The stop is taken first (conservative).
- No delisting returns, halts or short-sale restrictions are modelled. A halted stock has missing bars and is treated as above.

## Isolation (what this run may not touch)

- It writes only `data/intraday/` (not in git), `results/intraday/` and this file.
- Its attempt lines go to `results/intraday/attempts.jsonl`, never to `log/trials.jsonl`. The daily N and the evidence bar are unchanged by the run; a test proves it (plan spec 29, A12).
- The daily loop, the evidence bar, the forward simulation, the dashboards and the paper run read none of its files (plan spec 29, A15).
- No order of any kind, no account call other than reading the asset list and market data. No change to `config/limits.yaml`, `config/paper_rules.yaml` or `config/candidates.yaml`.

## Result

Filled in after the run. Leave empty before.

- Date run:
- Command:
- Commit and `engine_dirty`:
- Universe file and hash; first date with bars; sessions scored:
- Numbers (per version, at 1x and 2x):
- Deflated Sharpe, N used:
- Pass or fail:
- Notes:
- Intraday attempt count after the run:
