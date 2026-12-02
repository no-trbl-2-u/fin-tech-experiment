# Decisions

## Made by the owner

| Date | Decision | Source |
|---|---|---|
| 2026-12-02 | Build an automated trading project around the Robinhood account; accepts it is high-risk money | Owner's request |
| 2026-12-02 | Run a research pass with 50 Sonnet agents, exclusive lanes, then a verification pass, then 3-5 plans plus an index-fund baseline | Owner approved the rewritten prompt "as written" |
| 2026-12-02 | Add a historical simulation capability to tune the agent's instructions, skills and settings before real money | Owner's added note |
| 2026-12-02 | Claude builds, backtests and paper-tests; the owner chooses strategy and limits and arms live trading | Part of the approved prompt |
| 2026-12-02 | Keep a `findings-dump/` directory in the repo with sources, disagreements and decisions | Owner's request |

## Made by Claude during the pass (process only, reversible)

| Decision | Reason |
|---|---|
| Lane list and source assignments for the 50 agents | Needed to make lanes non-overlapping |
| Ran agents in batches of up to 20 | Harness limit of 20 concurrent subagents |
| 5 verifier agents, grouped as permissions, rules/tax, costs/brokers, simulator, strategy edge | These are the claims a plan choice rests on |
| No Robinhood account tools were called; only three tool schemas were read | Research did not need account data |
| Research files committed to branch `claude/serene-planck-7czf3v` and a pull request opened | Session hook required committing untracked files |

## Recommendation on the table (not a decision)

Plan B (fixed slow rules on index funds, AI as news analyst and risk brake, orders through the Robinhood agentic account), with Plan C (news-reaction AI agent) as a paper-only experiment. Confidence 70. The owner has not chosen a plan.

## Open, for the interview

Round 1 was put to the owner once and the dialog closed without an answer. Nothing below is decided.

1. Goal: smaller crashes with index-like returns, beat the index, or learn by experiment.
2. Money for the first live stage in the agentic account.
3. Monthly ceiling for data and AI running costs.
4. The news idea: paper-only side test, brake only, main plan, or drop.
5. Approval: approve every order on the phone, unattended after gates, or unattended from the start.
6. Assets: index funds only, individual stocks, crypto. (Research advises options out of version 1.)
7. Where it runs: the Windows PC or a small rented server.
8. Whether 3 months of paper trading before real money is acceptable.
9. Risk limits: per-trade risk, max position, daily loss stop, drawdown halt.
10. Which plan (Baseline, A, B, C, D, E or a combination).

## Things to check before building, whatever the plan

1. Read Robinhood's Agents Agreement and Agentic Account agreement (no agent read them).
2. Confirm in the Robinhood app whether trade approvals are on by default for the external connector and which trades always need approval.
3. Confirm the account's day-trading and good-faith-violation rules as Robinhood applies them now.
4. Confirm which crypto fee route applies to the account.
