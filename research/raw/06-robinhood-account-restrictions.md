# Lane 06: Robinhood account types and trading restrictions (checked 2026-12-02)

Method note: robinhood.com support pages were read through WebFetch (small-model summaries) and WebSearch summaries. The `pattern-day-trading` article returned 404 to direct fetch, so the day-trading claims rest on search summaries plus the directly fetched `intraday-margin` article. Treat as secondary until read in a browser.

## Findings
| Claim | Source URL | Conf |
|---|---|---|
| Robinhood says FINRA intraday margin standards replace the Pattern Day Trader rule on June 4, 2026. PDT flags are removed and the $25,000 minimum no longer applies to margin day trading. The $2,000 margin minimum equity still applies. The wording is future tense, so I did not confirm it is live. | https://robinhood.com/us/en/support/articles/pattern-day-trading/ (search summary only) | 60 |
| Intraday margin gives up to 2x the standard margin buying power, only 9:30-16:00 ET, and only with good-for-day orders. It is not available in extended hours or the 24 Hour Market, and cannot be used for GTC or recurring orders. | https://robinhood.com/us/en/support/articles/intraday-margin/ | 85 |
| Intraday margin needs a self-directed individual or joint margin account with at least $2,000 equity. It is NOT available for retirement, custodial, managed, trust, or agentic accounts. | same | 85 |
| Open positions must meet standard overnight margin at close, or you get a margin call or intraday margin deficit (IMD). Robinhood may close positions to cure it. Repeated failure to cure an IMD can limit the account to cash-available trading for 90 calendar days (no margin, no opening or increasing shorts, can still close). | same | 85 |
| Cash accounts cannot trade with unsettled stock or option sale proceeds. Margin accounts can, immediately. A cash account also cannot close an option and open a new one at the same time (no rolling). | https://robinhood.com/us/en/support/articles/settlement-and-buying-power/ and https://robinhood.com/us/en/support/articles/robinhood-accounts/ | 85 |
| Stocks, ETFs and options settle T+1 (since May 28, 2024). Crypto sale proceeds are available immediately. | https://robinhood.com/us/en/support/articles/T1-settlements/ and settlement-and-buying-power (same domain) | 90 |
| Instant Deposit: up to $1,000 buying power immediately after a bank deposit starts. The full ACH transfer can take up to 5 business days. The buying power is "provided in good faith and subject to limitations". | https://robinhood.com/us/en/support/articles/settlement-and-buying-power/ | 85 |
| Instant Deposit funds may be restricted for options because they have not settled. Robinhood says you may be able to use them for options later with a higher balance (excluding options positions) and a good deposit history. The advice is to deposit in advance and wait. | https://robinhood.com/us/en/support/articles/instant-deposits-and-options/ | 85 |
| Options approval: Investing > Get options trading > confirm investor profile > sign the Options Agreement. The level (2 or 3) is assigned "in part" from the profile. Joint accounts get the level both owners qualify for. | https://robinhood.com/us/en/support/articles/options-investing/ | 85 |
| Level 2 = long calls and puts, covered calls, cash-secured puts. No naked options. | https://robinhood.com/us/en/support/articles/basic-options-strategies/ | 85 |
| Level 3 = multi-leg strategies (spreads, straddles, strangles; condors per search summary). It is margin accounts only, so not cash accounts and not Retirement. No numeric income or net-worth thresholds are published. | https://robinhood.com/us/en/support/articles/advanced-options-strategies/ | 85 |
| Agentic (MCP) account: a separate self-directed individual account. The agent trades only with funds deposited into it, and has read access to your other accounts. It counts toward a 10-account limit and needs a primary individual account in good standing. | https://robinhood.com/us/en/support/articles/agentic-trading-overview/ | 80 |
| Agent order types: market (shares or dollars), limit, stop limit, stop market. Agents cannot place multi-leg options orders. | https://robinhood.com/us/en/support/articles/trading-with-your-agent/ | 85 |
| Agent crypto is unavailable in some states, including New York. Moving into a restricted state removes new crypto orders (open orders stay), and access returns 45 days after moving back. Trade approvals default OFF for MCP accounts and ON for built-in agents. Some trades may still need approval even when off. | same | 85 |
| Robinhood may restrict or suspend order entry, or close an agentic account, for security, regulatory or operational reasons. Repeated sub-$0.01 fractional orders can trigger restriction. This comes from search summaries of the Customer Agreement (revised Nov 2, 2026). | https://cdn.robinhood.com/assets/robinhood/legal/Robinhood-Customer-Agreement.pdf (search summary only) | 55 |

## Not found / uncertain
- NOT FOUND: any Robinhood support text on "good faith violation" or free-riding rules for cash accounts. Settlement pages do not mention them.
- NOT FOUND: whether a cash account may day trade at all, or any day-trade count limits for cash accounts. The intraday-margin page is silent.
- UNCERTAIN: whether June 4, 2026 has actually taken effect for Robinhood. The cached copy of the page is future tense. The old Day Trading Risk Disclosure PDF still describes PDT (4 day trades in 5 days, $25k).
- NOT FOUND: the "instant account" definition. The accounts page lists only cash and margin. Instant Deposits is a feature, not an account type.
- NOT FOUND: numeric thresholds for options approval, position limits, and a list of order rejection reasons. The agent article says it does not cover them.
- UNCERTAIN: whether the agentic account is cash or margin, and what it can do under the new intraday rules (see implications).
- Per-state crypto availability list: only "including New York" is confirmed.

## Implications for this project
- Small account (under $2,000): it likely gets no intraday margin at all. It behaves as a cash-like account, where sale proceeds are unusable for one trading day. Capital is the real limiter on trade frequency, so the simulator must model T+1 cash availability.
- The agentic account is explicitly excluded from intraday margin. Even after the PDT repeal, the agent likely cannot day trade on borrowed buying power, and may only recycle settled cash. Verify the agentic account's cash or margin status in the app before designing around day trades.
- Agents cannot place multi-leg options. Options strategies are limited to long calls and puts, plus covered or cash-secured positions, with Level 2 as the ceiling. Skip spread-based strategies.
- Simulator rules to add: T+1 settlement, the $1,000 instant deposit cap (new money is not tradable for 5 days for options), no trading before the open, GTD-only intraday orders, and rejection or restriction events as scored failures.
- Risk controls: build a kill switch for restriction or suspension (Robinhood can disable MCP connectivity without notice). Keep trade approval ON at first, since the default for MCP accounts is OFF. Avoid order patterns that look abusive (rapid cancel/replace, sub-cent fractional orders).

## Tooling verdicts
- Robinhood agentic (MCP) account: maybe. It is the stated target, but excluded from intraday margin, no multi-leg options, no cost. 
- Intraday margin: avoid for this project (not available to agentic accounts, and needs $2,000+).
- Instant Deposits: maybe, for equities only. Never rely on them for options.
- Margin account on the agentic account: unknown. Check in the app.

## Plan pitch
Design the strategy as a cash-account-compatible, low-turnover system: the agent decides at most a few trades a day, uses only settled cash, and treats every order as one that can be rejected or restricted. The simulator enforces T+1 availability and the order-type limits (no multi-leg) so that the agent's results already reflect the real account constraints.

## Claims that most need independent verification
1. That PDT is actually repealed and live at Robinhood (the support page wording is future tense, and the legal PDF is outdated).
2. Whether the agentic account has cash or margin status and whether any day-trade limit applies to it.
3. The 90-day cash-only limit after repeated IMD failures, and what else triggers restrictions in practice (good faith violations are undocumented).
