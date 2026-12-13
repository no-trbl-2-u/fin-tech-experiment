# Lane 51: crypto venue all-in cost vs Alpaca, and a retail FX track (2026-12-13)

Reference material only (ADR-0001). Not a decision. Question for the owner: `docs/QUESTIONS.md` Q-VEN-1, Q-FX-1.
Method: 13 Haiku research agents, one source list each, no overlap; plus live public order books pulled by
`scratchpad/ob/books.py` (3 snapshots, 2026-12-13 ~07:40 UTC, Sunday, a quiet hour) and an Alpaca quote read.
Many venue pages returned 403 to the fetchers; rows taken from search snippets carry lower confidence.

## 1. Premise check

Alpaca tier 1 is 0.25% taker / 0.15% maker a side (`config/costs.yaml`, confidence 90). "0.50%" is a taker round trip.
Most US venues charge MORE than Alpaca at under $10K 30-day volume. Only three found charge less.

## 2. Posted fee per side, US retail, under $10K 30-day volume

| Venue | Taker | Maker | Source | Conf |
|---|---|---|---|---|
| Bullish US | 0.005% | 0% | https://www.bullish.com/us/spot ; https://support.exchange.bullish.com/wiki/spaces/BHC/pages/9373547/Understanding+fees | 55 (taker not US-specific) |
| Binance.US | 0.02% | 0% | https://www.binance.us/fees | 80 |
| Crypto.com Exchange | 0.12% | 0.065% | https://crypto.com/exchange-pro/en-US/document/fees-limits (global page, US not confirmed) | 40 |
| **Alpaca (today)** | **0.25%** | **0.15%** | `config/costs.yaml`, docs.alpaca.markets/us/docs/crypto-fees | 90 |
| Bitstamp | 0.40% | 0.30% | https://www.bitstamp.net/fee-schedule/ | 45 |
| IBKR (Paxos/Zero Hash) | 0.18%, min $1.75/order | same | https://www.interactivebrokers.com/en/pricing/commissions-cryptocurrencies.php | 60 |
| Public (API) | 0.60% | - | `research/raw/11` | 80 |
| Schwab | 0.75% | - | https://www.schwab.com/cryptocurrency/trade-crypto | 50 |
| Kraken Pro | 0.80% | 0.40% | https://www.kraken.com/pro/fees | 80 |
| Coinbase Advanced | 0.90% | 0.50% | https://www.coinbase.com/blog/were-lowering-fees-for-many-active-traders-on-coinbase-advanced | 55 (sources conflict) |
| Robinhood (exchange route) | 0.95% | 0.50% | `research/raw/01` | 85 |
| Webull, eToro US | ~1% spread | - | https://www.webull.com/help/faq/11091-Fees-Limits ; https://www.etoro.com/en-us/help/s/article/how-does-etoro-crypto-pricing-work-US | 80 |
| Gemini ActiveTrader | 1.20% | 0.60% | https://www.gemini.com/fees/activetrader-fee-schedule | 85 |
| Uphold | 2.0-3.8% spread | - | https://uphold.com/en-us/get-started/service-fees | 40 |

Zero-fee subscriptions (Kraken+, Coinbase One) exclude Pro/Advanced/API trading (conf 40-65).

## 3. Measured spread and slippage (bps from mid, median of 3 snapshots, buy side)

| Coin | Alpaca spread* | Binance.US spread / $500 buy | Bitstamp | Coinbase | Kraken | Gemini |
|---|---|---|---|---|---|---|
| BTC | 3.2 | 0.1 / 0.4 | 0.0 / 0.0 | 0.0 / 0.0 | 0.0 / 0.0 | 0.7 / 0.4 |
| ETH | 2.5 | 1.0 / 0.6 | 0.1 / 0.0 | 0.1 / 0.8 | 0.1 / 0.0 | 6.1 / 3.0 |
| SOL | 6.4 | 3.4 / 1.7 | 0.2 / 0.1 | 3.4 / 1.7 | 1.7 / 0.9 | 11.8 / 5.9 |
| LINK | 20.4 | 4.1 / 3.5 | 4.5 / 2.3 | 1.4 / 2.7 | 2.1 / 1.1 | 18.4 / 9.2 |
| DOGE | 32.7 | 4.1 / 2.0 | 0.6 / 0.3 | 4.1 / 2.5 | 0.9 / 0.4 | 12.2 / 6.1 |
| AVAX | 60.6 | 6.8 / 5.9 | 1.4 / 0.7 | 3.4 / 3.0 | 3.4 / 1.7 | 8.6 / 4.3 |

*Alpaca: top-of-book quote only (07:45 UTC), top size about $50 on BTC/ETH/SOL, so a $500 order walks the book (not measured).
Bullish book not pulled. One quiet Sunday hour: re-measure across weekdays before relying on it (conf 60 on the pattern).

Finding: on alts, Alpaca's spread costs more than its fee (AVAX 61 bps, DOGE 33 bps vs 1-7 bps elsewhere).

## 4. All-in taker round trip at $500 (2 x fee + 2 x half-spread/slippage), bps

| Venue | BTC | SOL | AVAX | In R at a 0.5% stop |
|---|---|---|---|---|
| Binance.US | ~5 | ~7 | ~16 | 0.1R |
| Alpaca | ~53+ | ~56+ | ~110+ | 1.1R (BTC) to 2.2R (AVAX) |
| IBKR ($1.75 min) | ~70 | ~70 | n/a | 1.4R |
| Bitstamp | ~80 | ~80 | ~81 | 1.6R |
| Kraken Pro | ~160 | ~162 | ~163 | 3.2R |
| Coinbase Advanced | ~180 | ~183 | ~186 | 3.6R |
| Gemini | ~241 | ~252 | ~249 | 4.8R |

## 5. Where US volume is

The Block, USD-supported spot volume "as of Nov 1, 2026": Coinbase $32.0B, Kraken $19.1B, Crypto.com $9.8B, Bitstamp $4.2B,
Binance.US $0.76B, Gemini $0.58B (https://www.theblock.co/data/crypto-markets/spot/usd-support-exchange-volume, conf 45).
Most US volume sits on venues that charge MORE than Alpaca at small size. Volume follows liquidity and trust, not entry-tier fees.
Reddit threads on what small algo traders use: not reachable (blocked).

## 6. Access limits (the "legal check")

- Binance.US blocks: AK, AS, CT, GA, GU, ME, MP, NY, NC, ND, OH, OR, TX, VI, VT, WA; WI crypto-only (https://support.binance.us/en/articles/9842798, dated 2026-11-04, conf 80). USD ACH restored 2025-05-29 (conf 70).
- Kraken: not NY, ME (conf 70). Crypto.com US: not NY (conf 45). Schwab: not NY, LA. eToro: not NV, HI. Gemini: all 50 states (conf 60).
- Bullish US state list: not found.
- No venue found offers a paper/testnet that mirrors its own book; paper testing would stay on Alpaca with the new fee in `SimBroker`.

## 7. Crypto futures route (partial)

Kraken Derivatives US perps live since 2026-06-15 (BTC, ETH, SOL, XRP, ADA, LINK, DOGE, LTC, AVAX; 8-hour funding)
(https://blog.kraken.com/product/kraken-derivatives-us/first-cftc-regulated-perpetual-futures-for-us-traders, conf 80).
Coinbase nano BTC 0.01 BTC/contract (conf 50). Fees and margins: not retrieved (cmegroup.com and coinbase.com 403).
Leverage products: outside the charter's long-only cash scope unless an ADR says otherwise.

## 8. FX track

| Fact | Source | Conf |
|---|---|---|
| US retail spot FX only via CFTC-registered RFED/FCM; NFA counts 4 RFEDs (2026-11-30) | https://www.nfa.futures.org/registration-membership/membership-and-directories.html | 85 |
| Min deposit 2% majors, 5% others; USD/MXN is 5% (max 20:1) | 17 CFR 5.9; https://www.nfa.futures.org/members/member-resources/files/forex-regulatory-guide.html | 90 |
| FIFO, no hedging (NFA 2-43) | https://www.nfa.futures.org/rulebooksql/rules.aspx?RuleID=RULE+2-43&Section=4 | 90 |
| Alpaca has no spot FX | https://docs.alpaca.markets/us/docs/local-currency-trading-lct | 85 |
| OANDA US: no minimum deposit, trades from 1 unit, v20 REST API 120 req/s, free practice account, candles back to 2005 | help.oanda.com/us ; developer.oanda.com/rest-live-v20 | 60-85 (US API eligibility not stated) |
| OANDA US spread EUR/USD 1.4 pips; USD/MXN spread not published | https://www.oanda.com/us-en/trading/our-pricing/ | 60 |
| tastyfx (ex-IG US): 0.8 pip EUR/USD; USD/MXN min spread "50" (units unstated); 12% margin; FIX-only API, case-by-case | https://www.tastyfx.com/accounts/pricing/ ; https://www.tastyfx.com/platforms/fix-api/ | 50-80 |
| IBKR IdealPro min USD 25,000 a trade; smaller orders route to odd-lot pricing (not found) | interactivebrokers.com/en/trading/forexOrderSize.php | 60 |
| Profitable retail accounts per quarter: tastyfx 34.5-38.5% (4 quarters to 2026-09-30); FOREX.com 32.6% (Q2 2026) | https://www.tastyfx.com/public-and-risk-disclosures/ ; https://www.forex.com/en-us/terms-and-policies/risk-disclosure/ | 80 / 35 |
| ESMA: 74-89% of retail CFD accounts lose | ESMA 2018 decision notice | 70 |
| Intraday FX patterns exist (fix-time dollar moves, W-shape) but no source gives effect sizes net of retail costs | Krohn, Mueller & Whelan 2018 WP | 50 |

The owner's example, $10 to $11 of pesos in an hour, is a +10% move. USD/MXN hourly moves are about 0.1% on a typical hour
(confidence 50, from memory; the hourly data pull failed: Dukascopy timed out, Yahoo blocked). A 10% hour is about a 100x outlier.
Retail FX profit comes only through leverage (20:1 on MXN), which also multiplies the 65% of accounts that lose.

Not done: the USD/MXN hourly-move vs spread backtest. Needs an OANDA practice account API key (owner creates the account) or
another reachable 1-minute FX source.

## 9. Addendum 2026-12-13: USD/MXN move sizes, measured

Source: ECB reference rates via https://api.frankfurter.dev (daily, 519 days, 2024-11-29 to 2026-12-11; confidence 85 on the data,
it is one fixing a day, not a tradable price). Hourly data still not reachable (Dukascopy tunnel closed).

| Measure | Value |
|---|---|
| Daily absolute move, median / mean | 0.34% / 0.44% |
| Daily absolute move, 95th percentile / largest | 1.11% / 2.59% |
| Days with a 10% move | 0 of 518 |
| Hourly move implied by daily volatility / sqrt(24), mean absolute | about 0.10% (a model, not a measurement; confidence 55) |

Retail USD/MXN spread: not published by OANDA; tastyfx lists a minimum of "50" (if pips, 0.0050 MXN, about 2.5 bps; confidence 40).
At about 10 bps an average hour, a round trip costs roughly a quarter to a half of a typical hour's move before any edge.
On $2,000 without leverage an average hour moves about $2. At the 20:1 cap ($40,000) it moves about $40, and the largest day
in two years (2.59%) would cost about $1,040; a 5% move would take the whole $2,000.
