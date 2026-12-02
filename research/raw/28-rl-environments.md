# Lane 28 - RL trading environments and their evidence (checked 2026-12-02)

## Findings
| Claim | Source URL | Conf |
|---|---|---|
| FinRL (17.2k stars, 282 open issues, no GitHub releases) now describes itself as the original "educational and research" framework; production use is redirected to FinRL-X / FinRL-Trading. Newest dated status entry is 2022-06-25 (v0.3.5). Live trading in the original is "basic Alpaca support". | https://github.com/AI4Finance-Foundation/FinRL | 80 |
| FinRL README disclaimer: academic purposes only, not advice, do not deploy real money without professional advice. | same | 85 |
| FinRL-Meta (~2.0k stars, 76 open issues, not archived) is the "market environment and benchmark layer"; data connectors include Alpaca, IEXCloud (IEX Cloud is, from memory, shut down in 2024, so that connector is likely dead), QuantConnect, WRDS, Yahoo, Binance, CCXT. | https://github.com/AI4Finance-Foundation/FinRL-Meta | 70 |
| FinRL-Meta authors themselves list low signal-to-noise, survivorship bias and backtest overfitting as the main obstacles for financial RL benchmarks. | https://arxiv.org/pdf/2211.03107 (via search summary) | 70 |
| Gort et al. (arXiv 2209.05559): DRL trading papers commonly report inflated backtest profits from overfitting; picking the highest-return agent after tuning is a source of overfitting; plain K-fold CV is flawed for time series; they propose a hypothesis-test for probability of overfitting. Evidence is 10 cryptos, one short window. | https://arxiv.org/abs/2209.05559v1 | 75 |
| Gym-Trading-Env (499 stars, v1.1.3 on PyPI per badge, 15 open issues): fast Gymnasium env with margin/short support; its backtesting feature is "Coming soon". No last-commit date retrievable. | https://github.com/ClementPerroud/Gym-Trading-Env | 60 |
| gym-anytrading (2.4k stars, only 42 commits, Gymnasium API, no financial disclaimer; README says you will "extend your own" env, i.e. a toy). | https://github.com/AminHP/gym-anytrading | 65 |
| TensorTrade (7.4k stars, 1,093 commits, Apache-2.0, Python 3.11/3.12, dev version v1.0.4-dev). Its own README: PPO on BTC/USD beat buy-and-hold only at 0% commission (+$239 vs -$355); at 0.1% commission it lost $650. "Commission costs currently exceed prediction profits." | https://github.com/tensortrade-org/tensortrade | 80 |
| Surveys: RL-in-finance results depend heavily on data selection, cost assumptions and validation protocol; simulation-to-real is a core open problem; agents can exploit backtester/cost-model artifacts and fail out-of-sample under regime shifts. | https://arxiv.org/html/2408.10932v3 ; https://arxiv.org/pdf/2605.19337 (via search summaries, not fully read) | 60 |
| No independent third-party replication of FinRL results found, and no study measuring live RL performance versus its backtest found. | web searches 2026-12-02 | 55 |

## Not found / uncertain
- Last-commit dates for all five repos (GitHub page capture blanked them; gh API blocked in this session). Treat "maintained" as unverified beyond FinRL's own redirect to FinRL-X.
- Compute/RAM figures: NOT FOUND in a primary source. From memory, unverified: FinRL examples use stable-baselines3 PPO/A2C/DDPG on daily data for ~30 stocks; trains on CPU in minutes to hours, a 16 GB PC is plausible; GPU optional. Many seeds x walk-forward folds multiplies this.
- Whether FinRL-X/FinRL-Trading is real, mature, or just rebranding: not opened.
- Peer-reviewed live-trading evidence of RL beating buy-and-hold net of costs: NOT FOUND.

## Implications for this project
- Training an RL agent means: define state (prices, indicators), actions (position sizes), reward (return minus costs), then run millions of simulated steps on a historical series, repeated over seeds and walk-forward folds. It consumes the same replay simulator we need anyway, so the simulator is the shared core; the RL algorithm is optional.
- RL is a poor fit for a beginner: high variance across seeds, easy to overfit one history, results swing with cost assumptions (TensorTrade's own README shows edge vanishing at 0.1% costs), and the "news edge" thesis is text-based and does not fit a price-state gym.
- Better fit: an LLM/rules agent whose prompts, skills and parameters are tuned in a leak-free replay simulator with realistic costs, walk-forward splits, a sealed final-exam period and a buy-and-hold S&P benchmark. Few tunable knobs means less overfitting surface.
- Reuse from RL tooling: the Gymnasium-style reset/step interface as a design pattern for the simulator, and the Gort et al. idea of quantifying probability of backtest overfitting before trusting a tuned result.
- Risk control: a tuned-in-sample "winner" should be treated as suspect until it passes the sealed exam and a paper-trading period.

## Tooling verdicts
- FinRL: maybe (reading/learning only); upstream says education/research, production moved elsewhere. Free.
- FinRL-Meta: maybe; useful data-connector ideas, stale connectors (IEXCloud). Free.
- Gym-Trading-Env: maybe; decent fast env if RL is ever tried; no backtesting yet. Free.
- gym-anytrading: avoid for real work; toy. Free.
- TensorTrade: avoid as a foundation; dev-version, honest README shows costs kill it. Free.
- RL as the main strategy method: avoid for v1.

## Plan pitch
Build the replay simulator first with a Gymnasium-like step interface and a pluggable "agent" (LLM prompt, rule set, or later an RL policy). Tune only a handful of agent settings on training periods using walk-forward folds, report a probability-of-overfitting style check, and judge only on a sealed final-exam window versus S&P buy-and-hold net of costs. Revisit RL only if simple agents show a cost-surviving edge.

## Claims that most need independent verification
1. That no peer-reviewed study shows RL agents beating buy-and-hold net of costs live (absence of evidence from two web searches only).
2. Actual maintenance recency (last commits) of FinRL, FinRL-Meta, Gym-Trading-Env, TensorTrade.
3. Compute/RAM needs (from memory only).
