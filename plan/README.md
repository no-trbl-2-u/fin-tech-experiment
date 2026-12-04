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

- (none yet)

**Held** (waits on a person's word; never picked until the
line goes; each line is a lock that times out:
`- **<NN.k>** · <reason> · since: <date> · until: <date or
condition> · max_age: 14d`, an optional `· fallback: release`):

- **10.3** · the required check and the scheduled task are set with the owner present · since: 2026-12-04 · until: the owner is at the PC · max_age: 14d
- **09.4** · the dry run needs the owner's Claude token and GitHub App in GitHub · since: 2026-12-04 · until: the owner sets them · max_age: 14d
- **13.3** · the owner decides whether order-path changes are held (widens ADR-0033 point 3) · since: 2026-12-04 · until: the owner answers · max_age: 14d
- **13.4** · the owner is not sure yet whether the permanent stop latches · since: 2026-12-04 · until: the owner answers · max_age: 14d
- **14.6** · needs the owner's tax rate in `config/tax.yaml` · since: 2026-12-04 · until: the file exists · max_age: 14d
- **12.4** · the owner decides whether a scheduled run may write the AI trader's decision (ADR-0020 points 4 and 5) · since: 2026-12-04 · until: the owner answers · max_age: 14d
- **12.6** · needs one edit to `daily-sim.yml`, which is the owner's to allow · since: 2026-12-04 · until: the owner answers · max_age: 14d

## Specs

| # | Initiative | Spec | Status | Progress |
|---|---|---|---|---|
| 3 | The ledger notices a missing tail | [03-ledger-tail.md](03-ledger-tail.md) | planned | not chunked |
| 4 | Notional buys on Alpaca paper | [04-notional-buys.md](04-notional-buys.md) | planned | not chunked |
| 5 | A simple options fill model | [05-options-fill-model.md](05-options-fill-model.md) | planned | not chunked |
| 6 | QuantConnect re-run for a finalist | [06-quantconnect-crosscheck.md](06-quantconnect-crosscheck.md) | planned | not chunked |
| 7 | The check-in dashboard as a page in the repo | [07-dashboard-in-repo.md](07-dashboard-in-repo.md) | planned | not chunked |
| 9 | The build loop runs unattended on GitHub Actions | [09-cloud-build-loop.md](09-cloud-build-loop.md) | planned | 2 left |
| 10 | Pull requests are reviewed on the owner's PC and merge when green | [10-review-and-auto-merge.md](10-review-and-auto-merge.md) | planned · priority 2 | 1 left |
| 11 | Claude proposes new trading rules from the daily results | [11-agent-analyst.md](11-agent-analyst.md) | planned | 4 left |
| 12 | An AI paper trader competes in the forward simulation | [12-agent-paper-trader.md](12-agent-paper-trader.md) | planned | 6 left |
| 13 | Safety rails before any real money | [13-safety-rails.md](13-safety-rails.md) | planned | 4 left |
| 14 | The simulator tells the truth about costs | [14-cost-true-simulator.md](14-cost-true-simulator.md) | planned | 6 left |
| 15 | Published simple rules as baselines to beat | [15-baselines.md](15-baselines.md) | planned | 4 left |
| 16 | The luck panel's "months needed" is an estimate, not a floor | [16-luck-test-honest.md](16-luck-test-honest.md) | planned | 3 left |

> What was built before adoption is in
> [`CURRENT-STATE.md`](CURRENT-STATE.md) (the old `PLAN.md`).
> Not in this queue, and only by the owner's ADR: the live
> adapter, measured costs, a drawdown halt, shorting
> (`CHARTER.md` s9, `docs/QUESTIONS.md`). The daily loop's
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
