# 36 — A crypto day-trading rule is tested once on past 5-minute crypto bars, after fees, before any crypto day-trading paper order

> A costed replay of a range-breakout rule on every Alpaca coin
> priced in US dollars that clears a data floor, over a 24-hour
> UTC day that ends flat at 00:00 UTC, in six versions, on past
> 5-minute bars dated on or before 2024-12-02, on a virtual
> $2,000 pot of its own, scored against SPY on the charter gate
> and beside BTC held. Its attempts go on the intraday list,
> apart from the daily trial registry. A paper stage is not part
> of this spec.

## Why

On 2026-12-11 the owner asked to add crypto to the day-trading
track and answered six questions
(`docs/interview/round-11.md`, recorded as ADR-0053, Proposed):
test on past crypto bars first; a 24-hour day that ends flat at
00:00 UTC, when the daily limits reset; any coin Alpaca trades
against US dollars; its own pot, separate from the stock pot;
that pot is $2,000. ADR-0053 item 1 puts the past-data test
before any crypto day-trading paper order, "the plan 29 pattern".
This spec is that test.

Why it is a test and not a build-and-see: Alpaca takes 0.25% a
side on a crypto market order (`config/costs.yaml`, crypto
section), so a round trip costs 50 bps in fees plus about 20 bps
of guessed spread and slippage, where a stock pays about nothing
in fees. On a $500 position that is $3.50 a round trip against
$10 at risk a trade. The stock test (I-0001) lost to SPY under the
intraday costs and its sign turned on the assumed costs
(`docs/experiments/intraday-orb-test-2026-12-08.md`, "Result").
Crypto starts with a larger toll. No favourite is given for the
hypothesis; for a prior, the daily crypto result on BTC and ETH
failed the gate's drop limb (ADR-0044) and confidence is 75 that
all six versions here fail. A fail is a result: it closes the
question at the price of one run.

Checked in the code on 2026-12-11:

- **The engine is built for New York sessions.**
  `engine/intraday/clock.py` fixes `OPEN = 09:30`, a 16:00 or
  13:00 close and a 15:55 flat bar; `sim.simulate_day(bars, close,
  range_minutes, target_r)` reads those; `intake.validate_5min`
  accepts bars from 09:30 to 16:00 only and stock `feed=sip`.
- **Crypto data exists as daily bars only.** `engine/fetch.py`
  has `asset_class="crypto"`, a key-less crypto client
  (`_alpaca_crypto_client`) and a 24/7 `SessionClock`, but its
  request builder asks `TimeFrame.Day`. `data/verified/` holds
  `btc_usd_daily.csv` and `eth_usd_daily.csv`. No 5-minute crypto
  bar and no list of Alpaca's coins is in the repo.
- **Sizing is whole shares of a stock.** `sim.size_shares` floors
  to whole shares and `sim.plan_order` builds a `us_equity` order.
  Crypto is fractional (`engine/broker.py`: crypto is always
  fractional).
- **The governor takes crypto orders.**
  `config/limits.yaml` allows the class and lists
  `crypto_exempt_symbols: [BTC/USD, ETH/USD]`, which lifts the
  25% position cap for those two (ADR-0029, the daily sleeve).
  `engine/governor.py` applies the cap, the 0.5% risk limit and the
  drawdown latches to a crypto order as to a stock order.
- **The attempt list is shared and already general.**
  `engine/intraday/attempts.py` writes `results/intraday/attempts.jsonl`
  with `source: "intraday"` and a `run` word (now `I-0001`);
  `engine.trials.check` refuses that source, so a line cannot
  reach `log/trials.jsonl`.
- **Day-trading limits in force for the stock pot** (ADR-0051,
  "caps follow the pot": 0.5% of pot equity at risk a trade, 25%
  of pot equity a position; ADR-0052: no daily trade cap,
  `max_trades_per_day: null`): the daily loss stop (3% of
  equity) and the drawdown latches (15%, 22%) of `config/limits.yaml`
  stay.

The experiment entry, fixed before any bar is seen, is chunk 36.1
(id I-0002 on the intraday list). This spec builds what it needs
and runs it once.

Learning metric this improves: whether a rule type the stock test
could not reach, run around the clock on coins, beats SPY after
fees on the charter gate, with its attempt count on the record. It
changes no limit, no paper rule and no threshold of the evidence
bar.

## Design

### Decisions made upfront (do not ask)

1. **The owner's answers** (round 11, ADR-0053): past data first;
   a 24-hour day that ends at 00:00 UTC with every position flat
   by then and the daily limits reset; any coin Alpaca trades
   against USD, "filtered only by data and liquidity floors the
   plan states"; its own $2,000 pot, apart from the stock pot and
   the daily sleeve (so the pot's equity, cash, latches and loss
   stop are the crypto replay's own).
2. **Past data only.** No bar dated after 2024-12-02 (UTC date) is
   requested, stored or loaded (ADR-0039, `engine.holdout.TUNING_END`).
   The request's end is 23:59:59 UTC on 2024-12-02; the last
   bar is the 23:55 bar of that day. Nothing reads `data/sealed/` or
   `data/forward/`. No day, bar or price beyond that date enters any
   test of the rule.
3. **Paper and simulation only.** No chunk places, cancels or
   changes an order, imports `engine/alpaca_adapter.py` or
   `engine/ledger_branch.py`, or touches a paper account. The only
   account call is the read-only asset list (36.3), and crypto bars
   need no key. **A paper stage is not part of this spec.** It is
   plotted only after the result is in and the owner has decided
   (ADR-0053 item 1, ADR-0048 item 2). The result of this test does
   not start one.
4. **Prices and volume only** (ADR-0012). **Long only**
   (`CHARTER.md` s2; Alpaca cannot short crypto,
   `docs/ACCOUNT-FACTS.md`). **Free data only** (`CHARTER.md` s3):
   Alpaca's crypto history needs no paid plan.
5. **Nothing of the outside pack** is run, installed, imported or
   copied. The rule is written here and in the entry in plain words.
6. **Edit nothing that is shared and decided:** no chunk edits
   `config/limits.yaml`, `config/paper_rules.yaml`,
   `config/candidates.yaml`, `config/costs.yaml`, `config/daytrade.yaml`,
   `engine/trials.py`, `.github/workflows/`, `.claude/settings.json`,
   or pushes `paper-config`, `paper-ledger`, `daytrade-ledger` or
   `daily-sim`. Limits and costs are read, never written.
7. **Prove first** (as specs 24 to 26 and 29): each chunk writes its
   test, sees it fail, then builds. Tests use made-up bars and fake
   clients: no network, no keys, no real price file.
8. **Extend before you add.** What is reused from plan 29's engine,
   what is extended and what is new:
   - Reused unchanged: `engine/intraday/attempts.py` (the list; the
     run word is `I-0002`), the exit rules of `sim._exit` (open
     first, then stop first, a missing bar fills nothing),
     `sim.fill_price`, `sim.tally`, the `Trade` and `Bar` shapes,
     `engine/intraday/score.py` (`score_run`, `score_experiment`,
     the gate through `engine.grid.verdict`, the Deflated Sharpe
     through `engine.overfit.dsr_of`, the bootstrap, year table
     and exposure figures), the `Account` class and replay loop of
     `scripts/intraday_run.py` (latches, entry order, marks), `Pacer`
     and the retry wrapper there, `engine.holdout`, `engine.governor`,
     `engine.broker.load_costs`, `engine.fetch._alpaca_crypto_client`
     and the sha256 meta files of `engine.fetch`.
   - Extended, behind tests that pin the stock behaviour byte for
     byte: `sim.simulate_day` and `sim._exit` take an optional day
     shape (slots, range slots, trigger window, flat slot) that
     defaults to the New York one; `Account.day` takes the day's
     slot list and an asset class; `PacedClient` forwards
     `get_crypto_bars`.
   - New: a UTC day clock, the crypto intake and its 5-minute
     validation, the crypto universe and floors, fractional sizing
     and the crypto cost scaling, the crypto run script and its
     report.
   - Not reused: `engine/daytrade/data.py` and the paper stage's
     code (stock, IEX, live); the stock scan (no gap, no news, no
     opening bell).
9. **No order cap of its own.** ADR-0052's `max_trades_per_day:
   null` is the default: the pot trades every signal that fits its
   cash and caps. The governor's `max_orders_per_day: 50` (25 round
   trips) stays, as in I-0001.

### The universe and survivorship

- **Source** (D?cdt-universe): Alpaca's asset list with
  `asset_class=crypto`, active and inactive, drawn once and frozen
  with its date and sha256 (the pattern of `engine/intraday/universe.py`,
  its own file `results/intraday/universe-crypto-<date>.json`; a
  second draw is refused). A coin is in if its symbol is
  `<COIN>/USD`. Stablecoins (`USDT`, `USDC`, `DAI`, `TUSD`,
  `PYUSD`, `USDG`) are dropped as untradable ranges, each counted.
  Pairs quoted in another coin (`BTC/USDT`) are out: the owner asked
  for coins priced in US dollars.
- **What the list misses** (the bias, stated in the entry, the
  universe file and the result, with a test that compares the words):
  coins Alpaca never listed, or listed and delisted before it
  recorded them, are absent, and many small coins fell to near zero
  before they went. A long-only rule never meets them, so the result
  is probably too high (direction: too high; size unknown; confidence
  60 on the direction). A coin Alpaca listed late joins the test
  only from its first bar, so the list is also tilted toward coins
  that survived to be listed (same direction). A reused or renamed
  symbol may join two histories (direction unknown).
- **How the test handles it, since it cannot fix it:**
  1. Eligibility is decided each day from earlier data only (the
     floors below), never from today's market size or rank, so a
     coin is not in because it is big now.
  2. The delisted check of 36.3 asks Alpaca, for coins it lists as
     inactive, whether it serves their past bars, and counts how many
     coins were ever eligible and are now inactive. It is reported.
  3. A **BTC/USD and ETH/USD only** line is run beside, for every
     version. Those two existed throughout the window and cannot be
     survivors of a later list, so that line carries no
     survivorship tilt. It is reported, never gated, and not an
     attempt.
  4. The result states the bias and the default reading of a pass
     is "evidence for a later decision", as for I-0001.
- **History length.** Alpaca's crypto bars are expected to start in
  2021 (confidence 65; the intake probe records the real first date
  of BTC/USD 5-minute bars). The window is that first date plus 30
  days of warm-up to 2024-12-02, roughly 3.8 years, one boom, one
  bear and one recovery. It is short next to I-0001's 8.8 years, so
  every figure carries a wide interval (the report prints it) and the
  year table splits by calendar year.

### Data floors

All fixed now, from earlier data only (D?cdt-universe; confidence
40: they are guesses, set before any bar is seen, and not tuned):

- A coin is eligible on a UTC day if it has at least 30 full prior
  UTC days of 5-minute bars (warm-up);
- its median daily dollar volume (close x volume, summed over the
  day's bars) over those 30 days is at least $250,000, a light floor
  next to the pot's $500 position (Alpaca's own venue may report
  less volume than the whole market, so the floor stays low);
- at least 95% of the 8,640 five-minute slots of those 30 days have
  a bar (a gap fills nothing, so a coin that trades in bursts cannot
  honour a stop).

Eligibility is counted every day. A median of fewer than 3 eligible
coins a day stops the run before any version is run, and the
session writes a `[needs-user-call]` row in `plan/AUDIT.md`: the
floors are not then changed to fit.

### The rule (D?cdt-rule)

Crypto has no opening bell, no gap and no scan. The nearest copy of
plan 29's rule that needs nothing the market does not offer is a
range at the start of the **UTC day**. For each eligible coin each
UTC day:

1. The day is 288 five-minute bars, 00:00 to 23:55 UTC. The range is
   the first L minutes: its high is the highest high and its low the
   lowest low of those bars (L = 60, 120 or 240).
2. The trigger is the first bar after the range whose close is above
   the range high and which closes at or before 23:30 UTC (the same
   25 minutes before the flat bar that plan 29 leaves).
3. Entry is a buy at the open of the next bar.
4. The stop is the range midpoint, rounded down to the price grid of
   the coin (the cent for a coin over $1, else eight significant
   digits). If the entry open is at or below the stop there is no
   trade; if the stop is under 0.05% of the price below the entry
   there is no trade (`sim.MIN_STOP_FRACTION`).
5. The target is the entry plus T times the risk (T = 1 or 2).
6. The trade ends at the stop, the target, or the open of the 23:55
   bar, whichever comes first. Nothing is held past 00:00 UTC.
7. One trade per coin per day. Long only. A coin whose range bars
   are not all present does not trade that day (counted; the slot is
   not refilled). When two coins trigger on the same bar, the one
   with the larger median dollar volume is sized first, then A to Z.

Exit order inside a bar is I-0001's: the open is checked first (an
open under the stop fills at the open; an open at or above the target
fills at the target), then the stop before the target. Nothing uses
facts from after the bar being decided.

**The grid.** Three range lengths and two targets, six versions, six
attempts:

| Version | Range L | Target T | Attempt |
|---|---|---|---|
| CORB-060-1R | 60 min | 1R | 1 |
| CORB-060-2R | 60 min | 2R | 2 |
| CORB-120-1R | 120 min | 1R | 3 |
| CORB-120-2R | 120 min | 2R | 4 |
| CORB-240-1R | 240 min | 1R | 5 |
| CORB-240-2R | 240 min | 2R | 6 |

The ranges are 4%, 8% and 17% of the day (I-0001 used 1% to 8%).
They are longer than the stock ones because a 5-minute crypto range
is narrower than the toll: at 70 bps a round trip, a trade whose stop
is 0.5% away pays 1.4R in costs before it can win. The entry reports
the cost in R of every trade. No cost floor on the stop is a dial: it
would be a seventh free choice made after seeing that, and the test is
meant to find whether the rule survives the toll as it is. A cost floor
is Q3.

### Costs (D?cdt-costs)

Each fill pays what the crypto section of `config/costs.yaml` says
(read, never written): `fee_taker_bps` 25 (documented: Alpaca crypto
fees tier 1, confidence 90), `half_spread_bps` 5 and `slippage_bps`
5 (guesses, not measured), so 35 bps a fill and 70 bps a round trip
at 1x. The gate is read at **1x and 2x**, where 2x doubles the
spread and the slippage and **leaves the fee alone** (`broker.scale_costs`
doubles the fee too, which would bracket a number that is known, so
the crypto scaling is its own small function). A **4x** run (spread
and slippage times four, the fee unchanged) is reported beside and is
not gated. The fee is on the notional each side, as Alpaca charges
what is received.

I-0001's sign turned on assumed costs, so the report also holds a
**measured-spread line**: if Alpaca serves past crypto quotes, a
sample of 20 days spread over the window gives each coin's median
half spread, shown next to the assumed 5 bps; if it does not, the
report says so. The measured line never gates (ADR-0044: no crypto
number counts until measured; this is the first look).

### Sizing and limits (defaults pending the owner; D?cdt-sizing)

The stock pot's rules as they stand are the defaults. The owner did
not ask about the crypto pot's limits (round 11, "Not asked"), so
each is marked a default, changeable without redoing the build:

- Virtual pot **$2,000** (the owner's answer), starting equity at the
  baseline; cash earns nothing in the gated run (as D122).
- **Risk per trade 0.5%** of pot equity, **position cap 25%** of pot
  equity (ADR-0051: the caps follow the pot, no dollar ceiling),
  fractional quantity floored to 8 decimals; an order under a
  minimum notional of $10 (Alpaca's crypto minimum, to be checked in
  36.5; confidence 50) buys nothing and is counted.
- **No daily trade cap** (ADR-0052, `max_trades_per_day: null`).
- **Daily loss stop 3%** of equity, reset at **00:00 UTC**; de-risk
  at 15% below the peak, halt at 22% below it, as `config/limits.yaml`
  and ADR-0038 have them. A halt is not cleared in the replay (as in
  I-0001, where eight of twelve gated runs ended halted); the report
  gives the halt date.
- Every order carries its stop and passes `engine/governor.py` with
  `config/limits.yaml` unchanged, except that the in-memory copy has
  `crypto_exempt_symbols` emptied so BTC/USD and ETH/USD obey the 25%
  cap like every coin (the exemption is the daily sleeve's, ADR-0029;
  the file is not edited).
- Only 0.5% risk is run: there is no 0.25% dial. A refusal is
  counted, never retried.

### The yardstick (D?cdt-yardstick; Q1)

Default: **the charter gate against SPY is the binding test**
(`CHARTER.md` s1: SPY is the only yardstick, ADR-0018; the same
gate the daily rules and I-0001 face; all three limbs at 1x and 2x
costs), **with the Deflated Sharpe of at least 0.95 as part of the
pass mark** (ADR-0047 term 11, carried over), N being the lines on
the intraday list when the result is read: 12 for this run (I-0001's
six and these six), because both tests are day-trading attempts of one
family. **BTC/USD held on the same dates is a second reported line**
(return, largest drop, CVaR95, beside each version), not a gate: held
BTC failed the gate's drop limb on 2021-2024 (ADR-0044), and a rule that
beats SPY while losing to BTC is still a pass of the charter test.

SPY is on the dates of `data/verified/spy_daily.csv` inside the window
(no exchange calendar is needed). The crypto pot's equity is read at
the end of each of those dates' UTC day; a weekend's profit or loss
lands in the next SPY date's return. Both start with $2,000 on the same
first date.

### Attempts and isolation

Six lines, one per version at 1x costs, go to
`results/intraday/attempts.jsonl` with `source: "intraday"` and
`run: "I-0002"`, never to `log/trials.jsonl` (D?cdt-attempts).
The 2x, 4x, BTC-and-ETH-only and measured-spread runs are not
attempts. Nothing in the daily path reads any new file; the daily
N and the evidence bar do not move (ADR-0047 term 3, applied here).

### Where it runs

One command, on the owner's machine or in a cloud session as for
I-0001 (ADR-0014). Crypto bars need no key; the asset-list read uses
the paper keys through `engine.envkeys` and never prints them. The run
reads the frozen universe and the stored bars, and refuses a second
real run (its own guard file under `results/intraday/`).

### Owner steps (not chunks)

- Accept ADR-0053 (Proposed). Nothing here sends an order, so the
  build chunks do not wait for it.
- Answer Q1 to Q4, or leave their defaults.
- Say "go" in chat for 36.10, the one-time run. Read the result once.
- After the result: decide whether a crypto paper stage is plotted.
  Not before.

### Later (not built by this spec)

- A crypto day-trading paper stage, its pot's ledger and limits file,
  a flatten job at 00:00 UTC, an AI session that runs round the clock
  (ADR-0053 consequences). All wait on the result and the owner.
- Other rules (a prior-24-hour range, a trend filter, maker limit
  orders at 15 bps), more coins by hand, quotes-based costs: each a
  new dated entry with new attempt lines.
- Real money in any form; shorting; news; paid data.
- The sealed window after 2024-12-02, only at the owner's call
  (ADR-0039).

## Contracts

**Isolation** (ADR-0047, applied). Each point has a test, named by
its acceptance id.

- `log/trials.jsonl` and `trials.counts` do not change when the
  crypto run runs; `trials.from_results_dir(results/)` returns the
  same lines with the crypto result files present as absent (A10).
- The forward simulation, `scripts/loop_*.py`, the scorecard, the
  dashboards, the paper run, the day-trading scripts
  (`scripts/daytrade_*.py`, `engine/daytrade/`) and every workflow
  read no path under `data/intraday/crypto/` and no
  `results/intraday/*crypto*` file, and import no module this spec
  adds (A10).
- The new modules import no order path and write only under
  `data/intraday/crypto/` and `results/intraday/` (A10).
- No file names a date after 2024-12-02; the result files pass
  `tests/test_results_holdout.py` (A2, A12).
- `config/limits.yaml` and `config/costs.yaml` are read, never
  written (A6, A7).

**Data.** A crypto bar file is `datetime,open,high,low,close,volume`
with `datetime` in UTC on the 5-minute grid (`YYYY-MM-DD HH:MM`, the
bar's start), plus a meta file (symbol, feed or location as the client
reports it, timeframe, first and last bar, rows, sha256, fetch date).
A day's file holds only the bars Alpaca returned; a slot with no bar
is a gap, counted, never filled.

**Probe.** The intake's first call is one small request for BTC/USD
5-minute bars of one UTC day dated before the end, and a second for
its first available bar. Empty or refused: it stops, writes the answer
to the manifest, fetches nothing else, and exits non-zero.

**Attempt line.** The fields of `engine/trials.py` `FIELDS`, with
`source: "intraday"`, `run: "I-0002"`, `rule` holding the version's
dials, the cost multiplier and `asset_class: "crypto"`, and `key` the
version's name. Append-only.

## Acceptance

- **A1** The experiment entry I-0002 exists before any bar is
  fetched and fixes: the rule, the six versions, the floors, the
  costs and their scaling, the sizing defaults, the yardstick and
  pass mark, the survivorship statement, the attempt count and the
  holdout line; a test checks each heading is present and the
  "Result" section is empty.
- **A2** The crypto intake probes first, fetches 5-minute USD-coin
  bars on the UTC grid with no bar after 2024-12-02, validates them
  on write and on load (ascending, finite positive prices, high not
  under low, volume not negative, on the grid, 00:00 to 23:55 only),
  and refuses a request that ends later, before a client exists.
- **A3** The universe is Alpaca's crypto asset list (active and
  inactive, `<COIN>/USD`, stablecoins dropped and counted), drawn once
  and frozen with date and hash; its file carries the bias statement
  word for word with the entry; the delisted check records how many
  inactive coins Alpaca serves bars for.
- **A4** Eligibility each UTC day uses only data before that day:
  30 prior days, median dollar volume of $250,000 or more, 95% of
  slots present; a test that a bar of the day itself, or later,
  changes no coin's eligibility; the eligible count a day is recorded
  and a median under 3 stops the run.
- **A5** The replay: range from the first L minutes of the UTC day,
  trigger, next-bar entry, midpoint stop, target, flat at the open of
  the 23:55 bar; one trade per coin per day; each skip counted; the
  stock replay's results on made-up bars are unchanged byte for byte
  by the extension; a test per entry and exit case.
- **A6** Costs: each fill pays the crypto fee of `config/costs.yaml`
  and its spread and slippage; the 2x run doubles spread and slippage
  and not the fee; the 4x run is reported only; a test that a $500
  round trip at 1x costs $3.50.
- **A7** Sizing and limits: fractional quantity from the stop
  distance floored to 8 decimals, cut to the 25% cap and to cash;
  every order carries its stop and passes the governor with
  `crypto_exempt_symbols` emptied in memory; the daily loss stop
  resets at 00:00 UTC; a refusal is counted, not retried; an order
  under the minimum notional buys nothing and is counted. Account size
  and risk have no default in code.
- **A8** The scorer builds each version's curve and SPY's on the dates
  of the SPY file with the same starting money, reads the gate at 1x
  and 2x with `engine.grid.verdict`, computes the Deflated Sharpe with
  N from the intraday list, and reads pass or fail exactly as the entry
  fixes it; a figure that cannot be computed is a fail. BTC/USD held on
  the same dates and the BTC-and-ETH-only run are scored beside and never
  gate.
- **A9** The report holds trades by outcome, win rate, average R with a
  90% interval, the cost in R and the fee share of gross profit, the
  per-coin and per-year tables, eligible coins a day, the skip counts,
  the halt date, the BTC held line, the 4x run, the measured-spread line
  (or its absence), after-tax return, and the survivorship statement.
- **A10** Static and run tests: the six attempt lines carry
  `source: "intraday"` and `run: "I-0002"`, and writing them leaves
  `log/trials.jsonl` byte for byte unchanged; no daily-path file or
  workflow names a crypto-intraday path or imports a module this spec
  adds; the new modules import no order path and write only their two
  folders.
- **A11** One command runs the whole test (probe, universe, bars,
  eligibility, six versions at 1x and 2x, the beside runs, the scorer
  and the report), refuses a second real run, and has a dry run on a
  short window that writes no attempt line, no report and no universe
  file.
- **A12** The run happened once: six attempt lines appended,
  results and manifest under `results/intraday/`,
  `tests/test_results_holdout.py` passes over them, the entry's
  "Result" is filled once from the result files,
  `docs/experiments/README.md` names the entry and the intraday count,
  and no paper rule, limit, candidate or ADR status changes.

## Open questions

Each is the owner's. Where the question is about the owner's own
money, risk or charter, no favourite is given (interview rule 12); the
default is what the build takes until the owner says otherwise.

1. **Yardstick.** Which test decides pass or fail? Default: the charter
   gate against SPY, with the Deflated Sharpe at 0.95 and N counting the
   whole intraday list (12), BTC held shown as a second line. Options:
   (a) that default; (b) the gate against BTC held instead of SPY
   (a coin test judged by coins; note `CHARTER.md` s1 names SPY the
   only yardstick, so this needs the owner's word and an ADR); (c) must
   beat both; (d) N counting only these six (a weaker correction).
2. **The pot's limits.** Default: the stock pot's rules as they stand
   (0.5% risk, 25% position cap, no trade cap, 3% daily loss stop,
   the drawdown latches). The owner may set the crypto pot's own,
   for example a wider cap or a different loss stop; the run takes
   them as arguments of the limits it is given, so a change is a rerun
   of the entry, not a rebuild.
3. **A cost floor on the stop.** Default: none (every version takes
   every signal and the report shows the cost in R). Option: skip any
   trade whose planned loss is under its own round-trip cost; it would
   be a seventh dial and a second entry.
4. **Coins.** Default: every eligible `<COIN>/USD` of the frozen list
   (the owner's answer). Option: add a top-N by prior dollar volume;
   not taken, since the owner chose any coin.
5. **After a pass.** Default: nothing is decided; a pass is evidence
   for a later decision, a fail closes the experiment as logged. A paper
   stage is plotted only after the result and the owner's word.

Engineering, for review (no answer needed to build): `D?cdt-rule`,
`D?cdt-universe`, `D?cdt-costs`, `D?cdt-sizing`, `D?cdt-yardstick`,
`D?cdt-attempts`.

## Conflicts and ordering

- Plan 29's engine is built and its one run is done; this spec adds
  files and extends `engine/intraday/sim.py`, `scripts/intraday_run.py`
  (a forwarding method) and `engine/intraday/attempts.py` (a run word
  argument, if one is not already taken) behind tests that pin the
  stock behaviour. A fix to those files from plan 29's review
  (`plan/pending/plot-intraday-hardening.md`) lands first if open; the
  chunk here that edits the same function follows it.
- Spec 20 owns daily crypto in the forward simulation; its chunk 20.8
  (`engine/fetch.py` daily crypto bars in the workflow) is not needed
  here. This spec calls the same client builder and adds a 5-minute
  request of its own.
- Spec 35 (the stock paper stage) owns `engine/daytrade/`,
  `scripts/daytrade_*.py` and `config/daytrade.yaml`; this spec reads
  none of them and no chunk here needs a 35 chunk.
- ADR-0052 (renumbered from the second 0051 by an open pull request)
  is cited by its new number.
- `needs` lists only chunks of this spec. ADR-0053 is Proposed; no
  chunk here sends an order, so none is held.

## Chunks
Measure: 12 open · 0 closed · next A13

No chunk is held. 36.10 is the one run and waits for the owner's
word in chat.

- [ ] **36.1** The experiment entry I-0002 fixes the rule, versions, floors, costs, bias and pass mark before any bar is fetched · S · closes A1 · needs —
  - New `docs/experiments/intraday-crypto-test-<date written>.md`
    (id I-0002; its own line on the intraday list, no number of the
    daily register), `tests/test_crypto_intraday_entry.py`.
  - Fails first: the entry has no "Result" text, names all six
    versions, the floors, the 1x/2x/4x costs, the sizing defaults,
    the yardstick, the bias statement and the holdout line.
- [ ] **36.2** The crypto intake probes, then fetches 5-minute USD-coin bars on the UTC grid up to 2024-12-02 and validates them · M · closes A2 · needs 36.1
  - New `engine/intraday/crypto_intake.py`, `scripts/crypto_intraday_fetch.py`,
    `tests/test_crypto_intake.py`, a `.gitignore` line for
    `data/intraday/crypto/`.
  - Reuses `engine.fetch._alpaca_crypto_client`, `engine.holdout`, the
    meta and hash helpers; `PacedClient` forwards `get_crypto_bars`
    (extended, with a test pinning the stock call). One request class
    with `TimeFrame(5, Minute)`.
  - Fails first: an end after 2024-12-02 is refused before a client
    exists; an empty probe stops with no further call; a bar off the
    grid or after the date fails on load.
- [ ] **36.3** The crypto universe is drawn once from Alpaca's asset list, frozen with its bias, and each day's eligible coins come from earlier data only · M · closes A3, A4 · needs 36.2
  - New `engine/intraday/crypto_universe.py` (the pattern of
    `universe.py`), `engine/intraday/crypto_floors.py`,
    `tests/test_crypto_universe.py`, `tests/test_crypto_floors.py`.
    D?cdt-universe.
  - Fails first: a coin's bar dated the day itself changes nothing in
    its eligibility that day; a stablecoin is dropped and counted; a
    second draw is refused; the bias words match the entry's.
  - The delisted check asks, for inactive coins, whether bars are
    served, one daily and one 5-minute request each.
- [ ] **36.4** The replay runs a range breakout on a UTC day and ends flat at its last bar · M · closes A5 · needs 36.1
  - New `engine/intraday/crypto_clock.py` (288 slots, range slots for
    60, 120 and 240 minutes, trigger window to 23:30, flat bar 23:55);
    `engine/intraday/sim.py` extended (day shape argument, default the
    New York one); `tests/test_crypto_clock.py`,
    `tests/test_crypto_sim.py`. D?cdt-rule.
  - Fails first: one test per entry and exit case of A5 on made-up
    bars, each with its expected fill; a test that the stock results
    on a fixed set of made-up bars are unchanged.
- [ ] **36.5** Each fill pays the crypto fee, spread and slippage, and each order is sized fractionally from its stop and passes the governor · M · closes A6, A7 · needs 36.4
  - `engine/intraday/crypto_sim.py` (costs, `size_units`, `plan_order`
    for `asset_class` crypto), `tests/test_crypto_costs_sizing.py`.
    D?cdt-costs, D?cdt-sizing.
  - Reads `config/costs.yaml` and `config/limits.yaml` (in memory:
    `crypto_exempt_symbols` emptied); writes neither. Account size and
    risk are required arguments.
  - Checks Alpaca's crypto minimum order notional in the docs and
    records it in the entry's notes (default $10 until read).
  - Fails first: a $500 round trip at 1x costs $3.50; 2x leaves the
    fee at 25 bps; a $600 order on a $2,000 pot is cut to $500; a loss
    stop is reset at 00:00 UTC, not midnight New York.
- [ ] **36.6** The scorer reads the charter gate against SPY at 1x and 2x, corrects for the attempt count, and shows BTC held beside · M · closes A8 · needs 36.5
  - New `engine/intraday/crypto_score.py` (the SPY-dated curves, the
    BTC line from the stored 5-minute files, the BTC-and-ETH-only
    scoring), `tests/test_crypto_score.py`; `attempts.py` takes the run
    word `I-0002` if it does not already. D?cdt-yardstick,
    D?cdt-attempts.
  - Calls `engine.grid.verdict`, `engine.metrics`, `engine.overfit.dsr_of`
    and `score.score_experiment` unchanged.
  - Fails first: a made-up version that passes three limbs with a
    Deflated Sharpe under 0.95 reads fail; one with no trades reads
    fail; a weekend's loss lands in the next SPY date's return.
- [ ] **36.7** The report holds every figure beside the gate, the bias statement and the measured-spread line · M · closes A9 · needs 36.3, 36.6
  - `engine/intraday/crypto_score.py`, `tests/test_crypto_report.py`;
    a past-quotes sample of 20 days per coin in
    `crypto_intake.py`, reported only.
  - Fails first: the report lacks a figure the entry lists; a coin with
    no past quotes says so instead of a number.
- [ ] **36.8** Tests prove the daily loop, the dashboards, the paper run, the day-trading scripts and the workflows read nothing of the crypto test, and the attempt lines stay off the daily registry · S · closes A10 · needs 36.7
  - New `tests/test_crypto_intraday_isolation.py` (static reading of
    the daily-path files and workflows, an import check of the new
    modules, six lines written to a temp list leaves a copy of
    `log/trials.jsonl` byte for byte unchanged).
  - Fails first: a planted mention of `data/intraday/crypto` in a copy
    of a daily-path file is caught.
- [ ] **36.9** One command runs the whole test, refuses a second real run, and has a dry run on a short window · M · closes A11 · needs 36.2, 36.3, 36.8
  - New `scripts/crypto_intraday_run.py`, `tests/test_crypto_intraday_run.py`;
    imports `Pacer` and `Account` from `scripts/intraday_run.py` as
    `tests/test_intraday_run.py` does. The dry run takes a window of a
    few days and a few coins and writes nothing final.
  - Fails first: a second real run is refused; a dry run writes no
    attempt line, no report and no universe file.
- [ ] **36.10** The six versions are run once and the result is written into the entry · M · closes A12 · needs 36.9
  - Waits for the owner's word in chat: do not run it, and do not
    start it from the Asap lane, until the owner says go. The owner
    or a session with the owner's go-ahead runs
    `python3 scripts/crypto_intraday_run.py --account 2000`.
  - Writes six attempt lines (run `I-0002`), results and manifest
    under `results/intraday/`, the entry's "Result" once, and one line
    in `docs/experiments/README.md`. If the median eligible coins a day
    is under 3, or the probe is refused, stop and write a
    `[needs-user-call]` row in `plan/AUDIT.md`.
  - A rerun after a defect is a new dated entry with new lines.
  - Reads the result once; plots no paper stage.
