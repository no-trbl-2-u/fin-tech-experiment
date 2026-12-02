# Lane 19: QuantConnect LEAN (checked 2026-12-02)

## Findings
| Claim | Source | Conf |
|---|---|---|
| LEAN is Apache-2.0, event-driven, Python/C#, modular; CLI runs backtest/optimize/live/research in Docker | https://github.com/QuantConnect/Lean | 90 |
| Plans: Free $0, Researcher $84/mo ($844/yr), Team $168, Trading Firm $480, Institution $1,272 | https://www.quantconnect.com/pricing.md | 85 |
| Free: 1 backtest node, 0 live nodes, no paper/live trading, 10K orders/backtest cap. Researcher: 2 backtest, 2 live nodes, local coding (CLI/VSCode), paper + live, 10M orders cap | https://www.quantconnect.com/pricing | 85 |
| Local CLI requires membership of an org on a PAID tier; needs Docker running; Windows MS-Store Python unsupported (use Anaconda); docs give NO RAM figure | https://www.quantconnect.com/docs/v2/lean-cli/key-concepts/getting-started | 85 |
| Local backtests need data on disk: buy from QuantConnect, use Polygon/Databento/Theta Data, own data, or random `lean data generate` | same | 85 |
| Cloud nodes: backtest B-MICRO 2c/8GB up to B8-16 8c/16GB; live L-MICRO 0.5GB to L2-4 4GB; research R1-4 to R8-16 | https://www.quantconnect.com/docs/v2/cloud-platform/organizations/resources | 85 |
| Per-node monthly prices not on fetched pages. Third-party review claims backtest nodes $14-96/mo, live $24+/mo (unverified, may be dated) | search snippet only | 30 |
| Live brokers (docs list): Interactive Brokers, Alpaca (US equities/options/crypto), TradeStation, Tastytrade, Public, Schwab, Webull, Tradier, Coinbase, Kraken, Binance, etc. ROBINHOOD NOT LISTED | https://www.quantconnect.com/docs/v2/lean-cli/live-trading/brokerages | 85 |
| Staff said (older forum) Robinhood can't be added: no official API, won't rely on unofficial libs. Predates the official Robinhood MCP | https://www.quantconnect.com/forum/discussion/12914/robinhood-api-robin-stocks/ (search snippet) | 55 |
| Default slippage = NullSlippageModel (ZERO slippage); VolumeShareSlippageModel available; custom fill/slippage/fee models are plain classes; fee example `ConstantFeeModel` | https://www.quantconnect.com/docs/v2/writing-algorithms/reality-modeling/slippage/key-concepts ; .../reality-modeling/key-concepts | 85 |
| Walk-forward is implemented in-algorithm: scheduled `train` re-optimises params on trailing window (e.g. 365d) monthly, applies winner | https://www.quantconnect.com/docs/v2/writing-algorithms/optimization/walk-forward-optimization.md | 85 |
| Parameter optimisation: local in Docker free of node charges; cloud billed hourly in credits (snapshot $0.15-0.60/h nodes) | https://quantconnect.com/docs/v2/lean-cli/optimization/deployment (search snippet) | 55 |
| Tiingo News Feed: ~10,000 US equities, from Jan 2014, second frequency, streamed as events (staff: "point in time"); needs dataset subscription; forum says ~$10/mo | https://www.quantconnect.com/docs/v2/writing-algorithms/datasets/tiingo/tiingo-news-feed (search snippet) + forum | 55 |
| Official remote MCP server (https://www.quantconnect.com/api/v2/mcp): projects/files, compile, backtests, optimisations, paper-live deploy, research notebooks; needs paid agent node (A1-1 etc.; free A-MICRO can't). Works with Claude Code | https://www.quantconnect.com/docs/v2/ai-assistance/mcp-server/key-concepts | 85 |
| Repo github.com/QuantConnect/mcp-server (Docker) exists; status possibly deprecated in favour of remote MCP; community quantconnect-mcp on PyPI | search results only | 45 |

## Not found / uncertain
- Node monthly prices, US equity/options data prices (QCC credits), Benzinga news price/PIT detail: NOT FOUND (pricing pages rendered without numbers; dataset doc URLs 404'd).
- RAM needs for local LEAN on 16 GB Windows: NOT FOUND officially. From memory, unverified: Docker Desktop/WSL2 plus LEAN container for daily equity strategies is light (a few GB); minute-resolution options universes can be heavy.
- Whether LEAN has a current Robinhood plugin: no evidence; GitHub issues not opened.
- Whether current Researcher plan alone covers local use plus live nodes cost, and whether the Free plan still allows local CLI (docs say paid org required).

## Implications for this project
- Robinhood live execution is not available through LEAN. Use LEAN purely as the simulator ("flight simulator"); live orders go via Robinhood MCP in a separate executor, or via Alpaca/IBKR if the owner changes broker.
- LEAN's default zero-slippage is dangerous: must explicitly set spread/volume slippage, per-order fees and model taxes outside LEAN (it does not model taxes).
- Strategy logic and signals should be emitted as a decoupled interface so the same agent code runs in backtest and live.
- LEAN's data feed enforces time ordering (no look-ahead in the engine), but LLM training-memory leakage is not addressed by LEAN; needs a separate control (post-cutoff test period or anonymised headlines).
- Walk-forward and out-of-sample holdout must be built by the user (scheduled train function, plus a locked final date range); benchmark vs SPY buy-and-hold is a one-line benchmark setting.
- Budget: roughly $84/mo Researcher (minimum for local CLI) plus data, news (~$10 unverified) and optional agent node; verify total.

## Tooling verdicts
- LEAN engine (local, Docker): use - open source, serious fill/event model; need paid org for CLI; $84/mo plan.
- QuantConnect cloud backtest: maybe - convenient, but data stays on their side and costs scale.
- Official QC MCP server: maybe - lets Claude Code edit/run backtests; needs paid agent node (price NOT FOUND).
- LEAN live with Alpaca/IBKR: maybe - only if leaving Robinhood.
- LEAN live with Robinhood: avoid - unsupported.
- Tiingo News via QC: maybe - PIT timestamps good, ~$10/mo unverified.

## Plan pitch
Use LEAN CLI locally as the replay engine: custom slippage/fee models, a news-event handler that feeds timestamped headlines to an LLM agent, scheduled walk-forward retuning, a sealed final-exam date range, and SPY as benchmark. The same signal code then drives the Robinhood MCP executor with human approval on. Start with daily/hourly bars to stay within 16 GB.

## Claims that most need independent verification
1. Real monthly total (plan + nodes + equity/options/news data) for a local-only workflow.
2. Whether the free tier or Researcher is required for CLI and which data is downloadable locally and at what price.
3. Point-in-time quality of Tiingo/Benzinga timestamps (publish vs ingestion time).
