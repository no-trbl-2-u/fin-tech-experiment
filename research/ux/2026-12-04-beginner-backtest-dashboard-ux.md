# Beginner-friendly backtest dashboard UX: research pass (2026-12-04)

Reference material only (ADR-0001). Web research by a subagent; coverage is thin. Many official tool pages (Portfolio Visualizer, testfol.io, Composer, TradingView, Empower, Betterment) were not fetched.

## Examples
- QuantConnect backtest report (fetched): https://www.quantconnect.com/docs/v2/our-platform/backtesting/report
  - Equity curve vs benchmark.
  - Underwater drawdown with the top 5 drops marked.
  - Annual-return bars with an average line.
  - Monthly heatmap.
  - "Crisis events" small charts.
- Portfolio Charts FAQ (fetched): https://portfoliocharts.com/faq/
  - Worst-case outcome by start year.
  - Notes that drawdown depth depends on data frequency.
- Curvo vs testfol.io, third-party comparison (fetched): https://www.findmymoat.com/vs/curvo-backtest-vs-testfol-io
  - Curvo is described as beginner-oriented. Confidence 60.
- Portfolio Visualizer review, search snippet only: https://dev.to/pickuma/portfolio-visualizer-review-backtesting-that-goes-beyond-the-equity-curve-28n2
- Drawdown explainers (search results):
  - https://axup.substack.com/p/what-can-we-learn-about-the-stock
  - https://www.heygotrade.com/en/learn/what-is-drawdown-meaning-risks-and-example/
- They Draw It (fetched): https://mucollective.northwestern.edu/theydrawit
  - "Guess before reveal" charts.
  - The page cites no learning evidence.
- Uncertainty visualization:
  - Padilla et al. 2021 (fetched): https://pmc.ncbi.nlm.nih.gov/articles/PMC7868089
    - Quantile dotplots: a visible spread changed decisions more than a text label did.
  - Kay et al., snippet only: https://vis.mit.edu/classes/6.859/readings/pdfs/Kay-WhenishIsMyBus.pdf
  - Kale/Hullman et al., snippet only: https://arxiv.org/pdf/2007.14516
    - Dotplots were best for estimating sizes, not necessarily for decisions.

## Patterns ranked by the subagent (confidence in brackets)
1. Equity curve vs SPY under a plain yes/no headline [80].
2. Underwater drawdown, worst 3 labelled "fell X%, took Y months to recover", plus a note that a 50% fall needs +100% to recover [75].
3. Monte Carlo as a 20-dot quantile dotplot: "of 20 alternate histories, N passed" [80; evidence-based, lay participants].
4. Per-year bars, green where it beat SPY, grey where it lagged, with an average line [75].
5. Holding timeline band under the equity curve [65; the subagent's own idea].
6. Crisis panels: 2020, 2022 [70].
7. Start-date luck chart [65].
8. Guess-before-reveal step [50; unproven].

Not found: patterns for "which settings mattered" and for after-tax.
