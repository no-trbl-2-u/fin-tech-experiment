# Lane 38 - Academic evidence: can LLMs predict stock returns from news/text? (checked 2026-12-02)

## Findings
| Claim | Source URL | Conf |
|---|---|---|
| Lopez-Lira & Tang (arXiv 2304.07619, v6 latest): GPT-4 headline scores (YES/UNKNOWN/NO) on 4,123 US stocks, 159,137 firm-headlines, Oct 2021-May 2024 (post training cutoff, so no memorisation). ~82% of news is overnight | https://arxiv.org/html/2304.07619v6 | 90 |
| Initial reaction is huge (mean 3-4%/day long-short) but NOT tradable by most investors. Tradable part is post-announcement drift: mean 0.34%/day overnight, 0.50% intraday; pre-cost Sharpe 2.97 / 2.63; hit rate only 55-58% | same | 85 |
| Concentrates in small stocks (overnight interaction t=4.75), in negative news (short leg: 26 bps/day, Sharpe 2.01 vs long leg 8 bps/day, Sharpe 0.78), and in some topics (insider transactions, dividends); earnings reports show no significant drift | same | 85 |
| Timing: returns 1-15 min after release not significant; drift appears from 15 min to close and close-to-close. So no need for millisecond speed, but a next-day-open entry captures less | same | 75 |
| Costs: baseline ~700% cumulative pre-cost; >300% at 5 bps round trip; >100% at 10 bps; unprofitable at 20 bps. Turnover ~190%/day full rebalance (~46%/day with 25% partial). Still >300% pre-cost after excluding stocks <= $5 and bottom size quintile | same | 80 |
| Decay (authors' own, suggestive not causal): annualised Sharpe 6.54 (2021 Q4), 3.68 (2022), 2.33 (2023), 1.22 (Jan-May 2024) | same | 80 |
| Weaker/older models don't work: GPT-1/2/BERT negative drift Sharpe; GPT-3.5 1.66, Llama2-70b 0.97, GPT-4 2.97. Capability threshold | same | 80 |
| Later versions add a theory model: predictability can persist in equilibrium (information capacity constraints) while returns shrink as LLM adoption rises. Abstract-level only, not verified in full text | https://arxiv.org/abs/2304.07619v6 (via search snippets) | 55 |
| Glasserman & Lin (2023): two biases, look-ahead and "distraction" (company knowledge skews sentiment). In-sample, anonymised headlines did better than originals, so distraction mattered more; stronger for large firms. Out-of-sample after the training cutoff, look-ahead is not a concern | https://arxiv.org/abs/2309.17322 | 85 |
| He, Lv, Manela, Wu (2025): ChronoBERT/ChronoGPT trained only on past text give next-day news-return Sharpe close to a much larger Llama, so look-ahead bias seems modest. A search snippet claimed "at least 54% of predictability persists"; I did NOT verify that figure | https://arxiv.org/abs/2502.21206 ; https://arxiv.org/abs/2510.11677 | 70 (54% figure: 30) |
| Gao, Jiang, Yan (arXiv 2512.23847): statistical test for look-ahead propensity in LLM forecasts; PDF could not be parsed, findings only from search snippet | https://arxiv.org/pdf/2512.23847 | 35 |
| Earnings-call LLM studies exist (Ghosal SSRN 6351439/6510327, 2019-2023 transcripts, embeddings; claims profit after costs and lag but admits short out-of-sample period). Abstract-level only, not opened | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6351439 | 35 |

## Not found / uncertain
- Independent replication of L-L&T by authors outside their group: NOT FOUND.
- Evidence of decay through 2025-2026: NOT FOUND beyond the authors' own Jan-May 2024 data point (Sharpe 1.22).
- Realistic net-of-cost study using bid-ask spreads, borrow fees for shorts, and retail execution: NOT FOUND (their cost grid is flat bps; short-leg dominance means borrowing cost matters; Robinhood retail short selling availability not checked, other lane).
- Peer-reviewed earnings-call LLM evidence: only SSRN/arXiv abstracts seen. Full text of L-L&T beyond first ~100k characters (appendices, adoption tests) not read.
- Whether intraday/overnight returns assume execution at prices a retail account could get: not verified.

## Implications for this project
- The evidence is real but thin: one main paper (plus its authors' extensions), 2.6 years, Sharpe falling every year. Treat "LLM reads news, trades" as a hypothesis to test, not an edge.
- Edge concentrates where retail is worst placed: small/illiquid stocks and short legs on negative news. Costs of 10-20 bps wipe most of it, and a $5k-class retail account trading small caps will face spreads at that level or worse.
- Drift lasts hours to a day, so a slow loop (minutes) is adequate; speed is not the moat. Daily turnover is the cost killer, so test partial-rebalance and long-only variants separately (long leg is weak: Sharpe 0.78).
- Simulator: must use model versions whose training cutoff precedes the test period, or anonymised headlines, or chronologically consistent models (ChronoGPT); must model spread >= 10 bps and fail the strategy at 20 bps; must hold out recent months as the exam since decay is the main risk.
- Earnings news showed no drift in the paper (price already moved), so do not expect LLM reading of big scheduled releases to help.

## Tooling verdicts
- ChronoBERT / ChronoGPT (open weights, He et al.): maybe, good for leak-free backtests; free, runs locally if small.
- Anonymised-headline method (Glasserman & Lin): use, in the simulator as a leak check; free.
- Commercial LLM APIs for live scoring: maybe, cost per headline small but unmeasured here (NOT FOUND).
- Using ChatGPT/LLM to backtest pre-cutoff years: avoid, memorisation contaminates.

## Plan pitch
Build the news-LLM signal as one pluggable module, scored only on post-cutoff data with anonymised headlines, and run it through the simulator at 5/10/20 bps costs against buy-and-hold. Expect it to fail net of costs for a retail account; keep it only if it beats the benchmark on the held-out final months with partial rebalancing. Pair it with a slow trend baseline so the system has something that is not a news bet.

## Claims that most need independent verification
1. The decay trend (Sharpe 6.54 to 1.22) and whether it continued to zero through 2025-2026.
2. That drift returns are capturable at realistic retail prices (open/close fills, shorting access and borrow costs) rather than at idealised prices.
3. The He et al. "at least 54% persists without leakage" figure (snippet only).
