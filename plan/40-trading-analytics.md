# 40 — Every trading session leaves a trace and every trade its analytics, so the weekly review can say why

> Each track records, beside its trades, what the agent did
> (commands, waits, tool calls, tokens, helpers), what it
> looked at and passed over, how each trade went between entry
> and exit, and which code, skill and model ran. The records
> are small files in each track's own folder. The weekly review
> reads them. Nothing here changes a trading rule.

## Why

The owner asked on 2026-12-11 for the analytics a retro needs,
"not just their trading numbers, but other information about
the trading (their tool calls, delays in their tool calls,
everything else you think could be important)", and to
"provide the agent everything it needs".

Checked on 2026-12-11:

- **The ledgers hold the trades and little else.** A
  day-trading ledger line is a decision, an order, a fill, a
  refusal or a note (`daytrade-ledger:ledger.jsonl`). There is
  no line for a command run, a wait, or a candidate looked at
  and left.
- **What the session did is prose.** The skill asks for
  "commands run, helpers used, each pull and push outcome" in
  the session note (`.claude/skills/day-trader/SKILL.md`); a
  script cannot count prose.
- **A session's own transcript is on its disk.** In a cloud
  session the file under `~/.claude/projects/<folder>/<id>.jsonl`
  holds, for this very session on 2026-12-11, 380 assistant
  messages each with token counts, 204 tool calls, and a
  timestamp on 1,014 lines. Nothing reads it. Its shape is not
  a documented contract (confidence 70 that a scheduled
  session has the same file).
- **Nothing measures a trade between entry and exit**, what a
  passed-over candidate did next, or how old the price was when
  the order went. Slippage and the IEX gap are already plotted
  under spec 35 and are not repeated here.
- **The buy-and-hold dollars are unknown**: the paper ledger
  has no starting-cash record (spec 31, D142); spec 31 owns
  that fix and this spec only reads its result.
- **No record ties a day's result to what ran**: the commit,
  the skill's text, the config and the model are not stamped
  on anything.

## Design

**Five records a session day, per track, each a small JSON
file in the track's own results folder** (`results/daytrade/`
for the stock day trader, the crypto pot's folder for crypto,
the loop's log folder on `paper-config` for buy and hold). No
record crosses a track (ADR-0048 item 4). Each carries a
`stamp`.

1. **The stamp** (`stamp`): the commit the session ran from,
   the sha256 of the skill file and of the track's config, the
   model id the session reports, the scheduled task's name,
   session start and end. Written by one helper,
   `engine/runstamp.py`, that reads and hashes and writes
   nothing but its return value.
2. **The call log** (`calls/<DATE>.jsonl`): one line each time
   a track script runs: command, argument names (never values
   that could be secret), start, end, milliseconds, exit code,
   the outcome word it printed, and the `fetched_at` of the
   data it returned. Written by the scripts themselves through
   one wrapper, so it does not depend on the agent remembering.
3. **The session trace** (`trace/<DATE>.json`): written at the
   end of the session by `scripts/session_trace.py` from the
   session's own transcript file. Counts and times only:
   tool calls by tool name; for each tool the count, total and
   longest time from call to result; the time the model took
   between a result and its next call (count, median, longest);
   the longest idle gap; tokens in, out, cache read and cache
   written by model; helpers started, their model and their
   tokens; refused or failed tool calls; context compactions;
   wall time. **It never copies a message, a tool's input or a
   tool's output**: those can hold anything, a key included. A
   transcript it cannot find or parse gives `status: no_record`
   with the reason, and the session goes on.
4. **The candidates** (`candidates/<DATE>.jsonl`): each symbol
   the session looked at, when, from which scan rank, and what
   became of it: `taken`, `skipped` with a reason code from a
   fixed list (halt, offering, deal, legal, earnings to come,
   spread, no setup, helper unreadable, cap, time), or
   `refused` with the order script's code. The skill writes it
   through `scripts/daytrade_order.py candidates add`, which
   checks the shape. Each helper answer is kept the same way:
   symbol, verdict, model, seconds, and whether the trader's
   own re-read agreed.
5. **The trade analytics** (`analytics/<DATE>.json`): written
   after the close by `scripts/daytrade_analytics.py` from the
   ledger and that day's bars. For each trade: time in trade,
   how the exit happened (stop, target, flatten, other), the
   furthest it went for and against the entry in R, the age of
   the quote when the order was sent, seconds from decision to
   order and from order to fill, the spread at entry. For each
   passed-over candidate: what the same entry, stop and target
   rule would have made, marked `hypothetical` and never added
   to any result. For the day: SPY from the first entry window
   to the flat-by time, and the pot beside it.

**Run health** comes out of records 2 and 3 with no new file:
whether the session started on time, how it ended, each ledger
pull and push outcome, when the flatten ran against its
window.

**The weekly review reads them** (spec 38's script and page):
an "agent" block for each track (calls, waits, tokens, cost in
tokens, helpers, failures), a "decisions" block (candidates by
outcome and reason, passed-over results marked hypothetical),
a "trades" block (the excursion figures, exits by kind), a
"what changed" line built from the stamps (a new commit of the
skill, a config change, a model change between two days), and
under every average the count it rests on with the line "too
few trades to say" below a count the page states.

**Decisions made upfront (do not ask).**

- Records are written by scripts wherever a script can; the
  agent is asked only for what only it knows (why it skipped).
- A missing record never stops a session or an order. Every
  writer fails soft and says so in the session note.
- No raw transcript is stored anywhere in the repo.
- Bars for the analytics are the same free IEX bars the
  session used (`CHARTER.md` s3), all dated after the holdout.
- The hypothetical results of passed-over candidates feed no
  gate, no rule and no count of attempts; they are a prompt
  for a question, not a result.
- The crypto track gets the same five records with its own
  script names once spec 37's code is the base; the
  buy-and-hold loop gets the stamp and the trace only (it
  sends no order and scans no candidate).

## Contracts

- `stamp`: `commit`, `skill_sha256`, `config_sha256`, `model`,
  `task`, `started_utc`, `ended_utc`.
- A call-log line: `command`, `args` (names only), `start_utc`,
  `end_utc`, `ms`, `exit`, `outcome`, `fetched_at`.
- Reason codes for `skipped` are a closed list in one module;
  an unknown code is refused.

## Acceptance

- **A1** The record shapes and the reason codes live in one
  module with a fixture of each, and a test refuses a record
  that carries a field outside its shape.
- **A2** `engine/runstamp.py` returns the stamp for a checkout
  and writes nothing; the same checkout gives the same stamp.
- **A3** Each stock day-trading script run adds one call-log
  line with its times, exit code and outcome, also when the
  script fails, and holds no argument value.
- **A4** `scripts/session_trace.py` turns a transcript fixture
  into the trace's counts and times, and a test shows no
  message text, tool input or tool output reaches the file.
- **A5** A missing or unreadable transcript gives `no_record`
  with a reason and exit code 0.
- **A6** One cloud session writes a trace of itself that
  matches its own run (the probe); the result, and what a
  scheduled session's transcript looked like, is logged in
  `docs/experiments/`.
- **A7** The order script's `candidates add` writes a checked
  line; the skill tells the session when to call it and to
  record each helper answer; a test pins those lines.
- **A8** `scripts/daytrade_analytics.py` writes each trade's
  time in trade, exit kind, furthest move for and against in
  R, quote age and the two delays from a fixture ledger and
  fixture bars, and the same bytes on a second run.
- **A9** Each passed-over candidate gets its hypothetical
  result, marked so, and a test shows no gate, loop, registry
  or weekly total adds it to a result.
- **A10** The day's SPY figure for the session window sits
  beside the pot's.
- **A11** The crypto track writes the same five records.
- **A12** The daily loop's session writes its stamp and trace
  on `paper-config`.
- **A13** The weekly file and page show the agent, decisions,
  trades and what-changed blocks for each track that has the
  records, and "not recorded" for one that has not.
- **A14** Every average on the weekly page shows its count,
  and the too-few line below the stated count.
- **A15** The isolation tests still pass with no new
  exception: each track's analytics code reads and writes only
  its own track's files, and the weekly reader stays the one
  named reader.
- **A16** The three trading skills and the scheduled tasks'
  prompts end a session with the trace and the analytics, and
  the experiment entry says the records exist.

## Open questions

Each has a default the build takes; the owner may change it.

1. **May the trace read the session's own transcript file?**
   Default: yes, counts and times only, nothing copied. The
   file's shape is not a promise from the tool's maker, so the
   reader is written to fail soft and the probe (A6) runs
   first.
2. **Where do the records live?** Default: in the pull request
   each session already opens with its note; the call log and
   candidates also travel on the track's ledger branch so the
   flatten session's calls join the day's.
3. **How long are they kept?** Default: for good; they are a
   few kilobytes a day.
4. **Is a token count turned into dollars?** Default: no;
   tokens by model are shown, and a price table is the owner's
   to add.
5. **Below how many closed trades does the page say "too few
   to say"?** Default: 30, the count ADR-0037 uses for paper
   fills.

## Chunks
Measure: 16 open · 0 closed · next A17

- [ ] **40.1** The record shapes, the reason codes and the stamp · S · closes A1, A2 · needs —
  - New `engine/analytics_shapes.py`, `engine/runstamp.py`,
    `tests/test_analytics_shapes.py`.
- [ ] **40.2** Each stock day-trading script logs its own run · M · closes A3 · needs 40.1
  - One wrapper around `main` in `scripts/daytrade_*.py`.
- [ ] **40.3** The session trace from a transcript, and the probe · M · closes A4, A5, A6 · needs 40.1
  - New `scripts/session_trace.py`, a hand-made transcript
    fixture with no real text in it.
- [ ] **40.4** Candidates and helper answers as data · M · closes A7 · needs 40.1
  - `scripts/daytrade_order.py candidates add`, the skill's
    lines, `tests/test_daytrade_skill.py`.
- [ ] **40.5** Each trade's analytics after the close · M · closes A8, A10 · needs 40.2
  - New `scripts/daytrade_analytics.py`.
- [ ] **40.6** What the passed-over candidates did, marked hypothetical · M · closes A9 · needs 40.4, 40.5
- [ ] **40.7** The crypto track writes the same records · M · closes A11 · needs 40.5
- [ ] **40.8** The daily loop's session writes its stamp and trace · S · closes A12 · needs 40.3
- [ ] **40.9** The weekly review shows the agent, decisions, trades and what-changed blocks · M · closes A13, A14, A15 · needs 40.5, 40.3
- [ ] **40.10** The skills and the scheduled tasks end a session with the records · S · closes A16 · needs 40.3, 40.5
