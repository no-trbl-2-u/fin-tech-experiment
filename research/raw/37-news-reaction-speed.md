# Lane 37 - News reaction speed (checked 2026-12-02)

Method note: the search tool returned page summaries; two PDFs (Martineau full text, Keim paper) were unreadable binary, so those claims rest on abstracts or secondary summaries.

## Findings
| Claim | Source URL | Confidence |
|---|---|---|
| Scheduled US macro surprises: SPY and E-mini S&P futures adjust within milliseconds (published abstract says 5 ms); trading rises over 100-fold. Fastest traders earned only ~$19k/event (SPY) and ~$50k/event (futures), not growing over time. Sample 2008-2014. | https://econpapers.repec.org/RePEc:oup:rfinst:v:31:y:2018:i:12:p:4650-4687. (Chordia, Green, Kottimukkalur, RFS 2018) | 85 |
| Earnings releases cause price jumps in almost every announcing firm; after-hours releases jump >90% of cases; for the biggest stocks adjustment can take milliseconds; spillovers to non-announcing firms and the market. | https://ideas.repec.org/a/eee/jfinec/v167y2025ics0304405x25000182.html (Christensen, Timmermann, Veliyev, JFE 2025) via search summary | 75 |
| Machine-readable news (RavenPack): 35.7% of the reaction is priced in by 10 s (vs 28.4% before analytics); strongest effect in first 5 s; mis-labelled "relevant" stories move price, then correct after ~30 s to 2 min when humans react; vendor latency ~300 ms. Users are mainly high-frequency hedge funds. | https://knowledge.wharton.upenn.edu/article/high-frequency-trading-profiting-news/ (summary of Keim et al.; paper PDF unreadable) | 70 |
| Interest-rate futures: majority of reaction done within 30 s (Australia); European bond futures: gradual response over the first seconds with trading. | Search snippets (Smales; ECB WP 1177 https://www.ECB.europa.eu/pub/pdf/scpwps/ecbwp1177.pdf), not opened | 55 |
| Newspaper news (Tetlock): stale-news reactions partly reverse within a week, i.e. retail-type investors overreact to repeated information. | Search summary of "All the News That's Fit to Reprint"; related https://papers.ssrn.com/abstract=685145 (403 on fetch) | 60 |
| Heston-Sinha (900k Thomson Reuters stories): daily news predicts returns 1-2 days; weekly news ~1 quarter; positive news priced in ~1 week, negative news with long lag, much of the delayed response at the next earnings announcement. | https://www.federalreserve.gov/econres/feds/news-versus-sentiment-predicting-stock-returns-from-news-stories.htm | 85 |
| Martineau: PEAD absent for large stocks since 2006 and recently faded even for microcaps; prices absorb earnings surprises on announcement day. | https://ideas.repec.org/a/now/jnlcfr/104.00000122.html (Critical Finance Review 2022) | 85 |
| Contested: two 2025 papers claim PEAD persists; Subrahmanyam replication finds t=2.18 with all stocks but 1.43 excluding microcaps (~3% of market value); the new papers do not address trading costs. | https://anderson-review.ucla.edu/is-post-earnings-announcement-drift-a-thing-again | 65 |
| Anomaly profits roughly halved after decimalization as liquidity and arbitrage capital grew. | https://ink.library.smu.edu.sg/lkcsb_research/4735 (Chordia, Subrahmanyam, Tong 2014; via search summary) | 70 |
| Geopolitics (IMF GFSR Apr 2025): average stock reaction ~3%; country-specific shock -0.3% on aggregate prices, persistent (2+ years for severe); global shocks last ~1 quarter; military conflicts largest. Reaction occurs on event day to within a week; chapter does not test under/overreaction. | https://www.imf.org/-/media/files/publications/gfsr/2025/april/english/ch2.pdf.md | 75 |
| Practitioner claim: markets stabilise within ~18 days of geopolitical shocks on average; 7 in 10 times higher after 3 months (commentary, not peer reviewed). | https://finance.yahoo.com/news/happens-stocks-geopolitical-market-shock-234744625.html (search snippet) | 35 |

## Reaction time scales by news type (synthesis of the above)
- Scheduled macro data and index-level reactions: milliseconds to a few seconds.
- Earnings headline numbers for large stocks: milliseconds to seconds; the full surprise is now in the price on announcement day (Martineau).
- Text/headline news read by machines: seconds to ~2 minutes for the bulk; humans arrive at 30 s and later.
- Slow diffusion: negative news and weekly news aggregates, days to a quarter (Heston-Sinha), strongest in small, hard-to-trade stocks (from memory for the "small stocks" part, unverified).
- Geopolitical shocks: first move same day; longer effects over weeks to years depend on severity, with no clean tradable rule found.

## Not found / uncertain
- Net-of-cost returns (spread, slippage, borrow) for Heston-Sinha-style slow news strategies: NOT FOUND.
- Stock-level breakdown of where slow effects survive (size, liquidity): only the microcap point on PEAD was verified.
- Whether LLM-based news reading gives any edge beyond RavenPack-type analytics: NOT FOUND in this lane.
- Original Tetlock stale-news journal version and the Keim paper's exact title/authors not confirmed.
- Specific geopolitical-event academic studies (Caldara-Iacoviello etc.): not retrieved.

## Implications for this project
- A seconds-to-minutes retail latency is two to four orders of magnitude slower than where scheduled and headline news is priced; "react before the market" is not available.
- Any remaining edge is in slow effects (days to weeks), which are mostly small-cap, costly to trade, and weakening as liquidity and arbitrage capital grow. They must be tested net of realistic costs.
- Simulator: use daily or hourly decision bars, not intraday news timing. Data must carry true publication timestamps; test only horizons of at least 1 day. A control that tests "random entries with the same holding period" will show whether news adds anything.
- Risk controls and cockpit: log time from news to order; expect most "signal" to already be in the price. Keep the S&P buy-and-hold benchmark front and centre.
- Geopolitical shocks are better treated as a risk-reduction trigger (position sizing, volatility) than an alpha signal.

## Tooling verdicts
- RavenPack-type news analytics: avoid for this project (enterprise priced, cost not verified, its users are the fast traders).
- Heston-Sinha / PEAD style signals: maybe, as backtest hypotheses only; verified evidence says weak and cost-sensitive.
- Free academic datasets and papers listed above: use.

## Plan pitch
Make the news thesis the first falsifiable experiment: in the simulator, run a day-or-longer-horizon news-sentiment strategy on liquid large caps with full costs, against buy-and-hold and a random-entry control, with a locked final exam period. Expect null results; if so, redirect effort to risk management and low-cost allocation rather than news speed.

## Claims that most need independent verification
1. That PEAD is gone for large stocks (Martineau) versus alive (2025 papers): rerun on own data with costs.
2. Heston-Sinha: negative-news drift persisting a quarter, and whether it survives costs in a liquid universe.
3. Time-scale numbers from the RavenPack study (35.7% at 10 s), known only from a secondary summary.
