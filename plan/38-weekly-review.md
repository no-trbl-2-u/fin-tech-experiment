# 38 — A weekly review reads every track's paper record, shows it on one dashboard and suggests what to improve

> Each Saturday a script adds up the week for the three paper
> tracks (buy and hold, the stock day trader, the crypto trader)
> and for the project's running costs. A scheduled Claude
> session turns that into a dashboard with a view for each
> track and a combined view, a retro, and a short list of
> suggestions. It reads only. It changes no rule, limit or
> config.

## Why

The owner asked on 2026-12-11 (`docs/interview/round-12.md`) for
"a weekly task that goes through all the trading performance
data and suggests ways to increase the effectiveness of our
experiments", with "a 'Weekly' dashboard for all 3 projects, and
a 'combined weekly' total. With a 'retro' section for what went
well, what did not, and n suggestions for how we could
potentially increase effectiveness (whether that's increased
profit, better organization, more performant scripts or testing,
less cost consuming AI/scripting/action minutes, etc)".

Checked in the code on 2026-12-11:

- **Each track reports on its own, by the day.** The daily loop
  writes a day page and a dashboard link on branch
  `paper-config` (`.claude/skills/daily-loop/SKILL.md` step 9).
  `scripts/daytrade_report.py` writes the stock day trader's
  day record. The crypto trader's report is in pull request 238
  (`scripts/crypto_report.py`), not on `main`.
- **One weekly piece exists, for one track.**
  `scripts/loop_readback.py` runs on Fridays inside the daily
  loop and reads the loop's own logs. It knows nothing of the
  day-trading pots.
- **Nothing adds the tracks up, and nothing reads costs.** No
  script reads GitHub Actions minutes, test time or Claude
  usage. The spend ledger (34.7) is held.
- **The records are kept apart on purpose** (ADR-0048 item 4):
  three ledgers on three branches (`paper-ledger`,
  `daytrade-ledger`, and the crypto pot's in pull request 238).

## Design

**The smallest version first.** A prompt-only Saturday task
that reads the three day reports would give a retro with no
fixed numbers: two runs could add the week up differently. So
the numbers come from a script and the words from the session.

**Two parts.**

1. `scripts/weekly_review.py --week YYYY-Www --out-dir
   results/weekly` reads each track's own record, read only,
   and writes one file, `results/weekly/YYYY-Www.json`. Run
   twice on the same records it writes the same bytes.
2. A skill, `.claude/skills/weekly-review/SKILL.md`, run by a
   scheduled Claude session: run the script, build the page
   from a fixed template, write the retro and the suggestions,
   publish, open one pull request with the week's files.

**The week.** Saturday 00:00 UTC to the next Saturday 00:00
UTC. The five stock sessions and seven crypto days ending
00:00 UTC both fit inside it whole. The file is named for the
ISO week of its Monday.

**What the script reads, per track.**

| Track | Record | Figures |
|---|---|---|
| Buy and hold (daily loop) | `paper-ledger:ledger.jsonl`, `paper-config:log/decisions.jsonl`, `daily-sim:forward/` | paper equity at start and end, week's profit and loss in dollars and percent, fills, rule in force and any change, SPY over the same days, missed runs |
| Stock day trader | `daytrade-ledger:ledger.jsonl`, `results/daytrade/`, `docs/experiments/daytrade-sessions/` | pot equity at start and end, profit and loss, trades, wins, losses, average R, refusals by reason, trades by catalyst tag, days flat at the close, sessions run of sessions due |
| Crypto trader | the crypto pot's ledger and day reports (spec 37) | the same figures as the stock day trader, with fees paid |

A track whose record is missing or unreadable gets `status:
no_record` and a reason; the others are still written. A
figure with no source is `null` with a `why`, never a guess.

**The combined view** is one line of arithmetic the script
does: the three pots' dollars at the start of the week, at the
end, and the difference, beside SPY for the same days. It is
written only to the weekly file and the page. No gate, loop,
registry or ledger reads it, and the page says under it that a
week of paper is not evidence of an edge (ADR-0037). The
tracks' own records are not touched (ADR-0048 item 4).

**Costs.** From GitHub's API, read only: Actions minutes used
in the week by workflow, the count and average length of the
`tests` runs, failed runs. From the repo: sessions the
scheduled tasks ran (one note or log a session). Claude usage
has no source the script can read today; it is `null` with a
`why` until the spend ledger (34.7) or a session-written usage
line exists (open question 3).

**The page.** One Claude artifact, always from the same
template (`docs/dashboard/weekly-template.html`), four views:
buy and hold, stock day trader, crypto trader, combined. Then
the retro (went well, did not) and the suggestions. Built by
`scripts/build_weekly_dashboard.py` from the weekly file plus
a `retro.json` the session writes; the builder refuses a retro
that carries a number the weekly file does not hold. Few words,
charts first (the owner is a visual learner). The link goes in
the week's note.

**The retro and the suggestions.** The session writes
`docs/weekly/YYYY-Www.md`: what went well, what did not, and
at most 5 suggestions (open question 2). Each suggestion has:
a kind (`profit`, `organisation`, `speed`, `cost`), the figure
or file it rests on, what to do, a 0 to 100 confidence, and
what it would need (an owner's decision, an ADR, a `/plot`).
A suggestion is text. The session opens no plot, edits no
config, rule, limit, skill or scheduled task, and sends no
order. The owner turns one into work with `/plot` or says no;
the next week's note lists last week's suggestions with what
became of each.

**Decisions made upfront (do not ask).**

- The script lives apart: no trading script, loop script or
  engine module imports it, and it imports no module that
  writes a ledger. A test pins both.
- It reads the branches with `git show origin/<branch>:<path>`
  after a fetch, as the daily loop does; it never checks one
  out and never pushes one.
- The holdout (2024-12-03 to 2026-12-02) is not read: paper
  records start after it. A test refuses a `--week` inside it.
- The week's files land by a pull request from the session's
  own branch, never a push to `main`.
- The scheduled task is created only after the owner accepts
  the ADR of 38.1 and has seen one hand-run week (38.8).

## Contracts

`results/weekly/YYYY-Www.json`: `week`, `from_utc`, `to_utc`,
`tracks` (`buy_hold`, `stock_daytrader`, `crypto_daytrader`,
each with `status` and its figures), `combined`, `costs`,
`sources` (each record read, with its branch, path and last
commit), `generated_by`. No timestamp of the run inside, so a
re-run is byte-identical.

## Acceptance

- **A1** An ADR, proposed for the owner, records the weekly
  review: what it reads, that it suggests only, its week, its
  scheduled session and its place under ADR-0009's allowance.
- **A2** `scripts/weekly_review.py` writes the weekly file for
  the buy-and-hold track from fixture records, and the same
  bytes on a second run.
- **A3** The stock day trader's figures are in the weekly
  file, and match `scripts/daytrade_report.py`'s day records
  for the same days.
- **A4** The crypto trader's figures are in the weekly file,
  with fees paid.
- **A5** A missing or unreadable record gives that track
  `no_record` with a reason and leaves the other tracks
  whole; a figure with no source is `null` with a `why`.
- **A6** The combined view holds the three pots' start, end
  and difference beside SPY, and a test shows no gate, loop,
  registry or ledger code reads the weekly file.
- **A7** The costs section holds the week's Actions minutes by
  workflow and the `tests` runs' count and average length,
  from recorded API answers in the tests.
- **A8** A test shows the script and the builder write nothing
  outside `results/weekly/` and the page's output folder,
  import no ledger-writing module, and are imported by no
  trading, loop or engine file.
- **A9** `scripts/build_weekly_dashboard.py` builds the page
  with its four views, the retro and the suggestions from the
  template, and refuses a retro holding a number that is not
  in the weekly file.
- **A10** The skill names every command it may run, says it
  changes no rule, limit, config, skill or scheduled task and
  sends no order, caps the suggestions, and a test pins those
  lines.
- **A11** Each suggestion in the week's note has its kind, its
  source, its confidence and what it would need; the note
  lists last week's suggestions with what became of each.
- **A12** One week is run by hand and shown to the owner; then
  a scheduled task runs the skill each Saturday, and the
  experiment entry says how to stop it.

## Open questions

Each has a default the build takes; the owner may change it.

1. **Does a combined total sit right with "kept apart"
   (ADR-0048 item 4)?** Default: yes, as a sum shown on the
   page and in the weekly file only, read by nothing, with the
   "not evidence" line under it. The owner asked for it in
   these words. The ADR of 38.1 says so.
2. **How many suggestions ("n")?** Default: at most 5, ranked.
3. **Where does Claude usage come from?** Default: not
   measured until a source exists; each scheduled session is
   asked to write one usage line in its note, and the spend
   ledger (34.7) stays held.
4. **When does it run, and on which model?** Default: Saturday
   09:47 New York time, on the model the trading tasks use,
   named by its exact id (ADR-0055).
5. **Does the page replace the daily dashboards?** Default:
   no; it links to them.

## Chunks
Measure: 12 open · 0 closed · next A13

- [ ] **38.1** An ADR for the weekly review, and the weekly file's shape · S · closes A1 · needs —
  - New `docs/adr/NNNN-weekly-review.md` (Proposed), an entry
    in `docs/experiments/`, and the file's shape as a fixture
    in `tests/fixtures/weekly/`.
- [ ] **38.2** The script adds up the buy-and-hold week · M · closes A2, A5 · needs 38.1
  - New `scripts/weekly_review.py`, `tests/test_weekly_review.py`.
- [ ] **38.3** The script adds up the stock day trader's week · M · closes A3 · needs 38.2
- [ ] **38.4** The script adds up the crypto trader's week · M · closes A4 · needs 38.2
  - Waits on spec 37 (pull request 238) being on `main`.
- [ ] **38.5** The combined view, the costs, and the fence around the weekly file · M · closes A6, A7, A8 · needs 38.3
  - The combined view counts a `no_record` track as absent and
    says so.
- [ ] **38.6** The page is built from one template, and refuses a retro with a number of its own · M · closes A9 · needs 38.5
  - New `docs/dashboard/weekly-template.html`,
    `scripts/build_weekly_dashboard.py`.
- [ ] **38.7** The session's skill: script, page, retro, suggestions, one pull request · M · closes A10, A11 · needs 38.6
  - New `.claude/skills/weekly-review/SKILL.md`,
    `tests/test_weekly_review_skill.py`.
- [ ] **38.8** One week by hand for the owner, then the Saturday task · S · closes A12 · needs 38.7
  - The task is created only after the owner accepts the ADR
    of 38.1.
