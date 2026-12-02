# Account facts

Read-only checks through the Robinhood connector. Account numbers are not recorded here. Settings can change at any time, so re-check before relying on one.

| Fact | Value | Source | Checked |
|---|---|---|---|
| Accounts visible to the agent | Two individual, self-directed accounts, both active | `get_accounts` | 2026-12-02 |
| Main account | Default account, margin type. The agent can read it and cannot trade in it. | `get_accounts` | 2026-12-02 |
| Agent account | Nicknamed "MCP", limited-margin type. The only account the agent can trade in. | `get_accounts` | 2026-12-02 |
| Options level | None on either account | `get_accounts` | 2026-12-02 |
| Trade approvals on the agent account | Off: trades do not need the owner's manual approval. Only the owner can change this, in the Robinhood app. | `get_trade_approval_setting` | 2026-12-02 |

## What this settles

- An outside agent cannot trade in the owner's main account. The "same account" option in Q1 does not exist on Robinhood; holdings in the main account are out of the agent's reach by design.
- Phone approval of every trade is a setting, and it is currently off. Robinhood's support pages say "certain trades may still require approval" without saying which (`research/raw/03-robinhood-agentic-mcp.md`).

## Not yet checked

- Which account holds the Anthropic shares, balances, and crypto status (not needed yet).
- Whether shorting is possible in a limited-margin agent account.
- The Agents Agreement and Agentic Account agreement.
- Day-trading and settlement rules as applied to the agent account.
- Which crypto fee route applies.
