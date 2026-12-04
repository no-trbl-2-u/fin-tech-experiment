# 15 — Published simple rules as baselines to beat

> The best-known simple strategies run as fixed candidates in
> the forward simulation, so any rule the loop picks is judged
> against them as well as against SPY.

## Why

Research (`research/pitch-sweep-2026-12-04/`, topics 22 to
28): the 200-day trend rule, volatility targeting, dual
momentum, Bitcoin trend and option selling each have published
support, and each is called a baseline, not an edge: results
are often gross of costs, in-sample, or weaker after
publication. Checked 2026-12-04: `engine/strategies.py` has
buy-and-hold, trend, weekly trend and time-series momentum,
with volatility targeting as an option. Dual momentum is not
built. Options wait on spec 05.

## Design

- **Fixed, never tuned.** Each baseline uses the parameters its
  source published. The daily loop may not change them, so
  they add no attempts.
- **Candidates in the forward simulation:** SPY 200-day trend;
  SPY with a volatility target; dual momentum across the
  symbols already allowed; BTC/USD 200-day trend.
- **Labelled.** The forward table and scorecard mark them
  "baseline", and say whether the rule in use beats each.
- **Leverage and option selling are left out**: leverage is
  not allowed by the limits, and options wait on spec 05.

Decisions made upfront (do not ask):

- Each baseline's source and parameters are looked up and
  cited in `docs/specs/strategies.md` when built, not written
  from memory.
- Tests on the tuning window only; the holdout stays sealed.

## Contracts

- `engine/paper_rules.py` allowed values; a baseline is marked
  so the loop cannot select or edit it as its own rule.

## Acceptance

- **A1** Dual momentum exists as a strategy with tests and a
  cited source.
- **A2** The four baselines run in the forward simulation with
  published parameters, marked "baseline", and code refuses a
  change to them by the daily loop.
- **A3** The scorecard says whether the rule in use beats each
  baseline.

## Open questions

(None.)

## Chunks
Measure: 3 open · 0 closed · next A4

Not chunked yet.
