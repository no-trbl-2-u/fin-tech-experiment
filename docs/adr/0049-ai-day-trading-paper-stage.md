# ADR-0049: The day-trading paper stage is an AI that follows the day-trader-skill pack's steps in a scheduled Claude session, with our risk checks

- Status: Accepted (owner, 2026-12-10)
- Date: 2026-12-10
- Decided by: owner

The owner's answers are in `docs/interview/round-8.md` (question dialog, 2026-12-10). The owner accepted it on 2026-12-10 ("I accept ADR-0048 and ADR-0049"), after the pull request that added it was merged. It builds on ADR-0048, accepted the same day.

## Context

ADR-0048 left four items of the day-trading paper stage open: the pot, the loss limits, who sends the orders, and the live price feed. In round 8 the owner answered them, and chose an AI that picks the trades over the fixed rule that plan 29 tests. Three of the answers go against accepted ADRs, so they are recorded here as changes for this stage only.

## Decision

For the day-trading paper stage:

1. **Pot.** Its own virtual $2,000 inside the existing Alpaca paper account, separate from the daily track's $2,000 (ADR-0024).
2. **Loss limits.** The past-data test's: 0.5% of the pot at risk per trade ($10), at most 3 trades a day, at most $500 per position, and the charter's drawdown stops (`CHARTER.md` s4, ADR-0038). Read from `config/limits.yaml` or a day-trading limits file the governor reads; nobody retypes a number.
3. **Who decides and sends.** Claude, in a Claude session, picks and places the paper orders through the trading day.
4. **Who starts the session.** A schedule starts it every market day. **This changes ADR-0020 item 5 ("No unattended AI") for day-trading paper orders only.** No API key is added: the session runs on the owner's Claude allowance (ADR-0009).
5. **Inputs.** Prices and volume, plus news and filings, "for now". **This changes ADR-0012 (prices and volume only) for day-trading paper orders only.**
6. **Method.** Claude follows the pack's steps (scan, news, entry, exit, sizing, risk check), and our risk governor, plain code outside the AI, checks every order and fails closed (ADR-0013). **This changes ADR-0028 item 5 (the pack sits outside the engine and its results do not count) for this stage:** the pack's method is used and its paper results are recorded. Where the pack reads Yahoo, Alpaca data is used instead.
7. **Live prices.** Alpaca's free real-time IEX feed (`CHARTER.md` s3).

**Unchanged:** paper only; agents place no real order and move no money (CLAUDE.md). Long only (`CHARTER.md` s2). The stage is a plumbing and gross-failure check (ADR-0037, ADR-0048 item 2), not evidence of an edge. Its results, ledger and attempts stay apart from the daily track's (ADR-0048 item 4). Plan 29's past-data test of the fixed rule runs as planned (ADR-0047). The daily rules, their evidence bar and the holdout do not move.

**Not decided here:** any real-money step; whether day-trading money ends the day in the daily picks; the comparison of the AI with and without news (Q-R8-1); the session's length and its allowance budget; what the AI may do when the session fails mid-day with a position open.

## Options considered

- Sender: the fixed rule from a GitHub job (Claude's favourite, confidence 60); the fixed rule from the owner's PC; AI in a Claude session (chosen).
- Session start: the owner starts it (Claude's favourite, confidence 60); a schedule (chosen); the owner starts it and approves each trade.
- Inputs: prices and volume only (Claude's favourite, confidence 65); plus news and filings (chosen, "for now").
- Method: the pack's steps with our checks (chosen); free choice within limits; the fixed rule with the AI explaining.
- Feed: free IEX real-time (chosen); paid real-time SIP; free SIP 15 minutes late.

## Evidence

- `research/verify/V5-strategy-edge.md` (g): no public AI agent beat buy-and-hold after costs over 6 months or more.
- `docs/experiments/analysis-day-trader-skill-2026-12-08.md`: the pack publishes no rerunnable result; its one printed example averages -0.062 R before costs on 28 decided trades; its order path is built around a person's yes for each order.
- Weak or missing: there is no past-data test behind an AI that picks day trades, and none is possible on dates the model has seen (`CHARTER.md` s5 stage 2). IEX carries a small share of market volume, so a scan on it ranks stocks differently from the SIP test. Whether one paper account can hold both tracks without disturbing the daily run's reconcile is not tested.

## Consequences

- The paper stage and plan 29 now test different things: plan 29 a fixed rule on past data, the paper stage an AI on live prices. A plan 29 result says nothing about the AI.
- The stage spends Claude allowance every market day (ADR-0009's half-allowance line applies).
- The pack's person-approval gates are replaced by the governor and the limits above; nobody approves an order by hand.
- A new plan spec is needed. Before any order: a test that the daily paper run's reconcile, its $2,000 slice and its limits ignore day-trading orders; a hard end-of-day flatten that does not depend on the session being alive; and a record of every decision the AI makes and why.

## What would change this

- The reconcile test failing: the stage moves to its own paper account.
- The allowance cost of a daily all-session run, once measured.
- A month of paper results showing gross failure (ADR-0037), or the forward comparison of Q-R8-1.
- The owner preferring the fixed rule after reading plan 29's result.
