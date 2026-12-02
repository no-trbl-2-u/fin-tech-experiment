# Lane 25 - LLM look-ahead bias (checked 2026-12-02)

Note: only abstracts/summaries were opened (arxiv abs pages and one HTML page, read via a summarising fetch tool); full-paper effect sizes mostly not verified.

## Findings
| Claim | Source URL | Confidence |
|---|---|---|
| GPT-4o (cutoff Oct 2023) recalls S&P 500 daily levels pre-cutoff with ~0.61% MAPE and 69-81% directional accuracy; post-cutoff MAPE 13-20% and direction 44-49% (coin flip). Recall vanishes after cutoff. | https://arxiv.org/html/2504.14765v2 | 80 |
| Telling the model to "only use data before date X" in a system prompt did not stop accurate recall of later data (98% GDP accuracy). Prompt date-fences are not a safeguard. | https://arxiv.org/html/2504.14765v2 | 80 |
| Masking company names in earnings calls failed: the model still identified the company 100% for Apple/Meta/Microsoft, >85% for all Magnificent Seven. Authors say post-cutoff data should be the PRIMARY evaluation sample; small post-cutoff samples have low power. | https://arxiv.org/html/2504.14765v2 | 80 |
| A statistical test (Lookahead Propensity) finds forecast skill is larger where the model likely memorised the outcome; the effect is positive in-sample and drops to ~zero just after the training cutoff. | https://arxiv.org/abs/2512.23847 | 85 |
| Glasserman & Lin: in-sample, anonymised headlines gave BETTER GPT sentiment strategy results than raw ones (a "distraction effect" outweighs look-ahead); post-training-window, look-ahead is not a concern. | https://arxiv.org/abs/2309.17322 | 85 |
| Anonymisation destroys useful information: in earnings-call work, information loss was larger than look-ahead bias effects. | https://arxiv.org/html/2511.15364v1 (via search snippet only) | 55 |
| "Parametric look-ahead bias": largest model-level in-sample return correction -67.1% (five 7-14B models, five mega-cap stocks); decoding fix FinCAD raised in/out-of-sample rank correlation 0.779 to 0.846. Small sample, preprint. | https://arxiv.org/abs/2605.24564 | 60 |
| Look-Ahead-Bench reports "significant lookahead bias in standard LLMs" (Llama 3.1, DeepSeek 3.2) via alpha decay across regimes; point-in-time models (Pitinf) generalise better. No numbers read. | https://arxiv.org/abs/2601.13770 | 60 |
| "Profit Mirage": back-tested LLM-agent returns "evaporate once the model's knowledge window ends"; proposes FinLake-Bench. No numbers read. | https://arxiv.org/abs/2510.07920 | 60 |
| ChronoBERT/ChronoGPT: yearly models since 1999 trained only on text available by each date; news-based next-day return Sharpe comparable to much larger Llama, so bias described as "modest" and model/application dependent. Small (BERT/GPT-2 scale) models only. | https://arxiv.org/abs/2502.21206 | 75 |
| Live/forward benchmarks exist (LiveTradeBench, 50-day live, 21 LLMs; Agent Market Arena; Alpha Arena anecdotal: only 6 of 32 stock-round results gained). | https://arxiv.org/abs/2511.03628 ; search summary only for others | 50 |

## Not found / uncertain
- Pitched effect sizes (Sharpe inflation) for frontier models; not read from full papers.
- Cutoff dates of ChronoBERT models were not on the abstract page.
- Whether frontier agent models (with tools/web) can be fenced at all: NOT FOUND.
- Exact training cutoff of the model to be used (stated mid-2026) is the owner's premise, not verified here.

## Implications for this project
- Any replay of dates before the model's training cutoff is contaminated, and the model can recall prices/news outcomes; masking and prompt fences are unreliable. Treat in-cutoff results as plausibility checks only.
- The valid exam is dates strictly after the cutoff (from mid-2026 on), scored on data the model could not have seen. Today is Dec 2026, so only about 5-6 months exist, a small, low-power sample; compare to S&P buy-and-hold with wide error bars.
- Forward paper trading (live, with decisions logged with timestamps before outcomes) is the real final exam and grows the sample daily.
- For earlier history, use rules/quant strategies (no LLM memory) or small time-stamped models (ChronoBERT-type) for news scoring; LLM agent tuning on old data mainly measures memory.
- Simulator must feed point-in-time data only (as-published news, unadjusted-then-known fundamentals) and log every prompt/output for audit.
- Do not tune agent prompts on the post-cutoff window repeatedly; each tuning pass burns the scarce clean sample.

## Tooling verdicts
- ChronoBERT/ChronoGPT (Hugging Face, manelalab): maybe - cheap, free, small; for news sentiment in pre-cutoff replay.
- Look-Ahead-Bench / FinLake-Bench: maybe - for measuring a candidate model's leakage; unverified usability.
- FinCAD decoding: avoid - needs open-weight model access, immature.
- Entity masking: maybe - cheap hygiene, not proof; can hurt signal.
- Live/forward paper trading: use - $0.

## Plan pitch
Split time into three zones: pre-cutoff (rules-only strategies and small time-stamped models; LLM agent not trusted), post-cutoff to today (one-shot clean exam for the LLM agent, tuned only on a small slice and exam kept sealed), and forward paper trading with immutable timestamped decision logs. Run a memorisation probe (ask the model to recall prices/headline dates for the replay period) to measure how contaminated each date range is before trusting any replay score.

## Claims that most need independent verification
1. Effect sizes of leakage for current frontier models (only abstracts read; -67.1% figure is for small models/5 stocks).
2. ChronoBERT's claim that bias is "modest" generalises beyond news-return prediction.
3. That "Profit Mirage"/Look-Ahead-Bench conclusions hold for tool-using agents, not just prompted forecasters.
