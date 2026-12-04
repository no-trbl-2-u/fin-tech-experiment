# Rapid "pennies per trade" trading for a small retail account: research pass (2026-12-04)

Reference material only (ADR-0001). Web research by a subagent. Most claims come from search summaries; full pages were not opened, so exact figures need spot-checks.

**Verdict (subagent inference): not viable as a profit strategy on about $2,000. Confidence 88.**

## Retail day-trader outcomes (strong evidence)
- **Barber, Lee, Liu, Odean, Taiwan 1992-2006:** about 15-20% of day traders beat the market in a given year; most lose. In aggregate, day traders lose.
  - https://faculty.haas.berkeley.edu/odean/papers/day%20traders/day%20trading%20and%20learning%20110217.pdf
  - https://ideas.repec.org/a/oup/rasset/v10y2020i1p61-93..html
- **Chague, De-Losso, Giovannetti, Brazil:** 97% of those who kept going for more than 300 days lost money; 1.1% earned more than the minimum wage.
  - https://econpapers.repec.org/RePEc:spa:wpaper:2019wpecon47
- **ESMA 2018:** 74-89% of retail CFD accounts lose money. Weak relevance: CFDs are a different product.
  - https://www.esma.europa.eu/node/84933

## Why pennies per trade is hard
- **Speed:** professional firms compete in milliseconds. Arbitrage windows shrank from a median of 97 ms (2005) to 7 ms (2011).
  - https://www.nber.org/system/files/working_papers/w29011/w29011.pdf
- **Spread (inference):** buying at the ask and selling at the bid costs about as much as the target gain. Limit orders tend to fill when the price is about to move against you.
- **Wash-sale rule:** losses can't be deducted if the same stock is rebought within 30 days before or after the sale.
  - https://www.investor.gov/introduction-investing/investing-basics/glossary/wash-sales
- **Tax (general knowledge, not sourced):** short-term gains are taxed as ordinary income.

## Alpaca and rules
- **Day-trading rule:** FINRA's replacement of the $25k pattern-day-trader rule (SR-FINRA-2025-017) takes effect June 4, 2026, phasing in to Oct 20, 2027. Alpaca's own date was not verified.
  - https://www.finra.org/rules-guidance/notices/26-10
- **Fractional orders:** market, limit, stop and stop-limit, day orders only. Extended hours work for fractional limit orders only. Alpaca's documents conflict on this; verify on the paper account.
  - https://docs.alpaca.markets/docs/fractional-trading
- **Paper fills are optimistic:** Alpaca's docs say paper trading leaves out latency slippage, queue position, market impact and fees. A paper test can't validate spread capture.
  - https://docs.alpaca.markets/docs/paper-trading
- **Data:** free real-time data is IEX-only (one exchange). Full-market (SIP) data newer than 15 minutes needs a paid plan.
  - https://docs.alpaca.markets/docs/about-market-data-api
- **API limit:** about 200 requests a minute per account (support page and forum, not confirmed on current docs).

## What a fair test would need
- Tick or quote data, preferably full-market (SIP).
- Spread crossed on every order that fills immediately.
- A latency delay.
- Queue position for limit orders.
- Wash-sale and short-term tax modelled.
- Pre-registration, with every variant tried counted.

Possibly feasible: a lower-frequency intraday rule on SPY or QQQ, with few trades a day and a target move many times the spread. Likely marginal after costs and tax.
