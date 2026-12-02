# Lane 24 - Open-source LLM trading-agent frameworks (checked 2026-12-02)

## Findings
| Claim | Source URL | Confidence |
|---|---|---|
| TradingAgents paper (Xiao et al., v7): analysts (fundamental/sentiment/technical), bull/bear researchers, traders, risk team; gpt-4o-mini/gpt-4o for quick tasks, o1-preview for deep reasoning; ~11 LLM calls and 20+ tool calls per prediction | https://arxiv.org/html/2412.20138 | 85 |
| TradingAgents evaluation: only Jan 1 - Mar 29 2024 (3 months), AAPL/GOOGL/AMZN; reported cum. return 23-27%, Sharpe 5.6-8.2, max DD 0.9-2.1%. Authors admit Sharpe is above expected range. Transaction costs not stated. No dollar token cost given | https://arxiv.org/html/2412.20138 | 85 |
| TradingAgents repo: Apache-2.0, ~124k stars, 519 commits, no formal releases listed. Current README describes a main agent plus specialist agents (equity, macro, quant, risk) and Markdown skills; says it "researches and answers; it does not place trades"; backtesting not mentioned on page. Needs a Tauric API key for filings/news data even with other LLM providers | https://github.com/TauricResearch/TradingAgents | 70 (page rendering may be summarised; README seems to have changed from the paper design) |
| TradingAgents maintainer admitted (Jun 13 2026) data-level leakage fixed (yfinance news filtering) but model-level (memorised) leakage is a "fundamental limitation"; issue #805 still open, blinding proposals unanswered as of Oct 12 2026 | https://github.com/TauricResearch/TradingAgents/issues/805 | 90 |
| Independent one-year reproduction (Jan 2025-Jan 2026, 5 tickers, $100K): buy-and-hold $104.8K; TradingAgents $106.4K gross, $102.3K net; Sharpe 0.43 gross to 0.22 net; commissions ~$4,080; token cost not itemised | https://www.alphaxiv.org/abs/2605.16895.md (The Alpha Illusion, arXiv 2605.16895) | 75 (secondary summary) |
| FINSABER (long-horizon re-test, 2004-2024, survivorship-aware, includes delisted S&P names, commissions modelled): FinMem and FinAgent did not beat buy-and-hold in most setups; no significant alpha (p>0.34); LLMs too conservative in bull, too aggressive in bear markets. Pretraining leakage acknowledged but not corrected. TradingAgents not tested (no code at that time, 3 symbols/3 months) | https://arxiv.org/html/2505.07078v4 | 85 |
| FinMem (Yu et al., arXiv 2311.13743): profiling + layered memory (working + long-term ranked by recency/relevancy/importance) + decision module. Repo MIT, 973 stars, last dated README item June 2024; train mode fills memory, test mode replays dates (--start-time/--end-time); needs OpenAI embeddings key (ada-002) regardless of chat backend | https://arxiv.org/abs/2311.13743 ; https://github.com/pipiku915/FinMem-LLM-StockTrading | 80 |
| FinAgent (KDD'24, arXiv 2402.18485): multimodal (news, prices, charts), tools (technical indicators, expert guidance), diversified memory retrieval, two-level reflection; 6 datasets incl. crypto; headline 92.27% return on one dataset. Official code link NOT confirmed | https://arxiv.org/abs/2402.18485v2 | 70 |
| FinRobot (AI4Finance): Apache-2.0, 8.5k stars; V2 desktop = lead agent + 5 pipeline agents + bull/bear/judge debate + 32 deterministic valuation operators; research/valuation oriented (DCF, comps, earnings), not a documented backtest/trading engine; desktop build macOS Apple Silicon only | https://github.com/AI4Finance-Foundation/FinRobot | 80 |
| FinGPT: MIT, ~21.8k stars; sentiment models and FinGPT-Forecaster (Dow 30 only, weekly direction from news); last dated release Nov 2023; "not a trading system", academic-use disclaimer | https://github.com/AI4Finance-Foundation/FinGPT | 80 |
| Other traction: AI Hedge Fund (virattt) ~45.3k stars Jan 2026; Vibe-Trading (HKUDS) claims walk-forward/Monte Carlo/bootstrap backtest tools; Agentic Trading Lab (Open-Finance-Lab) leaderboard on shared market windows. Not opened individually | https://arxiv.org/pdf/2601.13770 ; https://github.com/HKUDS/Vibe-Trading ; https://github.com/Open-Finance-Lab/AgenticTrading | 40 |
| Reproducibility audit of execution realism in LLM trading research exists (data provenance, temporal splits, timing, turnover, costs) | https://arxiv.org/pdf/2606.08285.pdf | 40 (title/summary only via search) |

## Not found / uncertain
- Last-commit dates and current release tags for all repos (GitHub API blocked; pages show no dates).
- Dollar LLM cost per decision: no framework publishes one. Only call counts (TradingAgents ~11 LLM + 20 tool calls per prediction). Estimate must be measured by us.
- FinAgent official code repo; FinMem independent evaluation beyond FINSABER.
- Whether TradingAgents' current backtest mode exists in the new README (page does not mention it).
- Opened-page verification of AI Hedge Fund, Vibe-Trading, Agentic Trading Lab.

## Implications for this project
- Published headline results (3-month windows, Sharpe >5) are not credible evidence; the only longer, cost-aware, survivorship-aware tests (FINSABER, Alpha Illusion) show LLM agents roughly tie or lose to buy-and-hold net of costs. Treat the news-reaction edge as unproven.
- None of these is a trading engine for Robinhood; none is a validated simulator. We should reuse ideas, not adopt a framework wholesale: role split (analysts, bull/bear debate, risk gate), layered/reflective memory, deterministic compute separated from LLM narration (FinRobot).
- Model-level leakage is unsolved even by the leading project; our simulator must itself enforce point-in-time data, blinding (ticker/date masking), and post-cutoff final exam (lane 25).
- Costs: add LLM token cost to net returns; multi-call debate designs are expensive and hard to run over many years, so cheap single-agent baselines must be compared against multi-agent ones.
- Keep final order authority outside the LLM (deterministic risk module, position limits, Robinhood trade-approval), as the Alpha Illusion paper recommends.

## Tooling verdicts
- TradingAgents: maybe - study/prompt-and-role patterns and its data-leak fix; free (Apache-2.0) plus LLM API fees; no trading, unclear backtest, needs Tauric API for data.
- FinMem: maybe - small, reusable memory design and train/test date replay; stale since mid-2024; needs OpenAI embeddings.
- FinRobot: maybe (ideas only) - research/valuation focus, macOS-only desktop.
- FinGPT: avoid as core - sentiment/forecaster models for Dow 30, dormant releases; sentiment models maybe as cheap feature.
- FinAgent: avoid - code availability unconfirmed.
- FINSABER benchmark methodology: use as evaluation template (see paper).
- AI Hedge Fund / Vibe-Trading / Agentic Trading Lab: maybe - unverified, inspect before use.
All cost $0 software; LLM API cost unknown until measured.

## Plan pitch
Do not adopt a framework; write a small own agent (analyst, skeptic/risk, decider) whose instructions and skills are Markdown files, and run it inside our own point-in-time replay simulator with blinded tickers/dates, realistic costs, token cost deducted, and a post-cutoff holdout. Benchmark it against buy-and-hold S&P 500 and against a no-LLM rule baseline, using FINSABER's setup (many symbols, 10+ years incl. delisted, regime breakdown) as the template. Use TradingAgents/FinMem as reference implementations for role design and memory.

## Claims that most need independent verification
1. TradingAgents repo state: maintenance cadence, whether it has a real backtest mode, and the Tauric API data dependency (the fetched README differs from the paper).
2. The Alpha Illusion TradingAgents reproduction numbers (read only via a summary page).
3. Star counts and capabilities of AI Hedge Fund, Vibe-Trading and Agentic Trading Lab (from search snippets only).
