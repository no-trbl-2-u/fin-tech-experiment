# ADR-0028: Check-in 1 decisions: next grids, daily cadence, paper control, Monte Carlo knob

- Status: Accepted (owner, 2026-12-06)
- Date: 2026-12-04
- Decided by: owner

## Context

Check-in 1 (`docs/checkins/2026-12-04-dashboard.html`, experiment 0006): no SPY trend setting passed. The best one (6-month) returned 159.5% against SPY's 245.7%, with a drawdown ratio of 0.47. The owner also asked about the day-trader-skill pack (github.com/Jakeschincariol/day-trader-skill, MIT licence).

## Decision

1. The next grids explore all four directions:
   - weekly trend signals
   - holding a bond ETF instead of cash when out of SPY
   - more ETFs
   - crypto (BTC and ETH, paper only per ADR-0010)
   Each becomes a strategy option on the dashboard.
2. Check-ins are daily for now (ADR-0020).
3. Scheduled paper runs start with the SPY buy-and-hold control, as experiment 0007. They submit paper orders only after the owner sets the repository variables `PAPER_RUN_ACTIVE=true` and `PAPER_EXPERIMENT=0007`.
4. Monte Carlo replay, an idea borrowed from the day-trader-skill pack's "time machine", is built into our engine and becomes a dashboard knob.
5. The owner may also install the skill pack for manual paper play. It sits outside the engine, its results do not count, and it never gets live keys.

## Options considered

- Next grid: bonds when out, more ETFs, crypto, weekly signals. All four were chosen.
- Cadence: daily (chosen), every 2 to 3 days, weekly.
- Paper: start the control now (chosen), wait for a better strategy, not sure.
- Skill pack: borrow ideas only, install for manual play, ignore. The owner chose both of the first two, plus a knob.

## Evidence

- Experiment 0006 results: `docs/experiments/0006-spy-trend-grid-final.md`.
- Skill pack contents: README and the `trader-broker` and `trader-timemachine` SKILL.md files, read 2026-12-04. Its order skill requires a risk pass, a typed yes and an approval card; it defaults to paper. The other 9 skills and its code were not read. Its backtest numbers were not verified.

## Consequences

- More symbols mean more data to verify, and more attempts per grid. The 50-combination cap still applies to each check-in.
- Scheduled paper orders begin once the variables are set. Disabling the workflow stops them (ADR-0022).
- The skill pack runs `uvx alpaca-mcp-server` unpinned, and it asks for paper keys in the desktop config. Keep it on paper keys only.

## What would change this

- A grid direction that keeps failing.
- Paper plumbing failing experiment 0007.
- The skill pack doing anything beyond its stated gates.
