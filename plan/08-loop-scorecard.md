# 08 — The daily loop keeps score of its own rule changes

> Each rule change the daily loop makes is recorded in a fixed
> format and scored on later days, so the owner and the loop
> can see whether the changes help.

## Why

The owner's pitch (`spec.md`): simulations run daily "to
generate data that gets used to recursively tune the agent's
trading ability". Checked 2026-12-04:

- The loop's record does not exist yet. The `paper-config`
  branch, where the loop writes its rules and `log/`, is not on
  GitHub. The forward simulation has 2 days
  (`daily-sim:forward/2026-12-04.json`).
- The log the skill asks for is a free-text page a day
  (`.claude/skills/daily-loop/SKILL.md` step 6). Nothing can
  add those pages up.
- Nothing measures the tuning itself. The dashboard shows the
  attempt count and overfitting numbers for backtests
  (ADR-0030), not whether the loop's past changes did better
  than the rules they replaced.
- A replaced rule can leave `candidates.yaml`. Then the
  forward simulation stops tracking it, and the change can
  never be scored.

Terms: a **decision** is one day's outcome, "kept" or
"changed". The **scorecard** is the table that scores every
"changed" decision on the days after it.

## Design

- **Decision record.** One JSON line per loop day in
  `paper-config:log/decisions.jsonl`. `engine/loop_log.py`
  validates, appends and reads it. Fields: `date`, `action`
  (`kept` or `changed`), `rule_before`, `rule_after` (rule
  objects as `engine/paper_rules.py` accepts them; equal when
  kept), `reason`, `forward_days`, `attempt_count`. A bad line
  is refused with a message naming the field.
- **Scorecard.** `scripts/loop_scorecard.py --decisions <file>
  --forward <newest forward json> --out <json>`. For each
  `changed` decision it reads the curves in the forward file
  and reports, from the day after the change to the last day:
  the return of the new rule, of the old rule, and of SPY; and
  `helped` (new beat old). A rule with no curve reads
  `not tracked`, never zero. Totals: changes made, changes
  scored, changes that helped, forward days. `too_few_days` is
  true under 20 forward trading days.
- **The loop uses it.** The skill writes one decision line a
  day, runs the scorecard before deciding, keeps a replaced
  rule in `candidates.yaml` so it stays tracked, and shows the
  scorecard on the daily dashboard.
- **Information, not a gate** (ADR-0030). The scorecard never
  blocks a change.
- **Luck panel** (pitch P1,
  `research/pitch-sweep-2026-12-04/README.md`). The scorecard
  also reports, for the rule in use: forward days so far; the
  running count of rules ever tried; the gap between its
  backtest return and its forward return, each per year; and a
  plain sentence, "too early to tell" until 20 forward days,
  then how many more months of the same lead over SPY would be
  needed before luck is an unlikely explanation. Backtest
  numbers are labelled "not evidence": only forward days count.
- **Benchmark with dividends.** The benchmark is SPY with
  dividends reinvested. The scorecard states which price series
  it used; if the data has no dividends, it says so in its
  output and does not claim a beat on that basis.

Decisions made upfront (do not ask):

- 20 trading days is about one month, the minimum paper period
  in `CHARTER.md` stage 3.
- The build writes code, tests, a spec and the skill text. It
  never writes `paper-config` and never edits
  `config/paper_rules.yaml` or `config/candidates.yaml`: the
  loop does, when it next runs.
- Tests use small made-up decision and forward files. No
  network. Nothing dated inside the holdout.
- No new dependency.
- "Months needed" uses the standard test of a mean daily lead
  against zero at the 5% level, raised for the number of rules
  tried. The formula and its source go in `docs/specs/loop-log.md`,
  looked up and cited when 08.5 is built, not written from memory.

- **Using the decision record** (learned in 08.1; binds 08.2
  and 08.3):
  - Match a decision's rule to a forward curve with
    `engine.loop_log.rule_key`, never by comparing dicts. Two
    forward results can share one key; they have the same
    curve.
  - Every forward curve starts fresh on 2026-12-03, so a return
    since a change is the ratio of two points on the curve,
    not the file's `total_return`.
  - A change dated after the curve's last day, or on a day the
    curve lacks, is "not scored yet". It is never counted as
    not helping.
  - The module has no command line. 08.3 adds a small script
    the skill calls; the skill never writes a line by hand.
  - A second line for the same day is refused. The skill reads
    that as "already logged today".
  - One bad line stops reading. The skill then reports the
    line number and makes no decision line that day.
  - `attempt_count` comes from the previous line, plus the new
    rules tried that day; the first line starts from the count
    in `docs/experiments/README.md`.

## Contracts

- `docs/specs/loop-log.md`: the decision line and the
  scorecard's output, field by field.
- `forward/YYYY-MM-DD.json` as `scripts/forward_sim.py` writes
  it today (`results[].rule`, `results[].curve`). Read only.
- `.claude/skills/daily-loop/SKILL.md` is edited by chunk 08.3
  only.

## Acceptance

- **A2** `scripts/loop_scorecard.py` gives each `changed`
  decision the new rule's, old rule's and SPY's return since
  the change, and `helped`; a rule without a curve reads
  `not tracked`.
- **A3** The scorecard's totals and `too_few_days` are correct
  on test files with zero, one and several changes.
- **A4** The daily-loop skill writes a decision line each day,
  reads the scorecard before deciding, keeps replaced rules as
  candidates, and puts the scorecard on the dashboard.

- **A5** The scorecard names its benchmark series and whether
  it includes dividends, and a test proves a data file without
  dividends is reported as such.
- **A6** The scorecard reports forward days, rules tried, the
  backtest-to-forward gap, and the "too early" or "months
  needed" sentence, each checked by a test on made-up files.
- **A7** The daily dashboard shows the luck panel beside every
  result, and labels backtests "not evidence".

## Open questions

- Should a change ever be refused while `too_few_days` is
  true? Default: no; it is shown, and the loop must say so in
  its reason (ADR-0030: information, not a gate).

## Chunks
Measure: 6 open · 1 closed · next A8

- [ ] **08.2** Scorecard script over decisions and the forward
  file · M · closes A2, A3 · needs —
- [ ] **08.3** Daily loop writes decisions and reads the
  scorecard · S · closes A4 · needs 08.2
- [ ] **08.4** Benchmark is SPY with dividends, and says so ·
  S · closes A5 · needs 08.2
- [ ] **08.5** Luck panel: days, rules tried, gap, months
  needed · M · closes A6, A7 · needs 08.4, 08.3
