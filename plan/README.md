# fintech roadmap

> What is still to build, one spec per initiative, each ending
> in chunks sized to one session. Read by every shipping skill
> (`/next`, `/ship-a-chunk`, `/plan-a-spec`, `/march`,
> `/iterate`, `/oversight`) to pick the next chunk. The plan only shrinks:
> a finished chunk leaves as one line in
> [`ARCHIVE.md`](ARCHIVE.md).

---

## Lanes

**Asap** (built before the table, in this order, once their
needs are done):

- **24.1** · engine audit S1-H: the paper run reads week-ends a session late
- **24.2** · engine audit S5-C: a second paper run repeats the order
- **24.3** · engine audit S4-A: an unread rule key trades the default rule
- **24.4** · engine audit S4-A: a repeated key or `010` in a rules file
- **24.29** · engine audit S3-A: tests pin today's two failure cases (no code change)
- **24.6** · engine audit S5-A: measure the $2,000 slice (no behaviour change)
- **99.1** · automate footgun `pending-body-text` (seen 2×), spec 99's ladder chunk.
- **25.1** · scripts audit P1-A: a second loop run on one day can change the rules with no bar
- **25.2** · scripts audit P1-A, P1-C: a change the bar refused can still be pushed and trade
- **25.3** · scripts audit P4-A: pin and measure the fixed $2,000 paper sizing (no behaviour change)

**Held** (waits on a person's word; never picked until the
line goes; each line is a lock that times out:
`- **<NN.k>** · <reason> · since: <date> · until: <date or
condition> · max_age: 14d`, an optional `· fallback: release`):

- **10.3** · the required check and the scheduled task are set with the owner present · since: 2026-12-04 · until: the owner is at the PC · max_age: 14d
- **14.6** · needs the owner's tax rate in `config/tax.yaml` · since: 2026-12-04 · until: the file exists · max_age: 14d
- **34.1** · spec 34 question 1 (stop and target fills), with 34.9, 34.2 and 34.3; the owner chose to hold them ("nothing is built until you answer the hold") · since: 2026-12-09 · until: question 1 is answered (a "no" removes the chunks) · max_age: 14d
- **34.4** · spec 34 question 2 (fresh-price re-check); the owner chose to hold it · since: 2026-12-09 · until: question 2 is answered (a "no" removes the chunk) · max_age: 14d
- **34.5** · spec 34 question 3 (sizing from the stop distance; no favourite); the owner chose to hold it · since: 2026-12-09 · until: question 3 is answered (a "no" removes the chunk) · max_age: 14d
- **34.6** · spec 34 question 4 (five daily screens); the owner chose to hold it · since: 2026-12-09 · until: question 4 is answered (a "no" removes the chunk) · max_age: 14d
- **34.7** · spec 34 question 5 (spend ledger); the owner chose to hold it · since: 2026-12-09 · until: question 5 is answered (a "no" removes the chunk) · max_age: 14d
- **34.8** · spec 34 question 6 (a scheduled plan-audit pass; no favourite); the owner chose to hold it · since: 2026-12-09 · until: question 6 is answered (a "no" removes the chunk) · max_age: 14d
- **33.4** · Q2 (your charter s5 scope): how a tuning-window grid starts, with earlier bars, a later window start, or a label · since: 2026-12-09 · until: the owner answers spec 33 question 2 · max_age: 14d
- **33.5** · Q1 and Q2: whether a rerun counts as an attempt (changes how hard ADR-0036 limb 4 is) and how the grid starts · since: 2026-12-09 · until: the owner answers spec 33 questions 1 and 2 · max_age: 14d
- **25.8** · Q-count: how limb 1 counts a late rule's sessions changes how hard ADR-0036 is · since: 2026-12-08 · until: the owner answers Q-count · max_age: 14d
- **25.9** · question 9: a break in the decision chain, logged with or without the bar · since: 2026-12-08 · until: the owner answers question 9 · max_age: 14d
- **25.11** · question 6 (money): paper sizing, a fixed $2,000 or a stake that compounds; answer with ADR-0046 · since: 2026-12-08 · until: the owner answers question 6 · max_age: 14d
- **25.14** · question 8: a null fragile mark and ADR-0036 limb 6 · since: 2026-12-08 · until: the owner answers question 8 · max_age: 14d
- **25.22** · question 7: which pull requests are held for the owner (supersedes ADR-0033 point 3) · since: 2026-12-08 · until: the owner answers question 7 · max_age: 14d
- **26.10** · Q-count: step-6 backtests counted in N changes how hard ADR-0036 is · since: 2026-12-08 · until: the owner answers Q-count · max_age: 14d
- **23** · waits for the owner to accept ADR-0043 (idle cash in a T-bill fund; PROPOSED on branch interview/round-6) · since: 2026-12-08 · until: ADR-0043 is Accepted · max_age: 14d
- **24.5** · engine audit S3-A fix: changes how hard ADR-0036 limb 4 is · since: 2026-12-08 · until: the owner answers the S3-A question · max_age: 14d
- **24.8** · changes what the paper governor measures: needs ADR-0046 Accepted and the owner's answer to the order-sizing question (spec 25 question 6) · since: 2026-12-08 · until: ADR-0046 is Accepted and question 6 is answered · max_age: 14d

## Specs

| # | Initiative | Spec | Status | Progress |
|---|---|---|---|---|
| 10 | Pull requests are reviewed on the owner's PC and merge when green | [10-review-and-auto-merge.md](10-review-and-auto-merge.md) | planned · priority 2 | 1 left |
| 14 | The simulator tells the truth about costs | [14-cost-true-simulator.md](14-cost-true-simulator.md) | planned | 1 left |
| 18 | The loop proves an edge before it changes a rule | [18-audit-fixes.md](18-audit-fixes.md) | planned · priority 1 | 1 left |
| 20 | Crypto rules run in the daily simulation, and the simulation runs once after 00:00 UTC | [20-crypto-forward-sim.md](20-crypto-forward-sim.md) | planned | 9 left |
| 24 | The defects the 2026-12-08 engine audit found are fixed, each behind a test that failed first | [24-engine-audit-fixes.md](24-engine-audit-fixes.md) | planned | 29 left |
| 99 | Guard the traps: an open footgun seen twice becomes a test, a hook or a lint | [99-guard-the-traps.md](99-guard-the-traps.md) | planned (**Asap**: each chunk) | 1 left |
| 21 | A paired test of challenger against incumbent is measured before anything changes | [21-paired-challenger-test.md](21-paired-challenger-test.md) | planned | 4 left |
| 22 | A turnover dial in the grid, then one experiment on trading less | [22-turnover-dial.md](22-turnover-dial.md) | planned | 4 left |
| 23 | Idle cash sits in a T-bill fund, in the simulation and in paper | [23-idle-cash-in-tbill-fund.md](23-idle-cash-in-tbill-fund.md) | planned | 7 left |
| 25 | The loop's decision path, scorecard and paper path keep what they promise, each fix behind a test that failed first | [25-loop-and-paper-path-fixes.md](25-loop-and-paper-path-fixes.md) | planned | 28 left |
| 26 | The forward simulation, the research runners and the dashboard say what they did, and tripwires watch the loop | [26-forward-sim-runners-and-tripwires.md](26-forward-sim-runners-and-tripwires.md) | planned | 26 left |
| 27 | The code no pass had read keeps what it promises, and the bar is measured past its first change | [27-unchecked-code-and-bar-process.md](27-unchecked-code-and-bar-process.md) | planned | 13 left |
| 28 | Tests pin the vol target, the trim, the loss figure and the caps the full mutation run left loose | [28-sizing-and-limit-pins.md](28-sizing-and-limit-pins.md) | planned | 8 left |
| 29 | An opening-range day-trading rule is tested once on past 5-minute bars against SPY, kept apart from the daily work | [29-intraday-orb-test.md](29-intraday-orb-test.md) | planned | 10 left |
| 30 | Spec 21's paired test is corrected before it is built: it allows for its daily looks, is checked against its own stated rate, refuses copies it cannot judge, and its measurement shows its power and its blind spots | [30-paired-test-fixes.md](30-paired-test-fixes.md) | planned | 4 left |
| 31 | The loop's plumbing checks itself: the paper run reconciles with the broker, a missed run raises an issue, the loop keeps what it learns, and `--now` is gone | [31-loop-plumbing.md](31-loop-plumbing.md) | planned | 7 left |
| 32 | Tests pin the severity 3 gaps the full mutation run left, and the modules it never mutated get a run of their own | [32-severity-3-mutation-gaps.md](32-severity-3-mutation-gaps.md) | planned | 8 left |
| 33 | Each paper gap says what kind it is, the simulator charges the sell-side fees, and the tuning-window grids wait on two answers about cash and start | [33-small-sim-and-cost-items.md](33-small-sim-and-cost-items.md) | planned | 5 left |
| 34 | Stops in the daily simulator, five daily screens as candidates, and an agent spend ledger, each held on the owner's word | [34-held-stops-screens-spend.md](34-held-stops-screens-spend.md) | planned | 9 left |

> What was built before adoption is in
> [`CURRENT-STATE.md`](CURRENT-STATE.md) (the old `PLAN.md`).
> Not in this queue, and only by the owner's ADR: the live
> adapter, measured costs, shorting (`CHARTER.md` s9,
> `docs/QUESTIONS.md`). The drawdown halt is decided (ADR-0038)
> and built in spec 13. The daily loop's
> rule changes are not chunks; they live on `paper-config`.

## How the loop reads this folder

1. **Pick.** An explicit argument wins (`/ship-a-chunk 02.3`).
   Otherwise the first ready chunk in the Asap lane, then in
   priority rows (a Status of `planned · priority N`,
   `priority 1` first), then in table order. Within a spec,
   the first chunk whose `needs` are done. A need is done when
   its line is gone from every spec. Held chunks are never
   picked.
2. **Spec.** Read the spec end to end: Design and Contracts
   are decided upfront, and Acceptance says what done means.
3. **Bearings.** `bearings.md` holds stack pins, contracts,
   visual defaults, the sub-agent registry and standing
   decisions. Read once per session.
4. **Arrive.** New work enters through `/plot` (one task,
   researched and chunked, with its place in line: `asap`
   appends to the Asap lane, `anytime` leaves the row in table
   order after every priority row), `/messy` (a dump of
   thoughts, clustered into themes, each refined into a spec),
   or `/oversight` promoting a
   [`CANDIDATES.md`](CANDIDATES.md) entry.

## Chunks, measure, archive

- **Chunks.** Each spec ends with `## Chunks`, listing only
  chunks still to build: `- [ ] **NN.k** <title> · S|M|L ·
  closes A1, A2 · needs —`. S is about an hour, M a few hours,
  L one full session at most; anything bigger is split into
  vertical slices that each ship something runnable and
  tested. A chunk's sub-bullets carry only real requirements.
- **Measure.** Acceptance bullets carry stable IDs (`A1`,
  `A2`, …). Every chunk says which IDs it `closes` (or
  `partial`s); splitting a chunk divides its IDs among the
  children. The line reads `Measure: 2 open · 5 closed · next
  A8`, and `open + closed = next − 1`: IDs are never
  renumbered or reused.
- **No bloat.** A new infrastructure spec links to a learning
  or risk metric it improves. Owner questions are batched
  weekly.
- **Closing shrinks the plan.** In the commit that ships a
  chunk: remove its line and the A-IDs it closed, fix the
  Measure line, drop it from other chunks' `needs` and from
  the lanes, update the row's `N left`, and append one line to
  `ARCHIVE.md` (date, chunk, ≤ 10 words, commits). No ticked
  or struck-through history stays in a spec.
- **Specs end.** When every ID is closed, the spec's lasting
  rules move to `identity/` (or to `bearings.md`'s standing
  decisions, if there is no `identity/` yet), the file is
  deleted, and the archive gets
  `· NN · spec complete: <title> · deleted in <sha>`.
- **The gate.** `node scripts/plan-check.mjs --since HEAD` (in
  your verify composition) checks all of the above.

The full model: `nexus/concepts/plan-shape.md`.

## Layout

```
plan/
├── README.md                # this file: lanes + spec table
├── NN-<slug>.md             # one spec per initiative
├── ARCHIVE.md               # one line per finished chunk (append-only)
├── nexus.lock               # the nexus kit version this plan follows
├── bearings.md              # standing context: stack, contracts, defaults, sub-agents, posture
├── AUDIT.md                 # latest /iterate audit (rewritten on each pass)
├── CRITIQUE.md              # external-observer findings (append-only via /critique)
├── CANDIDATES.md            # candidates from /expand, gated by /oversight (each becomes a spec)
├── CURRENT-STATE.md         # adopt-by-need: brownfield retrofit only (see nexus/playbooks/existing-project.md §1)
├── reflexes.md              # adopt-by-need: ≤50-line always-read core (see nexus/customization/lessons-layer.md)
└── lessons.md               # adopt-by-need: domain-keyed corpus, read by offset
```

## Where design lands

The user emits design exports asynchronously into `design/` at
the project root. The loop does not wait for design: if the
export isn't there, the next chunk that touches that surface
integrates it when it lands.

## How the audit works

`/iterate` writes findings to `plan/AUDIT.md` with this format:

```markdown
# Site audit

> Last pass: <ISO date>
> Pass count: <n>

## Top 5 findings (scored)

### [8.1] <one-line description>
- category: <content-gaps | data-gaps | seo | links | a11y | tests | perf | external-critique | external-issue>
- impact: <0-10>
- ease: <0-10>
- next: <action — invocation, sub-agent, or follow-up>
```

Entries are flipped `[ ]` → `[x]` (with commit hash) as
addressed. A finding too big for one `/iterate` pass becomes a
chunk (or a spec) through `/oversight`.

A line `> Bias: <category> (set via oversight <date>)` at the
top of `AUDIT.md` weights that category 1.5x in `/iterate`'s
scoring. Set / cleared via `/oversight reset`.

The queues stay cheap to read (`nexus/concepts/plan-shape.md`,
"State diet"): the headers of `AUDIT.md`, `CANDIDATES.md` and
`CRITIQUE.md` keep only their `Last pass`, `Pass count` and
`Posture` lines (20 lines at most; a pass's narrative goes in
its commit body), and Done rows closed more than 30 days ago
are deleted (`node scripts/plan/state.mjs compact --write`).

## Reflexes and lessons (adopt-by-need)

`reflexes.md` + `lessons.md` are a two-tier lessons layer —
copy them in once the project has accumulated real recurring
lessons (not day-1 setup notes). See
`nexus/customization/lessons-layer.md` for the caps, the
promotion path (lesson → reflex), and the drain path (reflex
→ skill procedure edit).

## Closing a chunk by hand

If a chunk ships outside the loop, close it by hand exactly as
above (line out, A-IDs out, Measure fixed, archive line in) and
run `node scripts/plan-check.mjs --since HEAD` before the
commit. The loop relies on the plan being true.

## Related skills

- `skills/ship-a-chunk.md` — build one chunk end-to-end and
  close it.
- `skills/plan-a-spec.md` — write or chunk a spec without
  shipping code.
- `skills/ship-data.md` — ship one data record (if applicable).
- `skills/iterate.md` — audit + ship one improvement; closes
  GitHub issues when their fix lands.
- `skills/critique.md` — external-observer pass; writes to
  `CRITIQUE.md`.
- `skills/triage.md` — issue review; routes open issues into
  `AUDIT.md` / `BACKLOG.md` / the plan.
- `skills/expand.md` — plan-expansion pass; reads signals,
  proposes candidates to `CANDIDATES.md`.
  Posture-controlled (bold default; strict opt-out).
- `skills/march.md` — outer dispatcher (used with `/loop`).
- `skills/oversight.md` — user-in-the-loop adjustment (the only
  skill that asks questions). Promotes candidates into specs.
