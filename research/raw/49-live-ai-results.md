# Lane 49 - Public live track records of AI/LLM-driven trading
Checked 2026-12-02. Note: alphaarena.ai returned HTTP 429 and nof1.ai has no results page, so Alpha Arena figures are secondary (news/third-party) only. arXiv PDFs were unreadable via fetch; only abstracts/HTML read.

## Findings
| Claim | Source URL | Conf |
|---|---|---|
| Alpha Arena S1 (Oct 18-Nov 3 2025): 6 LLMs, $10k each, crypto perps on Hyperliquid, no human intervention. Qwen 3 Max won (~+22%); GPT-5 ended ~$3,733 (~-63%); most models lost | https://www.gncrypto.news/news/qwen-wins-alpha-arena-season-1-with-22-percent-returns/ | 65 |
| Per-model S1 figures conflict between outlets (one list: Claude -45%, Grok -57%, Gemini -63%; field avg ~-28%) | https://forklog.com/en/four-out-of-six-ai-models-suffer-losses-in-trading-tournament/ (via search snippet only) | 40 |
| Nof1 founder: models show persistent behavioural "personalities"; LLMs handle numeric time-series poorly; "not yet feasible to hand money to an LLM" | gncrypto article above; forklog above | 60 |
| S1.5 (late Nov-Dec 3 2025, US stocks, 8 models x 4 rule-sets, $10k per account): anonymous "Mystery Model" (Grok 4.20) won, ~+12% avg, profitable in all 4 contests; GPT-5.1 2nd, Gemini 3rd. Window only ~2 weeks | https://www.gncrypto.news/news/mystery-model-alpha-arena-season-1-5-winner/ | 60 |
| Third-party recomputation: only ~5-6 of 32 S1.5 accounts finished positive, ~7 of 8 models lost on aggregate, ~$43k fees on ~$380k stakes, one account 10,757 fills; rule-set averages -9.5% (Monk Mode) to -41.8% (Situational Awareness). Single non-primary source | https://tradingagentstack.com/alpha-arena-results/ (search snippet only, not opened) | 30 |
| No source found benchmarks S1/S1.5 against buy-and-hold or S&P 500 | searched; NOT FOUND | 70 |
| AI-Trader (HKUDS, arXiv 2512.10971): 6 LLMs, US stocks / A-shares / crypto, multiple frequencies; most agents show poor returns and weak risk management; risk control decides robustness; "general intelligence does not automatically translate to effective trading"; code+data open | https://arxiv.org/abs/2512.10971 | 85 (abstract only) |
| HKU live FX benchmark: higher trading frequency did not necessarily raise returns; GLM/GPT ~break-even | https://www.hkubs.hku.hk/aimodelrankings_en/abstract/FX_Trading.html (search snippet) | 45 |
| TradeArena (arXiv 2605.28850, 2026): on 5 yrs weekly GSPC/BTC/ETH, risk-aware agent return 0.136 vs buy-and-hold 0.143 (drawdown -37% vs -63%); rolling 2-yr windows mean 0.090 vs 0.221 for B&H; 51-stock intraday: B&H +0.7% vs agent -1.4%; realistic execution slippage cost 4,306 vs 271 ideal; LLM "correlation blind spot" (GOOGL/GOOG weighted together). Authors: "not a profitability claim" | https://arxiv.org/html/2605.28850 | 80 (first 100k chars read) |
| LiveTradeBench (arXiv 2511.03628): 50-day live eval of 21 LLMs; high LMArena score did not imply better trading; distinct risk appetites | https://arxiv.org/abs/2511.03628 (snippet) | 55 |
| AIEQ (Amplify, AI-managed ETF, inception 2017-10-16): NAV +115.73% cumulative, 8.80%/yr to 2026-11-30; expense ratio 0.75%; still trading | https://amplifyetfs.com/aieq/ | 90 |
| AIEQ trails SPY over multi-year windows (5y ann 6.12% vs 13.44%; 3y -3.65% vs 8.37%; as-of date unknown); 2021 Bloomberg-sourced: ~64% vs 75% S&P TR since launch; SPY fee 0.0945% | https://portfolioslab.com/tools/stock-comparison/AIEQ/SPY (snippet) | 45 |

## Not found / uncertain
- Official Alpha Arena leaderboard/fees/trade counts (site rate-limited); S1/S1.5 vs buy-and-hold; AI-Trader numeric tables; same-window AIEQ vs S&P 500 TR figure as of Nov 2026; any peer-reviewed analysis of Alpha Arena (the arXiv ID 2610.26324 surfaced in search resolved to an unrelated PDF; unverified).
- Alpha Arena windows (2 weeks) are far too short to infer skill; sample size per model tiny.

## Implications for this project
- Public live LLM-trading evidence is weak and mostly negative or noise: short windows, leveraged crypto perps, large dispersion between models and rule-sets. Do not assume the news/LLM thesis has an edge; treat it as null until the simulator shows otherwise.
- Simulator must model fees/slippage explicitly: TradeArena shows execution costs swing results by an order of magnitude; overtrading (thousands of fills) is the plausible loss mechanism.
- Guardrails: hard cap on leverage (none initially), trades/day limit, max position and correlation checks (LLMs miss correlated holdings), risk gate outside the LLM. Risk-gating cut drawdown strongly while roughly matching buy-and-hold returns.
- Expect results close to or below buy-and-hold net of costs; benchmark everything vs an S&P 500 fund over multiple rolling windows, not one path.
- Run each configuration many times; run-to-run and rule-set variance is huge, so a single good run (like S1 Qwen) is not evidence.
- Even the one long-lived AI fund (AIEQ) charges 0.75% and trails index funds on multi-year windows.

## Tooling verdicts
- Alpha Arena (alphaarena.ai): maybe - inspiration/leaderboard only, free, not reproducible.
- AI-Trader (github HKUDS/AI-Trader): maybe - open-source benchmark harness worth reading for design; free.
- TradeArena (arXiv 2605.28850): maybe - useful template for audited risk-gate and cost modelling.
- AIEQ: avoid as a vehicle - 0.75% fee, lags index; use only as evidence.

## Plan pitch
Use public AI-trader failures as the design spec: build the agent with a deterministic risk gate (no leverage, trade-count cap, correlation and position limits) and run it in the simulator against an S&P 500 fund across many rolling windows with realistic costs. Pre-register a pass bar (net-of-cost beat of buy-and-hold on held-out periods, repeated N seeds) before any real money; default outcome if it fails is simply buy-and-hold.

## Claims that most need independent verification
1. Season 1/1.5 per-model returns and "31 of 38 accounts lost money / $43k fees" (official leaderboard not read).
2. AI-Trader numeric results vs buy-and-hold (only abstract read).
3. AIEQ vs S&P 500 total return over the same dates through 2026 (undated third-party data).
