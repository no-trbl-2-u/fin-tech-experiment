---
date: 2026-12-05
---

## Add plan/17-after-the-first-real-runs.md
~~~ acceptance
- **A?skill** The daily-loop skill says what to do in each
  case its first real run (2026-12-05) had to guess, shown by
  tests on the skill's text.
- **A?paper** The day's log page and the dashboard say whether
  the paper run is sending orders or is a dry run, and which
  rule the ledger's lines belong to, shown by tests.
~~~
~~~ chunks
- [ ] **17.?skill** The daily-loop skill covers what its first run had to guess · S · closes A?skill · needs —
  - Edits `.claude/skills/daily-loop/SKILL.md` and
    `tests/test_daily_loop_skill.py` only. Hard limits stay
    word for word.
  - Step 4: the exact commands to start an empty
    `paper-config`, and the two yaml files copied from
    `origin/main`, not the local checkout.
  - Steps 5 to 7: forward `days` of N means N-1 days of
    returns; `fragile: null` reads "not known";
    `beat_benchmark` is on the scorecard's change rows only.
  - Step 8: on the first day the scorecard says the AI trader
    is "not tracked" while a decision file is written; that is
    expected. With nothing to separate the choices, the step
    says so in the reason and never invents one.
  - Step 9: name the publishing tool that exists; say what the
    paper curve shows with no data; give the confidence score
    a scale; push the dashboard link's commit.
  - Commits use the PC's git identity; say so.
- [ ] **17.?paper** The daily loop says whether paper orders are being sent · S · closes A?paper · needs —
  - Seen 2026-12-05: `paper-run.yml` sends orders only when
    the repo variable `PAPER_RUN_ACTIVE` is `true`. It is not
    set, so every scheduled paper run is a dry run, and the
    ledger's one line is a dry run for another rule.
  - The skill's step 3 reads each ledger line's mode and rule;
    the log page and dashboard say "dry run: no paper orders
    are being sent" or name the fills, and never show a dry
    run as a result.
  - Edits the skill, its test and `docs/specs/loop-log.md`.
    Does not set the variable and does not edit
    `paper-run.yml`: switching paper orders on is the owner's.
~~~
~~~ questions
- Paper orders are off: `PAPER_RUN_ACTIVE` is not set. The
  owner switches it on with
  `gh variable set PAPER_RUN_ACTIVE --body true`. Default: it
  stays off and the daily loop says so each day.
~~~
