---
date: 2026-12-12
---

## Add plan/35-ai-day-trading-paper-stage.md
~~~ acceptance
- **A?dt-sell-command** `scripts/daytrade_order.py sell --symbol S` is
  the only way the session sells (ADR-0062 item 1). It refuses a symbol
  the pot does not hold, a quantity other than the whole position, a
  time outside the session or inside the flatten's hold on the ledger,
  and a set latch; it writes the decision record first (the position's
  result so far in dollars and in R, the trade the cash is for or "none
  yet", the inputs read), cancels that position's two bracket legs,
  sends one market sell with a `dt-` id, follows it to a final state
  and records the fill. It never sells more than the pot holds. A
  failed leg cancel sends no sell. Tests on the fake broker cover each
  refusal, the order of the records, a partial fill and a sell that
  never fills.
- **A?dt-sell-skill** `.claude/skills/day-trader/SKILL.md` says when the
  session may sell (its own judgment, ADR-0062), that `sell` is the
  only path, and that every other "never cancel, never sell by hand"
  rule stands; a test pins the text. DT-0001 carries a dated change
  before the first session that may sell.
- **A?dt-sell-analytics** The day's analytics follow each position the
  session sold to the flat-by time on the same bars and record what
  holding it would have given (stop, target or flatten, in dollars and
  in R), marked hypothetical, beside the result of the trade the cash
  went to (ADR-0062 item 3). It feeds no rule and no limit. The weekly
  review shows the count of sells and the sum of both columns.
- **A?dt-departure-log** Every departure from a step of
  `.claude/skills/day-trader/SKILL.md` is on the record with its
  reasoning (ADR-0062 item 6, the owner's condition). A command
  `scripts/daytrade_order.py departures add --step <step> --did <what>
  --why <reason>` appends one line to `results/daytrade/departures/DATE.jsonl`
  (time, step, what was done instead, why; refused when a field is
  empty); the day's analytics carry the lines under `departures` and
  the weekly review shows their count and text. The skill tells the
  session to run it at the moment of any departure (an entry, a sizing,
  an exit, a timing, a skipped or added step), and says that logging is
  not permission: the hard limits may not be departed from. A test pins
  the skill text and the record's shape.
~~~
~~~ chunks
- [ ] **35.?dt-departure-log** A departure from the skill is recorded with its reasoning and shown in the analytics · M · closes A?dt-departure-log · needs —
  - `scripts/daytrade_order.py`, `engine/daytrade/candidates.py` or a
    new `engine/daytrade/departures.py`, `scripts/daytrade_analytics.py`,
    `.claude/skills/day-trader/SKILL.md`, the weekly review's reader,
    their tests.
- [ ] **35.?dt-sell-command** The order script sells a whole position on the session's word, and only it · M · closes A?dt-sell-command · needs —
  - `scripts/daytrade_order.py`, `engine/daytrade/decision.py`,
    `engine/daytrade/pot.py` only where a test shows the need,
    `tests/test_daytrade_order.py`, `tests/test_daytrade_isolation.py`.
- [ ] **35.?dt-sell-skill** The skill says when and how the session may sell · S · closes A?dt-sell-skill · needs 35.?dt-sell-command
  - `.claude/skills/day-trader/SKILL.md`, `tests/test_daytrade_skill.py`,
    `docs/experiments/daytrade-paper-stage-2026-12-10.md`.
- [ ] **35.?dt-sell-analytics** What a sold position would have done is recorded beside what replaced it · M · closes A?dt-sell-analytics · needs 35.?dt-sell-command
  - `scripts/daytrade_analytics.py`, its tests, the weekly review's
    reader.
~~~
~~~ questions
- **Does the crypto day trader get the same freedom?** Default: no; ADR-0062 covers the stock day trader only. The owner's to say.
~~~

## Edit plan/README.md
~~~ old
- **99.12** · automate footgun `test-file-global-names-shadow` (seen 2×), spec 99's ladder chunk.
~~~
~~~ new
- **99.12** · automate footgun `test-file-global-names-shadow` (seen 2×), spec 99's ladder chunk.
- **35.?dt-departure-log** · a departure from the skill is recorded with its reasoning (ADR-0062 item 6, Accepted 2026-12-12).
- **35.?dt-sell-command** · the order script sells a whole position on the session's word (ADR-0062).
- **35.?dt-sell-skill** · the skill says when and how the session may sell (ADR-0062).
- **35.?dt-sell-analytics** · what a sold position would have done is recorded (ADR-0062).
~~~
