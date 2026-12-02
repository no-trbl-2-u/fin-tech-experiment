# Lane 20: NautilusTrader (checked 2026-12-02)

## Findings
| claim | source URL | confidence |
|---|---|---|
| Licence: LGPL-3.0 (hypersync builds add MPL-2.0 code). Fine for private use; no copyleft burden on your own strategy code if you only import it. | https://github.com/nautechsystems/nautilus_trader | 85 |
| Maturity: ~32k stars, Rust core + Python control layer. v2.0.0 is still in release-candidate stage (rc10 on 2026-11-30); docs say API "becoming more stable", breaking changes between releases, rc not recommended for production. | https://github.com/nautechsystems/nautilus_trader ; https://github.com/nautechsystems/nautilus_trader/releases | 85 |
| Cadence: rc5 15 Sep, rc6 4 Oct, rc7 15 Oct, rc8 28 Oct, rc9 10 Nov, rc10 30 Nov 2026: roughly every 1-3 weeks, and every one lists breaking changes (renames, removed classes, DB schema changes). Pin a version. | https://github.com/nautechsystems/nautilus_trader/releases | 85 |
| Plain `pip install` resolves to the 1.x line; 2.x needs `--pre`. Python 3.13-3.15, 64-bit only (rc7 dropped 3.12). | https://nautilustrader.io/docs/latest/getting_started/installation | 85 |
| Windows: official support is "Windows Server 2022 or later, x86_64"; Windows wheels exist (nightly channel, none in develop). Desktop Windows 10/11 not explicitly named; docs say other platforms "may work but aren't tested in CI". WSL2/Linux is the safer route. | https://nautilustrader.io/docs/latest/getting_started/installation | 80 |
| Backtest and live use the same core components; same strategy code runs in backtest, sandbox (live data, simulated fills) and live. Docs caveat that live adds venue/timing/reconciliation behaviour a sim may not reproduce. | https://nautilustrader.io/docs/latest/concepts/overview ; https://nautilustrader.io/docs/latest/concepts/behavioral_models/ | 85 |
| Fill models: Default (uses recorded book; prob_fill_on_limit=1.0, prob_slippage=0.0), BestPrice, OneTickSlippage, Probabilistic, Two/ThreeTier, SizeAware, CompetitionAware, VolumeSensitive, MarketHours; custom via is_limit_filled()/is_slipped(); `random_seed` for reproducibility. Tier sizes are fixed constants. Bar data lacks intra-bar timing, so bar-driven fills are approximate. | https://nautilustrader.io/docs/latest/concepts/backtesting/fill-models/ | 85 |
| Fee models: MakerTakerFeeModel (default), FixedFeeModel, PerContractFeeModel, plus option/probability models; custom via get_commission(). Instrument-level maker_fee/taker_fee removed in rc6. Nothing built-in for US equity regulatory fees (SEC/TAF), spread or tax; would be custom. | https://nautilustrader.io/docs/latest/concepts/behavioral_models/ ; releases page | 75 |
| Latency model: StaticLatencyModel (insert/update/cancel delays in ns) or custom subclass; only affects simulated execution. | https://nautilustrader.io/docs/latest/concepts/behavioral_models/ | 85 |
| Integrations list (stable): Databento, Interactive Brokers, Coinbase, Binance, Bybit, Kraken, OKX, Polymarket, Betfair, Tardis, CoinAPI, FinFeed etc.; Kalshi beta. NO Robinhood broker, Alpaca, Tradier, Schwab, Polygon. ("Lighter on Robinhood" is a crypto DEX, unrelated to the brokerage.) | https://nautilustrader.io/docs/latest/integrations | 90 |
| IB adapter: via TWS/IB Gateway socket API; stocks, options, futures, FX etc.; paper ports 7497/4002; historical bars/ticks with IB pacing limits; requires protocol >= 213. | https://nautilustrader.io/docs/latest/integrations/interactive_brokers/ | 85 |
| Custom data (e.g. news): define class with ts_event and ts_init (`@customdataclass`), register, wrap in CustomData/DataType, write to ParquetDataCatalog in ascending ts_init order, add to BacktestEngine via `add_data` (sorted by ts_init), strategy `subscribe_data`/`on_data`. Replay is ordered by ts_init, which gives a natural no-lookahead control if ts_init = time the news was knowable. No news example in docs; BacktestDataConfig takes only built-in types. | https://nautilustrader.io/docs/latest/concepts/data | 80 |
| RAM: no official figures. Discussion #3406 (out of memory loading ticks) - maintainer advice is chunked streaming via high-level BacktestNode; PR #3513 thread reports optimize_file_loading exhausting memory. Wheels use 128-bit high-precision mode by default. | https://github-users.yhajoka.workers.dev/nautechsystems/nautilus_trader/discussions/3406 (mirror, via search snippet only) ; installation page | 45 |

## Not found / uncertain
- Official RAM/footprint numbers: NOT FOUND. Daily bars for a few hundred symbols should be small, but unverified.
- Whether desktop Windows 10/11 is supported: only Windows Server 2022+ is named.
- Beginner learning curve: no primary source. My judgement (unverified): steep (event-driven actors, message bus, instrument/venue/account setup, frequent API breaks).
- Any US-equity commission/SEC-fee model, borrow/short cost, tax modelling: NOT FOUND (assume custom).
- Fill-model page `/concepts/fill_models` returned 404; used /backtesting/fill-models/.
- Stock-split/dividend adjusted-data handling: not checked.

## Implications for this project
- Robinhood has no adapter. Nautilus can be the simulator, but live execution to Robinhood would need a custom execution client wrapping the Robinhood MCP/API (substantial work, API churn). Alternatively keep Nautilus for research/backtest only and run a thin separate live loop, or use IB (adapter is stable) if broker choice is open.
- Parity is real for strategy code, but only if the agent logic is a Nautilus Strategy/Actor; an LLM agent calling external tools would need its decisions fed in as deterministic, cached, timestamped signals during replay.
- No-lookahead: ts_init-ordered replay of custom news data is a good structural guard, but it does not stop an LLM's memorised knowledge; that is a separate problem.
- Costs: realistic equity costs (spread, SEC/TAF fees, slippage, tax) require custom fee/fill models; with bar data intra-bar fills are approximate.
- Unfinished 2.0 line with 1-3 weekly breaking releases: pin one rc, budget maintenance time. 16 GB RAM is likely fine with chunked catalogs (unverified).
- Cockpit/dashboard must be built separately; Nautilus offers no ready UI.

## Tooling verdicts
- NautilusTrader backtest engine: maybe - powerful and honest about limits, but heavy for a beginner and unstable API; free.
- Nautilus live engine for Robinhood: avoid for now - no adapter.
- Nautilus Interactive Brokers adapter: maybe - only if IB is considered; free software (IB data fees separate).
- Databento adapter: maybe - stable data source; pricing not in my lane.

## Plan pitch
Use a lightweight own replay harness (or Nautilus pinned to one rc under WSL2/Linux) that feeds time-stamped bars and news in ts_init order into a decision function, with custom equity fee/slippage models and a sealed holdout period. Decide after a one-week spike: if a simple strategy runs end to end in Nautilus in a few days, keep it; otherwise write a minimal custom event loop.

## Claims that most need independent verification
1. Desktop Windows 10/11 actually runs the 2.0 rc wheels (docs name only Windows Server 2022+).
2. Memory behaviour on realistic multi-year, multi-symbol datasets (only anecdotal threads, via mirror).
3. That no third-party community adapter exists for Robinhood/Alpaca (only the official docs and one search were checked).
