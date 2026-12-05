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

Checked again 2026-12-04, after spec 08 was built:

- Still true: no code names an AI trader or a decision file.
- Already built, and used here unchanged: `engine/backtest.py`
  `run_multi` (several symbols through one `SimBroker`), the
  governor inside `SimBroker`, and the forward file's
  `results` list (`scripts/forward_sim.py`).
- "The scorecard (spec 08)" is now `scripts/loop_scorecard.py`,
  contract `docs/specs/loop-log.md`. It runs
  `engine.loop_log.rule_key` on the `rule` of every entry of
  `results` and refuses the file if one fails. An entry that
  is not a rule would stop the scorecard, so 12.3 changes both
  together.
- `.github/workflows/daily-sim.yml` copies two files from
  `paper-config` (`paper_rules.yaml`, `candidates.yaml`) and
  runs `forward_sim.py` with no other flag. A decision log on
  `paper-config` does not reach the daily simulation until
  that workflow changes. No chunk may edit it (see Open
  questions and 12.6).
- A day's decision cannot be written afterwards. Each day
  before 12.4 is built is a day the AI trader holds.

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
  the scorecard (`scripts/loop_scorecard.py`) beside the rules.
- **It does not drive the paper account.** The rule in
  `paper_rules.yaml` still trades on Alpaca paper. Promoting
  the agent to that seat is a later decision of the owner's.
- **Never real money.** Nothing here touches a live path.

Named for the builder (2026-12-04):

- **The file.** `ai_trader/YYYY-MM-DD.json` on `paper-config`,
  named for the session it is for. One JSON object, every
  field required, any other refused: `session` (`YYYY-MM-DD`,
  an XNYS session, equal to the file name), `written_at` (a
  UTC instant), `targets` (symbol to share of the account:
  each share above 0 and at most 1, the sum at most 1; an
  empty object is "all cash"), `reason` (one line). Contract:
  a new file `docs/specs/ai-trader.md`.
- **The module.** `engine/ai_trader.py`: `check(decision)`,
  `load_dir(path)` (every file, oldest first; a bad file
  raises `AITraderError` naming the file and the field) and
  `Replay` (below). It reads files it is given: no git, no
  network.
- **The writer.** `scripts/ai_decision.py --dir <folder>
  --session YYYY-MM-DD --targets '<json>' --reason "<line>"
  --rules <file> --candidates <file> [--now <UTC time>]`. It
  stamps `written_at` itself and writes the file. Exit 2,
  nothing written: the session's open (XNYS, from
  `exchange_calendars`, as `engine.data.SessionClock` does for
  the close) is at or before now; `session` is not a session;
  a bad field. Exit 10: that session's file exists; it is
  never overwritten. The decision file is never written by
  hand.
- **Symbols.** A symbol must be `SPY`, the symbol of the rule
  in use, or a candidate's (`--rules`, `--candidates`): those
  are the symbols the daily simulation fetches bars for. The
  shape is `paper_rules.check`'s, and a symbol in
  `engine.governor.ALWAYS_BLOCKED` is refused by name.
- **`Replay(decisions, sessions)`** is a strategy
  (`target_weights(bars, ctx)`). At the close of day `d` it
  returns the targets of the file whose `session` is the next
  session after `d`. No such file: the targets it last
  returned (hold). None yet: `{}` (cash). It never reads a
  file for a session on or before `d`, and never one whose
  `written_at` is at or after its session's open.
- **In the forward file.** `forward_sim.py --ai-decisions
  <folder>`. Without the flag the output is byte for byte what
  it is today. With it, one more entry in `results`:
  `"kind": "ai_trader"`, `"rule": null`, `"label": "AI
  trader"`, `"current": false`, and every other field a rule's
  entry has, plus `"decisions"` (files replayed). Rule entries
  gain no field. The curve comes from `run_multi` over the
  symbols the log names, benchmark first, with the same
  `SimBroker(CAPITAL, limits, costs, ledger)` as `_curve`
  builds for a rule.
- **A bad log never costs the rules their results.** If the
  folder is missing or empty, a file is refused, or a symbol
  has no bars, there is no AI entry in `results`, the
  top-level `ai_trader_note` says why in one line, and the
  rules are scored as before. Exit 0.
- **In the scorecard.** `load_forward` skips `rule_key` for
  an entry with `"kind": "ai_trader"` and still checks its
  curve's dates against the benchmark's; `_current` and the
  `changes` never use it. A new top-level section `ai_trader`,
  after `changes`: `tracked`, `label`, `days`, `decisions`,
  `forward_return`, `benchmark_return` (both over the whole
  curve), `ahead` (`true`, `false`, or `null` when
  `benchmark_series.dividends` is not `true`), `fills`,
  `refusals`, `note`. No luck test is run on it. `schema`
  stays `2`: a section is added, nothing changes meaning.

Decisions made upfront (do not ask):

- Symbols are limited to those the paper rules already allow.
- The governor and `config/limits.yaml` apply unchanged.
- No news feed (ADR-0012).
- Long only, no leverage, US equities: what
  `engine/strategies.py` already says a weight is.
- The AI trader's only output is the decision file. It has no
  broker path: no step, script or test calls Alpaca or any
  other broker, connector or outside app (ADR-0026), and the
  paper bot never reads `ai_trader/`.
- The code calls no model and holds no API key (ADR-0020
  point 5). The decision is made by Claude in the daily-loop
  session and handed to the writer as flags.
- The AI trader counts as one rule tried, on the day of its
  first decision file (`--new-rules-tried`).
- No job on GitHub Actions and no cloud build tick (spec 09)
  ever writes a decision file.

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
- May the daily decision be written in a scheduled daily-loop
  run, with nobody at the PC? ADR-0020 point 4 allows the AI
  paper trial "inside these sessions", and point 5 says "No
  unattended AI and no API key". ADR-0030 already has the
  loop change the rules daily. Default: yes. The scheduled
  run is a Claude Code session on the owner's PC, on the
  subscription, with no API key, and it only writes a file
  that plain code replays. If the owner reads ADR-0020 as
  forbidding it, the file is written only in a run the owner
  starts, and other days are "hold". 12.4 waits on this.
- The daily simulation runs on GitHub and does not see the
  decision log (see Why). For the AI trader to be in each
  day's forward file, `.github/workflows/daily-sim.yml` needs
  one more copy from `paper-config` and the `--ai-decisions`
  flag. That workflow is one no chunk edits. Default: the
  owner allows that one edit in this spec, and 12.6 makes it.
  Until then the log is kept daily and replayed only by hand.

## Chunks
Measure: 3 open · 0 closed · next A4

- [ ] **12.1** A decision file has a written contract, a checker and a writer that refuses a late file · M ·
  closes A1 · needs —
  - New: `docs/specs/ai-trader.md` (written first),
    `engine/ai_trader.py` (`check`, `load_dir`),
    `scripts/ai_decision.py`, `tests/test_ai_trader.py`. The
    runner joins the CLI contract in `plan/bearings.md`.
  - The file, the writer's flags and exit codes, and the
    symbol rule as in Design.
  - Tests pass `--now`: one minute before the open is
    written; at the open, after it, a weekend and a holiday
    are refused; an existing file is exit 10 and unchanged; a
    share of 0, a negative share, a sum above 1, ANT, a symbol
    that is no candidate, and each malformed field are refused
    by name with nothing written.
  - Made-up files in a temporary folder; sessions dated on
    or after 2026-12-03. No network, no git, no broker call,
    no model call. Nothing loads the holdout window
    2024-12-03 to 2026-12-02.
  - Does not edit `config/` or any workflow, and pushes no
    branch.
- [ ] **12.2** `Replay` turns a decision log into orders that pass the same broker and governor as a rule's · M ·
  partial A2 · needs 12.1
  - `engine/ai_trader.py` `Replay(decisions, sessions)`, as
    in Design, run in tests through
    `engine.backtest.run_multi` and `SimBroker` on made-up
    bars (`tests/synth.py`).
  - No look-ahead, shown by tests: a file for session D
    changes no order before D's open; removing every file
    after D leaves the curve up to D unchanged; a file whose
    `written_at` is after its session's open is never used.
  - A missing day holds; before the first file the account is
    cash; an empty `targets` sells to cash.
  - Every order goes through `SimBroker.submit`, so
    `engine/governor.py` checks it exactly as any other
    order. A test gives a target the limits refuse and reads
    the refusal from the ledger; the replay goes on, and the
    order is not retried. No code path sizes or fills an
    order outside `weights_to_orders` and `SimBroker`.
  - Reads a made-up limits mapping in tests; never edits
    `config/limits.yaml`. No network, no broker call, no
    model call, nothing dated in the holdout.
  - Updates `docs/specs/ai-trader.md` ("Replay").
- [ ] **12.3** The forward simulation scores the AI trader beside the rules, and the scorecard reads that file · M ·
  closes A2 · needs 12.2
  - `scripts/forward_sim.py --ai-decisions <folder>` and the
    `results` entry as in Design; same `CAPITAL`,
    `FORWARD_START`, costs file and limits file as a rule.
    The entry's curve has the benchmark's dates exactly.
  - Without the flag, `tests/test_forward_sim.py` passes
    untouched and the output is byte for byte the same.
  - A bad or empty log, or a symbol with no bars: no entry,
    `ai_trader_note` set, rules scored, exit 0 (a test for
    each).
  - `scripts/loop_scorecard.py`: `load_forward` accepts the
    entry; every existing section is byte for byte the same
    with and without it; the luck panel still takes the rule
    in use from rule entries only. The `ai_trader` section
    is 12.5's.
  - One test runs `forward_sim.py` on made-up bars and a
    made-up log, then `loop_scorecard.py` on its output: exit
    0.
  - Updates `docs/specs/loop-log.md` (the forward file's new
    entry and note; what `load_forward` accepts) and
    `docs/specs/ai-trader.md`.
  - Does not edit `.github/workflows/daily-sim.yml` or any
    other workflow: the flag is passed by hand until 12.6.
    Made-up data, no network, nothing dated in the holdout.
- [ ] **12.4** The daily loop writes one decision file a day, before the next session opens · S ·
  partial A3 · needs 12.1
  - **Waits on the owner:** the second open question (may a
    scheduled run write the decision, under ADR-0020 points 4
    and 5). Do not build until it is answered.
  - Edits `.claude/skills/daily-loop/SKILL.md` and its test
    only. One step after the rule decision is logged: decide
    the targets from what the loop has already read (forward
    file, ledger, scorecard), run `scripts/ai_decision.py`
    with `--dir <pc>/ai_trader`, commit `ai_trader/` with the
    day's log, push `paper-config`.
  - Exit 10: already written, fine. Exit 2: no decision file
    today; say so in the log and the report; never write the
    file by hand and never backdate one.
  - The step says: paper only; the file is the only output;
    never place, cancel or modify an order, and never call a
    broker tool, connector or outside app; no news (ADR-0012);
    the first file adds 1 to `--new-rules-tried`.
  - Every hard limit of the skill stays word for word.
    `tests/test_daily_loop_skill.py` checks the step's place,
    the script, its exit codes and flags, and those words.
  - The chunk itself pushes no branch and writes no decision
    file. Does not edit `.claude/settings.json`.
- [ ] **12.5** The scorecard has an AI trader section and the dashboard shows it beside the rules · M ·
  partial A3 · needs 12.3
  - `scripts/loop_scorecard.py`: the `ai_trader` section as
    in Design, after `changes`, always present. With no AI
    entry in the forward file: `tracked` false, every figure
    `null`, `note` from `ai_trader_note` or "not in the
    forward file". `schema` stays `2`.
  - `ahead` is `null` unless the benchmark has dividends, as
    `beat_benchmark` is. The section never says "beat".
  - Skill step 8: the AI trader's curve is on the forward
    chart with the rules, its row in the forward table, with
    `ai_trader.note` when it is not tracked; never shown as a
    zero. The luck sentence is not applied to it: the page
    says it has had no luck test.
  - Updates `docs/specs/loop-log.md` ("Output", a new "AI
    trader" part) and `tests/test_daily_loop_skill.py`.
  - Made-up forward dicts built in the test; no network, no
    model call, nothing dated in the holdout.
- [ ] **12.6** Each day's forward file carries the AI trader · S ·
  closes A3 · needs 12.3, 12.4
  - **Waits on the owner:** the third open question. This
    chunk edits `.github/workflows/daily-sim.yml`, which no
    chunk may edit until the owner allows it in this spec.
  - If allowed: in the step that copies the loop's rules,
    also copy `ai_trader/` from `origin/paper-config` to a
    folder, and pass `--ai-decisions` to `forward_sim.py`. No
    new secret, no new permission, no other workflow touched.
    `tests/test_cloud_loop_workflows.py` pins that workflow by
    blob id: update the pin in the same chunk.
  - A missing `ai_trader/` on `paper-config` must leave the
    run green (12.3's note).
  - The chunk never pushes `paper-config`, `paper-ledger` or
    `daily-sim`; the workflow's own `persist` job is
    unchanged.
