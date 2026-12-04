# 11 — Claude proposes new trading rules from the daily results

> The daily loop can suggest a new kind of rule, and the
> suggestion reaches the build queue, so the search is no
> longer limited to four strategy types.

## Why

The owner, 2026-12-04: the agent's role is "Analyst, then
trader on paper"; and earlier, tune "everything, literally
everything". Checked 2026-12-04:

- The loop can only pick among the values
  `engine/paper_rules.py` allows: four strategy types
  (`buyhold`, `trend`, `trend_weekly`, `tsmom`).
- Nothing carries an idea from a trading result into `plan/`.
- Research (`research/pitch-sweep-2026-12-04/`, topics 19 and
  47): large funds use AI agents to propose and test ideas,
  with plain code trading. Topics 2, 3 and 46: agents trading
  directly have mostly lost to buy-and-hold.

## Design

- **Idea record.** When the daily loop sees a pattern the
  allowed rules cannot express, it writes one idea: the rule
  in a sentence, why the results suggest it, the published
  source if any, and how it would be tested. Fixed format,
  validated by code.
- **Into the queue.** Ideas go to `plan/CANDIDATES.md` through
  a pull request. `/oversight` or `/expand promote` turns one
  into a spec; a build chunk then adds the strategy type, its
  tests and its `docs/specs/strategies.md` entry.
- **Every new rule type is counted** as attempts, and the luck
  panel (spec 08) shows the count.
- **Limits stay out of reach.** An idea never proposes a
  change to `config/limits.yaml`, the governor or the holdout.

Decisions made upfront (do not ask):

- A new law is still a Proposed ADR first (the owner's rule).
- Tests on the tuning window only; the holdout stays sealed.

## Contracts

- `plan/CANDIDATES.md` format (the kit's).
- `engine/paper_rules.py` `STRATEGIES` and `KEYS`.

## Acceptance

- **A1** An idea record has a fixed format, and code refuses
  one that is malformed or that names a limit, the governor
  or the holdout.
- **A2** The daily-loop skill files an idea as a candidate by
  pull request, and never more often than the cap allows.
- **A3** A promoted idea's strategy type is tradable by the
  paper rules and adds to the attempt count.

## Open questions

- How many ideas may the loop file? Default: one a week. More
  ideas mean more attempts, and more room for luck.

## Chunks
Measure: 3 open · 0 closed · next A4

Not chunked yet.
