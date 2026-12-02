# Lane 03: Robinhood agentic accounts / Trading MCP (checked 2026-12-02)

## Findings
| Claim | Source | Conf |
|---|---|---|
| Robinhood launched "Agentic Trading" (beta) + Agentic Credit Card 2026-05-27; agents connect via Trading and Banking MCP servers; launch asset class equities only, options/crypto/event contracts/futures "planned" | https://robinhood.com/us/en/newsroom/robinhood-is-now-open-to-agents/ | 90 |
| MCP endpoint: https://agent.robinhood.com/mcp/trading. Supported clients: Claude Code (`claude mcp add robinhood-trading --transport http <url>` then /mcp authenticate), Claude Desktop custom connector, ChatGPT dev mode, Codex/Codex CLI, Cursor, Grok, Perplexity, Replit, others | https://robinhood.com/us/en/support/articles/onboarding-an-external-agent/ | 92 |
| "Agentic account" (called "MCP account"/"Agentic account") = separate self-directed individual (non-IRA) account you fund yourself; agent can TRADE only there but has READ access to all your Robinhood accounts incl. account numbers, positions, balances, order history | same + https://robinhood.com/us/en/support/articles/agentic-trading-overview/ | 92 |
| Opened during MCP authentication flow; requires a primary individual investing account in good standing; counts toward the 10 self-directed individual account cap | onboarding article above | 90 |
| Trade approvals ON by default: agent proposes, you place manually in app. Can be turned off (Agent Settings > General, after acknowledging risks); then agent places "eligible" trades without per-order confirmation; "certain trades may still require approval" (unspecified) | https://robinhood.com/us/en/support/articles/robinhood-agents-overview/ ; https://robinhood.com/us/en/support/articles/setting-up-an-agent/ | 85 |
| Approvals for MCP/outside-agent accounts "still rolling out, not all customers have access"; terms say setting may not function as described during testing | https://www.finder.com/stock-trading/robinhood-agentic-accounts (secondary quoting Robinhood); search snippet of support pages | 60 |
| Crypto trade approvals must stay on in CA, CT, NY | https://www.pymnts.com/?p=4264530 (secondary) | 65 |
| 2026-09-29 HOOD Summit: "Robinhood Agents" (built-in, in-app agents, mobile-only full setup, app >= 2026.39.0) described as replacing Agentic Trading; external MCP still documented. Cortex is a separate in-app assistant (Gold subscribers) | pymnts above; https://robinhood.com/us/en/support/articles/setting-up-an-agent/ ; https://robinhood.com/us/en/careers/blog/loop-stays-dumb-so-the-model-can-be-smart/ | 70 |
| "Agent Loops" (research/trade continuously or on a schedule, standing instructions) = "Coming soon", no date, as of page fetch today | https://robinhood.com/us/en/agentic-trading ; https://robinhood.com/us/en/agents/ | 85 |
| Limits: no dollar/order-size/rate limits published anywhere found. Only cap = amount you deposit. Order types: market, limit, stop limit, stop market, take-profit/stop-loss. No margin borrowing (limited margin = unsettled proceeds only; cash account option) | setting-up-an-agent; robinhood-agents-overview | 80 |
| Finder (secondary): agents cannot place multi-leg options orders or move/stake/lend crypto; futures and event contracts unsupported; crypto needs Robinhood Crypto account, not NY | https://www.finder.com/stock-trading/robinhood-agentic-accounts | 60 |
| Fees: no agent-specific trading fee listed; normal fee schedule (stocks/ETFs commission-free; index options per-contract fee per Finder). Built-in agent chat uses tokens from prepaid balance (free starting balance); Agent Apps (paid data) $5-30/mo after 1-month trial | robinhood-agents-overview; pymnts | 70 |
| Auth mechanism not named in official docs (likely OAuth; community reports show OAuth with refresh tokens) | onboarding article; https://claudeissues.com/issue/65895-bug-mcp-oauth-token-exchange-silently-fails-for-robinhood-mcp-servers-empty-acce (via search snippet) | 55 |
| Disclosures: Robinhood does not control, supervise, monitor, recommend or audit agents; you assume all risk incl. total loss; data shared with AI provider governed by that provider's terms; push notification per trade, activity feed, instant disconnect | newsroom post | 92 |

## Not found / uncertain
- Official docs on headless/scheduled use of the MCP by an outside program: NOT FOUND. Docs list only interactive clients and say contact support for others.
- Token lifetime, refresh behaviour, rate limits, order-size caps, which trades still need approval when approvals are off: NOT FOUND.
- Claude connector directory listing for Robinhood: NOT FOUND in search (it works as a custom connector per Robinhood docs).
- Developer API docs / "Token usage billing" article: not opened (404/not retrieved).
- Whether approvals-off works on external MCP accounts for all users (rollout caveat).
- Unofficial third-party "robinhood-for-agents" (github.com/kevin1chun/robinhood-for-agents) claims headless token refresh; unverified, likely not the official MCP.

## Implications for this project
- Official, sanctioned path exists: agent in an isolated funded account with a hard capital cap (the deposit). Good natural risk boundary.
- Unattended trading is possible in principle (approvals off) but "certain trades" may still need approval, and scheduling (Loops) is not live; a cron-driven external agent is undocumented and relies on OAuth refresh working headlessly, which community reports say is flaky.
- Safest design: keep decision logic in our own program/cockpit with our own limits, kill switch and logging; use MCP read tools for data and order tools only as the execution layer, with approvals ON initially (phone tap = human gate).
- No published rate/size limits means we must impose our own per-order, daily-loss and position caps.
- Robinhood offers no sandbox/paper mode found; simulator must be separate (other lanes).
- Costs: no trading fee; LLM token cost is ours (or Robinhood token balance if built-in agent).

## Tooling verdicts
- Robinhood Trading MCP (external agent): maybe/use for execution with approvals ON; $0 platform fee found.
- Robinhood built-in Agents / Loops: avoid for now (not live, black box, mobile-only, token billing).
- Cortex: avoid (chat assistant, Gold only, not a trading API).
- Agent Apps paid data: avoid (US$5-30/mo, unproven value).
- robinhood-for-agents (unofficial): avoid (ToS/security risk).

## Plan pitch
Build the strategy/risk engine locally, scored by the simulator. In live mode, have it emit order proposals into the Robinhood agentic account with approvals ON, so the owner taps approve on a phone for the first weeks; only consider approvals-off with a small deposit once headless auth is proven stable and our own caps are enforced.

## Claims that most need independent verification
1. That approvals can really be turned off on an external MCP account and which trades still force approval.
2. That OAuth tokens can be refreshed unattended for a scheduled non-chat client (no official statement).
3. That Robinhood Agents "replaced" Agentic Trading and external MCP remains supported (secondary source, pymnts).
