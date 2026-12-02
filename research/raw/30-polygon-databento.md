# Lane 30 - Polygon.io (now Massive) and Databento
Checked 2026-12-02. Note: the fetch tool summarises pages with a small model; the pricing pages came back partial (see Not found).

## Findings
| claim | source URL | confidence |
|---|---|---|
| polygon.io/pricing returns HTTP 301 to massive.com/pricing: Polygon.io is now Massive (Massive.com, Inc.) | https://polygon.io/pricing -> https://massive.com/pricing | 95 |
| A search result says the rebrand was effective 2025-10-30, with old API keys/host still working and MASSIVE_API_KEY replacing POLYGON_API_KEY (old name kept as deprecated alias). A third-party listing gave a different year. I did not open the press release | web search result summary (not primary) | 55 |
| Massive "Stocks Advanced": $199/month ($159-ish with annual billing = "20% less"), real-time stock data, websockets, 20+ years history, Financials and Ratios included; marked "Individual use only" | https://massive.com/pricing | 80 |
| Massive "Financials & Ratios" standalone: $29/month, individual use only. Other add-ons: NYSE Order Imbalances $49, partner data $99 each | https://massive.com/pricing | 80 |
| Massive docs: personal use gets the full US feed across all exchanges; business use needs "tailored plans" with exchange licensing | https://massive.com/docs/stocks/getting-started | 70 |
| Official-looking MCP server: github.com/massive-com/mcp_massive (MIT, 405 stars, tools search_endpoints / call_api / query_data, built-in Black-Scholes, Sharpe, SMA/EMA). README says "experimental, could be subject to breaking changes". Hosted version at https://mcp.massive.com. Needs Python 3.12+, uv | https://github.com/massive-com/mcp_massive | 85 |
| Databento pricing tiers: Usage-based (pay-as-you-go, historical only); Standard $199/month (live data, no licence fees, 16+ years L0 history, 1 year L1, 1 month L2/L3); Plus $1,750/month licence fees (annual contract); Unlimited $4,500/month (annual) | https://databento.com/pricing | 75 |
| Databento: new users get $125 free historical credit, expires after 6 months, one per team | https://databento.com/pricing | 80 |
| Databento live data is billed per message plus pass-through licence fees; usage-based live "not available for US Equities" and to be deprecated elsewhere (text mentions March 2025, so the page may be stale) | https://databento.com/pricing | 60 |
| Databento licence table shows "Personal use, up to 2 devices, licence fees included" (likely the Standard tier; table layout unclear) | https://databento.com/pricing | 50 |
| Databento US equity datasets: EQUS.MINI (aggregated BBO + OHLCV-1s/1m/1h/1d, trades, MBP-1/TBBO), EQUS.SUMMARY, XNAS.BASIC, XNAS.ITCH; options: OPRA.PILLAR | https://databento.com/docs/venues-and-datasets , https://databento.com/docs/datasets/equs-mini | 85 |
| OPRA.PILLAR: 20 options venues (as of Sept 2026), top-of-book, last-sale and stats; feed captured by UDP multicast in NY4; data before 2023-03-28 is subsampled (not packet capture), so no cbbo-1s/tcbbo there; trade side not provided | https://databento.com/docs/datasets/opra-pillar | 90 |
| Databento has no MCP server of its own that I could find; third-party ones exist (jdmiranda, deepentropy, Nice-Wolf-Studio, nimblemarkets/dbn-go). Official SDK is databento/databento-python | web search (not primary) | 60 |

## Not found / uncertain
- Massive options, currencies and crypto plans/prices, and the free/Basic/Starter/Developer stock tiers (with delayed data and rate limits): the fetched pricing page showed only Stocks Advanced and add-ons. It may be rendered by JavaScript. NOT FOUND for options and crypto.
- Massive rate limits, tick (trades/quotes) history depth per tier, latency figures: NOT FOUND.
- Databento: price per GB for historical data, cost of full minute-bar history for the US equity universe, which tier includes equities or OPRA live, equity history start dates, latency numbers: NOT FOUND. The tier tables on the page only detailed CME futures.
- Whether Databento Standard $199 covers US equities live: unclear.
- Crypto on Databento: not checked.

## Implications for this project
- For an individual, Massive Stocks Advanced at $199/month is the only real-time tier I confirmed. It is expensive for a first prototype. Free or low tiers likely exist but I could not verify them.
- Robinhood's own MCP already gives quotes, so paid real-time data is not needed at the start. Paid data is more justified for the simulator (history).
- For the simulator, Databento pay-as-you-go with the $125 credit is the cheapest way to test: pull minute OHLCV (EQUS.MINI) for a few symbols and periods, with no subscription. Cost per GB must be checked in the cost estimator first.
- Options history (OPRA) is huge and subsampled before 2023-03-28; backtesting options before that date is weak. Avoid options in v1.
- Neither vendor supplies news as known at each moment. A separate lane has to cover that, and these vendors only cover the price side.
- Licence: Massive Advanced is individual-use only. Databento personal use appears limited to 2 devices. Do not redistribute data via the dashboard to others.

## Tooling verdicts
- Databento usage-based + $125 credit: use (for simulator history); cost depends on volume, $0 until credit is spent.
- Databento Standard: maybe (only if live data is needed and equities are covered; $199/month).
- Massive Stocks Advanced: maybe ($199/month; individual only; 20+ years).
- Massive free/low tiers: unverified.
- mcp_massive: maybe (official-looking, experimental, MIT; useful for exploring data from an agent, though a live agent should not have a tool that can burn API quota).
- Databento Plus/Unlimited: avoid ($1,750 and $4,500/month, annual).
- Third-party Databento MCP servers: avoid (unvetted).

## Plan pitch
Build the simulator's price store from Databento pay-as-you-go: download one-minute bars for a small watchlist for a few years into local Parquet files, using the free credit. Keep the final-exam years in a separate folder the agent code cannot read. Defer any subscription until the simulator shows a strategy worth running live, and use Robinhood's own quotes for live trading at first.

## Claims that most need independent verification
1. Massive plan list, prices and free tiers (page rendered only partly; check in a real browser).
2. Databento tier contents: which tier includes US equities live data, and the per-GB cost of minute OHLCV history (use the cost estimator).
3. Rebrand date (2025-10-30) and that old Polygon keys still work.
