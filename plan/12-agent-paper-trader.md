# 12 — An AI paper trader competes in the forward simulation

> Claude's own daily trading decisions are logged before each
> session and scored on forward days against SPY, as one more
> candidate beside the rules. Paper only.

## Why

The owner's pitch asks for "agent-driven trading", and on
2026-12-04 the owner chose "Analyst, then trader on paper".
ADR-0020 point 4 (accepted) already allows it inside sessions:
"Claude proposes paper trades, and the governor checks them."
Checked 2026-12-04:

- Nothing records or scores a decision made by Claude. What
  trades is a rule.
- Research (`research/pitch-sweep-2026-12-04/`, topics 1, 2,
  3, 7, 48): the evidence expects an AI trader to lose to the
  index. Topic 6: only days after the model's training cutoff
  are clean evidence. A forward-only paper test is the cheap,
  honest way to find out.

## Design

- **Decision log.** In each daily session, before the next US
  session opens, Claude writes its target holdings (symbol and
  share of the account) and a reason to a dated file on
  `paper-config`. Code validates it and refuses a file dated
  for a session that has already opened.
- **Replay.** `scripts/forward_sim.py` gains a candidate type
  that replays the log through the same engine, costs and
  governor as every rule. A missing day means "hold".
- **Scored like the rest.** It appears in the forward table and
  the scorecard (spec 08) beside the rules.
- **It does not drive the paper account.** The rule in
  `paper_rules.yaml` still trades on Alpaca paper. Promoting
  the agent to that seat is a later decision of the owner's.
- **Never real money.** Nothing here touches a live path.

Decisions made upfront (do not ask):

- Symbols are limited to those the paper rules already allow.
- The governor and `config/limits.yaml` apply unchanged.
- No news feed (ADR-0012).

## Contracts

- The decision file format, in `docs/specs/`.
- `forward/YYYY-MM-DD.json` gains one more `results` entry;
  existing fields do not change.

## Acceptance

- **A1** A decision file is validated, and one written after
  its session opened is refused.
- **A2** The forward simulation replays the log as a candidate
  with the same costs and governor checks as a rule.
- **A3** The daily-loop skill writes one decision file a day,
  and the dashboard shows the AI trader beside the rules.

## Open questions

- Should the AI trader ever take over the paper account?
  Default: no, until the owner says so.

## Chunks
Measure: 3 open · 0 closed · next A4

Not chunked yet.
