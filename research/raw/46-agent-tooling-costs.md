# Lane 46 - LLM agent tooling and costs (checked 2026-12-02)

## Findings
| Claim | Source URL | Confidence |
|---|---|---|
| Price per MTok (input / output): Haiku 5.5 $0.10/$0.50 (prompts <=100k; $0.50/$2.50 above); Sonnet 5.5 $2/$10; Opus 5.5 $4/$20; Fable 5.2 $8/$40; Haiku 4.5 $1/$5 | https://platform.claude.com/docs/en/about-claude/pricing | 95 |
| Cache hit: Sonnet 5.5 $0.10/MTok (0.05x), Opus 5.5 $0.20, Haiku 5.5 $0.01. 5-min cache write 1.25x, 1-hour write 2x. Cache and batch discounts stack | same | 95 |
| Batch API: 50% off input and output (Sonnet 5.5 $1/$5, Haiku 5.5 $0.05/$0.25, Opus 5.5 $2/$10). Not available for fast mode or Managed Agents sessions | same | 95 |
| Models 4.7 and later use a tokenizer producing ~30% more tokens for the same text (affects estimates) | same | 90 |
| Web search tool costs $10 per 1,000 searches; web fetch has no extra charge beyond tokens. Tool-use system prompt adds ~286 tokens (Sonnet 5.5) | same | 90 |
| No free API tier; minimum credit purchase $5 | same | 90 |
| Managed Agents bills tokens plus $0.08 per running session-hour | same | 90 |
| Headless run: `claude -p "..." --output-format json` returns result, session_id, `total_cost_usd`; `--json-schema` gives validated `structured_output`; `--resume <id>`; `--max-budget-usd` cap; `--bare` skips hooks/skills/MCP/CLAUDE.md for reproducible runs; `--mcp-config` supplies MCP servers; `--permission-prompts none` denies anything needing a human | https://code.claude.com/docs/en/headless | 92 |
| Scheduling: cloud scheduled tasks (Anthropic-run, machine off OK, min 1 h, fresh git clone, no local files, connectors only); Desktop scheduled tasks (your machine, local files, MCP config files); `/loop` (needs open session, expires after 30 days, jitter up to 30 min late); GitHub Actions `schedule` also works | https://code.claude.com/docs/en/scheduled-tasks | 90 |
| Agent SDK (Python/TypeScript) takes `mcpServers` (stdio, http/sse, or in-process SDK servers), `allowedTools` with `mcp__server__*` wildcards. Swapping real tools for mock servers is a config change | https://code.claude.com/docs/en/agent-sdk/mcp | 92 |
| Agent Skills = folder with `SKILL.md` (name + description frontmatter) plus optional files/scripts. Metadata ~100 tokens always loaded; body <5k tokens when triggered. Claude Code skills are plain files in `.claude/skills/` (git-versionable). API skills are uploaded via `/v1/skills`, workspace-wide, and do NOT sync across surfaces | https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview | 92 |
| Alpaca official MCP server (MIT): orders, positions, stock/option/crypto bars, news, snapshots; paper trading default `ALPACA_PAPER_TRADE=true` | https://github.com/alpacahq/alpaca-mcp-server | 80 |
| Massive (ex-Polygon) MCP server (MIT, experimental): tools `search_endpoints`, `call_api`, `query_data`; historical aggregates, trades/quotes, Benzinga news and ratings; needs API key; hosted at mcp.massive.com | https://github.com/polygon-io/mcp_polygon | 70 |
| Many community yfinance/Finnhub/Alpha Vantage MCP servers exist; I did not vet their maintenance, licences or security | https://geekflare.com/guides/best-financial-data-mcp-servers/ (search snippet only) | 35 |

### Cost estimate (my arithmetic from the price table, not a quoted figure)
Assumed single-call decision: 20k input tokens (instructions, skill, market snapshot, headlines), 1.5k output, no tools.

| Model | Per decision | Per 1,000 decisions | Batch (-50%) |
|---|---|---|---|
| Haiku 5.5 | $0.003 | ~$2.75 | ~$1.40 |
| Sonnet 5.5 | $0.055 | ~$55 (~$32 if 12k of input is cached) | ~$27 (~$16 with cache) |
| Opus 5.5 | $0.11 | ~$110 | ~$55 |
| Fable 5.2 | $0.22 | ~$220 | ~$110 |

A multi-turn agentic loop with tool calls (assume ~100-150k cumulative input tokens) costs roughly 5-10x more: ~$0.25-0.5 per decision on Sonnet 5.5, i.e. ~$250-500 per 1,000. A live schedule of 1 decision per market hour (~7/day, ~150/month) on Sonnet 5.5 is about $8/month single-call, ~$40-75 agentic. Add the ~30% tokenizer inflation as a safety margin.

## Not found / uncertain
- Cloud scheduled-task (routines) pricing and run limits: not opened (page https://code.claude.com/docs/en/routines.md not fetched). NOT FOUND.
- Whether Claude Code subscription plans can be used for unattended `-p` runs versus API key: `--bare` doc says API key required; plan rules not verified.
- Any existing MCP record/replay (VCR-style) tool: NOT FOUND in my sources. Official MCP registry and modelcontextprotocol.io were not opened.
- Maintenance dates of finance MCP servers (no last-commit dates visible); free-tier rate limits for Massive/Alpaca data not verified. Market data historical depth and "as-of" news timestamps not checked (other lanes).
- Tokens per decision are assumptions; measure with token counting endpoint.

## Implications for this project
- Cheap enough to backtest: 1,000 single-call decisions cost $2-55 on Haiku/Sonnet (half with Batch). Use a cheap model for screening runs and Sonnet-class for final exam runs; budget a few hundred dollars for a serious tuning campaign, not thousands.
- Simulator design: run the agent through the Agent SDK with `mcpServers` pointing at OUR OWN mock MCP servers (market data, news, broker) that serve only data timestamped before simulated "now" and fill orders with a cost model. Same tool names as live, so the agent code is identical live vs sim. Only config differs.
- Package "instructions + skills + settings" as a git folder (`.claude/skills/*`, system prompt file, settings JSON). Version = git commit hash; a simulator run records that hash plus model ID and `total_cost_usd`. Swapping a variant is checking out a different folder, with `--bare` plus explicit flags for reproducibility.
- Batch API cannot do multi-step tool loops interactively (it is single-request), so cheap batch backtests suit single-shot decision prompts with pre-assembled context; agentic backtests must use live (full price) calls.
- Unattended live running: Desktop scheduled task or plain OS scheduler (Windows Task Scheduler) running `claude -p`/SDK script is simplest; cloud tasks have min 1 h and only fresh clone/connectors. `/loop` is unsuitable (session-bound, 30-day expiry, jitter).
- Look-ahead leakage from model memory cannot be fixed by tooling here; use models whose training cutoff precedes test windows or treat results as contaminated (needs another lane).

## Tooling verdicts
| Tool | Verdict | Reason / cost |
|---|---|---|
| Claude Agent SDK (Python/TS) | use | programmatic loop, MCP config, cost tracking; pay per token |
| `claude -p` headless + `--bare` | use | simple scheduled/CI runs; same token costs |
| Agent Skills as files in git | use | free; versionable and swappable |
| Skills API upload | avoid for now | workspace-wide, not synced, code-exec container with no network |
| Batch API | use for backtests of single-shot prompts | -50% |
| Prompt caching | use | cache reads 0.05-0.1x |
| Claude Managed Agents | maybe | +$0.08/session-hour, no batch; no clear need |
| `/loop` | avoid | session-bound, expires |
| Desktop / OS-scheduler runs | use | machine must be on; free |
| Cloud scheduled tasks | maybe | min 1 h, no local files; pricing NOT FOUND |
| Alpaca MCP | maybe | good for paper-trading comparison/data; separate broker, not Robinhood |
| Massive/Polygon MCP | maybe | experimental; historical + news; paid tiers unknown |
| Community yfinance MCPs | avoid for sim | unvetted, unofficial data, no point-in-time guarantees |

## Plan pitch
Build the trading agent as an Agent SDK program whose tools are three MCP servers (data, news, broker). In live mode they wrap Robinhood/data vendors; in simulation they are our own replay servers driven by a simulated clock that refuses any data stamped after "now" and fills orders using a cost model. Agent instructions and skills live in one git folder; every sim run logs commit hash, model, cost and score versus an S&P 500 buy-and-hold benchmark. Screen variants with Haiku/batch, confirm finalists with Sonnet on a held-out period.

## Claims that most need independent verification
1. That the Messages Batch API can run these decision prompts (single request each) at the stated 50% discount with caching stacking, and any queue-latency limits (only the pricing page was read).
2. Cloud scheduled task (routines) limits and cost, and whether unattended `claude -p` is allowed on a subscription versus requiring an API key.
3. The Massive (Polygon) and Alpaca MCP servers' free-tier limits, historical depth and whether their news carries reliable publication timestamps for point-in-time replay.
