# Open questions

A question stays here until an ADR or the charter settles it.

| # | Question | Raised | Blocks | Needed to answer |
|---|---|---|---|---|
| Q4 | Is shorting in scope for version 1? It needs a margin account with $2,000 at any broker. Budget is $2,000 (ADR-0005) but the first stake is $500 (ADR-0006), so shorting is out at first. Round 2: excluded "for now" (ADR-0010); owner not sure when to decide. Round 4: stays parked until a buy-only strategy passes stage 1; later an on/off switch in simulation only. | Round 0 follow-up | Shorting strategies | The shakedown testing shorting on Alpaca paper, then the owner's choice. |
| Q6 | Does Alpaca's customer agreement allow AI-driven trading on the owner's own account? Re-checked 2026-12-04: self-directed, API trading is a stated service, no ban found (confidence 80). Paper shorting documented. Still open: whether an AI-run program is a "third party" needing a POA. | ADR-0004 | Live adapter only (paper unaffected) | A written answer from Alpaca support, asked by the owner before any live stake. See `docs/ACCOUNT-FACTS.md`. |
| Q7 | Monthly ceiling for data and hosting. | Round 1 | Paid data, rented server | The owner, "when we get there". |
| Q11 | Tooling for live trading: where live keys live (T2), live runtime (T10), SMS alert service, stronger kill switch. T4, T6, T7, T11 settled for paper (ADR-0022). | Engine map | Live trading | Before the first real stake. |
| Q-R6-1 | Does a paired test replace limb 4 of the ADR-0036 evidence bar? | Round 6 | Any rule change inside about three years | The paired test's false-pass rate and power on no-edge data, measured beside today's bar. Then a new ADR. |
| Q-R6-2 | May a rule's turnover be tuned to cut tax? ADR-0025 says tax never affects trades. | Round 6 | Acting on the turnover test | The turnover test's numbers, the live venue (Alpaca individual accounts are taxable only), then a new ADR. |
| Q-R8-1 | Does the day-trading AI do better with news and filings than with prices and volume only? The owner asked for "a sim with each". | Round 8 | Keeping news in the day-trading paper stage (ADR-0049 item 5) | A forward paper comparison of the two; a past-data run is not valid for an AI on dates it has seen (`CHARTER.md` s5 stage 2). A design for running two arms, and its allowance cost. |
| Q-R15-1 | How does a track return to real money after a track stop (22% below its peak sends it back to paper, ADR-0064 item 5)? | Round 15 | Building the track stop; any second live run of a stopped track | The owner's rule: for example a fresh pass of the track's gate, a waiting time, or never. Until answered a stopped track stays on paper. |
| Q-R15-2 | What are the early-warning signs and stop conditions for the owner's two pre-mortem answers of round 15: "a software or broker fault" and "a track went live on luck"? | Round 15 (interview rule 23) | The first real order | The owner's wording. Claude's draft, not agreed: a ledger and broker mismatch, a missed end-of-day exit or an order of unknown outcome blocks that track's buys until the owner clears it; a live track behind SPY after costs over its first 3 live months forces a review. |
| Q-R16-1 | How does an $800 top-up move a live track's peak? The track stop and the de-risk are measured down from the peak (ADR-0064 item 5, ADR-0038), and today's code moves the peak only by the pot's value (`engine/safety.py`). | Round 16 | Building the track stop and the top-up | The owner's rule. Claude's draft, not agreed: the peak rises by the amount paid in, so a top-up neither hides a fall nor causes a stop. |
| Q-R15-3 | For the $800 top-up (ADR-0064 item 8): which track is "best" when more than one passes, and is a "month" a calendar month or the last 21 trading days? | Round 15 | The monthly top-up report | The owner's choice. Claude's draft, not agreed: the largest return over SPY's in the calendar month just ended. |
| Q-VEN-1 | (Shadow costs: ADR-0065, Accepted 2026-12-13; the real-money venue stays open.) Move the crypto track's paper fee (and later its real-money venue) off Alpaca? Only Bullish US (0%/0.005%), Binance.US (0%/0.02%) and Crypto.com (0.065%/0.12%, unconfirmed for US) charge less than Alpaca's 0.15%/0.25%; Coinbase, Kraken, Gemini charge 2-5x more. Alpaca's alt spreads (AVAX 61 bps, DOGE 33 bps) cost more than its fee. Binance.US blocks 16 states. `research/raw/51-crypto-venues-and-fx.md`. | 2026-12-13 research | Any change to `config/costs.yaml` crypto fees; the real-money broker ADR | Owner is in Pennsylvania (2026-12-13): Binance.US does not list PA as blocked (conf 80); Bullish US PA access not checked; whether to accept Binance.US/Bullish counterparty risk; then a new ADR. |
| Q-FX-1 | (Parked by the owner 2026-12-13: "let's stick to crypto". Open: no hourly backtest run; evidence leans no, confidence 65.) Add a retail FX track? US access is via 4 NFA-registered dealers only, leveraged, FIFO; Alpaca has none. 62-66% of retail FX accounts lose each quarter (tastyfx disclosures). A +10% hour on USD/MXN is about a 100x outlier. `research/raw/51-crypto-venues-and-fx.md`. | 2026-12-13 research | Any FX build | Scope is a charter s9 call. Before deciding: a USD/MXN hourly-move vs spread backtest, which needs an OANDA practice account key from the owner. |
| Q-R18-1 | When is "more of each pot in the market" taken up? The owner's goal in round 18 was "Both": no cash earning $0 (served by ADR-0043) and more in the market. In the same round the owner kept the ETF target at 15% and the stock risk a trade at 0.5%, and lowered the crypto cap to 25%. | Round 18 | A higher ETF target, a higher risk a trade, a higher crypto cap | The evidence the round's favourites named: 30 or more closed trades in a day-trading pot with a total above $0 after costs; for the ETF, a change to the gate's worst-days limb or new facts on the weight step (the owner kept step 0.25 after experiments 0030 and 0031). |

## Closed

| # | Question | Closed by |
|---|---|---|
| Q-R18-2 | Should the paper rule round its QQQ weight down in steps finer than 0.25? | The owner, round 18 (2026-12-17), after experiments 0030 and 0031: "Keep 25-point steps". Reopens only with new facts. |
| Q-AUD-1 | How "least loss spikes" is measured | ADR-0035 (accepted 2026-12-06): CVaR95 at most 0.75x SPY's, max drawdown ceiling kept. |
| Q-AUD-2 | Evidence bar for daily rule changes | ADR-0036 (accepted 2026-12-06). |
| Q-AUD-3 | What paper trading must prove | ADR-0037 (accepted 2026-12-06): plumbing and gross failure. |
| Q-AUD-4 | Proposed ADRs 0027-0031, 0033 | Accepted by the owner, 2026-12-06. |
| Q-AUD-5 | Holdout status | ADR-0039 (accepted 2026-12-06): sealed file; SPY hold and trend exposed. |
| Q-AUD-6 | Runtime drawdown limits | ADR-0038 (accepted 2026-12-06). |
| Q9 | Holdout length with all-history windows | ADR-0025 (accepted): newest 2 years, fixed. |
| Q10 | Tax treatment for reports | ADR-0025 (accepted): show pre-tax and after-tax; rate is a dial, starts at 24%. |
| Q2 | Is Robinhood the right broker? | ADR-0004 (accepted): build against Alpaca's practice account first. |
| Q3 | Approval mode | ADR-0013 (accepted): unattended from the start. |
| Q5 | Is crypto in scope, and through which venue? | ADR-0010 (accepted): paper only at first, on Alpaca. |
| Q1 | How are the Anthropic shares kept out of the bot's reach? | Owner gave the symbol ANT (2026-12-02). Governor blocks ANT and options on ANT (`config/limits.yaml`). The bot is never connected to the account holding the shares (ADR-0004). Superseded 2026-12-12 by ADR-0061: ANT is no longer blocked; the shares stay at a broker this system has no order path to. |
| Q8 | Which yardstick rules? | ADR-0018 (accepted): S&P 500 only. |
