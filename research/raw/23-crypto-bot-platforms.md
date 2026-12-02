# Lane 23 - Open-source crypto bot platforms (Freqtrade, Hummingbot, Jesse)
Checked 2026-12-02. GitHub API (gh) was blocked for this session; I used the GitHub web pages and official docs instead.

## Findings
| Claim | Source | Conf |
|---|---|---|
| Freqtrade is very active: latest release 2026.11 on 30 Nov 2026, monthly releases (2026.10, 2026.9). 57.5k stars, 33.5k commits. | https://github.com/freqtrade/freqtrade/releases ; https://github.com/freqtrade/freqtrade | 90 |
| Freqtrade has backtesting, hyperopt, dry-run, FreqAI (self-training ML models), Telegram and web UI, SQLite persistence. | https://github.com/freqtrade/freqtrade | 90 |
| Freqtrade hyperopt uses Optuna (NSGAIIISampler), spaces (roi, stoploss, trailing, protection), losses incl. Sharpe/Sortino/Calmar/MultiMetric. Docs describe NO train/test split or walk-forward; you hold out data yourself via `--timerange`. | https://www.freqtrade.io/en/stable/hyperopt/ | 85 |
| Freqtrade backtest assumes NO slippage for fills inside the candle's high/low range; fees applied on entry and exit; entries at candle open; stoploss checked before ROI, which can make stoploss exits look more common than in live trading. | https://www.freqtrade.io/en/stable/backtesting/ | 90 |
| `lookahead-analysis` reruns the backtest per signal and compares indicator columns to find future-data use. It misses untriggered signals and can false-flag pairlist-dependent strategies. `recursive-analysis` checks indicators whose values depend on how much history is loaded (backtest vs live drift) and does a basic indicator-only look-ahead check. | https://www.freqtrade.io/en/stable/lookahead-analysis/ ; https://www.freqtrade.io/en/stable/recursive-analysis/ | 90 |
| Freqtrade protections: StoplossGuard, MaxDrawdown (equity mode recommended), LowProfitPairs, CooldownPeriod. Each pauses trading for a set duration. They are also applied in backtests. | https://www.freqtrade.io/en/stable/plugins/ | 90 |
| Freqtrade exchanges: Binance, Bybit, OKX, Kraken (spot + futures), Gate, Bitget, Hyperliquid, HTX, BingX, Bitvavo, KuCoin. Coinbase and Robinhood are NOT listed. Other CCXT exchanges "may work" without stoploss-on-exchange. | https://www.freqtrade.io/en/stable/exchanges/ | 85 |
| Kraken API gives only 720 candles; backtesting needs `--dl-trades` or Kraken trade CSV dumps, with high RAM use. | https://www.freqtrade.io/en/stable/exchanges/ | 85 |
| Freqtrade docs warn against `shift(-1)` in strategies, and say backtests never replace dry-run. Non-static pairlists make backtests non-reproducible. | https://www.freqtrade.io/en/stable/strategy-customization/ ; https://www.freqtrade.io/en/stable/backtesting/ | 85 |
| Hummingbot is Apache-2.0 with 21.5k stars; latest release v2.18.0 on 18 Nov (year not shown, presumably 2026), previous 22 Sep, 29 Jul. Strategy types: Scripts, Controllers, Executors. It has Coinbase (`coinbase_advanced_trade`) and Kraken spot connectors. No Robinhood. | https://github.com/hummingbot/hummingbot ; .../releases | 80 |
| Hummingbot paper trading: the README's example paper-trades against live Binance data with no keys. The README says Controllers can be backtested, but I found no detailed backtest docs (two doc URLs 404). Its focus is market making / HFT, not signal-based strategies. | https://github.com/hummingbot/hummingbot | 60 |
| Hummingbot's API can place orders and read balances, so its own blog says to protect it (e.g. Tailscale). | https://hummingbot.org/blog/ | 70 |
| Jesse is MIT-licensed, ~8.9k stars, 3.6k commits. Backtesting with Optuna + Ray optimisation, cross-validation, Monte Carlo. It claims backtests are free of look-ahead bias, but gives no verification tool. The GitHub Releases page is empty, so I could not verify its release cadence. | https://github.com/jesse-ai/jesse | 70 |
| Jesse live and paper trading come from a separate closed plugin that needs a license key from jesse.trade (`jesse install-live`). Price not stated in the docs, and I could not load the exchange list. | https://docs.jesse.trade/docs/livetrade | 75 |

## Not found / uncertain
- Jesse: price of the live plugin, supported exchange list, release cadence (all NOT FOUND; jesse.trade pages returned 403/404).
- Hummingbot: detailed backtesting docs and fee/slippage model (NOT FOUND); built-in kill switch or risk limits (NOT FOUND).
- Whether any of the three works with Robinhood Crypto: NOT FOUND for all three. Only a custom CCXT-style connector would do it, and I did not verify that CCXT supports Robinhood.
- Freqtrade dry-run internals (simulated fills from the live order book) not fetched.
- Maintainer bus factor and open-issue health: only page counts seen (Freqtrade 20 open issues, Hummingbot 64).

## Implications for this project
- None of these trade Robinhood stocks or reach Robinhood crypto. They are patterns and a possible crypto side-lab, not the stock engine. Kraken or Coinbase are the realistic crypto venues.
- Freqtrade's backtest does not charge slippage. Our simulator must add spread/slippage and taxes itself, and must not trust candle-fill assumptions.
- Look-ahead tooling here covers code bias only (indicators using future candles). It does nothing about an LLM remembering the future, which our simulator must handle separately (date-masked news, post-cutoff periods).
- Hyperopt without built-in walk-forward invites overfitting. We should enforce a sealed final-exam period outside the optimiser's reach.
- Freqtrade's dry-run is a good "paper-first" gate. Backtest, then dry-run, then small live is a workflow to copy.

## Tooling verdicts
- Freqtrade: use (as a pattern source; maybe as a crypto lab). Free, very active, MIT/GPL not verified. $0.
- Hummingbot: maybe. Market-making oriented, backtest docs thin, but has Coinbase and Kraken connectors. $0.
- Jesse: maybe. Clean backtest/optimise engine, but live/paper is a paid closed plugin with price unknown. Price NOT FOUND.

## Plan pitch
Copy Freqtrade's structure: a strategy is a plain file with declared tunable parameters in named spaces. Runs go backtest, then hyperopt on a training window only, then dry-run, then live. Add what it lacks: a sealed out-of-sample period the optimiser cannot touch, realistic slippage and tax charges, and a lookahead-analysis style test that reruns decisions with data truncated at each timestamp and flags any difference. Port the protections (stoploss guard, equity drawdown lock, cooldown, per-instrument lockout) as risk controls on the stock agent.

## Claims that most need independent verification
1. Freqtrade's licence (I believe GPL-3.0, from memory, unverified) and that no Robinhood path exists.
2. Hummingbot's actual backtesting capability and fee/slippage model.
3. Jesse's live-plugin price and exchange list.
