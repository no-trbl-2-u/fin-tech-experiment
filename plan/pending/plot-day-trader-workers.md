---
date: 2026-12-11
---

## Add plan/35-ai-day-trading-paper-stage.md
~~~ acceptance
- **A?worker-answer** A worker's answer has one shape for every kind of
  reading (scan, bars, news and filings): the symbol, the kind, a
  verdict, one line of reason, the items read with their ids and times,
  and each command run with its exit code and fetch time. A script
  checks an answer file and refuses one that is malformed, names a
  command outside its kind's list, or is older than its kind's shelf
  life. The session uses only answers that pass.
- **A?worker-reads** The session hands its reading to workers on a
  smaller model (ADR-0053 item 5): one scan worker returns the
  shortlist; one worker a symbol returns the opening range, the trigger
  bar and the rejected-bar check; the news and filings readers of
  ADR-0051 stay. A worker runs only the read commands of its kind,
  writes no decision file and runs no order or ledger command. Before
  any `buy` the session itself reads one fresh `quote` and the trigger
  bar, and they must agree with the worker's answer or the setup is
  dropped.
- **A?session-keeps-lines** The deciding session keeps a short state
  file for the day (watchlist, each symbol's latest passing answer in
  one line, decisions made, the next time to look) and works from it:
  the skill tells it to read raw bars or headlines only for the check
  before a `buy`. A session that restarts reads the state file and the
  ledger and carries on.
- **A?worker-count** The session note and the day's record give, for
  the session and for each worker: its model, its commands, and how
  many answers passed, failed the check or were not used; and the
  session's own length and command count beside the first sessions'
  numbers without reading workers.
~~~
~~~ chunks
- [ ] **35.?worker-answer** A worker's answer has one checked shape · S · closes A?worker-answer · needs —
  - New `scripts/daytrade_worker.py check`, its tests. Contract first:
    every worker chunk writes to it.
- [ ] **35.?worker-reads** Scan and bar workers read for the session, and the session re-checks before it buys · M · closes A?worker-reads · needs 35.?worker-answer
  - `.claude/skills/day-trader/SKILL.md` (Helpers), `tests/test_daytrade_skill.py`.
- [ ] **35.?session-keeps-lines** The session works from a short state file and can restart from it · M · closes A?session-keeps-lines · needs 35.?worker-answer
  - `data/daytrade/state/DATE.json` (git-ignored), a `state` command
    that writes and reads it, the skill's watch steps.
- [ ] **35.?worker-count** The record counts each worker's model, commands and answers · S · closes A?worker-count · needs 35.?worker-reads
  - `engine/daytrade/report.py`, the skill's step 13.
~~~
~~~ questions
- **Which model does a worker use?** Default: the smallest that returns
  a valid answer in a trial of ten readings; the session's model is
  never used for a worker.
- **Does the deciding session stay on its current model?** Default: yes
  (the owner's word of 2026-12-10); with the reading moved out, the
  first measured days say whether a smaller one would do.
~~~

## Decisions
- **D?dt-workers-plot** · 2026-12-11 · (proposed) Of the four usage levers offered (round 11 answer 6) the owner chose one: workers read, the trader decides. A script that watches and wakes the AI, a relay of short sessions and a usage budget are not plotted. The count of commands and models (A?worker-count) is plotted because the chosen lever cannot be judged without it; it stops nothing. *Why:* the owner's answer; ADR-0053 item 5.
