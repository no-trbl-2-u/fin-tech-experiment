# Lane 34 - Alternative and social data (checked 2026-12-02)

Note: several official pages returned 402/403 to my fetcher (X, Reddit). Those rows rest on search snippets or third-party summaries and are marked low confidence.

## Findings
| claim | source URL | confidence |
|---|---|---|
| Quiver API plans: Hobbyist $30/mo ($25 annual): Congress trading, holdings, lobbying, contracts; Trader $75/mo: adds Insider Trading, hedge funds, newsfeed; Hobbyist and Trader are NOT commercial use; Startup $125/mo (firms <$100k revenue) | https://api.quiverquant.com/pricing/ | 85 |
| Quiver offers REST API and an MCP server (10 of 18 tools on Hobbyist, all 18 on Trader) | https://api.quiverquant.com/pricing/ | 75 |
| STOCK Act: periodic transaction report due at the earlier of 30 days after learning of trade or 45 days after the trade; $200 late fee (waivable). So the signal is stale by design, up to ~45 days | https://www.flra.gov/Summary_of_PTR_Requirements (snippet via search, executive-branch summary of same statute) | 75 |
| House PTRs are filed electronically at fd.house.gov (per House Ethics memo); Senate site efd.senate.gov not verified | https://ethics.house.gov/wp-content/uploads/2023/01/FINAL-PTR-Due-Date-Pink-Sheet.pdf | 60 |
| Ziobrowski (2004) reported Senate buy portfolios at 31.1% vs 21.3% market, 1993-98 (pre-STOCK Act) | https://www.mit.edu/~jhainm/Paper/Eggmueller_CapitolLosses.pdf (secondary summary) | 55 |
| Eggers and Hainmueller ("Capitol Losses"): rebuilt actual portfolios 2004-08; found no evidence of informed trading, average member lagged the market 2-3%, trade-weighted only matched it | https://www.mit.edu/~jhainm/Paper/Eggmueller_CapitolLosses.pdf | 70 |
| Later work (Belmont et al. 2022) says members would have done better in index funds; abnormal returns reportedly fell after the 2012 STOCK Act. Conflicting: leaders earn abnormal returns in campaign-donor / home-state firms (1995-2021) | https://cepr.org/index.php/voxeu/columns/political-power-and-profitable-trades-us-congress | 55 |
| X API is pay-per-use: post read $0.005/resource, user read $0.010; cap 3M post reads per cycle; credits prepaid. Write prices disagree across sources | https://docs.x.com/x-api/getting-started/pricing (search snippet) | 65 |
| Reddit Data API: free tier ~100 queries/min only for approved non-commercial use; commercial use needs a separate written agreement; no public rate card. Snippet from third-party blogs, not Reddit | https://www.redditapis.com/blogs/reddit-api-commercial-use-licensing-explained-2026 | 45 |
| StockTwits terms last revised July 2026 and cover its APIs; no public API tier/price found; a third-party says registration + OAuth + tight limits | https://stocktwits.com/about/legal/terms | 35 |
| Google Trends official API is still alpha, approved testers only, 5-year rolling window; no GA found | https://developers.google.com/search/apis/trends | 75 |
| EDGAR data is free; max 10 requests/sec; must send a descriptive User-Agent; no support for scripts | https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data | 95 |
| Insider purchases (1975-96) earned ~40 bp/month abnormal return; insider sales none (Jeng, Metrick, Zeckhauser, NBER 6913). Old sample, gross of costs | https://www.nber.org/papers/W6913 | 80 |
| Social-media (WSB) evidence is mixed: DD posts predicted returns pre-GameStop, weaker after; some studies find activity but no abnormal returns; none found reporting net-of-cost results | https://pmc.ncbi.nlm.nih.gov/articles/PMC9210333 and https://ar5iv.labs.arxiv.org/html/2308.09485 | 45 |

## Not found / uncertain
- Official X, Reddit pages not readable (HTTP 402/403); X write pricing and any Reddit October 2026 change unconfirmed.
- StockTwits official API tiers/pricing: NOT FOUND.
- Form 4 filing deadline (two business days) and OpenInsider/Capitol Trades terms: not opened; from memory, unverified.
- Preis-Moat-Stanley Google Trends paper and its replications: not opened; from memory, unverified.
- Senate eFD site terms (it is known to restrict commercial reuse of data, from memory, unverified).
- Any recent (2024-26) net-of-cost out-of-sample test of congress-copy or WSB strategies: NOT FOUND.

## Implications for this project
- Treat all of these as weak, slow signals, not the news-reaction edge. Congressional data is up to 45 days old by law; any edge is mostly gone before you can see it.
- Cheapest useful set: EDGAR Form 4 (free) for insider buying, possibly clustered purchases only; this is the one signal with a long academic record, though gross of costs and on 1975-96 data.
- Simulator: every dataset must be stored by filing/publication timestamp, not trade date, to avoid look-ahead. Social data cannot be replayed historically without paid archives (Reddit/X history is costly or contractually restricted).
- Costs and terms: Quiver Hobbyist/Trader forbid commercial use, fine for personal use at $30-75/mo; Reddit and X are poor value for a hobby budget.
- Test via the simulator against buy-and-hold S&P 500 before paying for anything; treat "copy Congress" as a hypothesis expected to fail.

## Tooling verdicts
- SEC EDGAR (Form 4): use. Free, primary source.
- Quiver Quantitative API: maybe. $30/mo Hobbyist for congress data, $75/mo Trader for insiders; personal use only.
- X API: avoid for now. Pay-per-use ~$0.005/post, history costly; noisy.
- Reddit Data API: maybe/avoid. Free non-commercial approval uncertain; no historical archive.
- StockTwits: avoid until official API access is verified.
- Google Trends: maybe. Alpha API only; unofficial scraping is fragile.
- Capitol Trades / OpenInsider: avoid as data feeds (web scraping, terms unchecked); fine for manual browsing.

## Plan pitch
Build a point-in-time "filings feed" module: ingest EDGAR Form 4 and, optionally, Quiver congress data stamped with their public-availability time, and feed them to the simulator as low-weight context features. Run a pre-registered test (cluster-buy insider signal, congress-copy signal) against S&P 500 buy-and-hold on held-out years with costs; ship only if it clears the bar.

## Claims that most need independent verification
1. Current Reddit/X official API terms and prices (pages not readable here).
2. Whether congressional or insider signals retain any net-of-cost edge post-2012 (no recent study found).
3. Quiver plan limits (pricing page read via a summarizer; confirm commercial-use clause and tier contents).
