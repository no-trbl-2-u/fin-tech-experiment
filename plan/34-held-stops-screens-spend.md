# 34 — Stops in the daily simulator, five daily screens as candidates, and an agent spend ledger, each held on the owner's word

> Three owner-held items, plotted so that each is ready to build
> the day its question is answered: stop and take-profit fills in
> the daily simulator and the paper path, a fresh-price risk
> re-check, sizing from the stop distance, five daily screens as
> candidate rules with exits we choose, and a ledger of what the
> agents spend with a scheduled plan-audit pass. The owner chose
> on 2026-12-09 that nothing here is built until the hold is
> answered. Every chunk is held on a numbered question.

## Why

Two analyses of 2026-12-08 left these items with no chunk:

- `docs/experiments/analysis-day-trader-skill-2026-12-08.md`
  section 3 lists pieces of an outside skill pack that fit our
  scope (daily bars, paper): U1 sizing from the stop distance, U2
  stop and take-profit fills in the simulator, U3 five daily
  screens as candidate rules, U4 a fresh-price risk re-check
  before an order. Its section 6 asks C2 ("Should U1, U2 and U4
  be queued as candidates?", favourite U2, then U4, then U1,
  confidence 65, "No planned rule using stops would change it")
  and C3 ("Should U3 ... be tried?", favourite: "not until the
  paired challenger test in spec 21 is built, so a new rule is
  judged against the rule in force", confidence 60).
  The outside repository is reference material only (ADR-0001);
  this spec works from the analysis file and opens nothing of
  the pack.
- `docs/experiments/analysis-loop-tightening-2026-12-08.md`,
  "Loop 2", table "Gaps": "Agent cost | a ledger for ADR-0009 |
  no tokens, time or model recorded per run or per chunk", and
  "The built detectors | anything | `/iterate audit` 0 passes;
  `/critique` never (it needs a live site, and there is none)".

The owner chose on 2026-12-09, word for word from the dialog:
"Stops in the daily simulator" (described to them as: "stop and
take-profit fills (U2), fresh-price risk re-check (U4, touches
the governor), stop-distance sizing (U1)"), "Five daily screens
as rules" (U3), and "Spend ledger and scheduled audits"
(described as: "Record tokens per run; schedule audit and
critique passes. Spends your AI allowance (charter s3), so no
favourite"). The dialog grouped U1, U2 and U4 under stops, as
the analysis' C2 does; the owner may drop U4 or U1 by answering
question 2 or 3 "no". The owner chose to plot them as held
chunks: "nothing is built until you answer the hold".

"Schedule audit ... passes" is read here as the plan-audit pass
`/iterate audit` (`skills/iterate.md`, "audit-only; emit
`plan/AUDIT.md`"), the detector with 0 passes in the row above.
It is not the sliced code audit with planted defects that spec
25's question 15 (b) names (the hand-run engine audit of
2026-12-08, the "Gaps" row "The audit"). The two are separate
questions: question 6 below asks about the plan-audit pass, and
spec 25's question 15 stays as it is. `/critique` was named in
the dialog and is not chunked: it visits a live site, and there
is none (see "Later").

Checked in the code on 2026-12-09:

- **No stop in the order path.** `engine/broker.py:64-77`: an
  `Order` has no stop or target field and `to_governor` passes no
  `stop_price`; `to_payload` returns every field of the dataclass
  (`asdict`). `engine/alpaca_adapter.py:236-237` refuses any
  order that is not a market order.
  `docs/specs/sim-broker.md`, "Not covered": "limit/stop orders".
- **The governor already has a stop check, unused.**
  `engine/governor.py:29-31` and `:248-255`: risk per trade is
  `qty x |est_price - stop_price|`, checked only for an opening
  order that carries `stop_price` (ADR-0017). No order carries
  one today, so the check never runs.
- **No rule carries a stop.** `engine/paper_rules.py:33-44`: the
  five strategy types (`buyhold`, `trend`, `trend_weekly`,
  `tsmom`, `regime`) return target weights only, and a rule file
  with an unknown key is refused (`:68-70`).
- **The paper run sends after the close.**
  `.github/workflows/paper-run.yml:20` runs at 23:43 UTC, after
  the daily loop; a market order sent then fills at the next
  open. The price the governor is given is the last close
  (spec 26, A57, pins this). The paper run sizes from target
  weights against the positions it holds
  (`scripts/daily_paper_run.py:143`); the backtest sends orders
  only when the weights change (`engine/backtest.py:10-11`).
- **The generator adds new signal types.** Spec 19's 19.2 (closed
  by `plan/pending/19.2.md`) added `regime` to the table and the
  generator proposes it on the leader's symbol under the cap of 3
  a day (spec 19 A4, `engine/generator.py` `regime_signals`).
  Every rule it scores is a registry line (spec 19 A2).
- **Nothing records agent spend.** No file under `log/`,
  `docs/experiments/` or `results/` holds tokens per run; the
  only figures are hand-written tables at the end of analyses
  (for example the day-trader analysis, "Cost of this analysis":
  693,206 subagent tokens).

Learning metrics this improves, if the holds are lifted: whether
a rule with a stop can be scored honestly at all (U2), whether
the paper path refuses a trade whose risk grew since the close
(U4), the number of distinct rule families the loop has evidence
on, with N kept honest (U3), and whether the project stays inside
ADR-0009's allowance (the ledger). No chunk changes a limit, a
paper rule, a candidate file or a threshold of the evidence bar.

## Design

### Decisions made upfront (do not ask)

1. **Every chunk is held.** The owner's word of 2026-12-09. The
   pending file writes one Held line in `plan/README.md` per
   question, each naming the chunks that question holds
   (`scripts/plan/order.mjs` holds the chunk ids a Held line
   names). The session that records an answer removes that
   question's line only, so each answer unholds only its own
   chunks. A chunk whose question is answered "no" is removed by
   that session, with its A-IDs, and the spec says why in an
   archive line.
2. **Daily bars only.** This spec works on daily bars in
   `engine/broker.py`, `engine/backtest.py`, the forward
   simulation and the paper run. It does not touch the intraday
   test of spec 29 (ADR-0047, Proposed), which has its own stop
   logic on 5-minute bars in its own folder (`engine/intraday/`,
   D?orb-fills). Nothing here changes spec 29, and spec 29's
   isolation contract (its A15) means it reads none of this.
3. **Paper and simulation only.** No real order is placed,
   cancelled or changed. The paper adapter stays locked to paper
   (`engine/alpaca_adapter.py`, ADR-0004, ADR-0013).
4. **Past data only for tuning.** Any scoring stays inside the
   tuning window (to 2024-12-02) plus forward days from
   2026-12-03 (ADR-0039, spec 19 A3). Tests use made-up bars.
5. **No chunk edits** `config/limits.yaml`,
   `config/paper_rules.yaml`, `config/candidates.yaml`,
   `config/costs.yaml`, `.github/workflows/` or
   `.claude/settings.json`, or pushes `paper-config`,
   `paper-ledger` or `daily-sim`. Limits are read, never written.
6. **Prove first** (as specs 24 to 29): each chunk writes its
   test, sees it fail, then builds.
7. **Attempts are counted as the registry counts them.** Building
   a mechanism adds no attempt. Every rule scored with it adds at
   least one registry line (ADR-0036, ADR-0039;
   `engine/trials.py`). The bar's N is the number of lines
   (`trials.counts` "n", used by `scripts/loop_decision.py:200`),
   not the number of distinct rules; a rule the generator scores
   is one `loop` line (`engine/generator.py:256`), and a rule it
   keeps gets a `forward` line too (`trials.from_forward`). Where
   a chunk causes attempts, it gives both numbers: distinct rules
   and lines.

### How a daily-bar simulator fills a stop (the design question of U2)

A daily bar gives four prices and no order between them. The
simulator knows the open came first and the close came last; it
does not know whether the low or the high came first. The rules
below read every unknown against the rule (the conservative
reading), so a stop never looks kinder in the simulation than it
could have been in the market. They read the same as spec 29's
D?orb-fills where both apply.

- **How a rule declares a stop (34.9).** A rule file may carry
  `stop_pct` and `target_pct` (each optional, a positive number,
  read by any strategy type). At the signal close the levels are
  fixed as prices: stop = close x (1 - `stop_pct` / 100), target =
  close x (1 + `target_pct` / 100), carried on the buy `Order` as
  `stop_price` and `target_price` (new optional fields). The same
  two numbers are used by the backtest, the forward simulation and
  the paper run, because all three know the signal close
  (D?stop-rule). Until 34.9 is built, a stop is given only by a
  test or a caller of `SimBroker`.
- **Exits are armed from the session after the entry fill.** The
  paper run sends once a day after the close, so it can send a
  resting exit only after the buy has filled: the exit is live
  from the next session on. The simulator does the same, so the
  two paths agree on when an exit can fill. An entry bar that
  would have hit its stop is not a stop fill in either path
  (D?stop-fill).
- **Gap through the stop.** A bar that opens at or below the stop
  fills the stop at the open, not at the stop. This covers an
  entry that filled at an open already below its own stop: the
  buy fills (one set of buy costs), and the stop fills at the next
  session's open if that open is still at or below it.
- **Stop inside the bar.** A bar whose low is at or below the stop
  (and whose open is above it) fills at the stop.
- **Target.** A bar whose high is at or above the target fills at
  the target. A bar that opens at or above the target fills at the
  target too, not at the better open (the gap gift is not taken);
  the open came first, so a low in that bar that reaches the stop
  does not change it.
- **Both in one bar.** A bar that reaches both the stop and the
  target, with an open between them, fills the stop. The stop is
  assumed first.
- **Costs.** A stop or target fill is a sell and pays the sell
  costs of the cost model of spec 14 (`docs/specs/sim-broker.md`):
  the fill price x (1 - (half spread + slippage) bps), plus the
  commission and any sell-side fee in force (33.3 adds the SEC
  and TAF fees configured by 33.2 to sells; a stop fill pays them
  like any sell). No new cost number is added (D?stop-cost). The
  doubled-cost run (`STRESS_MULTIPLIER`, ADR-0036 limb 6) doubles
  them as for any fill.
- **Order of a session.** `begin_session` sets the open as the
  fill price (`engine/backtest.py:5-8`); `broker.submit` then fills
  the orders decided at the last close; then the resting exits are
  checked against the bar; then `mark_close`. So a market sell at
  the open fills first and the exits apply to what is left: a sell
  of part of a holding leaves the exits on the rest, and a sell of
  the whole holding removes them.
- **After an exit fill.** The symbol stays out until the rule's
  own weight for it goes to zero on a later close and then comes
  back; only that is a new entry with new levels. Without this
  the paper run, which sizes against its positions, would buy
  back the next day while the backtest, which acts only on a
  change of weights, would not (D?stop-rule).
- **Order records.** `to_payload` leaves out `stop_price` and
  `target_price` when they are `None`, so a run with no stop
  writes the same order and refusal records as before.
- **Cost model version.** `COST_MODEL` goes up by one from the
  value it has when 34.1 lands (from 2 to 3 if 33.3 has landed,
  which 34.1 needs), because the price rules of `SimBroker` gain a
  fill kind (`docs/specs/sim-broker.md`, "Scaled costs and the
  cost model version": each change raises it by one). A run with
  no stop gives the same numbers as before, to the last digit;
  only its recorded `cost_model` moves. The tests that assert the
  value change with it: `tests/test_broker.py:245`,
  `tests/test_forward_sim.py:583`, `tests/test_run_backtest.py:140`,
  `tests/test_grid.py:306`, and any `cost_model` in a golden file
  under `tests/` that 33.3 leaves (33.3 names
  `tests/golden/moved.json`). Stored results under `results/` keep
  the version they were run with.
- **Where the three paths agree, and where they cannot.** The
  backtest and the forward simulation both fill through
  `SimBroker`, so they agree by construction. The paper path agrees
  on the levels (both from the signal close) and on when an exit is
  armed (the session after the entry fill). It cannot agree on the
  fill price: Alpaca fills a paper stop from live quotes
  (`docs/ACCOUNT-FACTS.md:46`), not from a daily bar. The gap report
  (`docs/specs/sim-gap.md`) prices a paper stop or target fill by
  the rules above, so that difference shows as a gap row with
  `exit: "stop"` or `exit: "target"`.
- **What is not known about Alpaca (34.3's probe).**
  `docs/ACCOUNT-FACTS.md:60` says fractional orders go as `day`
  orders, market orders in normal hours, "limit and stop also
  listed", and `engine/alpaca_adapter.py:12-14` sends every us_equity
  order as `day`. The paper run holds fractional quantities
  (dollar buys). Not checked by this plot, and decided by the
  probe that is 34.3's first step: (1) whether a stop sell and a
  limit sell are accepted on a fractional quantity, and with which
  time in force; (2) whether a `day` exit sent after the close
  waits for the next session or is refused, and so whether exits
  are sent again each run; (3) whether the stop and the target can
  be sent as one order that cancels the other (OCO) on that
  quantity. Without (3), two resting sells on one holding could
  sell it twice, and a paper account starts at $100,000 by
  default and an account of $2,000 or more can short
  (`docs/ACCOUNT-FACTS.md:48,57`), which `allow_short: false`
  forbids; so without OCO the chunk stops with
  a `[needs-user-call]` row and sends nothing.
- **The governor bites once a stop exists.** As soon as an order
  carries `stop_price`, ADR-0017's risk per trade (0.5% of equity
  to the planned exit) is checked; it refuses the order, it does
  not shrink it. On the $2,000 paper slice that is $10 of planned
  loss. What else bounds the size depends on the symbol
  (`config/limits.yaml`, ADR-0017, ADR-0029,
  `engine/governor.py:236-241`):
  - A stock outside `index_etf_symbols`: the 25% position cap is
    $500. A buy of $500 with a stop 2% below the price risks $10
    and passes; with a stop 3% below it is refused. The cap sets
    the size for a stop nearer than 2%.
  - SPY and QQQ (the symbols of `config/candidates.yaml`, in
    `index_etf_symbols`): the position cap is 100% and
    `max_order_pct` is 100, so a buy may be the whole $2,000. A
    full buy with a stop 2% below risks $40 and is refused; it
    passes only with a stop within 0.5% of the price. The 0.5%
    limit sets the size for any stop farther than 0.5%: $1,000 at
    1%, $500 at 2%.
  - Under ADR-0038's de-risk, either cap is multiplied by the
    de-risk factor.
  So a rule with a stop trades at its target weight only with a
  stop very close to the price, or with sizing from the stop
  distance (U1, 34.5).

### Engineering decisions (logged for the owner's review)

Each is a `(proposed)` decision, numbered at settle by the pending
file, and queued as a `[needs-user-call]` row in `plan/AUDIT.md`.
Each says its confidence (0 to 100).

- **D?stop-fill** · The fill rules above: exits armed from the
  session after the entry fill, gap through the stop fills at the
  open, a stop inside the bar at the stop, a target at the target
  even on a gap up, the stop first when one bar holds both.
  Reason: each unknown is read against the rule, the rules match
  spec 29's D?orb-fills, and arming after the entry fill is what
  the after-close paper run can do, so the simulator and paper
  agree on timing. Confidence 65. What would change it: a measured
  paper record (34.3's gap rows) showing stops fill better than
  this reading, or a paper run that sends during market hours
  (then exits could be armed on the entry bar in both).
- **D?stop-rule** · A rule declares a stop and a target as
  `stop_pct` and `target_pct`, fixed as prices at the signal
  close; after an exit fill the symbol stays out until the rule's
  weight for it goes to zero and comes back. Reason: the signal
  close is the one price all three paths know when they decide,
  and the re-entry rule makes the paper run (sizing against
  positions) and the backtest (acting on a change of weights)
  trade the same. Confidence 55. What would change it: a rule
  family that needs a stop from the fill price or a trailing stop
  (a later version, a new attempt).
- **D?stop-cost** · A stop or target fill pays the sell costs of
  today's cost model, with no extra stop slippage number.
  Reason: a stop slips more than an order at the open, but there
  is no measured figure, measured costs are the owner's
  (`plan/README.md`, "measured costs"; `docs/specs/sim-broker.md:10`),
  and the doubled-cost run already gates fragility (ADR-0036 limb
  6). The paper gap rows of 34.3 are the evidence a later number
  would rest on. Confidence 50.
- **D?stop-paper** · The paper run sends a rule's stop and target
  as one resting paper sell on the held quantity that cancels the
  other when one fills (OCO), governor checked, rather than
  checking the close and selling at the next open; sent again each
  run if Alpaca's exits expire each day. Reason: a close-checked
  exit would be a different rule from the one the simulator
  scores, and the gap report could not tell the two apart.
  Confidence 50. What would change it: 34.3's probe finding that
  Alpaca does not take such an order for the paper run's
  fractional quantities (then the chunk stops and asks).
- **D?fresh-price** · U4 is a second governor check at send time
  on a fresh price, keeping the stricter answer: an order is sent
  only if it passes at both the price it was sized on and the
  fresh price. The fresh price is the latest trade from Alpaca's
  market data (IEX on the free plan, `docs/ACCOUNT-FACTS.md`,
  "Market data, free plan"), taken if its time is in the signal
  session or later; an older one, or none, is "no fresh price".
  With no fresh price, an opening order is refused and a reducing
  sell is sent (fails closed, ADR-0013). The simulator has nothing
  fresher than the last close at send time, so it is unchanged.
  Reason: it can only tighten, so it stays inside ADR-0017 (the
  limit values and their meaning do not move) and ADR-0013 (the
  governor stays plain code that fails closed). No new ADR is
  needed. Confidence 70 on the reading of the ADRs, 50 on the
  price source; what would change it: the owner reading "measured
  to the trade's planned exit" as fixing the price, which would
  need an ADR. On its value: today the paper run sends after the
  close, so for a stock the fresh price is about the close the
  governor already uses; the check bites only on an after-hours
  move or crypto (not traded in paper yet, ADR-0044).
- **D?screen-scope** · The five screens run on closes only, as new
  strategy types in `engine/paper_rules.py`'s table, proposed by
  spec 19's generator under its cap of 3 a day, each on the
  leader's symbol only, as `regime_signals` does (SPY or QQQ, the
  symbols of `config/candidates.yaml`). So 5 distinct rules, 5
  `loop` registry lines when first scored, and one more `forward`
  line for each the generator keeps. Run on both SPY and QQQ it
  would be 10 rules and at least 10 lines; that is not the
  default. The cap of 3 a day, shared with the neighbours, means
  the five take at least two days. No new symbol: a wide stock
  list is the owner's scope question S3 of the analysis. Reason:
  it keeps the universe, the data path and the trial registry as
  they are, and keeps N as low as the item allows. Confidence 60.
- **D?screen-exit** · Each screen has its own entry and exit,
  written here and fixed in a dated entry before its first
  scoring; a screen holds 100% of the symbol while in and 0%
  while out; a new signal while in is ignored (the clock is not
  reset); sessions held count from the entry fill; every exit is a
  signal at a close and fills at the next open (no stop fill).
  RSI is the 14-day RSI of closes (Wilder's smoothing).
  - **20-day breakout.** In: the close is above the highest of the
    20 closes before it. Out: a close below the 20-day average, or
    20 sessions held.
  - **Flag.** In: the close 15 sessions back to the close 5
    sessions back rose at least 5% (the pole), the last 5 closes
    before the signal stayed within 3% of each other (the flag),
    and the signal close is above the highest of those 5. Out: a
    close below the lowest of those 5 closes, or 10 sessions held.
  - **Close back above the 20-day average.** In: the close is
    above the 20-day average and the close before was below it.
    Out: a close below the 20-day average on a later session than
    the entry, or 10 sessions held.
  - **RSI under 30.** In: RSI below 30. Out: RSI above 50, or 10
    sessions held.
  - **RSI bounce.** In: RSI at or above 30 and the RSI the session
    before below 30. Out: RSI above 50, or 10 sessions held.
  Reason: the pack gives no exit and no definition of "flag" or
  "RSI bounce" (analysis U3; the pack itself is not opened); each
  exit fits its entry (the two oversold screens exit on recovery,
  not on a close below the average they entered under), needs no
  stop fill and no new data, and one version per screen keeps the
  count at 5 rules. Confidence 35 (the definitions and exits are
  ours; that is why they are fixed before the run and counted).
- **D?spend-source** · The ledger reads token counts from the
  session's own record of its run (the Claude Code transcript of
  the session, which holds usage figures per message), through a
  script, and records numbers only. Its first step is a probe:
  read one transcript; if no usage figures are found, stop and
  write a `[needs-user-call]` row, and record nothing guessed. The
  probe also looks for the subagents' figures; where they are not
  in the session's record, `subagent_tokens` is `null`. A line is
  a floor, not a total: it is written before the commit, so it
  misses what the session spends after it, and any subagent
  record it cannot read. Reason: no other source of per-run tokens
  exists in the repo. Confidence 50 that the transcript carries
  usable figures in a stable form.
- **D?spend-where** · On a build or plot branch, a run writes one
  new file, `log/spend/<date>-<skill>-<short id>.json` (the short
  id from the session id), in the commit it already makes: a new
  file per run conflicts with nothing on `main`. The daily loop
  appends a line to `log/spend.jsonl` on `paper-config`, which one
  loop writes. A run that commits nothing (`pr-review`) writes no
  line in this spec. Reason: no new branch, no extra commit, no
  push the run does not already make, and no shared file on
  `main` (`plan/pending/README.md`: two branches never write the
  same file). Confidence 60.
- **D?spec34-lanes** · The order inside the spec lists the
  analysis' C2 order: U2 (34.1, 34.9, 34.2, 34.3), then U4 (34.4),
  then U1 (34.5); then U3 (34.6); then the ledger (34.7) and the
  scheduled pass (34.8). Question 2's favourite departs from C2's
  "queue it" for U4 (build it only when it would catch something;
  reason under question 2). Every chunk is held. Confidence 65.

### Workflow and skill lines that change (owner merges)

No workflow changes in any chunk. 34.7 adds one step to the
skills that commit (`.claude/skills/daily-loop/SKILL.md`,
`skills/next.md`, `skills/ship-a-chunk.md`, `skills/plot.md`):
run the ledger script before the commit. 34.8 adds a scheduled
pass: on the owner's PC the owner creates the scheduled task in
person; on GitHub Actions its workflow file is a separate pull
request the owner merges after the ADR, not part of 34.8
(decision 5).

### Owner steps (not chunks)

- Answer questions 1 to 6 below, in any order. Each answer
  removes only its own Held line; a "no" removes its chunks.
- If question 3 or question 6 is answered yes, the answer is the
  owner's decision and becomes an ADR (`CLAUDE.md`, "How
  decisions get recorded"): sizing at a stated share of the risk
  limit; a scheduled plan-audit pass, where it runs, how often and
  under what allowance. The ADR names where the pass runs. On
  GitHub Actions a scheduled pass is outside ADR-0032 (which
  supersedes ADR-0020 point 5 "for building only") and outside
  charter s2 ("no unattended AI"), so that ADR must also supersede
  ADR-0020 point 5 for audits. On the owner's PC it runs like
  `pr-review` (ADR-0033), inside a session.
- For 34.8: create the scheduled task on the machine the ADR
  names. No key is typed in chat or a file.
- Spec 25's question 15 is a separate question (see question 6).

### Later (not built by this spec)

- U5, the day-trade counter: low value (analysis section 3,
  FINRA row). Not in this spec's items.
- Stop exits for the screens, as further versions: after 34.9,
  each a new dated entry and a new attempt.
- A measured stop slippage number in `config/costs.yaml`: the
  owner's (measured costs, `plan/README.md`;
  `docs/specs/sim-broker.md:10`), from 34.3's gap rows.
- `/critique` on a schedule: the owner's dialog named it, and it
  is not chunked: it visits a live site (`skills/critique.md`),
  and there is none (loop-tightening analysis, "Gaps":
  "`/critique` never (it needs a live site, and there is none)").
- A second reviewer model on pull requests (spec 25 question 15
  option (c)): it belongs with the review of spec 10, not here.
- A ledger line for runs that commit nothing (`pr-review` on the
  PC) and for the unattended build job of ADR-0032.
- An alarm for a missed scheduled pass: 31.4's `watch` job reads
  the `daily-sim` branch and `log/decisions.jsonl` only. Adding the
  pass's record to it is an edit of `.github/workflows/heartbeat.yml`
  (owner merges), for a later plot once question 6 is answered.
- The harness skills (`/expand`, `/iterate`, `/oversight`) reading
  Loop 1's logs (loop-tightening "Gaps", first row): chunked by no
  spec. 31.7's weekly readback is the daily loop's own; no harness
  skill reads the logs. A later plot.
- Spec 31 (sibling): the loop learning log, failure alarms for
  scheduled runs (31.3, 31.4) and the reconcile caller (31.2).
  Spec 33 (sibling): fill-gap cause tags (33.1) and sell-side SEC
  and TAF fees (33.2, 33.3). Spec 30 (sibling): the fixes to spec
  21's paired test (30.1 to 30.4). None is chunked here.

## Contracts

- **Order.** `Order` gains `stop_price` and `target_price`, both
  optional, both `None` by default; `to_governor` passes
  `stop_price` when set; `to_payload` leaves out each one that is
  `None`. A target at or below the entry's `est_price`, or a stop
  at or above it, is refused by the broker before the governor. A
  sell carries neither.
- **Rule keys.** `stop_pct` and `target_pct` are optional keys of
  any rule (34.9), positive numbers; the levels are fixed at the
  signal close.
- **Resting exits.** One stop and one target at most per holding,
  armed from the session after the entry fill; a new buy of a held
  symbol with different levels replaces the holding's exits for
  the whole holding; a partial sell leaves them on the rest; a sell
  of the whole holding removes them. After an exit fill the symbol
  stays out until the rule's weight for it goes to zero and comes
  back. The ledger records an exit fill as a `fill` with
  `exit: "stop"` or `exit: "target"`.
- **No change without a stop.** A run whose orders carry no stop
  or target gives the same equity curve, fills and ledger records
  as before, to the last digit; only the recorded `cost_model`
  moves up by one.
- **Fresh price.** `engine.governor.check` takes an optional
  `fresh_price`; when given, the price-based checks run at both
  prices and every reason from either is returned. No other check
  changes.
- **Screens.** A screen type reads closes up to the signal bar
  only; its entry and exit are those of D?screen-exit, fixed in its
  dated entry before its first scoring; a screen rule is a registry
  line each time it is scored.
- **Spend record.** `{date, run, skill, chunk, model,
  input_tokens, output_tokens, cache_read_tokens, subagent_tokens,
  minutes, floor}` (`floor` is always true: see D?spend-source).
  One file per run under `log/spend/` on a build or plot branch;
  one line per run in `log/spend.jsonl` on `paper-config`. Numbers
  and names only: no prompt text, no file content, no path outside
  the repo, no key. Never rewritten.

## Acceptance

- **A1** A held position with a stop fills at the open when the
  bar opens at or below the stop, and at the stop when only the
  low reaches it, each paying the sell costs of the cost model;
  a test per case on made-up bars with the fill price worked by
  hand.
- **A2** A target fills at the target when the high reaches it
  and when the bar opens above it (also when that bar's low
  reaches the stop); a bar that reaches both stop and target with
  an open between them fills the stop; exits are armed from the
  session after the entry fill, not on the entry bar; a market
  sell at the open fills before the exits are checked, and a
  partial sell leaves the exits on the rest.
- **A3** A run with no stop or target gives the same curve, fills
  and ledger records as before the change (order and refusal
  records carry no `stop_price` or `target_price` key);
  `COST_MODEL` is the old value plus one, and every test that
  names the old value is updated; `docs/specs/sim-broker.md`
  states the rules of A1 and A2.
- **A4** The forward simulation scores a made-up rule with
  `stop_pct` with the same fills as a backtest of the same bars,
  and the gap report prices a paper stop or target fill by the
  rules of A1 and A2.
- **A5** A paper exit fill whose order record has no stop or
  target level is listed in the gap report's `left_out` with a
  reason, never priced at the open.
- **A6** The paper adapter sends a rule's stop and target as one
  resting paper exit on the held quantity that cancels the other
  when one fills, through the governor, never for a symbol not
  held, and again each run if the probe found that exits expire
  each day; a fake client proves the requests. If the probe finds
  that Alpaca does not take such an exit for the paper run's
  quantities, the chunk stops and a `[needs-user-call]` row says
  so, and nothing is sent.
- **A7** A fake paper stop fill gives one gap row with `exit:
  "stop"` and the sim price of A1; after it, the paper run does
  not buy the symbol back until the rule's weight has gone to
  zero and come back.
- **A8** `governor.check` with a `fresh_price` refuses an opening
  order that breaks a price-based limit at either price, allows it
  when both pass, and returns the reasons of both; without
  `fresh_price` every result is as before.
- **A9** The paper adapter takes the latest trade as the fresh
  price when it is dated in the signal session or later; with an
  older one or none, an opening order is refused with a clear
  reason and a reducing sell is sent; the simulator is unchanged.
- **A10** An order for a rule with a stop is sized from the stop
  distance: whole or fractional quantity from equity x the risk
  share given by the run over (entry - stop), cut to the position
  cap and to cash; the risk share has no default in code and is
  never above `risk_per_trade_pct` of `config/limits.yaml`
  (read, never written). Hand-worked, for a stock outside
  `index_etf_symbols` (25% cap): on $2,000 at 0.5%, a $20.00
  entry with a $19.50 stop gives 20 shares; with a $19.80 stop the
  $500 cap gives 25. For SPY (100% cap): a $600.00 entry with a
  $588.00 stop gives 0.833333 shares (about $500).
- **A11** Five screen types are in the strategy table, each
  reading closes up to the signal bar only; a look-ahead test
  (changing any later bar never changes a day's signal) passes
  for each.
- **A12** Each screen's entry and exit are those of D?screen-exit,
  fixed in its dated entry before its first scoring; a test per
  screen on made-up bars shows the entry day, that a new signal
  while in changes nothing, and the exit day.
- **A13** The generator can propose the five screen rules on the
  leader's symbol under its daily cap; each scored version is a
  registry line; no chunk writes `config/candidates.yaml` or
  `config/paper_rules.yaml`, and a screen rule reaches the rule in
  force only through the evidence bar.
- **A14** The ledger's probe reads one transcript and finds usage
  figures, or stops with a clear message and writes nothing
  guessed; each run writes its record with the fields of the
  contract, to a new file under `log/spend/` on a build or plot
  branch and as a line of `log/spend.jsonl` in the daily loop.
- **A15** A test shows a spend record holds numbers and names
  only: a transcript with a planted key, a planted path and prompt
  text gives a record with none of them.
- **A16** The scheduled `/iterate audit` pass runs as the ADR that
  records question 6's answer says (where, how often), and writes
  its findings where the skill says (`plan/AUDIT.md`), keeping
  every `[needs-user-call]` row (`skills/iterate.md` "Durable rows
  survive the rewrite").
- **A17** Each scheduled pass writes its own spend record, and a
  monthly figure (sum of the records) is shown beside ADR-0009's
  allowance in words, without claiming a share of the allowance
  the ledger cannot see.
- **A18** A rule file may carry `stop_pct` and `target_pct`; the
  backtest fixes the levels at the signal close and sends them on
  the buy; after an exit fill it does not buy the symbol back until
  the rule's weight has gone to zero and come back; a rule file
  with either key not a positive number is refused.

## Open questions

Each is the owner's. Rule 11 of `docs/interview/RULES.md` gives a
favourite on an engineering question; rule 12 gives none on the
owner's money, risk, limits, scope or values. Each question says
which applies. The rows in `plan/AUDIT.md` carry the same wording.

1. **Question 1 (rule 11, engineering): should stop and target
   fills be built into the daily simulator and the paper path?**
   This is the analysis' C2 for U2. No planned rule carries a
   stop today; without U2 no rule with a stop can be scored at all.
   - (a) Build the simulator part now (34.1, 34.9, 34.2); build
     the paper part (34.3) when a rule with a stop is first
     proposed.
   - (b) Build all four now.
   - (c) Build none until a rule with a stop is proposed.
   - Not sure yet.
   - Favourite: (a). Reason: the simulator part (the fills, a rule
     key that declares a stop, and the forward simulation) is what
     lets a stop exit or stop sizing be scored at all (U1, later
     screen versions), and the paper part has no user until a rule
     with a stop could be in force, which the evidence bar puts at
     60 forward sessions after its first scoring at the earliest.
     Confidence 55. What would change it: a stop rule proposed now
     (then (b)), or the owner closing the door on stops (then (c)).
   - Holds 34.1, 34.9, 34.2, 34.3. Under (a), the session that
     records the answer writes a new Held line for 34.3 alone
     ("until a rule with a stop is first proposed").
2. **Question 2 (rule 11, engineering): should the paper path
   re-check an order's risk on a fresh price before it sends?**
   This is C2 for U4. It is inside ADR-0017 and ADR-0013
   (D?fresh-price); no new ADR.
   - (a) Build it now (34.4).
   - (b) Build it when the paper run sends during market hours,
     crypto is traded in paper, or a rule with a stop is in force.
   - (c) Do not build it.
   - Not sure yet.
   - Favourite: (b). Reason: the paper run sends after the close,
     so a stock's fresh price is about the close the governor
     already uses (spec 26 A57); the check would catch almost
     nothing today. This departs from the analysis' C2, which
     queues U4 second. Confidence 55. What would change it: a move
     of the paper run's time, crypto in paper (ADR-0044's end
     state), or a stop rule.
   - Holds 34.4.
3. **Question 3 (rule 12, risk): should a rule with a stop be
   sized from the stop distance, and at what share of the risk
   limit?** This is C2 for U1. No favourite: it sets how much of
   the owner's money each trade risks. The options run from least
   to most risk.
   - The evidence: on the $2,000 slice the 0.5% limit is $10 of
     planned loss a trade, and the governor refuses a stop order
     over it rather than shrinking it. For a stock outside the ETF
     list the 25% cap is $500 and sets the size for a stop nearer
     than 2%. For SPY and QQQ (the symbols the loop trades; exempt
     under ADR-0017 and ADR-0029, cap 100%, `max_order_pct` 100)
     the 0.5% limit sets the size for any stop farther than 0.5%:
     a full $2,000 buy with a stop 2% below risks $40 and is
     refused. The analysis' C2 calls U1 useless without a rule that
     carries a stop; spec 29 found the same cap effect for single
     stocks intraday (D?orb-sizing).
   - (a) No: rules keep target weights, and the governor refuses a
     stop order whose risk is over the limit. What it changes:
     34.5 is removed. What it costs and risks: no new risk; a stop
     rule on SPY or QQQ at full weight trades only if its stop is
     within 0.5% of the price, so most stop rules are refused
     every time and cannot be judged on paper.
   - (b) Yes, at 0.25% of equity ($5 a trade on $2,000). What it
     changes: 34.5 is built at that share, after an ADR. What it
     costs and risks: at most $5 of planned loss a trade (more on
     a gap through the stop); a SPY buy with a 2% stop is $250, so
     the rule holds a quarter or less of what a full-weight rule
     holds and its return is scaled down beside SPY.
   - (c) Yes, at the full 0.5% limit ($10 a trade on $2,000). What
     it changes: 34.5 is built at that share, after an ADR. What it
     costs and risks: at most $10 of planned loss a trade (more on
     a gap); a SPY buy with a 2% stop is $500, a stock buy with a
     2% stop is $500 (the cap and the limit meet there); every
     stop trade sits at the limit, so any trade the governor
     prices a little higher is refused.
   - Not sure yet.
   - Holds 34.5 (which also needs 34.1 and 34.9).
4. **Question 4 (rule 11 on timing): should the five daily
   screens be tried as candidate rules, and when?** This is C3 for
   U3. Trying them adds 5 rules to the attempt count and at least
   5 lines to the registry's N (one `loop` line each, one more for
   each the generator keeps; 10 rules and at least 10 lines if run
   on both SPY and QQQ, which D?screen-scope does not do). A higher
   N raises the bar every later rule must clear (ADR-0036 limb 4).
   Which screens and exits are tried is Claude's under ADR-0036
   (proposed, scored, counted; never in force except past the
   bar); the timing is asked here because the owner held it.
   - (a) After spec 21's 21.4 has reported (21.4 waits for spec
     30's 30.1 to 30.4).
   - (b) Now.
   - (c) After the owner has answered spec 25's Q-bar, so a new
     rule is judged under the bar that will stand.
   - (d) Do not try them.
   - Not sure yet.
   - Favourite: (a). Reason: the analysis' favourite (confidence
     60) is "not until the paired challenger test in spec 21 is
     built, so a new rule is judged against the rule in force".
     Our reading: spec 21 only measures, so a challenger is still
     judged by ADR-0036 as it stands; waiting buys the paired
     numbers beside the screens' scores, not a different judgement.
     Confidence 50. What would change it: an answer to Q-bar that
     replaces limb 4 (then (c) costs nothing more), or a rule in
     force that already passes the bar.
   - Holds 34.6. 34.6 `needs 21.4`; under (b) or (c) the session
     that records the answer takes `21.4` out of 34.6's `needs`
     (under (c) a Held line for Q-bar takes its place).
5. **Question 5 (rule 11, engineering): should each agent run
   record what it spent in a ledger?** Recording only; it spends
   nearly nothing and changes no schedule.
   - (a) Yes, with a probe first (34.7).
   - (b) Not now.
   - Not sure yet.
   - Favourite: (a). Reason: ADR-0009 sets a budget ("about half
     of the owner's weekly Claude usage allowance") and names
     "usage running over the allowance" as what would change it;
     without a ledger nobody can see that. Confidence 65. What
     would change it: the probe finding no usage figures in a
     session's record. The ledger records tokens, as a floor; it
     cannot read the allowance itself (the owner sees that in
     their Claude account).
   - Holds 34.7.
6. **Question 6 (rule 12, the owner's AI allowance, charter s3):
   should the plan-audit pass `/iterate audit` run on a schedule,
   and if so where, how often, and under what allowance?** No
   favourite: it spends the owner's allowance. The options run
   from least to most spend.
   - The evidence: `/iterate audit` reads the plan and the repo
     and rewrites `plan/AUDIT.md`; it has run 0 times
     (loop-tightening analysis, "Gaps"). Its cost in tokens is not
     known: no pass has been run or measured, and no figure on
     record is for this pass. The first pass with the ledger (34.7)
     would measure it. ADR-0009 sets the whole project at about
     half of the weekly allowance.
   - (a) No schedule; run by hand when wanted. What it changes:
     34.8 is removed. Cost: none beyond a hand run.
   - (b) Monthly, on the owner's PC, inside a session like
     `pr-review` (ADR-0033). What it changes: 34.8 is built; the
     pass runs only when the PC is on; an ADR records it. Cost: one
     pass a month, size unknown until measured.
   - (c) Weekly, on the owner's PC. Same as (b), four times the
     passes.
   - (d) On GitHub Actions, unattended, at a cadence the owner
     names. What it changes: 34.8 is built and a workflow is added
     in a separate pull request the owner merges; it needs an ADR
     that supersedes ADR-0020 point 5 for audits (ADR-0032 covers
     building only; charter s2 says "no unattended AI"). Cost: as
     (b) or (c) for the cadence chosen, and it runs whether or not
     anyone reads the result.
   - Not sure yet.
   - Related and separate: spec 25's question 15 asks how much of
     the allowance goes to independent checks of the code; its (b)
     is a monthly sliced code audit with planted defects, a
     different and heavier pass. That question is not reworded
     here and holds no chunk of this spec. An answer to one does
     not answer the other.
   - Holds 34.8 (which also needs 34.7, so the pass's spend is
     recorded from its first run).

Engineering, for review (no answer needed to build once a hold is
lifted): every `D?` decision above, in particular D?stop-fill,
D?stop-rule, D?stop-cost and D?screen-exit.

## Conflicts and ordering

- **Spec 24.** 24.19 changes `SimBroker.submit`'s checks at the
  fill (`engine/broker.py:391-469`); 34.1 edits the same function,
  so 34.1 needs 24.19. 24.9 changes how the adapter looks up a
  failed send; 34.3 adds orders to the same path, so it needs
  24.9. 24.3 makes a rules file with a key its strategy does not
  read an error; 34.9 adds `stop_pct` and `target_pct` and 34.6
  adds types with new keys, so both need 24.3. 24.8 (held on
  ADR-0046) changes the governor's account state in paper; 34.4
  does not touch the state and rebases if 24.8 lands first.
- **Spec 25.** 25.3 and 25.11 set the paper run's sizing; 34.5
  sizes stop rules in the same path, so it needs 25.11 (held on
  spec 25's question 6). Spec 25's question 15 is a separate
  question from this spec's question 6 and holds nothing here.
- **Spec 26.** 26.25 pins that the governor is handed the last
  close (A57) and writes it into `docs/specs/governor.md`; 34.4
  adds a second price beside it without changing that pin, so it
  needs 26.25. 26.7 changes how the gap report prices a fill; 34.2
  adds a fill kind to the same function, so it needs 26.7. 26.24
  edits `engine/governor.py` lines 34.4 does not touch; whichever
  lands second rebases.
- **Spec 27.** 27.2 and 27.3 change the generator's scoring and
  refusals; 34.6 adds proposals beside them. No logical order; the
  second to land rebases.
- **Spec 21 and spec 30.** 34.6 needs 21.4, which (after spec 30
  settles) needs 30.2 to 30.4, and 30.2 needs 30.1; so 34.6 waits
  for all of spec 30.
- **Spec 33 (sibling).** 33.3 raises `COST_MODEL` and edits the
  sell branch of `SimBroker.submit`; 34.1 edits the same branch
  and raises `COST_MODEL` again, so 34.1 needs 33.3. 33.1 adds
  cause tags in `engine/sim_gap.py` and `tests/test_sim_gap.py`;
  34.2 adds a fill kind there, so 34.2 needs 33.1. A stop fill
  pays the sell fees of 33.3 like any sell. If the five plots do
  not settle together, this plot settles after spec 33's and spec
  30's.
- **Spec 31 (sibling), the daily-loop skill.** 34.7 adds a step
  before the commit in `.claude/skills/daily-loop/SKILL.md`, whose
  step 7 is also edited by 31.5 (adds `log/scorecard.jsonl` to the
  commit) and 31.6, and which 31.1, 31.2, 31.7, 33.1 and 33.3 also
  edit, each with pins in `tests/test_daily_loop_skill.py`. 34.7's
  step goes before step 7's commit and adds `log/spend.jsonl` to
  its list; each touches its own lines; the second to land rebases
  and keeps the other's pins.
- **Spec 31 (sibling), alarms.** 31.4's `watch` job checks the
  `daily-sim` branch and `log/decisions.jsonl` only. 34.8 adds no
  alarm: a missed pass is not watched in this spec (see "Later").
- **Spec 29.** No shared file. Spec 29's fills (D?orb-fills) and
  this spec's D?stop-fill read the same way on purpose, except that
  this spec arms exits from the session after the entry fill (the
  after-close paper run cannot do otherwise).
- **Spec 19.** 34.6 uses the generator as 19.2 did for `regime`;
  it does not change the cap of 3 a day (spec 19 A4).
- This plot's pending file is
  `plan/pending/plot-s34-held-stops-screens-spend.md`. It inserts
  its roadmap row at the same anchor as the other plots of
  2026-12-09; its name sorts after theirs, so row 34 lands last.
- `needs` lists only chunks the plan holds. Questions are on the
  Held lane, not in `needs`.

## Fit with the rest of the plan

What each chunk rests on:

| Chunk | ADRs | Specs and chunks |
|---|---|---|
| 34.1 | ADR-0013, ADR-0017, ADR-0036 limb 6 | spec 14 (cost model, `COST_MODEL`), 24.19, 33.3 |
| 34.9 | ADR-0017, ADR-0036 | 24.3, 34.1 |
| 34.2 | ADR-0030 (daily simulation) | spec 14 (gap report, 14.1), 26.7, 33.1, 34.1, 34.9 |
| 34.3 | ADR-0004, ADR-0013, ADR-0024 | 24.9, 34.2 |
| 34.4 | ADR-0013, ADR-0017, ADR-0044 | 26.25 (A57) |
| 34.5 | ADR-0017, ADR-0024, ADR-0029, ADR-0046 (Proposed: until accepted, 34.5 sizes on whatever equity 24.6 and 25.11 leave) | 25.3, 25.11, 34.1, 34.9 |
| 34.6 | ADR-0001, ADR-0036, ADR-0039 | spec 19 (19.2's pattern, A2, A4), 21.4, 24.3 |
| 34.7 | ADR-0009 | none |
| 34.8 | ADR-0009, ADR-0033 (on the PC), ADR-0020 and ADR-0032 (on GitHub Actions, only with a new ADR) | 34.7 |

Overlaps found, and how each was resolved:

- **Spec 26 A57 (the governor's price).** U4 would change the
  price the governor is handed. Resolved by adding a second price
  beside it, leaving A57's pin true, and needing 26.25.
- **Spec 29 (D?orb-fills).** The same stop questions on 5-minute
  bars. Resolved by using the same readings here, in a different
  code path, and touching nothing of spec 29.
- **Spec 25 question 15.** A different audit (the sliced code
  audit). Resolved by asking about the plan-audit pass as this
  spec's own question 6 and stating the relation there; spec 25
  is not edited.
- **Spec 24.19, 26.7, 33.1, 33.3.** Same functions as 34.1 and
  34.2. Resolved by `needs`.
- **Spec 25.11 (paper sizing, held).** Same path as 34.5.
  Resolved by `needs`, so 34.5 waits on spec 25's question 6 too.
- **Spec 31 and spec 33 (siblings).** Failure alarms, the learning
  log and the reconcile caller are spec 31's; fees and cause tags
  are spec 33's. Named under "Later" and in "Conflicts".

What each item would cost if its hold is lifted:

| Item | Attempts | Allowance | New law |
|---|---|---|---|
| U2 (34.1, 34.9, 34.2, 34.3) | None to build. Each rule with a stop scored later: 1 rule, at least 1 registry line | Four M chunks | None (D?stop-fill is engineering; confidence 65 that no ADR is needed, as costs in `docs/specs/sim-broker.md` are engineering estimates) |
| U4 (34.4) | None | One S chunk; one price request per paper order | None: inside ADR-0017 and ADR-0013 (confidence 70) |
| U1 (34.5) | Each rule version sized this way and scored: 1 rule, at least 1 line | One S chunk | The owner's answer to question 3 becomes an ADR |
| U3 (34.6) | 5 rules and at least 5 registry lines (10 and 10 on both symbols), raising N for every later rule | One L chunk; afterwards the generator scores the five inside its cap of 3 a day | None: ADR-0036 governs |
| Ledger (34.7) | None | One M chunk; a few seconds a run | None |
| Scheduled pass (34.8) | None | One S chunk; then each pass, whose size is not known until the ledger measures the first | The owner's answer to question 6 becomes an ADR. On GitHub Actions it is outside ADR-0032 and charter s2: that ADR must also supersede ADR-0020 point 5 for audits. On the owner's PC it runs like `pr-review` (ADR-0033) |

What would have to change elsewhere if this spec is built:
`docs/specs/sim-broker.md` ("Not covered" loses "limit/stop
orders"; the cost model version), the tests that assert the old
`COST_MODEL` (34.1), `docs/specs/sim-gap.md` (a stop fill's price),
`docs/specs/governor.md` (the fresh price),
`docs/specs/alpaca-adapter.md` (resting exits), the strategy table
and the rule keys in `docs/specs/strategies.md`, and four skill
files (34.7). No workflow, limit, rule or candidate file.

## Item to chunk

| Item | Source | Chunk |
|---|---|---|
| U2 stop and take-profit fills | day-trader analysis s3, C2 | 34.1 (simulator), 34.9 (a rule declares a stop), 34.2 (forward simulation and gap report), 34.3 (paper) |
| U4 fresh-price risk re-check | same | 34.4 |
| U1 sizing from the stop distance | same | 34.5 |
| U3 five daily screens with our exits | same, C3 | 34.6 |
| Agent cost ledger | loop-tightening "Gaps", row "Agent cost"; ADR-0009 | 34.7 |
| The plan audit on a schedule | loop-tightening "Gaps", row "The built detectors" (`/iterate audit` 0 passes); the owner's dialog, "schedule audit ... passes" | 34.8 |
| `/critique` on a schedule | loop-tightening "Gaps", row "The built detectors"; the owner's dialog | Not chunked: there is no live site to visit |
| The sliced code audit on a schedule | loop-tightening "Gaps", row "The audit" | Not chunked here: spec 25's question 15 (b), the owner's, separate |
| Harness skills reading Loop 1's logs (`/expand`, `/iterate`, `/oversight`) | loop-tightening "Gaps", first row | Not chunked by any spec: a later plot (31.7's readback is the daily loop's own; no harness skill reads the logs) |
| `/expand` never run | loop-tightening "Gaps", row "The built detectors" | Not chunked by any spec |
| U5 day-trade counter | day-trader analysis s3 | Not chunked: low value, not in this spec's items |

## Chunks
Measure: 18 open · 0 closed · next A19

Every chunk is held (the owner, 2026-12-09). The Held lane in
`plan/README.md` has one line per question, each naming the
chunks it holds; each chunk names its question. The `needs`
fields name chunks only.

- [ ] **34.1** The simulated broker fills a holding's stop and target on daily bars, reading every unknown against the rule · M · closes A1, A2, A3 · needs 24.19, 33.3
  - Held on question 1.
  - `engine/broker.py` (`Order` fields, `to_payload` leaving out
    `None` levels, resting exits, the check after the submits and
    before `mark_close`, `COST_MODEL` up by one),
    `engine/backtest.py` (the check called in each session),
    `tests/test_broker.py`, `tests/test_backtest.py`, and the tests
    that assert the old `COST_MODEL` (`tests/test_forward_sim.py`,
    `tests/test_run_backtest.py`, `tests/test_grid.py`, and any
    golden file under `tests/` naming it), `docs/specs/sim-broker.md`;
    D?stop-fill, D?stop-cost.
  - The stop and target are given by the test or a caller; no rule
    declares one until 34.9.
  - Fails first: a bar opening below the stop must fill at the
    open (there is no stop today, so the holding is never sold).
  - Then one test each: stop inside the bar, target, gap above
    the target (with a low under the stop), both in one bar, no
    exit on the entry bar, a market sell at the open before the
    exits, a partial sell, and the unchanged run with no stop (byte
    for byte on the ledger, no new keys in order records).
  - No attempt: no rule with a stop is scored.
- [ ] **34.2** The forward simulation scores a rule with a stop, and the gap report prices a paper stop fill by the same rules · M · closes A4, A5 · needs 34.1, 34.9, 26.7, 33.1
  - Held on question 1.
  - `scripts/forward_sim.py` (passes a rule's `stop_pct` and
    `target_pct` through; the exit fields of the ledger record are
    the only new format), `engine/sim_gap.py`,
    `tests/test_forward_sim.py`, `tests/test_sim_gap.py`,
    `docs/specs/sim-gap.md`. Gap rows use 33.1's cause tags.
  - Fails first: a made-up paper stop fill is priced at the open
    today; the test wants the stop rule's price.
  - Tests do not need `exchange_calendars`.
- [ ] **34.3** The paper run sends a rule's stop and target as one resting paper exit, governor checked · M · closes A6, A7 · needs 34.2, 24.9
  - Held on question 1 (option (a) builds this only when a rule
    with a stop is first proposed).
  - First step, a probe, written into `docs/ACCOUNT-FACTS.md` with
    sources: starting from `docs/ACCOUNT-FACTS.md:46-48,57,60` and
    Alpaca's order documentation, settle (1) whether stop and limit
    sells are taken on a fractional quantity and with which time
    in force, (2) whether a `day` exit sent after the close waits
    for the next session, so whether exits are sent again each run,
    (3) whether the pair can go as one order that cancels the other
    (OCO). If (1) or (3) is no, stop and write a
    `[needs-user-call]` row (D?stop-paper); nothing is sent. Not
    checked by this plot.
  - `engine/alpaca_adapter.py`, `scripts/daily_paper_run.py` (the
    exits, and no buy-back after an exit fill until the weight
    resets), `tests/test_alpaca_adapter.py`,
    `tests/test_daily_paper_run.py`, `docs/specs/alpaca-adapter.md`.
    Paper only; a fake client; no real order.
  - Fails first: the adapter refuses a stop order today
    ("market orders only").
- [ ] **34.4** The paper adapter re-checks an order on a fresh price and sends it only if both prices pass · S · closes A8, A9 · needs 26.25
  - Held on question 2. Inside ADR-0017 and ADR-0013
    (D?fresh-price); no ADR.
  - `engine/governor.py` (`fresh_price`), `engine/alpaca_adapter.py`
    (latest trade, dated in the signal session or later),
    `tests/test_governor.py`, `tests/test_alpaca_adapter.py`,
    `docs/specs/governor.md`. `config/limits.yaml` read, never
    written.
  - Fails first: a buy of a stock outside the ETF list that passes
    at the close and breaks the position cap at a fresh price 10%
    higher is sent today.
  - Leaves 26.25's A57 pin as it is.
- [ ] **34.5** An order for a rule with a stop is sized from the stop distance, at the share the owner chose · S · closes A10 · needs 34.1, 34.9, 25.11
  - Held on question 3 (rule 12; no favourite). The answer is an
    ADR first.
  - `engine/strategies.py` (`weights_to_orders` takes a stop),
    `scripts/daily_paper_run.py`, `tests/test_strategies.py`,
    `docs/specs/strategies.md`. The share is an argument with no
    default in code, never above the limit file's value.
  - Fails first: the A10 cases ($20.00 entry, $19.50 stop, 20
    shares; $19.80 stop, 25 shares at the $500 cap; SPY $600.00
    entry, $588.00 stop, 0.833333 shares).
  - Each rule version sized this way and scored is 1 rule and at
    least 1 registry line.
- [ ] **34.6** Five daily screens are strategy types with fixed exits, and the generator can propose them · L · closes A11, A12, A13 · needs 21.4, 24.3
  - Held on question 4. Under (b) or (c) the session recording the
    answer takes `21.4` out of `needs`.
  - `engine/strategies.py`, `engine/paper_rules.py` (five types,
    as "How a type is added" in `docs/specs/strategies.md` says),
    `engine/generator.py` (on the leader's symbol only, as
    `regime_signals`), `tests/test_strategies.py`,
    `tests/test_strategy_table.py`, `tests/test_generator.py`;
    one new dated entry in `docs/experiments/` fixing the five
    rules, their entries and exits (D?screen-exit) before the first
    scoring; D?screen-scope.
  - Fails first: the look-ahead test for the 20-day breakout (the
    type does not exist).
  - The builder does not edit `config/candidates.yaml` or
    `config/paper_rules.yaml`; the generator proposes the rules
    on `paper-config` as spec 19 says, and the daily loop pushes
    them. A screen rule replaces the rule in force only past the
    ADR-0036 bar.
  - Causes 5 rules and at least 5 registry lines when first scored
    (one more line for each kept), and the entry says so.
- [ ] **34.7** Each agent run that commits records what it spent, numbers only, as a floor · M · closes A14, A15 · needs —
  - Held on question 5.
  - New `scripts/spend_log.py`, `tests/test_spend_log.py`; one step
    in `.claude/skills/daily-loop/SKILL.md` (before step 7's
    commit; the daily loop appends to `log/spend.jsonl` on
    `paper-config` and adds it to the commit list), `skills/next.md`,
    `skills/ship-a-chunk.md`, `skills/plot.md` (each writes a new
    `log/spend/<date>-<skill>-<short id>.json` in the commit it
    makes); the pins in `tests/test_daily_loop_skill.py`;
    D?spend-source, D?spend-where. The builder pushes nothing to
    `paper-config`.
  - First step: the probe (one transcript, usage figures found or
    stop; subagent figures found or `null`).
  - Fails first: a made-up transcript with a planted key, path and
    prompt text gives a record with none of them.
- [ ] **34.8** A scheduled `/iterate audit` pass runs as the owner's answer to question 6 says, and records its spend · S · closes A16, A17 · needs 34.7
  - Held on question 6 (rule 12; no favourite). The answer is an
    ADR first, naming where the pass runs and how often; under (a)
    this chunk is removed.
  - The pass is `/iterate audit` (the plan audit, `skills/iterate.md`),
    not spec 25's sliced code audit. The scheduled task is set up
    by the owner in person (on the PC), or, on GitHub Actions, by a
    workflow in a separate pull request the owner merges. This
    chunk writes the task's prompt into `docs/` and a check that
    the pass kept every `[needs-user-call]` row
    (`tests/test_audit_rows_kept.py`, new).
  - Fails first: a made-up `plan/AUDIT.md` rewrite that drops one
    `[needs-user-call]` row passes today.
- [ ] **34.9** A rule declares a stop and a target, and the backtest carries them to its orders · M · closes A18 · needs 34.1, 24.3
  - Held on question 1.
  - `engine/paper_rules.py` (`stop_pct`, `target_pct` as common
    keys, positive numbers), `engine/strategies.py`
    (`weights_to_orders` sets `stop_price` and `target_price` on a
    buy from the signal close), `engine/backtest.py` (no buy-back
    after an exit fill until the rule's weight has gone to zero and
    come back), `tests/test_paper_rules.py`,
    `tests/test_strategies.py`, `tests/test_backtest.py`,
    `docs/specs/strategies.md`; D?stop-rule.
  - Fails first: a rule file with `stop_pct` is refused today as an
    unknown key.
  - No attempt: no rule with a stop is scored.
