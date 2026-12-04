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

Checked again 2026-12-04, after spec 08 was built:

- Already built: the count of rules tried. The loop logs it
  each day (`scripts/loop_decision.py --new-rules-tried`), and
  the luck panel shows it as `luck.rules_tried`
  (`docs/specs/loop-log.md`, "Luck panel"). Spec 08 is
  complete and its file is gone; that document is its record.
- Not built: no idea record, no code that checks one, and no
  step in `.claude/skills/daily-loop/SKILL.md` that files one.
  `plan/CANDIDATES.md` is empty.
- The four types are written out in three places in
  `engine/paper_rules.py`: `STRATEGIES`, `build` and `label`.
  In `build` the last branch is a bare `else`, so a type added
  to `STRATEGIES` and forgotten in `build` would trade as the
  weekly trend rule without an error.
- The daily-loop skill's hard limits say "Push only to the
  `paper-config` branch". Filing an idea by pull request needs
  a second branch, so that line has to change (11.3).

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
  panel (`docs/specs/loop-log.md`) shows the count.
- **Limits stay out of reach.** An idea never proposes a
  change to `config/limits.yaml`, the governor or the holdout.

Named for the builder (2026-12-04):

- **The record** is one JSON object, checked by a new module
  `engine/idea.py` (`check(idea)` returns it or raises
  `IdeaError` naming the field, the way `engine/loop_log.py`
  does). Its contract is a new file
  `docs/specs/idea-record.md`. Fields, all required, any other
  refused: `date` (`YYYY-MM-DD`), `title` (one line),
  `strategy_name` (lower-case letters, digits and `_`; not
  already in `paper_rules.STRATEGIES`), `rule` (one sentence),
  `evidence` (why the results suggest it, citing numbers),
  `source` (a published source, or `null`), `test` (how it
  would be tested), `test_window_end` (`YYYY-MM-DD`, on or
  before 2024-12-02), `symbols` (a list of tickers in the
  shape `paper_rules.check` takes).
- **What is refused beside a malformed record.** A
  `test_window_end` after 2024-12-02. A symbol in
  `engine.governor.ALWAYS_BLOCKED`. Any text field that names
  a limit, the governor or the holdout: one list of phrases in
  `engine/idea.py`, matched without regard to case, holding
  `limits.yaml`, `governor`, `holdout`, `stop flag`,
  `kill switch`, and every key name in the governor's
  `REQUIRED`, `DAILY_STOP_KEYS` and `ORDER_CAP_KEYS`, read from
  `engine/governor.py` and not copied. The spec file lists
  the phrases. It is a word screen: it stops an honest
  mistake, not a determined rewording, and the spec file says
  so.
- **Filing** is a new runner, `scripts/loop_idea.py`:
  `--idea <file> --log <ideas log> --candidates <file> --date
  YYYY-MM-DD`. It checks the idea, checks the cap against the
  ideas log, appends one row under `## Pending` of the
  candidates file in the kit's format (`skills/expand.md`,
  step 2), and appends one line to the ideas log. Exit 0:
  filed. Exit 10: the cap is reached, nothing written. Exit 2:
  bad input, nothing written (the convention of
  `scripts/loop_decision.py`). It reads no git and no network.
  It joins the CLI contract in `plan/bearings.md`.
- **The ideas log** is `log/ideas.jsonl` on `paper-config`,
  beside `log/decisions.jsonl`: one line per idea filed
  (`date`, `title`, `strategy_name`). The daily loop commits
  it with the rest of `log/`. The cap is counted from it.
- **The pull request.** The daily loop makes a branch
  `idea/YYYY-MM-DD` from `origin/main` in its own worktree,
  runs the script on that worktree's `plan/CANDIDATES.md`,
  commits that one file, pushes the branch and opens a pull
  request. It never pushes `main`.

Decisions made upfront (do not ask):

- A new law is still a Proposed ADR first (the owner's rule).
- Tests on the tuning window only; the holdout stays sealed.
- An idea is a candidate, never a rule. Filing one changes no
  file under `config/` and nothing the paper bot reads.
- The code calls no model. The idea's words are written by
  Claude in the daily-loop session (ADR-0020 point 5: no API
  key); the scripts only check and file them.
- The cap is one constant in `scripts/loop_idea.py`, at the
  default below until the owner says otherwise.
- A3 is shown without waiting for a promotion: a made-up
  strategy type registered inside a test.
- `engine/grid.py` keeps its own list of types. Whether a new
  type joins the grid is for that type's own spec.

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
- May an idea become a spec by age alone? `plan/bearings.md`
  has `Promote: aged`: a candidate scoring 6.0 or more is
  promoted after 21 days unless the owner vetoes it. Default:
  no. An idea is filed with the score 5.0, under that floor,
  so only `/oversight` with the owner promotes it.

## Chunks
Measure: 3 open · 0 closed · next A4

- [ ] **11.1** An idea record is checked by code, with a written contract · M ·
  closes A1 · needs —
  - New: `docs/specs/idea-record.md` (written first),
    `engine/idea.py`, `tests/test_idea.py`. Fields and
    refusals as in Design.
  - A test for each refusal by field name: malformed, a
    `test_window_end` after 2024-12-02, an always-blocked
    symbol, each phrase group (a limit key, the governor, the
    holdout), a `strategy_name` already in `STRATEGIES`.
  - Pure code: made-up records, no network, no git, no broker
    call, no model call. Nothing loads the holdout window
    2024-12-03 to 2026-12-02.
- [ ] **11.2** `scripts/loop_idea.py` files a checked idea as a candidate row and refuses past the cap · M ·
  partial A2 · needs 11.1
  - Flags, exit codes and the ideas log as in Design. The row
    is the kit's (`skills/expand.md`, step 2): score 5.0,
    `kind: product`, `source signals` naming the daily loop
    and the date, `rationale` from `evidence` and `source`,
    `conflicts: none`.
  - `source signals` never reads `field (`: a row marked that
    way with a link in it fails `scripts/plan-check.mjs`.
  - Cap: at most one idea in any 7 days, counted from the
    ideas log by `date`. Exit 10 writes nothing to either
    file. A corrupt ideas log is exit 2, never a count that
    starts again.
  - Exit 2 and exit 10 leave both files byte for byte as they
    were. A second run for an idea already filed (same
    `strategy_name`) is exit 10.
  - Adds the runner to the CLI contract in `plan/bearings.md`
    and its flags to `docs/specs/idea-record.md`.
  - Tests in a temporary folder with made-up files: no
    network, no git, no model call. The script never writes
    under `config/`.
- [ ] **11.3** The daily loop files an idea by pull request when the rules cannot express a pattern · S ·
  closes A2 · needs 11.2
  - Edits `.claude/skills/daily-loop/SKILL.md` only (and its
    test): one new step after the decision is logged, as in
    Design, "The pull request". Exit 10 from the script means
    "no idea this week"; the loop says so and goes on.
  - The hard limit "Push only to the `paper-config` branch"
    becomes: push only `paper-config`, and one `idea/<date>`
    branch that changes `plan/CANDIDATES.md` and nothing
    else. "Never to `main`" stays. Every other hard limit
    stays word for word.
  - The step says an idea never names a limit, the governor
    or the holdout, and that a refused idea (exit 2) is
    dropped, not reworded until it passes.
  - `tests/test_daily_loop_skill.py`: the new step comes
    after the decision line; names the script, its three exit
    codes and the cap; every flag it passes exists in the
    script; the hard limits still hold. It checks words, not
    what an agent then does.
  - The chunk pushes no `paper-config`: the ideas log is
    first written by the loop itself. Does not edit
    `.claude/settings.json` or any workflow.
  - Queue one `[needs-user-call]` row in `plan/AUDIT.md`: the
    daily loop may now push a second branch and open a pull
    request (ADR-0031).
- [ ] **11.4** A new strategy type is one table entry that builds, labels, simulates and is counted · M ·
  closes A3 · needs —
  - `engine/paper_rules.py`: one table, name to builder,
    label and the keys it reads; `STRATEGIES`, `build` and
    `label` read it. `STRATEGIES` and `KEYS` keep their names
    and their present values. An unknown name raises
    `RulesError` in `build` and `label`: no bare `else`.
  - Behaviour for the four types does not change: every test
    in `tests/test_paper_rules.py`, `tests/test_loop_log.py`
    and `tests/test_forward_sim.py` passes untouched, and
    `rule_key` gives the same strings.
  - One test over every name in the table, and over a made-up
    type registered inside the test: `check` accepts it,
    `build` returns a strategy, `label` and
    `engine.loop_log.rule_key` give a string, and
    `scripts/forward_sim.simulate` scores it on made-up bars
    through `SimBroker`, so the governor
    (`engine/governor.py`) checks its orders exactly as any
    other rule's.
  - Counted: the daily-loop skill, step 7, says a rule of a
    type never used before counts in `--new-rules-tried`
    (`tests/test_daily_loop_skill.py` checks the words).
  - Updates `docs/specs/strategies.md` ("How a type is
    added": the table entry, the test, the spec entry, the
    count).
  - Does not edit `config/paper_rules.yaml`,
    `config/candidates.yaml` or `config/limits.yaml`. Made-up
    bars only; no network; nothing dated in the holdout.
