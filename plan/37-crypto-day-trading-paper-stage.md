# 37 — A crypto day trader trades a separate $2,000 paper pot in a daily AI session, with a resting stop on every coin and the pot flat by 00:00 UTC

> A scheduled Claude session, 13:00 to 21:00 UTC every day, picks
> long crypto day trades on any Alpaca coin priced in US dollars,
> writes a decision file for each and sends it only through a
> crypto order script. Each buy gets a resting stop-limit sell;
> the session sells at the target while it runs; a scheduled
> flatten sells everything from 23:55 UTC. The pot is $2,000 of
> virtual money with its own ledger, apart from the stock pot and
> the daily sleeve. Paper only. Built beside plan 36's one
> past-data run, not after it (ADR-0056).

## Why

On 2026-12-11 the owner asked to run the crypto past-data test
(plan 36, chunk 36.10) and, at the same time, to start a crypto
trader on paper, "to test both at the same time"
(`docs/interview/round-11-crypto.md`, questions 8 to 13; ADR-0056,
Proposed). The stock day-trader (plan 35) cannot do it: its
decision file takes only 1 to 5 capital letters, its order script
sends `us_equity` brackets of whole shares with a `day` time in
force, and Alpaca has no bracket order for crypto. The owner's
answers:

- Run the AI session in the busiest 8 hours of the day; consider
  hourly short sessions later if usage allows (Q10).
- Exits: a resting stop and a watched target (Q11).
- Any Alpaca coin, since Alpaca's crypto fee is a percentage (Q12).
- Its own $2,000; 0.5% risk a trade, 50% position cap (Q9, Q13).
- Judged against SPY on the charter gate, BTC held beside (Q8).

## What exists

- **The stock pot's machinery** (plan 35), mapped 2026-12-11:
  - `engine/ledger.py` and `scripts/daytrade_ledger.py`: a
    hash-chained JSONL ledger that travels on its own branch,
    append-only, never forced. The branch name is a fixed key of
    `engine/daytrade/config.py`, so a second pot needs it as a
    parameter (about 90% reusable).
  - `engine/daytrade/pot.py`: the pot's cash, equity, latches and
    caps from its own ledger, never the account. Float math that
    is symbol-agnostic; "today" is the New York date (about 70%).
  - `engine/daytrade/decision.py`: a 7-key decision file. The
    symbol pattern `[A-Z]{1,5}` and whole-share sizing refuse a
    coin (about 75% reusable).
  - `scripts/daytrade_order.py`: refusal records, ledger-first
    writes, `status` and `refresh`. The market clock, entry window,
    `asset_class` and bracket call are stock-only (about 50%).
  - `engine/alpaca_adapter.py`: `submit()` already sends crypto
    market orders with `gtc` and maps `BTCUSD` to `BTC/USD`.
    `submit_bracket` and `_bracket_reasons` are stock-only.
    `positions_by_prefix` sums a prefix's own fills from the order
    list, so pots in one account stay apart.
  - `scripts/daytrade_flatten.py`: cancels the prefix's orders and
    sells its positions; its time gate is the New York close and it
    refuses a fractional quantity (about 40%).
  - The day-trader skill: the order cycle, the never list and the
    helpers carry over; scan, news and filings are stock-only.
- **Crypto pieces of plan 36:** `engine/intraday/crypto_universe.py`
  (Alpaca's coin list, stablecoins dropped), crypto bars through
  `alpaca-py` (no key needed), fractional sizing in
  `engine/intraday/crypto_sim.py`, the crypto costs in
  `config/costs.yaml`.

The smallest version on what exists is the stock order cycle with
a crypto decision file, a crypto order path in the adapter, and a
second pot built from the same pot code with parameters. A new
flow is only the exit handling (no bracket) and the UTC clock.

## Design

### Decisions made upfront (do not ask)

1. **Separate pot, same account.** One Alpaca paper account holds
   the daily sleeve, the stock pot and this pot. This pot's orders
   carry the client order id prefix `cdt-`; its ledger records carry
   `broker: "alpaca_paper_cdt"`; its ledger lives on the branch
   `crypto-ledger`. Positions are counted from the pot's own fills
   (`positions_by_prefix`), never from the account's position list
   (the daily sleeve may hold BTC/USD or ETH/USD).
2. **The crypto day is the UTC day.** Daily limits reset at
   00:00 UTC; the session window is 13:00 to 21:00 UTC; entries stop
   at 20:30 UTC; the flatten acts from 23:55 UTC (D?cpt-clock).
3. **Orders.** A buy is a market order, `gtc`, with a fractional
   quantity. When the fill is recorded, the script sends a `gtc`
   `stop_limit` sell of the quantity the pot actually holds: Alpaca
   takes a buy's fee in the coin, so the pot holds the filled
   quantity less 0.25% (D?cpt-exits). The stop-limit's limit price
   is the stop less a band of 1% (a dial, `stop_limit_band_pct`),
   so a gap through the stop still sells unless the price falls
   more than 1% below it inside the bar; a stop-limit that does not
   fill is sold by the session or the flatten. The target is not an
   order: the session checks the latest trade each time it looks,
   and on a price at or above the target it cancels the stop, waits
   for the cancel, then sells at market (`sell-target`).
4. **Coins.** Any coin Alpaca lists as tradable against USD,
   stablecoins (DAI, PYUSD, TUSD, USDC, USDG, USDT) dropped,
   read once a session from the asset list. Owner's rule: any coin
   while the fee is a percentage of the trade (Q12).
5. **Sizing.** Quantity from the stop distance: risk 0.5% of the
   pot's equity, cut to 50% of equity, to the cash left and to
   Alpaca's minimum order notional (read in chunk 37.4; confidence
   50 that it is $10), floored to the coin's quantity increment
   from Alpaca's asset record. The caps follow the
   pot's equity, as for the stock pot (ADR-0051).
6. **Limits.** No daily trade cap. The governor's 3% daily loss stop
   (reset 00:00 UTC) and the 15% and 22% drawdown latches, measured
   on this pot. `config/limits.yaml` is not edited: as for the stock
   pot, the pot's own numbers are passed in memory.
7. **The session decides; scripts check.** As for stocks: the AI
   reads bars, quotes and (through helpers) news, writes a decision
   file per trade (symbol, entry, stop, target, reason, inputs,
   written_at), and only `scripts/crypto_order.py` sends anything.
   Long only. The script refuses outside the window, under a latch,
   on a stale quote (over 60 s), on an ask more than 10% of the risk
   above the entry, or when sizing gives less than the minimum.
8. **Who runs it.** Two scheduled Claude tasks the owner arms (as
   35.11 did for stocks): the session daily at 13:00 UTC; the
   flatten daily at 23:55 UTC. No GitHub Actions minutes are used.
   Before arming, one dry session (no order sent) and one session
   with paper orders on the owner's go.
9. **Yardstick and gate.** The paper stage is charter stage 3 for
   this pot: at least a month on live prices and 30 paper fills; a
   plumbing and gross-failure check, not an edge test; drawdown at
   most 75% of SPY's on the same dates; return shortfall inside the
   tracking-error interval. BTC held on the same dates is reported
   beside (owner, Q8). An experiment entry fixes these before the
   first order.

### Isolation

The stock day-trader, the daily loop, the paper run and the
dashboards read nothing of the crypto pot; the stock pot's
`dt-` orders and the crypto pot's `cdt-` orders never mix; the
stock day-trader still refuses a coin. The plan 36 run reads
nothing of this pot.

### Owner steps (not chunks)

- Accept ADR-0056 (Proposed).
- Say go for the first session with paper orders (37.11).
- Arm the two scheduled tasks (37.11 writes them; the owner
  approves).

### Later (not built by this spec)

- Hourly short sessions round the clock, if usage allows (Q10).
- Maker (limit) entries at the lower fee.
- Any real-money crypto order: a later ADR after the charter gates.

## Contracts

- `config/crypto_daytrade.yaml`: pot_usd 2000, risk_pct 0.5,
  max_position_pct 50, session 13:00–21:00 UTC, last entry 20:30
  UTC, flat_from 23:55 UTC, stop_limit_band_pct 1.0, fee_taker_bps
  25, prefix `cdt-`, broker `alpaca_paper_cdt`, ledger branch
  `crypto-ledger`, stablecoins list.
- Decision file: the stock 7 keys; symbol `<COIN>/USD` (`[A-Z0-9]{1,10}/USD`);
  prices as decimal numbers with up to 8 places, stop < entry <
  target; path `data/cryptotrade/decisions/<UTCdate>-<n>-<COIN>.json`.
- Ledger records: as the stock pot's (`decision`, `order`, `fill`,
  `refusal`, `flatten_run`), plus `stop_placed`, `stop_cancelled`,
  `target_sell`; fill quantities are decimal strings.
- Session note: `data/cryptotrade/sessions/<UTCdate>.md`, copied to
  `docs/experiments/crypto-sessions/<UTCdate>.md`.

## Acceptance

- **A1** The experiment entry for the crypto paper stage exists
  before any crypto paper order: the pot, limits, session hours,
  exits, coins, costs, the stage 3 gate, BTC held beside, what
  counts as a gross failure, and the known biases (crypto prices
  are Alpaca's own venue only; one session a day misses 54% of the
  day's volume).
- **A2** `config/crypto_daytrade.yaml` and its loader: every key
  above, validated (UTC times in order, percentages in range, the
  prefix and broker differ from the stock pot's); a test that the
  stock pot's config and loader are unchanged.
- **A3** The pot: cash, equity, latches and caps from its own
  ledger, with fractional quantities, the buy fee taken in the coin,
  the sell fee in dollars, and the day split at 00:00 UTC; a test
  that the stock pot computes the same as before on its recorded
  ledgers.
- **A4** The crypto decision file and sizing: a coin symbol, 8-place
  prices, long only; quantity from risk, cut to the 50% cap, cash
  and the minimum notional (read from Alpaca's docs and recorded
  with its source); the coin list from Alpaca's assets, stablecoins
  dropped.
- **A5** The adapter sends a crypto market buy (`gtc`, fractional),
  a `gtc` stop-limit sell for a given quantity, cancels by id, and
  counts a prefix's fractional position from its own fills; a stock
  bracket is unchanged; nothing in it can send an order outside
  paper.
- **A6** `scripts/crypto_order.py buy|sell-target|status|refresh`:
  every refusal of the Design written as a ledger record; a buy's
  fill places the resting stop for the held quantity; `sell-target`
  cancels the stop and confirms the cancel before the market sell;
  `refresh` re-places a stop that is missing for a held coin.
- **A7** `scripts/crypto_flatten.py` acts only from 23:55 UTC to
  23:59:59 UTC: cancels every `cdt-` order, waits for the cancels,
  sells every `cdt-` coin (fractional) and records a `flatten_run`;
  after 00:00 UTC it only looks. `scripts/crypto_ledger.py pull|push`
  moves the ledger on `crypto-ledger`, never forced.
- **A8** The crypto trader skill
  (`.claude/skills/crypto-trader/SKILL.md`): the window, how coins
  are found (movers by 5-minute bars, dollar volume), helpers for
  news only, the decision file, orders only through the script, a
  look at each open position at least every 15 minutes, the target
  sell, the session note, a dry mode that sends nothing, the never
  list; a test pins its scripts and limits.
- **A9** The day's report: trades, fills, fees, the pot's equity,
  the reconcile of the ledger against the account's `cdt-` orders,
  SPY and BTC held on the same dates.
- **A10** Isolation tests: the daily loop, the paper run, the stock
  day-trader scripts, the dashboards and the plan 36 run read
  nothing of the crypto pot; the stock pot ignores `cdt-` records
  and the crypto pot ignores `dt-` ones; the stock day-trader still
  refuses `BTC/USD`.
- **A11** One dry session, then one session with paper orders on
  the owner's go, both recorded in the entry; the two scheduled
  tasks written and armed by the owner.

## Open questions

Each is the owner's; the default is what the build takes.

1. **Hourly sessions.** Default: one 8-hour session a day. Later,
   if usage allows, short sessions every hour round the clock (Q10).
2. **Stop-limit band.** Default 1% below the stop. A wider band
   fills more surely on a gap and at a worse price.
3. **News for coins.** Default: Alpaca news by symbol through a
   helper, as for stocks; there are no filings for coins.
4. **The minimum order notional.** Default $10 until 37.4 reads
   Alpaca's figure.

## Conflicts and ordering

- ADR-0054 item 1 (past data first) is replaced for paper orders by
  ADR-0056 item 1; plan 36 is otherwise unchanged and its 36.10 run
  does not wait on this spec, nor this spec on it.
- 37.2, 37.3, 37.5 touch `engine/daytrade/` and
  `engine/alpaca_adapter.py`, which plan 35's open chunks also touch:
  each change keeps the stock behaviour by a pinned test.
- `needs` names only chunks of this spec.

## Chunks
Measure: 11 open · 0 closed · next A12
Rough total: about 2 days of building (confidence 35).

- [ ] **37.1** The experiment entry for the crypto paper stage fixes the pot, limits, hours, exits, coins, costs and the stage 3 gate before any order · S · closes A1 · needs —
  - New `docs/experiments/crypto-paper-stage-<date written>.md`,
    a row in `docs/experiments/README.md`,
    `tests/test_crypto_paper_entry.py`.
- [ ] **37.2** The crypto pot's config file and loader, with the stock pot's config pinned · S · closes A2 · needs 37.1
  - New `config/crypto_daytrade.yaml`, `engine/cryptotrade/config.py`,
    `tests/test_crypto_trade_config.py`.
- [ ] **37.3** The pot accounts fractional coins, the fee in the coin and the UTC day, with the stock pot unchanged · M · closes A3 · needs 37.2
  - `engine/daytrade/pot.py` takes the broker, the day's time zone
    and fractional quantities as parameters (stock defaults kept),
    or `engine/cryptotrade/pot.py` wraps it;
    `tests/test_crypto_trade_pot.py`, the stock pot's tests green.
- [ ] **37.4** The crypto decision file, fractional sizing and the coin list · M · closes A4 · needs 37.2
  - New `engine/cryptotrade/decision.py`, `engine/cryptotrade/coins.py`;
    Alpaca's minimum order notional read and recorded in
    `docs/ACCOUNT-FACTS.md`; tests.
- [ ] **37.5** The adapter sends crypto market buys, resting stop-limit sells and cancels, and counts fractional positions by prefix · M · closes A5 · needs 37.3
  - `engine/alpaca_adapter.py` (new crypto methods; stock bracket
    pinned), `tests/test_alpaca_adapter_crypto.py` with a fake client.
- [ ] **37.6** The crypto order script: buy with its resting stop, the target sell, status and refresh · M · closes A6 · needs 37.4, 37.5
  - New `scripts/crypto_order.py`, `tests/test_crypto_order.py`.
- [ ] **37.7** The crypto flatten at 23:55 UTC and the crypto ledger's branch · M · closes A7 · needs 37.5
  - New `scripts/crypto_flatten.py`, `scripts/crypto_ledger.py`
    (or `daytrade_ledger.py` with a pot argument), tests.
- [ ] **37.8** The crypto trader skill, with a dry mode · M · closes A8 · needs 37.6, 37.7
  - New `.claude/skills/crypto-trader/SKILL.md`,
    `tests/test_crypto_trader_skill.py`.
- [ ] **37.9** The day's report for the crypto pot, with SPY and BTC held beside · S · closes A9 · needs 37.6
  - New `scripts/crypto_report.py` (or `daytrade_report.py` with a
    pot argument), tests.
- [ ] **37.10** Tests prove the stock pot, the daily loop, the paper run, the dashboards and the plan 36 run read nothing of the crypto pot · S · closes A10 · needs 37.8, 37.9
  - New `tests/test_crypto_trade_isolation.py`.
- [ ] **37.11** A dry session, then one session with paper orders on the owner's go, then the two daily scheduled tasks · M · closes A11 · needs 37.10
  - The entry's Result lines; the session and flatten task prompts
    in `plan/pending/37.11.md`; the owner arms them.
