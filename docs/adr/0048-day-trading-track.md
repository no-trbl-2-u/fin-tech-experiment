# ADR-0048: A day-trading track is built beside the daily work: simulated first, then paper orders on the existing Alpaca paper account

- Status: Accepted (owner, 2026-12-10)
- Date: 2026-12-10
- Decided by: owner

The owner's answers are in `docs/interview/round-7.md` (question dialog, 2026-12-10). The owner accepted it on 2026-12-10 ("I accept ADR-0048 and ADR-0049"), after the pull request that added it was merged.

## Context

ADR-0047 allowed one past-data test of an opening-range day-trading rule and decided nothing after it. It put a forward paper run, any account plumbing and any write to the daily Alpaca paper account out of scope. On 2026-12-10 the owner said they want a day-trading system in place to simulate and then to paper trade on Alpaca, as a track that may later join the daily system and, later still, trade real money. The owner also asked to "integrate and use" the day-trader-skill pack.

## Decision

A day-trading track exists as a standing part of the project, on these terms:

1. **Stages.** Simulation on past data (plan 29, ADR-0047's terms unchanged), then paper orders on Alpaca. Real money is not decided here.
2. **Paper is a plumbing check.** Day-trading paper orders may start whatever plan 29's result is. A paper run of a rule that failed the past-data test shows only that the orders, fills and records work. It is not evidence of an edge.
3. **Paper account.** The existing Alpaca paper account, "for now". This replaces, for the paper stage only, ADR-0047's line that the test writes nothing to the daily Alpaca paper account.
4. **Kept apart.** Day-trading results, attempts, ledgers and config stay separate from the daily rules' through simulation and paper. Whether day-trading money ends each day in the daily system's picks is decided later.
5. **The pack.** How the day-trader-skill pack is used is left to Claude ("However you think it would be most successful"). The engineering decision taken: our engine replays the pack's rules from their plain-words description; nothing of the pack is imported into the engine. The pack stays installed outside the engine for the owner's manual play (ADR-0028 item 5). This is queued for the owner's review.

**Unchanged:** agents place no real orders and move no money (CLAUDE.md). Long only (`CHARTER.md` s2). Price and volume only (ADR-0012). Free data only (`CHARTER.md` s3). The holdout stays sealed (ADR-0039). The daily rules' trial registry and evidence bar do not move (ADR-0036).

**Not decided here** (each needs the owner before it is built on): the virtual size of the day-trading paper pot; its loss limits; who or what sends the paper orders and when (the daily loop runs once a day; a day-trading rule acts inside the session); the price feed for live paper bars; any real-money step.

## Options considered

- Pack role: our engine replays its rules (taken, as an engineering decision); the pack's code copied into the repo; the pack run by hand. The owner left the choice to Claude.
- Paper account: a second paper account (Claude's favourite, confidence 80); the existing account (chosen by the owner).
- Paper gate: paper as a plumbing check whatever the test says (chosen); paper only after a pass; both built at once.
- Day-end link: decide later and keep apart (chosen); design it in now; always separate.

## Evidence

- `docs/experiments/analysis-day-trader-skill-2026-12-08.md`: the pack's trade path needs 5-minute bars and stop and target fills; it publishes no rerunnable result; its one printed example averages -0.062 R before costs on 28 decided trades (confidence 85).
- `docs/experiments/intraday-orb-test-2026-12-08.md` and `plan/29-intraday-orb-test.md`: the past-data test; not yet run.
- Weak or missing: no day-trading result of ours exists. Whether one paper account can hold both tracks without disturbing the daily run's reconcile and its drawdown limits is not tested.

## Consequences

- Plan 29 is finished and run as planned. A new spec is needed for the paper stage; it cannot be built until the open items above are answered.
- Sharing the paper account means the account's equity and positions hold both tracks. The daily paper run's reconcile, its virtual $2,000 slice (ADR-0024, ADR-0046) and its limits must be shown to ignore day-trading orders before any is sent, or the daily paper record is spoiled.
- ADR-0047 is not edited. Its isolation of the past-data test stands; only the paper stage, which it left out, is added here.

## What would change this

- The reconcile test above failing, or the owner creating a second paper account: the paper stage moves to its own account.
- Plan 29's result, and the owner's reading of it.
- A later ADR on the day-end link or on real money.
