# Intraday experiment I-0002: range breakout on 5-minute crypto bars over a 24-hour UTC day, against SPY (past data only)

- id: I-0002 (the second entry on the separate intraday list; it takes no number of the daily register)
- date written: 2026-12-11, before any crypto bar is fetched or seen
- status: not run. Nothing is built yet: plan spec 36 builds it (chunk 36.1 writes this entry; 36.10 is the one run).
- law: ADR-0054 (Proposed, owner's answers of 2026-12-11, `docs/interview/round-11-crypto.md`); ADR-0047 (Accepted: the intraday list, past data only, the Deflated Sharpe in the pass mark); ADR-0039 (the holdout)
- grid size: 6 versions, 6 attempts on the intraday list
- runs in all: 6 versions x 2 cost levels (1x, 2x) = 12 gated runs; plus 6 runs at 4x costs, 6 runs on BTC/USD and ETH/USD only (each at 1x and 2x), and a measured-spread sample, all reported beside and none an attempt. Only the 6 versions at 1x are attempts.
- attempt count so far: intraday list 6 before this run (I-0001), 12 after it. The daily count (171, `docs/experiments/README.md`) does not move and is not summed with this one (ADR-0047 term 3).
- source of the idea: the owner's request of 2026-12-11 to add crypto to the day-trading track (`docs/interview/round-11-crypto.md`, ADR-0054 item 1), and the stock rule of I-0001 (`docs/experiments/intraday-orb-test-2026-12-08.md`) moved to a day that has no opening bell
- where the rule comes from: our own reading of I-0001's range breakout, with the range placed at the start of the UTC day. No outside pack is run, installed, imported or copied.

Everything above "Result" is fixed now. It is not changed after the first run. A changed rule, dial, floor, cost or pass mark is a new dated entry with new attempt lines.

Amended once, 2026-12-11, before the first run (no attempt line written, no return of the rule seen): the dollar-volume floor, on the owner's answer (see Floors).

## Hypothesis

At least one of six versions of a long-only range-breakout rule, traded on every eligible Alpaca coin priced in US dollars over a 24-hour UTC day that ends flat at 00:00 UTC, beats SPY buy-and-hold after fees on the charter gate (all three limbs, at 1x and at 2x costs) over the same dates on or before 2024-12-02, on a virtual pot of $2,000 risking 0.5% of the pot's equity a trade, and still clears a Deflated Sharpe of 0.95 with the intraday list's 12 attempts counted.

No favourite is given on the hypothesis (interview rule 12). For a prior: Alpaca takes 0.25% a side on a crypto market order, so a round trip pays 50 bps in fees plus about 20 bps of assumed spread and slippage, 70 bps in all, where a stock pays about nothing in fees; the stock test (I-0001) lost to SPY and its sign turned on the assumed costs; held BTC and ETH failed the gate's drop limb on 2021-2024 (ADR-0044). Confidence 75 that all six versions fail.

## The rule in plain words

Each UTC day, for each eligible coin (see "Floors"):

1. The day is 288 five-minute bars, 00:00 to 23:55 UTC. The range is the first L minutes of the day (L = 60, 120 or 240). Its high is the highest high and its low the lowest low of the 5-minute bars in it.
2. The trigger is the first 5-minute bar after the range whose close is above the range high and which closes at or before 23:30 UTC.
3. Entry is a buy at the open of the next 5-minute bar after the trigger bar closes.
4. The stop is the midpoint of the range, rounded down to the price grid of the coin (the cent for a coin over $1, else eight significant digits). If the entry open is at or below the stop, there is no trade. If the stop is less than 0.05% of the entry price below it, there is no trade.
5. The target is the entry price plus T times the risk (entry minus stop), with T = 1 or 2.
6. The trade ends at the stop, at the target, or at the open of the 23:55 bar, whichever comes first. Nothing is held past 00:00 UTC.
7. One trade per coin per day. Long only (Alpaca cannot short crypto). A coin whose range bars are not all present does not trade that day; it is counted and the slot is not refilled. When two coins trigger on the same bar, the one with the larger median dollar volume is sized first, then A to Z.

Exit order inside a bar is I-0001's: the open is checked first (an open under the stop fills at the open; an open at or above the target fills at the target), then the stop before the target. A missing bar fills nothing. Nothing uses facts from after the bar being decided. Prices and volume only (ADR-0012).

## The grid

Three range lengths and two targets, six versions, six attempts:

| Version | Range L | Target T | Attempt |
|---|---|---|---|
| CORB-060-1R | 60 min | 1R | 1 |
| CORB-060-2R | 60 min | 2R | 2 |
| CORB-120-1R | 120 min | 1R | 3 |
| CORB-120-2R | 120 min | 2R | 4 |
| CORB-240-1R | 240 min | 1R | 5 |
| CORB-240-2R | 240 min | 2R | 6 |

The ranges are 4%, 8% and 17% of the day. They are longer than I-0001's (1% to 8%) because a narrow range is narrower than the toll: at 70 bps a round trip, a trade whose stop is 0.5% away pays 1.4R in costs before it can win. No cost floor on the stop is set: it would be a seventh free choice made after seeing the toll, and the test is meant to find whether the rule survives the toll as it is. The report shows the cost in R of every trade.

## The universe, and its bias

- Source: Alpaca's asset list with `asset_class=crypto`, active and inactive, drawn once and frozen with its date and sha256 in its own file `results/intraday/universe-crypto-<date>.json`; a second draw is refused. A coin is in if its symbol is `<COIN>/USD`. Stablecoins (`USDT`, `USDC`, `DAI`, `TUSD`, `PYUSD`, `USDG`) are dropped as untradable ranges, each counted. Pairs quoted in another coin (`BTC/USDT`) are out: the owner asked for coins priced in US dollars (ADR-0054 item 3).
- Window: the first date Alpaca serves 5-minute BTC/USD bars plus 30 days of warm-up, to 2024-12-02. The first date is expected in 2021 (confidence 65); the intake probe records the real one. The window is short next to I-0001's, so every figure carries a wide interval and the year table splits by calendar year.

### Survivorship statement (fixed text; the universe file and the result repeat it word for word)

> Survivorship: Alpaca's list misses coins it never listed, and coins it listed and delisted before it recorded them, and many small coins fell to near zero before they went. A long-only rule never meets them, so the result is probably too high (direction: too high; size unknown; confidence 60 on the direction). A coin listed late joins the test only from its first bar, so the list is also tilted toward coins that survived to be listed (same direction). A reused or renamed symbol may join two histories (direction unknown).

How the test handles it, since it cannot fix it:

1. Eligibility is decided each day from earlier data only (see "Floors"), never from today's market size or rank, so a coin is not in because it is big now.
2. A delisted check asks Alpaca, for coins it lists as inactive, whether it serves their past bars, and counts how many coins were ever eligible and are now inactive. It is reported.
3. A BTC/USD and ETH/USD only line is run beside, for every version. Those two existed throughout the window and cannot be survivors of a later list, so that line carries no survivorship tilt. It is reported, never gated, and not an attempt.
4. The default reading of a pass is "evidence for a later decision", as for I-0001.

## Floors

Fixed now, from earlier data only (confidence 40, not tuned):

- A coin is eligible on a UTC day if it has at least 30 full prior UTC days of 5-minute bars (warm-up);
- at least 95% of the 8,640 five-minute slots of those 30 days have a bar (a gap fills nothing, so a coin that trades in bursts cannot honour a stop);
- of the coins that pass both and traded at all, the 5 with the largest median daily dollar volume (close x volume, summed over the day's bars, a day with no bar counting as zero) over those 30 days are eligible that day.

Amendment of 2026-12-11, before the first run. The entry first set a floor of $250,000 median daily dollar volume. The dry run of chunk 36.9 (read-only, 2024-11-04 to 2024-11-08) found no coin eligible: Alpaca's own venue reports far less than the whole market (October and November 2024, median dollars a day: XRP about $204k, BTC about $188k, ETH about $98k, DOGE about $43k, every other coin $16k or under). Asked through the question dialog, the owner chose "Top 5 by volume each day" (`docs/interview/round-11-crypto.md`, question 7). Only those volumes were seen to set this, and no return of the rule; the dry run's one figure besides was BTC held over that week. The $250,000 floor is not run. After the change the dry run was run again to prove the pipeline trades (three coins, BTC, ETH and AAVE, one week): every version failed the gate on that week; nothing was changed after it, and that week counts for nothing.

Eligibility is counted every day. If the median number of eligible coins a day is under 3, the run stops before any version is run, and a `[needs-user-call]` row is written in `plan/AUDIT.md`; the floors are not then changed to fit.

## Data

- Source: Alpaca crypto market data, 5-minute bars, no key needed (free). Timeframe 5 minutes on the UTC grid; a slot with no bar is a gap, counted, never filled. Stored as `datetime,open,high,low,close,volume` (UTC, the bar's start) in `data/intraday/crypto/` (not in git), with a meta file (symbol, location as the client reports it, timeframe, first and last bar, rows, sha256, fetch date) and a manifest of hashes committed under `results/intraday/`.
- Probe first: the intake's first call is one small request for BTC/USD 5-minute bars of one UTC day dated before the end, and a second for its first available bar. Empty or refused: it stops, writes the answer to the manifest, fetches nothing else, and exits non-zero (a `[needs-user-call]` row follows).
- Holdout: 2024-12-03 to 2026-12-02 stays sealed (ADR-0039). The request's end is 23:59:59 UTC on 2024-12-02; the last bar is the 23:55 bar of that day. No bar dated after 2024-12-02 is requested, stored or loaded; the intake refuses such a request before a client exists. Nothing reads `data/sealed/` or `data/forward/`.
- Where it runs: one command, on the owner's machine or in a cloud session (ADR-0014). The asset-list read uses the paper keys through `engine.envkeys` and never prints them.

## Fills and costs

- Entry at the open of the bar after the trigger bar closes. Stop and target are checked bar by bar after entry, as in I-0001. Flat at the open of the 23:55 bar.
- Each fill pays what the crypto section of `config/costs.yaml` says (read, never written): `fee_taker_bps` 25 (documented, Alpaca crypto fees tier 1, confidence 90), `half_spread_bps` 5 and `slippage_bps` 5 (guesses, not measured). That is 35 bps a fill and 70 bps a round trip at 1x. A $500 round trip at 1x costs $3.50. The fee is on the notional each side.
- The gate is read at 1x and 2x. 2x doubles the spread and the slippage and leaves the fee alone (the fee is a known number; `broker.scale_costs` would double it too, so the crypto scaling is its own small function). A 4x run (spread and slippage times four, the fee unchanged) is reported beside and is not gated.
- Measured-spread line: if Alpaca serves past crypto quotes, a sample of 20 days spread over the window gives each coin's median half spread, shown next to the assumed 5 bps; if it does not, the report says so. It never gates (ADR-0044: no crypto number counts until measured; this is the first look).
- Cash earns nothing in the gated run (as I-0001).

## Sizing and limits (defaults pending the owner; Q2)

The stock pot's rules as they stand are the defaults. The owner did not ask about the crypto pot's limits (round 11, "Not asked"), so each is a default, changeable without redoing the build:

- Virtual pot $2,000 (the owner's answer, ADR-0054 item 4), apart from the stock pot and the daily sleeve; its equity, cash, latches and loss stop are its own.
- Risk per trade 0.5% of pot equity; position cap 25% of pot equity (ADR-0051: the caps follow the pot, no dollar ceiling). Quantity is fractional, from the stop distance, floored to 8 decimals, then cut to the cap and to cash. An order under a minimum notional of $10 (Alpaca's crypto minimum, to be checked in chunk 36.5; confidence 50) buys nothing and is counted.
- No daily trade cap (ADR-0052, `max_trades_per_day: null`). The governor's `max_orders_per_day: 50` stays, as in I-0001.
- Daily loss stop 3% of equity, reset at 00:00 UTC. De-risk at 15% below the peak, halt at 22% below it (`config/limits.yaml`, ADR-0038). A halt is not cleared in the replay; the report gives the halt date.
- Every order carries its stop and passes `engine/governor.py` with `config/limits.yaml` unchanged, except that the in-memory copy has `crypto_exempt_symbols` emptied so BTC/USD and ETH/USD obey the 25% cap like every coin (the exemption is the daily sleeve's, ADR-0029; the file is not edited).
- Only 0.5% risk is run; there is no 0.25% dial. A refusal is counted, never retried.

## Benchmark

SPY buy-and-hold over the same dates, with the same starting money ($2,000), from `data/verified/spy_daily.csv` (ADR-0007, ADR-0018). SPY is on the dates of that file inside the window (no exchange calendar is needed). The crypto pot's equity is read at the end of each of those dates' UTC day; a weekend's profit or loss lands in the next SPY date's return. Both curves cover identical dates.

BTC/USD held on the same dates is a second reported line (return, largest drop, CVaR95, beside each version). It is not a gate.

## Pass/fail numbers (fixed now)

The charter gate (`CHARTER.md` s1; ADR-0019, ADR-0035), computed by `engine.grid.verdict` on the daily curves, after costs, over the same dates as SPY:

- Return limb: total return at least SPY's (0 points behind).
- Drop limb: max drawdown at most 0.75 x SPY's.
- CVaR limb: CVaR95 of daily returns at most 0.75 x SPY's.

A version passes if it passes all three limbs at 1x costs and at 2x costs, and its Deflated Sharpe Ratio is at least 0.95. All of this is read at 0.5% risk per trade.

- The count correction: `engine.overfit.dsr_of` on the version's daily returns at 1x costs, with N the number of lines on the intraday attempt list when the result is read (12: I-0001's six and these six, both being day-trading attempts of one family), and the spread of Sharpes taken from the six versions. The daily registry's N is not used and not changed.
- The 2x, 4x, BTC-and-ETH-only and measured-spread runs are not attempts and are not gated, except that 2x is the second cost level of the gate. The attempt count stays 6 for this entry whatever the number of runs.
- The experiment passes if at least one of the six versions passes. Each version is read; none is chosen as a "best" one.
- Fail: no version passes. A limb or a Deflated Sharpe that cannot be computed (for example, too few trades for a Sharpe) is a fail: not known is never a pass.
- Read once. The numbers are written into "Result" once. A rerun after a defect is a new dated entry, and its lines are added to the intraday list again.
- A pass is evidence for a later decision and nothing more. It starts no paper stage and is not a pass of the charter gate for real-money purposes unless a later ADR says so.

## Reported beside the gate (not gated)

Per version, at 1x, 2x and 4x: trades; trades by outcome (target, stop, flat by time, gap through stop); win rate; average R per trade with a 90% bootstrap interval; the cost in R and the fee share of gross profit; a table per coin and a table by calendar year (return, SPY's return, drawdown, trades); the eligible coins a day (median and range); every skip count (range bars missing, no trigger, stop too close, order under the minimum notional, governor refusal); the halt date; the BTC held line; the BTC-and-ETH-only run; the count of coins ever eligible that are now inactive; the measured-spread line, or its absence; after-tax return at 24% (`CHARTER.md` s3, ADR-0025); and the survivorship statement above.

## Owner questions this entry depends on

Numbered as in plan spec 36. Answered by the owner on 2026-12-11 (round 11, ADR-0054): test on past data first; a 24-hour day ending at 00:00 UTC; any coin Alpaca trades against USD; its own pot; the pot is $2,000.

Open, with the default this entry takes until the owner says otherwise:

1. Yardstick: the charter gate against SPY with a Deflated Sharpe of 0.95 and N = 12, BTC held beside.
2. The pot's limits: the stock pot's rules as they stand.
3. A cost floor on the stop: none.
4. Coins: every eligible `<COIN>/USD` of the frozen list.
5. After a pass: nothing is decided.

An answer that differs from a default is a new dated entry, not an edit of this one.

## Known biases (written before the run)

- Survivorship in the universe (above): likely too high, size not known.
- The bars are Alpaca's own crypto venue data. Its volume is far under the whole market's, so the floor is a rank (top 5 a day), not a dollar amount; a bar's high or low may be a print that could not have been traded at the size of a $500 position, so a target may look reached when it was not (direction: too high; size not known).
- The cost assumption is a guess (spread and slippage 5 bps each, confidence 40). The 2x and 4x runs bracket it upward only; the fee is documented. The measured-spread line is the first look and does not gate.
- The window is about 3.8 years (one boom, one bear, one recovery), so every figure has a wide interval.
- The floors, the range lengths and the 23:30 trigger limit are ours, set before any return of the rule is seen (the top-5 rank after one look at the venue's volumes, above). This tests our reading of a range breakout on a UTC day.
- Bars are 5 minutes, so the order of a stop and a target inside one bar is not known. The stop is taken first (conservative).
- No delisting returns, halts, exchange outages or stablecoin depegs are modelled. A coin with missing bars is treated as in "The rule".
- The pot's $500 cap and $10 minimum notional bite harder at $2,000 than on a larger account.

## Isolation (what this run may not touch)

- It writes only `data/intraday/crypto/` (not in git), `results/intraday/` and this file.
- Its attempt lines go to `results/intraday/attempts.jsonl` with `source: "intraday"` and `run: "I-0002"`, never to `log/trials.jsonl`. The daily N and the evidence bar are unchanged by the run; a test proves it (plan spec 36, A10).
- The daily loop, the evidence bar, the forward simulation, the dashboards, the paper run and the day-trading scripts read none of its files (plan spec 36, A10).
- No order of any kind; the only account call is the read-only asset list, and crypto bars need no key. No import of `engine/alpaca_adapter.py` or `engine/ledger_branch.py`. No change to `config/limits.yaml`, `config/costs.yaml`, `config/paper_rules.yaml`, `config/candidates.yaml` or `config/daytrade.yaml`.
- A paper stage is not part of this entry. It is plotted only after the result is in and the owner has decided.

## Result

Run once on 2026-12-11, 18:52 to 19:07 UTC, after PR #238 merged (owner's go: "Runs after 238 merges"), with `python3 scripts/crypto_intraday_run.py --account 2000`. 288 requests. Full figures: `results/intraday/report-I-0002.json`, `results/intraday/manifest-I-0002.json`; six attempt lines in `results/intraday/attempts.jsonl` (intraday list now 12: I-0001 and I-0002).

**The experiment fails.** Every version fails a limb of the charter gate at 1x and at 2x costs, and no Deflated Sharpe reaches 0.95.

- Window replayed: 1,400 UTC days, 2021-02-02 to 2024-12-02 (baseline 2021-02-01; 965 SPY dates). Universe drawn 2026-12-11: 33 of 73 listed coins kept; 20 with 5-minute bars. Eligible coins a day (top 5 by volume): median 5, range 2 to 5; none ever eligible and now inactive.
- SPY over the window: +69.41%. BTC held (shown beside, gates nothing): +185.80%, largest drop 76.7%.

| Version | Trades (1x) | Win rate | Avg R (90% interval) | Return 1x | Return 2x | Deflated Sharpe |
|---|---|---|---|---|---|---|
| CORB-060-1R | 198 | 0.515 | -0.300 (-0.419, -0.184) | -19.14% | -19.80% | 0.000 |
| CORB-060-2R | 175 | 0.389 | -0.239 (-0.421, -0.058) | -11.93% | -14.82% | 0.006 |
| CORB-120-1R | 218 | 0.509 | -0.210 (-0.316, -0.101) | -18.57% | -19.30% | 0.000 |
| CORB-120-2R | 299 | 0.398 | -0.122 (-0.254, 0.016) | -11.83% | -15.00% | 0.019 |
| CORB-240-1R | 244 | 0.500 | -0.205 (-0.312, -0.099) | -21.40% | about -22% | 0.000 |
| CORB-240-2R | 332 | 0.392 | -0.122 (-0.242, 0.001) | -17.22% | about -19% | 0.009 |

- Costs: cost per trade 0.26 to 0.39 R at 1x; the fee took 22% to 45% of gross profit.
- Measured half spread (a first look; never gates, ADR-0044): BTC 5.6 bps and ETH 5.5 bps against the assumed 5; the other 12 measured coins 11 to 67 bps (AAVE 67, BCH 43, DOT 31).
- BTC and ETH only (beside, never gates): -11% to -18% for every version.
- Reading: on these past bars the range breakout lost money before and after costs, in every version, while SPY rose and BTC held rose more. This is evidence for the owner's later decisions and starts or stops nothing by itself; the crypto paper stage (spec 37) was built beside this run on the owner's word and is not gated by it (ADR-0056).
