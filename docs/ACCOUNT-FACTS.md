# Account facts

Read-only checks through the Robinhood connector. Account numbers are not recorded here. Settings can change at any time, so re-check before relying on one.

| Fact | Value | Source | Checked |
|---|---|---|---|
| Accounts visible to the agent | Two individual, self-directed accounts, both active | `get_accounts` | 2026-12-02 |
| Main account | Default account, margin type. The agent can read it and cannot trade in it. | `get_accounts` | 2026-12-02 |
| Agent account | Nicknamed "MCP", limited-margin type. The only account the agent can trade in. | `get_accounts` | 2026-12-02 |
| Options level | None on either account | `get_accounts` | 2026-12-02 |
| Trade approvals on the agent account | Off: trades do not need the owner's manual approval. Only the owner can change this, in the Robinhood app. | `get_trade_approval_setting` | 2026-12-02 |

## What this settles

- An outside agent cannot trade in the owner's main account. The "same account" option in Q1 does not exist on Robinhood; holdings in the main account are out of the agent's reach by design.
- Phone approval of every trade is a setting, and it is currently off. Robinhood's support pages say "certain trades may still require approval" without saying which (`research/raw/03-robinhood-agentic-mcp.md`).

## Not yet checked

- Which account holds the Anthropic shares, balances, and crypto status (not needed yet).
- Whether shorting is possible in a limited-margin agent account.
- The Agents Agreement and Agentic Account agreement.
- Day-trading and settlement rules as applied to the agent account.
- Which crypto fee route applies.

## Alpaca (practice account first, ADR-0004)

Read on 2026-12-03 from Alpaca's docs (through the Alpaca docs tool), the Customer Agreement PDF (version V26.2026.07, opened and read in full as text), the Risks of Automated Trading PDF, and Alpaca's status page. Pages read through a summarising fetch are marked as such. Nothing here is from an Alpaca account of ours; no keys or account numbers were used. Confidence is 0 to 100.

| Fact | Value | Source (URL) | Checked (2026-12-03) | Confidence 0-100 |
|---|---|---|---|---|
| Agreement allows API trading | The account is "self-directed". Alpaca "provides trading and brokerage services through the Website, the App. and the Application Programming Interface (the 'API')". | https://files.alpaca.markets/disclosures/library/AcctAppMarginAndCustAgmt.pdf (section 4, Authorization) | yes | 90 |
| Agreement and software acting for the owner | "All transactions will be effected only on My order or the order of My authorized delegate." Granting a third party access to place orders is "solely at My risk". | same PDF, section 4 | yes | 80 |
| Third-party control needs paperwork | "In the event that I wish to grant a third-party power and authority over My Account, I will complete a Limited Power of Attorney and Hold Harmless Agreement". Also: "I further agree not to allow any person to trade for My Account unless a trading authorization for that person has been received and approved by Alpaca." | same PDF, sections 16(c) and 10 | yes | 80 |
| Is our AI a "third party" or "person"? | The text speaks of people and firms and does not mention AI or LLMs. Code that we write, run with the owner's own keys, is most naturally the owner's own order through the API. This is a reading, not a ruling. | same PDF; reading is ours | yes | 65 |
| Automated systems | The agreement mentions automated systems only for Alpaca's own side ("automated order entry and execution"), with no clause banning the customer's. | same PDF, section 33 | yes | 85 |
| Alpaca's own warning on automation | "Alpaca initially will only support algorithms that run on your own computer" and the platform "is NOT a high frequency trading platform". It asks for monitoring and alerts. Old text (v1.2020.02). | https://files.alpaca.markets/disclosures/library/RisksAutoTrading.pdf | yes | 70 |
| Alpaca can restrict or close any account | "at any time, at Your sole discretion and without prior notice to Me: prohibit or restrict My ... ability to trade, You may refuse to accept any of My transactions ... and/or You may terminate My Account." | same PDF, section 31 | yes | 90 |
| Alpaca ships an AI-agent tool itself | Official MCP server for "AI assistants like Claude, Cursor, and VS Code". Its notice: "Review all actions proposed by the LLM carefully" and "This server can place real trades". Summarising fetch. | https://github.com/alpacahq/alpaca-mcp-server | yes | 75 |
| Terms of Service (website, API) | Searched for words on algorithms, bots, AI, rate limits and abuse. Nothing relevant found. Text read as a PDF. | https://files.alpaca.markets/disclosures/library/TermsAndConditions.pdf | yes | 80 |
| Crypto Customer Agreement | Searched for the same words. Nothing beyond the same "Automated Systems" wording and the API mention. | https://files.alpaca.markets/disclosures/library/Crypto%20Customer%20Agreement.pdf | yes | 75 |
| Reports of accounts closed for bots | None found (carried over from the practitioner pass). Absence of evidence only. | `research/practitioner-pass.md` section 1 | yes | 50 |
| Paper shorting | Table lists "Short Selling" as supported on paper and live. Borrow fees are "Coming Soon" on paper, so paper shorts cost nothing extra. | https://docs.alpaca.markets/us/docs/paper-trading | yes | 85 |
| Paper crypto | "Paper trading simulates crypto trading as well." Crypto cannot be bought on margin or sold short, on any account. | https://docs.alpaca.markets/us/docs/paper-trading ; https://docs.alpaca.markets/us/docs/crypto-trading | yes | 90 |
| Paper options | Options are documented for the Broker API as levels 1 to 3: level 1 covered call and cash-secured put; level 2 adds long calls and puts; level 3 adds spreads. Whether a paper-only account has a level is a property of the account. ADR-0010 recorded level 3 from a read on 2026-12-02. Not re-read today. | https://docs.alpaca.markets/us/docs/options-trading-overview | page yes; account not re-read | 70 |
| How paper fills work | Orders fill from real-time quotes (NBBO), only once marketable. "Your order quantity is not checked against the NBBO quantities", so an order far bigger than the real liquidity still fills. 10% of the time a fill is partial, with a random size; the rest is re-checked later. | https://docs.alpaca.markets/us/docs/paper-trading | yes | 90 |
| What paper leaves out | Market impact, information leakage, slippage from latency, queue position for resting limit orders, price improvement, regulatory fees, dividends. Our own simulator must add spread, slippage, fees and dividends. | same page | yes | 90 |
| Paper start balance and data | $100k default, resettable. A paper-only account gets IEX data only. Wash-trade protection applies on paper too. | same page; https://docs.alpaca.markets/us/docs/user-protection | yes | 85 |
| Pattern day trader rule (PDT) at Alpaca | Alpaca's docs say the PDT designation and the $25,000 minimum are gone, replaced by FINRA's intraday margin rule. But the Customer Agreement says Alpaca may "continue to apply the former day trading margin requirements (including the pattern day trader designation)" during a phase-in, and may change this "without prior notice". Docs and contract disagree on what applies to a given account. Check the account's own flags before relying on either. | https://docs.alpaca.markets/us/docs/the-intraday-margin-rule ; PDF section 32 | yes | 55 |
| Intraday margin rule, small account | No day-trade count. Unmet intraday deficit: call to meet within two business days; after five business days unmet, a 90-day freeze on new debits and new shorts (closing shorts allowed). No call if the deficit is under $1,000 or 5% of equity. | https://docs.alpaca.markets/us/docs/the-intraday-margin-rule | yes | 70 |
| Day trading fractional shares | "Day trading fractional shares counts towards your day trade count." Old wording; may be stale given the new rule. | https://docs.alpaca.markets/us/docs/fractional-trading | yes | 45 |
| Cash account, good-faith, free-riding | Alpaca's docs: "All accounts are opened as margin accounts." A 2023 forum post from Alpaca staff says Alpaca has no cash accounts. So good-faith and free-riding rules for cash accounts are not described by Alpaca. Search snippet only for the forum post; Alpaca's unsettled-funds explainer not opened. | https://docs.alpaca.markets/us/docs/account-plans ; https://forum.alpaca.markets/t/question-regarding-cash-account-day-trading/14796 | docs yes; forum and explainer not verified | 55 |
| Does the PDT or day-trade rule cover crypto? | Alpaca's account protections "do not apply to crypto trading as cryptocurrencies are not marginable", except wash-trade prevention. | https://docs.alpaca.markets/us/docs/user-protection | yes | 80 |
| Crypto fees | Charged on what you receive. Tier 1 (30-day volume under $100,000): maker 0.15%, taker 0.25%. Tier 2 at $100,000: 0.12% and 0.22%. A small account stays on tier 1. A market order is a taker, so about 0.25% per side, about 0.5% per round trip, before spread. | https://docs.alpaca.markets/us/docs/crypto-fees | yes | 90 |
| Sell-side regulatory fees on US equity sells | Read 2026-12-10, rates as of then. **SEC Section 31 fee**: $20.60 per million dollars of sale value = 0.0000206 x trade value, sells only, from 2026-04-04 (advisory 2026-2 of 2026-02-27; it was $0.00 from 2025-05-14 to 2026-04-03, $27.80 from 2024-05-22, $8.00 before; FY2016 to FY2018 and FY2022 rates not read). Alpaca's schedule shows the same $0.0000206 x trade value and it equals `sec_fee_rate_sell` in `config/options.yaml`, so the two agree. **FINRA TAF** on covered equity sales: $0.000195 per share, maximum $9.79 per trade, sells only, from 2026-01-01 (the same figures for 2027 and 2028, then higher); FINRA's filing SR-FINRA-2026-021 pauses it to $0.00 for sales from 2026-10-01 to 2026-12-31 and it resumes 2027-01-01, and Alpaca's schedule (revised 2026-11-17) shows `$0 per share` now, so the pages differ only by that pause. Rates before 2026 were lower (2024: $0.000166, $8.30, from a search summary, not read on FINRA's page; 2016 to 2023 not read). `config/costs.yaml` holds the rate outside the pause, not Alpaca's $0 of the pause quarter. Both are charged on the executed quantity including fractional shares, with no rounding of shares; each fee type is added up per account per day and the day's total is rounded up to the cent. Not in the simulator's term: the FINRA **CAT** fee, $0.000003 per executed share on buys and sells (Alpaca's schedule; 1 share = 1 executed equivalent share), under $0.0001 on a $100 share (about 0.003 bps). Alpaca's regulatory-fees page lists only TAF and CAT for equities and refers rates to the fee schedule; the SEC fee appears on the schedule. Alpaca says the rates are subject to change without notice. | https://docs.alpaca.markets/us/docs/regulatory-fees ; https://files.alpaca.markets/disclosures/library/BrokFeeSched.pdf ; https://www.sec.gov/rules-regulations/fee-rate-advisories/2026-2 ; https://www.sec.gov/rules-regulations/fee-rate-advisories ; https://www.finra.org/rules-guidance/rule-filings/sr-finra-2024-019/fee-adjustment-schedule ; https://www.finra.org/sites/default/files/2026-09/SR-FINRA-2026-021.pdf | 2026-12-10 | 80 |
| Crypto order limits | Market, limit and stop-limit; time in force gtc or ioc; fractional; $200k per order cap; 24/7. Minimum BTC/USD order 0.0001 in the doc's example. | https://docs.alpaca.markets/us/docs/crypto-trading | yes | 80 |
| Crypto US state limits | Yes, state limits exist. The only state list I could open is dated May 2023 and names 25 jurisdictions: CA, CT, GA, ID, IL, IN, IA, KS, KY, ME, MD, MA, MI, MS, MO, MT, NE, NC, ND, OH, RI, SD, UT, VT, WA. A 2022 press release said 49 states except New York. The current page ("as of Oct 9, 2025") returned 404 for me. The lists disagree; the owner's state is not recorded here. Current list not verified. | https://alpaca.markets/support/alpaca-cryptocurrency ; https://alpaca.markets/support/what-regions-support-cryptocurrency-trading | partly | 35 |
| Margin and shorting minimum | "In order to trade on margin or sell short, you must have $2,000 or more account equity." Under $2,000: 1x buying power, no shorting. | https://docs.alpaca.markets/us/docs/margin-and-short-selling | yes | 90 |
| Shorting costs | Easy-to-borrow names (5,000+): $0 locate and borrow fees. Hard-to-borrow: needs a locate in lots of 100, single use, and a daily borrow fee. Margin interest 6.5% a year (5% elite) on overnight debit only. Fractional orders cannot be short. | https://docs.alpaca.markets/us/docs/margin-and-short-selling ; https://docs.alpaca.markets/us/docs/fractional-trading | yes | 85 |
| Individual live account | Individual taxable accounts only, no retirement accounts. Business accounts need $30,000. No minimum deposit for individuals was stated in what I read. | https://docs.alpaca.markets/us/docs/account-plans | yes | 75 |
| Fractional shares | Orders from $1 notional, over 2,000 eligible US equities, qty to 9 decimals, `day` time in force, market orders in normal hours (limit and stop also listed). Check the `fractionable` flag per asset. | https://docs.alpaca.markets/us/docs/fractional-trading | yes | 80 |
| Options approval for a live account | Approval per level (0 to 3) needs income, net worth, experience, objective and an options agreement. Outcomes: approved, lower level, pending review, rejected. Described for the Broker API, so the exact retail form is not verified. | https://docs.alpaca.markets/us/docs/options-trading-overview | partly | 60 |
| Market data, free plan (Basic) | Stocks and ETFs: real-time IEX only; history since 2016; recent SIP data limited ("latest 15 minutes" restriction, so `end` must be 15+ minutes old); 200 historical calls a minute; 30 websocket symbols. Options: indicative feed only. Paid Algo Trader Plus: $99 a month, all exchanges, 10,000 calls a minute. | https://docs.alpaca.markets/us/docs/about-market-data-api ; https://docs.alpaca.markets/us/docs/market-data-faq | yes | 90 |
| IEX vs SIP in practice | IEX is one exchange. Example in Alpaca's FAQ: one day for AAPL, 12,630 IEX trades against 535,134 consolidated. Backtests on IEX volume and prices are not the full market. | https://docs.alpaca.markets/us/docs/market-data-faq | yes | 85 |
| Trading API order rate limit | Not found in what I read. | not verified | no | 0 |
| API incidents in 2026 | Status page (summarising fetch) lists 19 Nov to 1 Dec: stale market data (43 min), missing shares after option assignments (52 min), incomplete options data (3 h 26 min), a Broker API history endpoint 5xx (56 min), planned maintenance 28 Nov (1 h 36 min), delayed options data 1 Dec (18 min). No uptime percentages shown. Search results add: 12 Mar order connectivity, 22 and 29 May brief Trading API disruptions (5 and 9 min), 31 Jul overnight pause, 18 Sep Broker API timeouts, 21 Oct overnight fractional trading disabled, 12 Nov options order rerouting. Several are market-data, options or overnight only. | https://status.alpaca.markets ; https://status.alpaca.markets/incidents/mrxh6c07x8h0 | yes (summary and search snippets, not each incident) | 60 |

### What this settles

- Nothing I read forbids or restricts a self-directed individual from placing orders by program through the API. The agreement names the API as a way to trade, and Alpaca publishes its own MCP server for AI assistants. This does not trigger the "what would change this" line in ADR-0004.
- Alpaca keeps a wide right to restrict or close any account without notice (section 31). That is a standing risk, not a ban.
- Paper trading supports shorting, crypto and (per ADR-0010's read) options. Paper fills are optimistic: no liquidity limit, no slippage, no dividends, no borrow fee. The Alpaca practice account is a second check only, as ADR-0004 says.
- Live shorting needs $2,000 equity. The first stake of $500 (ADR-0006) cannot short.
- Crypto costs about 0.25% per side as a taker on a small account. The 0.15% to 0.25% in the practitioner pass is confirmed.
- Free market data is IEX only, with a 15-minute limit on recent SIP data.

### Still open

- Whether a program driven by an AI model counts as an "authorized delegate" or a "third party" in sections 4, 10 and 16. A written answer from Alpaca support would settle it. I did not contact Alpaca.
- Whether PDT or the new intraday rule applies to a new live account. Read the account's own flags after the owner opens one.
- The current list of US states for crypto, and whether the owner's state is on it.
- Trading API order rate limit; retail options approval form; whether a minimum deposit exists.
- Whether Alpaca's practice account allows shorting in practice: the docs say yes; no test order was placed (not allowed for agents here). The shakedown in Q4 tests it.
- The Alpaca status history before 19 Nov was seen only through search snippets.

### Re-check 2026-12-04 (Q6 pass)

| Fact | Source | Quote | Confidence |
|---|---|---|---|
| Account is self-directed; trading through the API is a stated service | files.alpaca.markets/disclosures/library/AcctAppMarginAndCustAgmt.pdf (v25 2026.06), s.4 | "My Account is self-directed." | 90 |
| Third-party access is at the customer's risk; a third party trading needs a POA | same, s.4 | "My use or My grant of access to My Account to any third party ... is solely at My risk." | 85 |
| Fractional orders cannot be shorted | docs.alpaca.markets/docs/fractional-trading | "We do not support short sales in fractional orders." | 90 |
| Crypto cannot be shorted or bought on margin | docs.alpaca.markets/docs/crypto-trading | "Cryptocurrencies can not be sold short." | 90 |
| Options need account approval; levels 0 to 3 (3 adds spreads) | docs.alpaca.markets/docs/options-trading-overview | "Each customer account has to be approved for options before the first options trade is made." | 80 |
| The $25,000 day-trading minimum is replaced by an intraday margin rule | docs.alpaca.markets/us/docs/the-intraday-margin-rule | "The specific $25,000 equity minimum required to day trade has been removed." | 75 (recent change; effective date not verified) |

Not read: the "Risks of Automated Trading" disclosure, the Terms and Conditions PDF, the options agreement. Reading of the agreement is not a legal opinion.

Consequences for the engine: shorting is impossible with fractional shares (ADR-0023) and on crypto, and needs $2,000 equity live, so the parked shorting switch (Q4) would need whole-share orders. Our own code with our own keys reads as the customer acting; no outside app gets trading access (ADR-0026).

### Questions in `docs/QUESTIONS.md` these facts bear on

- Q6: agreement text read; no ban found; AI-as-third-party reading still open; shorting on paper documented as supported but not tested.
- Q4: $2,000 equity minimum confirmed; paper shorting documented; borrow fees not simulated on paper.
- Q3 and ADR-0013 (unattended orders): Alpaca's own risk notice asks for monitoring and alerts; the MCP server tells users to review LLM actions. No broker rule requires per-order approval.
- ADR-0010 (crypto, options on paper): crypto and options are supported; crypto state eligibility unverified.

### Crypto order sizes (read 2026-12-11, chunk 37.4)

| Fact | Source | Quote | Confidence |
|---|---|---|---|
| Each crypto asset record carries `min_order_size` (BTC/USD "0.0001"), `min_trade_increment` (BTC/USD "0.0001") and `price_increment` (BTC/USD "1"); all crypto is fractionable with per-asset precision | https://docs.alpaca.markets/us/docs/crypto-trading (page "Crypto Spot Trading"), read 2026-12-11 by the lead | the asset fields above, read from the page's example | 85 |
| An order must not exceed $200,000 notional | same | page limit on order size | 85 |
| Order types market, limit, stop_limit; time in force gtc or ioc; no margin, no shorting | same | page's order tables | 85 |

Alpaca's page gives sizes per asset (a coin's minimum and increment), not one dollar minimum. `min_order_notional_usd` ($10) in `config/crypto_daytrade.yaml` is our own floor, not Alpaca's. The engine reads each coin's `min_order_size`, `min_trade_increment` and `price_increment` from the asset list at run time (`engine/cryptotrade/coins.py`).

### Option activity types and the free option quote (read 2026-12-17, chunk 43.6)

| Fact | Source | Quote | Confidence |
|---|---|---|---|
| Non-trade account activity types for options: `OPASN` (option assignment), `OPEXC` (option exercise), `OPEXP` (option expiration); also `OPCA` (option corporate action), `OPCSH` (option cash), `OPTRD` (option trade) | alpaca-py 0.45.0, `alpaca.trading.enums.ActivityType`, read in the installed package 2026-12-17 | the enum members `OPASN`, `OPEXC`, `OPEXP`; names only, the package carries no description text | 80 (names from the client library, not seen on an account activity) |
| A latest option quote on the free `indicative` feed carries `bid_price`, `bid_size`, `bid_exchange`, `ask_price`, `ask_size`, `ask_exchange`, `conditions`, `tape`, `symbol` and `timestamp` (aware UTC); the request is `OptionLatestQuoteRequest(symbol_or_symbols=[...], feed=OptionsFeed.INDICATIVE)` through `OptionHistoricalDataClient.get_option_latest_quote` and both legs go in one request | live read of two SPY contracts through `engine/spreadtrade/quotes.py`, 2026-12-17 after the close | field names as listed; the two legs answered with their own timestamps | 90 |
| A contract record (`TradingClient.get_option_contract`) carries `open_interest` and `open_interest_date` | alpaca-py 0.45.0 `OptionContract` model | field names | 85 |

The reading was made with the market closed, so it says nothing about quote age in market hours; `max_quote_age_s` stays the placeholder until chunk 43.17.
