# 33 — Each paper gap says what kind it is, the simulator charges the sell-side fees, and the tuning-window grids wait on two answers about cash and start

> Three small items from `plan/CANDIDATES.md`, all rated low and
> plotted on the owner's word. A paper-fill row of the gap report
> gets a cause tag. A sell of a stock or ETF in the simulator pays
> the regulators' pass-through fees, read from their sources and
> kept as config. The tuning-window grids' cash basis and start are
> held on two owner questions, because a rerun counts in the trial
> registry. Nothing here moves a limit, a rule or a threshold.

## Why

The owner chose these three on 2026-12-09 knowing they are low
value. "Low-value four" was the label of the dialog option the
owner selected that day. It had four items: a mutation run on
modules never mutated (plotted as spec 32's 32.6 and 32.7),
fill-gap cause tags, the sell-side SEC and TAF fees, and the
cash-rate grid change. The last three are this spec. Each is
worth the following, in the candidates' own numbers.

**1. Paper sizing, score 3.5** (`plan/CANDIDATES.md`, "Paper
sizing"; the candidate says it "waits until paper fills exist",
and D?gap-cause-now overrides that, for the reason given there).
A dollar-notional paper buy fills a share count the
simulator does not predict, and Alpaca paper fills about 10% of
orders in part (`docs/ACCOUNT-FACTS.md`, "How paper fills work").
`scripts/sim_gap.py` reports the price gap of each fill and gives
no cause (`docs/specs/sim-gap.md`: quantity is "not covered").
There are 0 paper fills today. ADR-0037 asks for at least 30
before stage 3 can pass, "so the gap between simulator and paper
can be measured". Worth: when the fills come, a reader can tell
a gap that is by design (a dollar order) from one that is not,
without opening the ledger. It moves no number.

**2. Costs left out, score 4.5** (`plan/CANDIDATES.md`, "Costs the
simulator still leaves out"; this spec takes only its first half,
the sell-side SEC and TAF fees). The candidate's estimate: about
0.3 bps a sell, about 5 to 7 bps a year at the turnover of the
rule in force, so no verdict flips. I did not check those
figures; chunk 33.3 bounds them from stored fields. Worth: the
cost model stops leaving out a fee the broker passes through, and
the term is ready for a rule that trades more (spec 22's turnover
rows, spec 29's intraday replay). Today it is a few basis points.

**3. Cash at the risk-free rate and a start like the benchmark's,
score 6.5** (`plan/CANDIDATES.md`, "Main-window grids credit
cash"). The candidate asks for 1 to 2 chunks in `engine/grid.py`
and `engine/backtest.py`. **Most of it is built.** Chunk 18.11
(closed 2026-12-06) added the grid key `cash_rate` and the rule
that bars before `window.start` are read but not scored
(`docs/specs/grid.md`, "Cash at the risk-free rate and warmup").
Three check-in specs already use the key
(`docs/checkins/2026-12-06a-grid.yaml`, `2026-12-06b-grid.yaml`,
`2026-12-08b-grid.yaml`). What is left is the tuning-window grids
of the registered rules, which still run with cash at zero and
start in cash. Two facts shape what can be done:

- The size of each half is known only in part. Cash: on the
  tuning window the rule in force goes from 2.212 to 2.370 total
  return, about 14.0% to 14.6% a year, and is still 0.087 short
  of SPY, so its verdict does not flip
  (`docs/experiments/analysis-loop-tightening-2026-12-08.md`,
  suggestion 2; ADR-0043 evidence). On the long history it flipped
  SPY weekly 26 from fail to pass, 9.5% to 10.7% a year against
  9.6% (`docs/experiments/0021-long-history-rerun-us-market.md`).
  Start: on the long history, warmup alone left the rule at 9.5% a
  year and moved the market stand-in from 9.7% to 9.6%, a change of
  0.1 points in the gap, while cash alone took the rule from 9.5% to
  10.7%, so "cash interest decides the result" (same file). The
  tuning window has not been measured for the start. The candidate says the
  verifier "could not confirm the size of the effect".
- **The ETF files have no bars before the window.**
  `data/verified/spy_daily.csv`, `qqq_daily.csv`, `iwm_daily.csv`
  and `ief_daily.csv` each start on 2016-01-04, the same day as
  `window.start`. The grid's warmup rule has nothing to read, so a
  26-week rule sits in cash for its first half year while SPY is
  invested. To start invested the repo needs bars it does not
  hold, or a later window start, or a label. That choice is about
  what stage 1 scores (`CHARTER.md` s5: "all available history"),
  so it is the owner's (Q2 below).
- **A rerun is not free.** `results/grid-NNNN.json` files feed the
  trial registry, and N, the count the Deflated Sharpe of ADR-0036
  limb 4 uses, "is every line" (`engine/trials.py`, `identity` and
  `counts`; `scripts/loop_decision.py:239`; 153 from the stored
  files alone when 18.1 was built, `plan/AUDIT.md`). A tuning-window
  grid rerun saved as a numbered grid file adds its combinations to
  N. The repo has treated reruns both ways: experiment 0021 raised
  the attempt count by 1 (154 to 155); the 2026-12-08 analysis kept
  its reruns as views, and specs 22 and 23 default to not counting
  theirs. No accepted ADR says which
  (ADR-0011 says "every asset-and-strategy pair tried"; ADR-0030
  keeps the count as information; ADR-0036 uses N). The owner's
  question 4 in `analysis-loop-tightening-2026-12-08.md` ("do
  cash-rate reruns count as attempts?") was never asked. It is Q1
  below, and chunks 33.4 and 33.5 are held on it.

So item 3 becomes two held chunks, not a code change. Item 3 also
overlaps spec 23 (idle cash in BIL, held on ADR-0043, which is
Proposed); see "Fit with the rest of the plan".

Learning metric this improves: how much of the gap between the
simulator and paper is explained (33.1), and how far the cost
model sits from what a real sell costs (33.2, 33.3). Item 3
improves how far a tuning-window verdict sits from the basis SPY
is judged on (33.4, 33.5).

## Design

### Decisions made upfront (do not ask)

1. **Tags describe; they do not change a number.** 33.1 adds
   fields to the gap report. `gap_usd`, `gap_bps`, the total and
   the left-out list are what they were for the same input.
2. **No rate is written from memory.** 33.2's builder reads the
   current SEC and FINRA rates and Alpaca's fee page, and writes
   each with its URL, the date it was read and a confidence in
   `docs/ACCOUNT-FACTS.md` (where the crypto fee facts already
   live). The numbers then go into config, never into code. If the
   session cannot reach those pages, the chunk stops and says so
   (`agents.md` rule 8); it does not fill a number in.
3. **Nothing stored is rewritten.** No file in `results/` or
   `docs/experiments/` is edited (spec 14's rule). A stored result
   carries `cost_model` 1 or none, and a reader takes that as "not
   known", never as "fee included".
4. **No registered grid is rerun by 33.1 to 33.3.** 33.3 bounds the
   fee's size from stored fields and from the three rows the replay
   test runs (spec 26.2). Reruns are 33.5, held, and are one round
   (decision D?one-round).
5. **No limit, paper rule, candidate file or workflow is edited.**
   `config/limits.yaml`, `config/paper_rules.yaml`,
   `config/candidates.yaml`, `.github/workflows/` and
   `.claude/settings.json` are untouched by every chunk. The
   numbers already in `config/costs.yaml` (half spread, slippage,
   commission, crypto) do not move; 33.2 only adds an optional
   section.
6. **ADRs.** 33.1 rests on ADR-0037 and ADR-0030; 33.2 and 33.3 on
   ADR-0010 (simulate every asset class), ADR-0009 (free data
   only), the `crypto:` section of `config/costs.yaml` (ADR-0010;
   its own comment cites ADR-0023 D10 for the cadence; the
   precedent for an added section), ADR-0040 (options keep their own
   fee model) and ADR-0036 limb 6 (the doubled-cost mark); 33.4 and
   33.5 on ADR-0011, ADR-0019, ADR-0035, ADR-0036, ADR-0039 and, for
   the cash basis, ADR-0043 (Proposed, so not binding). No chunk
   breaks one. No new ADR is needed. `plan/README.md` line 39 puts
   "measured costs" under the owner's ADR and cites `CHARTER.md`
   s9, which lists no costs (a `[needs-user-call]` row asks the
   owner whether that citation should be corrected). The reading
   taken here: a regulator's published rate is a sourced fact, like
   `commission_usd` in the same file, not a measured cost, so 33.2
   and 33.3 are engineering and are not held (D?sell-fee-config;
   confidence 70). If the owner reads "measured costs" as covering
   every change to `config/costs.yaml`, 33.2 and 33.3 go on the
   Held lane (one line each).

### Engineering decisions (logged for the owner's review)

Each is a `(proposed)` decision, numbered at settle by the pending
file, and queued as a `[needs-user-call]` row in `plan/AUDIT.md`
(ADR-0031).

- **D?gap-cause-now** · Item 1. Build the tagging now, proved on
  ledgers that the adapter's own fake client writes
  (`tests/test_notional_fills.py` shows the way), and do not wait
  for paper fills. The first real fills are read once by hand
  against Alpaca's own order record (see "Later"). Reason: the
  ledger already holds what the tags need (`sent_as`,
  `notional_usd`, the sized `qty`, one `fill` record per partial
  step); waiting leaves the first 30 fills without causes, and the
  tags are read only. Confidence 70. Changes if the first real
  order records lack a field the fake client wrote: re-cut the
  tags then.
- **D?gap-cause-fields** · Item 1. A row gains `order_qty`,
  `filled_qty_total`, `qty_gap` and `causes` (a list from a fixed
  vocabulary: `notional`, `partial`; an empty list means the
  ledger shows no quantity difference, "price only"). The report
  gains `cause_counts` (rows per tag; a row can carry two tags, so
  the counts do not add to `fills_compared`). `schema` stays 1,
  fields only added, as spec 14 did. No cause is guessed: an order
  record written before `sent_as` existed gets no `notional` tag.
  Confidence 65. Changes if a reader of the report breaks on an
  added field (none is known).
- **D?sell-fee-config** · Item 2. The fees go in an optional
  `sell_fees` section of `config/costs.yaml`, not a new file.
  Reason: `costs_used` in every output then names the fee values
  without new plumbing, `scale_costs` already carries unknown keys
  over (33.2 makes it double this section too), and the `crypto:`
  section is the precedent (ADR-0010).
  The cost is that a file with no section keeps today's behaviour.
  Confidence 65. Changes if the owner wants `config/costs.yaml`
  closed to every edit (spec 14 decision): then a new file
  `config/sell_fees.yaml`, read beside it, and `costs_used` gains a
  `sell_fees` copy.
- Not a decision, a reading: the doubled-cost run (`scale_costs`,
  ADR-0036 limb 6, "not marked fragile at 2x costs") doubles
  `sell_fees` like every other cost. Leaving one out would narrow a
  threshold of the evidence bar, which is the owner's. Spec 34
  reads it the same way.
- **D?sell-fee-flat-rate** · Item 2. One current rate is applied
  over the whole history, as every other cost number is, and the
  chunk's experiment note says whether the rates of 2016 to 2024
  differed (the builder reads the earlier schedules). No dated
  schedule is built. Reason: the term is a few basis points; a
  dated table is more machinery than the effect. Confidence 70.
  Changes if the note shows the older rates were several times the
  current ones.
- **D?sell-fee-scope** · Item 2. The term applies to `us_equity`
  sells only. Options keep their own fees (`config/options.yaml`,
  ADR-0040; it already holds an SEC rate for option sells) and
  crypto its taker fee (the `crypto:` section of `config/costs.yaml`); neither pays the new term.
  The builder confirms from the sources which asset classes pay.
  Confidence 80.
- **D?one-round** · Item 3. The reruns of chunk 33.5 are one
  round that carries the cash basis, the start and cost model 2
  together, with each change's effect shown alone as a view (as
  0021 did), not three rounds. Reason: each round would add its
  combinations to N if Q1 is answered "counted". Confidence 75.
  Changes if the owner wants each change registered alone.
- **D?rerun-scope** · Item 3. The rerun covers the paper
  candidates and the rule in force, one registered tuning-window
  combination each (the entries of `config/candidates.yaml` and
  `config/paper_rules.yaml`, read and not edited; at most 9), not
  every registered grid. Reason: those are the rules the loop
  chooses among and the ones a bias would change; the other
  registered rows are history. The builder lists any entry with no
  registered tuning-window row ("not rerun: no row") and counts
  nothing for it. Confidence 55. Changes if the owner wants the
  whole register rerun.
- **D?spec33-lanes** · Chunks 33.1 to 33.3 are ready as soon as
  their needs close, in table order; 33.4 and 33.5 are on the Held
  lane. No Asap chunk. Reason: nothing here is urgent or harmful
  to wait for. Confidence 85.

### Workflow and skill lines that change (owner merges)

No workflow. `.claude/skills/daily-loop/SKILL.md` gets two small
edits from different chunks: 33.1 (the gap-report paragraph: show
each row's `causes`) and 33.3 (one line: forward numbers logged
before the cost model changed are on cost model 1 and not
comparable). Each has a pin test in `tests/test_daily_loop_skill.py`.

### Owner steps (not chunks)

- Answer Q1 and Q2 (below). Until then 33.4 and 33.5 wait.
- None else. The pages 33.2 reads are public; no key is needed.

### Later (not built by this spec)

- **First real fills.** When paper fills exist, the daily loop's
  gap report shows the tags. The first dollar buy and the first
  partial fill are compared once, by hand, with Alpaca's own order
  record; a mismatch becomes a row in `plan/AUDIT.md`. Not a chunk:
  it needs fills that do not exist.
- **How a partial fill counts toward the 30 fills of ADR-0037**
  (one order filled in two steps is two fill records). The tags
  make both counts available (`n` of fill records, `n` of orders).
  Which one the gate reads is the owner's reading of an accepted
  ADR; it is the owner's, asked in spec 31's open question on the
  stage 3 fill count. This spec decides nothing about it.
- **Reconcile's own cause line** for a position gap: not chunked by
  any spec. Spec 31's 31.2 prints the mismatch items only. A later
  plot, once fills exist. 33.1 does not edit `engine/reconcile.py`.
- **The rest of the "Costs left out" candidate:** IEX data in
  paper against SIP in backtests (paid data needs an ADR,
  ADR-0009), the placeholder slippage and crypto spread (they wait
  for paper fills), and the one IEF quote with a 4.4 bps spread
  (measured costs are the owner's, `plan/README.md`). Not chunked.
- **Spec 29's intraday replay** reads `config/costs.yaml` equity
  costs. Whether it charges the sell fee is spec 29's call: its
  sells are many and short, so the term is larger per dollar of
  profit there. Spec 29 is not edited here.
- **Spec 34's stop fills** (if they go through `SimBroker.submit`)
  are sells and pay the term through the same fee line, doubled in
  the doubled-cost run like any fill; spec 34's chunk says so.
- **A dated fee schedule** for 2016 to 2024 (see D?sell-fee-flat-rate).

## Contracts

- No stored result file, forward file, registry line or limit
  changes. 33.5, if released, writes new files only.
- 33.1: `docs/specs/sim-gap.md`'s row order gains the new keys
  after `gap_usd`; `schema` stays 1; an old report is still read.
- 33.2 and 33.3: a costs file with no `sell_fees` section gives
  fills, curves and results identical to before the chunk (only
  `cost_model` reads 2). `validate_costs` accepts such a file.
- `COST_MODEL` is raised from 1 to 2 by 33.3 (`docs/specs/sim-broker.md`:
  "any later change to those rules raises it by one"). Spec 34's
  34.1 (held) comes after 33.3 and raises it by one more. Every
  spec doc that names `cost_model` 1 is updated in the same pull
  request (`sim-broker.md`, `grid.md`, `backtest-metrics.md`,
  `loop-log.md`).
- Fees are part of `Fill.fee`, so `realised_pnl` is net of them and
  `engine/reconcile.py` on a simulated ledger needs no change.
- Tests use made-up bars, ledgers and rates; no network, no broker
  call, no bar dated after 2024-12-02 from the sealed file and no
  forward-window price. 33.5 reads only tuning-window bars through
  `engine.data` and the rate file through `load_rate_csv`, both
  clamped at 2024-12-02 (ADR-0039).

## Acceptance

Each item names the chunk that closes it.

- **A1** A paper-fill row of the gap report carries `order_qty`,
  `filled_qty_total`, `qty_gap` and `causes`. On a ledger written
  by the adapter with its fake client: a dollar buy has
  `notional`; an order filled in two steps, or a quantity order
  filled for less than it was sized, has `partial`; a dollar buy
  filled in two steps has both; a whole-share buy filled in full
  has `causes: []`. The report has `cause_counts`. A row whose
  order record has no `sent_as` gets no `notional` tag, and a fill
  left out of the report has no tags.
- **A2** For the same ledger and opens, every `gap_usd`, `gap_bps`,
  the total and the left-out list equal what the code gave before
  the chunk, and the existing `tests/test_sim_gap.py` passes
  unchanged.
- **A3** `scripts/sim_gap.py` prints the tags on each row's line
  and the counts at the end; the daily-loop skill shows each row's
  `causes` beside its gap ("price only" for an empty list) and says
  a tag shows what the ledger reveals, not the whole cause; a pin
  test holds that text.
- **A4** `docs/ACCOUNT-FACTS.md` has a row for the sell-side
  regulatory fees on US equity sells, with each rate's source URL,
  the date it was read, and a confidence; `config/costs.yaml` holds
  the rates under `sell_fees` with a `SOURCE` comment naming that
  row; no rate appears as a literal in `engine/`.
- **A5** `validate_costs` accepts a file with no `sell_fees` and
  refuses a negative, non-numeric, boolean or unknown-keyed
  section; `scale_costs` doubles `sell_fees` with the rest (every rate
  twice, the cap too) and shares nothing with its input; the repo's own file loads.
- **A6** A `us_equity` sell in `SimBroker` pays the SEC part (the
  rate times the sale value) plus the TAF part (the per-share rate
  times the shares, up to its per-trade cap), shown on hand-worked
  figures; a buy pays neither; the fee is on the `fill` record and
  in `realised_pnl`; an option sell and a crypto sell do not pay
  this term; a full rotation (sell one holding, buy another the
  same day) still fills in whole-share and fractional mode.
- **A7** With no `sell_fees` in the costs, fills, curves and
  results equal those of the code before the chunk (a test on
  made-up bars); `COST_MODEL` is 2 and each output names it; the
  spec docs say 2.
- **A8** The three stored rows of spec 26.2's replay are checked
  under the new fee: each row that moves has an entry in
  `tests/golden/moved.json` naming the row, the metric, the old and
  new figure and the experiment file below; one new file in
  `docs/experiments/` (`analysis-sell-fees-<date>.md`) gives what
  changed, why and the result, including an upper bound of the
  fee's drag on each registered tuning-window rule from stored
  fields (`trades`, `end_equity`; labelled a bound, not a rerun)
  and whether any verdict could move; the daily-loop skill says
  forward numbers before the change are on cost model 1.
- **A9** (held on Q2) Tuning-window grids start by the owner's
  answer: bars read before the window and the first scored day
  named (answer a); or a later `window.start` in the new grid
  specs (answer b); or each tuning-window verdict and dashboard row
  states that rules start in cash while SPY is invested (answer c).
  Whatever the answer, `docs/specs/grid.md` says which, and no
  stored result moves.
- **A10** (held on Q1 and Q2) One round of reruns exists: for the
  rule in force and each paper candidate with a registered
  tuning-window row, a new grid spec in `docs/checkins/` with
  `cash_rate: data/long/rf_daily.csv`, the start of A9 and cost
  model 2, run once on the tuning window, with a new experiment
  entry; the entry gives old and new return, drawdown ratio, CVaR
  ratio and verdict per row, each change's effect alone as a view,
  and the rows whose verdict moved.
- **A11** (held on Q1) The attempt count and N move exactly as the
  owner's answer says: the entry states the count read on the day,
  the files are saved where the registry reads them (answer a) or
  as analysis files where it does not (answer b), or only the
  rows that were acted on are registered (answer c); a test or the
  entry shows N before and after.

## Open questions

Each is the owner's. Q2 changes what stage 1 scores (`CHARTER.md`
s5), so it is the owner's; Q1 changes how hard ADR-0036 limb 4 is.
Both are hard to reverse, so under rule 13 the owner's first
instinct is asked in plain chat before the options are shown.
Whether to give a favourite (rule 11) or none (rule 12) is for the
person who asks the round to decide; the plot gives none.

1. **Does a rerun of a registered rule on a new cash basis count
   as an attempt?** A rerun repeats a rule already tried; only the
   cash basis (and, with 33.5, the start and the cost model)
   changes. Today a numbered grid file adds every combination to
   N, and N is the count the Deflated Sharpe uses against every
   challenger. The analysis's question 4 reads "Do the cash-rate
   reruns in this file count toward the attempt count?"
   (`docs/experiments/analysis-loop-tightening-2026-12-08.md`).
   Hard to reverse once rerun results sit in the
   registry (the registry never deletes a line). Knob? No: it is a
   counting rule, not a number to turn. Options, least count to
   most:
   - (a) **Not counted.** Reruns are kept as analysis files beside
     `results/` (as the 2026-12-08 reruns were, which said why: 0021
     "already calls such side readings 'Views (not attempts)'"),
     outside the folder the registry reads. N and the attempt count
     do not move. The numbers are views, never a registered verdict.
   - (b) **Counted only when acted on.** A rerun is a view until a
     rule is chosen, changed or kept because of it; then that
     combination is registered and counted once. N moves by the
     rows used.
   - (c) **Counted.** Each rerun combination is registered as a
     numbered experiment (as 0021 was, 154 to 155) and adds one
     attempt and one registry line. With at most 9 rows, N rises
     by at most 9 from its value on that day.
   - (d) **Not sure yet.** 33.4 and 33.5 keep waiting.
   What each changes: (a) leaves the bar where it is and gives the
   reruns no standing; (c) makes the bar harder by the rows rerun
   and gives them standing; (b) sits between. Spec 23's open
   question on cash-on reruns is the same question. Spec 23 holds
   option (a) as its interim default for its own cross-check
   (see its edit in `plot-s33`); spec 22's rows default to not
   counted. One answer closes all three. Default taken until you
   answer: none for 33.4 and 33.5, which wait.
2. **How should a tuning-window grid start?** SPY is invested from
   the first day; a rule with a look-back starts in cash until its
   signal is ready, and the ETF files have no earlier bars. Hard to
   reverse once new grids are written on one choice. Knob? No: it
   defines the scored window. Options:
   - (a) **Read earlier bars.** Fetch daily bars from before
     2016-01-04 for SPY, QQQ, IWM and IEF from a free source and
     put them before the window. The scored window stays 2016-01-04
     to 2024-12-02 and old numbers stay comparable. Needs those
     bars to exist on the free plan (ADR-0009); not confirmed here.
     Changes the data files' hashes.
   - (b) **Start the scored window later.** New grids start on
     the first session of 2017 (2017-01-03), and 2016 becomes the warmup. No new data. The
     scored window is one year shorter (about 8 years instead of
     about 9), and the new numbers are not comparable with the
     registered ones. `CHARTER.md` s5 says "all available history";
     this reads it as "all bars loaded".
   - (c) **Leave the start; say so.** Each tuning-window verdict and
     dashboard row states that rules start in cash while SPY is
     invested. No data or window change. The bias stays.
   - (d) **Not sure yet.** 33.4 and 33.5 keep waiting; what would
     settle it is a measure of the start alone on this window (0021
     measured it on the long history only: 0.1 points in the gap).
   What each changes: (a) is the only one that removes the bias
   and keeps the window; (c) costs nothing and fixes nothing.

## Conflicts and ordering

- **Within this spec.** 33.1 is independent of 33.2 and 33.3. 33.2
  before 33.3. 33.4 and 33.5 are held; 33.5 needs 33.3 and 33.4.
- **33.1 and spec 26.** 33.1 needs 26.7 (it rewrites how the gap
  report finds a fill's open and costs, in `engine/sim_gap.py`,
  `scripts/sim_gap.py`, the same skill paragraph and
  `tests/test_sim_gap.py`). 26.13 and spec 23's 23.6 also edit
  `tests/test_sim_gap.py`, and 25.11 under its option (a) edits
  `engine/sim_gap.py`; whichever lands second rebases. None of them
  adds a row key, so no key collides.
- **33.3 and the broker's other chunks.** 33.3 edits the fee line
  and the sell branch of `SimBroker.submit`. Spec 24 orders
  `engine/broker.py` as 24.18, 24.19, then 24.26, then 26.11; 27.11
  comes after those. 33.3 comes after all of them (its `needs`
  names 24.19, 24.26, 26.11 and 27.11; 24.18 is before 24.19). It
  also needs 26.2, so the replay net exists before the figures
  move (otherwise 26.2's first run would find stored rows already
  different with no entry saying why), and 28.2, whose hand sums
  in `tests/test_broker.py` (MU-R) were worked out without a sell
  fee: if they read the repo's costs file, 33.3 updates them.
- **Tests that read the repo's costs file.** Any test that sells on
  `config/costs.yaml` and compares a cash figure will see the fee;
  33.3 updates those (the list is whatever fails). Spec 32's
  mutation tests on `engine/broker.py` may sit near the same lines;
  second to land rebases.
- **33.4 and spec 26.** 33.4 needs 26.4, which adds
  `engine/warmup.py` ("bars a rule needs"); 33.4 uses that one
  function for the number of warmup bars and does not define a
  second.
- **33.5 and spec 23.** See below.
- **33.1 to 33.3 and the daily-loop skill.** Spec 31's 31.1, 31.2,
  31.5, 31.6 and 31.7 and spec 34's 34.7 also edit
  `.claude/skills/daily-loop/SKILL.md`; each on its own lines;
  whichever lands second rebases.

## Fit with the rest of the plan

What each chunk rests on, the overlaps I found, and what changes
elsewhere if this spec is built.

**33.1** rests on spec 14's chunks 14.1 (the gap report, closed)
and 14.2 (the daily loop shows it, closed), spec 04's dollar-buy
ledger fields (`sent_as`, `notional_usd`; `docs/specs/alpaca-adapter.md`),
ADR-0037 and ADR-0030. Overlap with spec 31 (reconcile caller):
reconcile compares cash and positions between the ledger and the
broker; 33.1 only labels price-gap rows. They share no file except
the daily-loop skill, on different lines. Overlap with 26.7, 26.13,
23.6 and 25.11: ordering above.

**33.2 and 33.3** rest on spec 14's 14.3 (`scale_costs`,
`COST_MODEL`, the doubled-cost mark; closed 2026-12-04) and 14.4
(the grid and backtest use it; closed), which own the cost model,
and on `docs/specs/sim-broker.md`, `docs/specs/options-fill.md`
(options already charge their own SEC rate; no double charge) and
ADR-0040. Spec 14's own decision "`config/costs.yaml` is not edited
by any chunk" was for spec 14's chunks; the one still open, 14.6,
does not touch `config/costs.yaml`. D?sell-fee-config says what
changes if the owner wants the file closed. Overlaps: 24.18,
24.19, 24.26, 26.11, 27.11 and 28.2 on `engine/broker.py` and
`tests/test_broker.py` (ordering above); spec 26.2's replay (33.3
needs it and adds `moved.json` entries); spec 22's turnover rows
(they rerun a reference row "on the same code": if 33.3 has landed
their reruns are cost model 2; their entry states `meta.cost_model`,
which is automatic); spec 29 (a later call, see "Later"); spec 20
(crypto pays no new term, D?sell-fee-scope). Spec 34's 34.1 (held)
edits the same sell branch and comes after 33.3.

**33.4 and 33.5** rest on 18.11 (closed: `cash_rate`, warmup),
ADR-0011, ADR-0019, ADR-0035, ADR-0036, ADR-0039 (rate file and bars
clamped at 2024-12-02; the holdout is never read) and `CHARTER.md`
s5. Overlap with **spec 23** (held on ADR-0043): 23 puts idle cash
in BIL in the forward simulation and in paper, and its 23.4 runs the
rule in force on the tuning window twice, once with `cash_rate` on
and once with the idle share in BIL; the first of the two is the
row 33.5 cites. 33.5 reruns the same rule with the same key. Resolved: if
23.4 has run, 33.5 cites its row and does not repeat it; if 33.5 runs
first, 23.4 cites 33.5's row; `plot-s33` edits spec 23's open
question so that 23.4's builder reads this (spec 23 holds option
(a) of Q1 as its interim default). Q1 is the same question as
spec 23's open question on cash-on reruns and the analysis's
question 4; one answer governs all. 33 edits only that one
question of spec 23, not its Held line, and does not depend on
ADR-0043: the rate-file cash basis in a grid is 18.11's, already
built. Overlap with **spec 22**: its rows say "cash earns nothing
... spec 23 is the place cash changes". 33.5 writes new files beside
them and never edits 22's grid specs, so 22's rows stay on cash 0
and are labelled so. Overlap with **spec 24's 24.13** and **26.23**
(`engine/grid.py` spec load): 33.4 and 33.5 edit no grid code unless
Q2 is answered (b) or (c) and the answer needs a new spec key; if
it does, the chunk stops and is re-cut after those two.

**Changes elsewhere if this spec is built:** `docs/specs/sim-gap.md`,
`sim-broker.md`, `grid.md`, `backtest-metrics.md` and `loop-log.md`
(new fields, cost model 2, the start basis); tests that name
`cost_model` 1 (`tests/test_broker.py`, `test_grid.py`,
`test_forward_sim.py`, `test_forward_ai_trader.py`,
`test_run_backtest.py`, `test_tax.py`); `docs/ACCOUNT-FACTS.md`;
`config/costs.yaml` (one added section); the daily-loop skill (two
lines); `tests/golden/moved.json` (from 26.2). `plan/CANDIDATES.md`
still lists the three candidates as Pending; `/oversight` promotes
them (this spec does not edit that file).

## Finding to chunk

Every item taken from the candidates, with what I found in the code
and the plan.

| Item | Found | Chunk |
|---|---|---|
| Paper sizing: notional and partial-fill gap cause (score 3.5) | The ledger already holds the inputs (`sent_as`, `notional_usd`, sized `qty`, one `fill` record per partial step); `sim_gap` says quantity is not covered. 0 paper fills today. Tagging is read-only. | 33.1 |
| Costs left out: sell-side SEC and TAF fees (score 4.5, first half) | Not modelled; options already model an SEC rate separately; no equity fee fact in `ACCOUNT-FACTS.md` beyond "paper leaves out regulatory fees". Cost model owned by 14.3 and 14.4 (closed). | 33.2 (facts and config), 33.3 (the broker) |
| Costs left out: IEX against SIP in backtests | Paid data needs an ADR (ADR-0009). | Not chunked: owner's ADR |
| Costs left out: placeholder slippage and crypto spread; one IEF quote at 4.4 bps | Wait for paper fills; measured costs are the owner's. | Not chunked: waits for fills |
| Cash at the risk-free rate (score 6.5, first half) | Built by 18.11 (`cash_rate`); three check-in specs use it; the tuning-window grids of the registered rules still run at zero. Reruns count in N. | 33.5, held on Q1 |
| Start invested like the benchmark (second half) | Warmup is built (18.11) but the ETF files start on the window's first day, so there is nothing to read. The choice is about what stage 1 scores. | 33.4, held on Q2; 33.5 |

## Chunks
Measure: 11 open · 0 closed · next A12

- [ ] **33.1** Each paper-fill row of the gap report says whether the gap came with a dollar order, a partial fill, or neither · M · closes A1, A2, A3 · needs 26.7
  - Item 1. D?gap-cause-now, D?gap-cause-fields. Read only; no
    number moves.
  - `engine/sim_gap.py` (the row, the report, a pure helper that
    groups the paper fills of one `client_order_id`),
    `scripts/sim_gap.py` (the printed line),
    `tests/test_sim_gap.py`, `docs/specs/sim-gap.md` (the "Not
    covered" quantity line becomes "tagged, not priced"),
    `.claude/skills/daily-loop/SKILL.md` (the gap-report paragraph)
    and its pin in `tests/test_daily_loop_skill.py`.
  - The tests build their ledger with the adapter and its fake
    client (as `tests/test_notional_fills.py` does), so a change to
    what the adapter writes breaks them; hand-written records only
    for the old-record case (no `sent_as`).
  - `partial` is two or more paper fill records for one order, or a
    quantity order filled below its sized quantity by more than the
    default `qty_tolerance` of reconcile (1e-6 shares). `notional`
    is `sent_as` equal to `"notional"`. A tag is not proof of the
    whole gap; say so in the spec and the skill line.
  - Fails first: the row has no `causes`; a dollar buy filled in
    two steps shows neither tag.
- [ ] **33.2** The sell-side regulatory fees on stock and ETF sells are read from their sources, recorded as facts and held as config · S · closes A4, A5 · needs —
  - Item 2, first half. D?sell-fee-config, D?sell-fee-scope. No rate is written from memory
    (decision 2).
  - The builder reads, in this order: Alpaca's fee page
    (`https://docs.alpaca.markets/us/docs/regulatory-fees`, the one
    `config/options.yaml` already cites), the SEC's current
    transaction-fee rate advisory, and FINRA's current Trading
    Activity Fee schedule. For each: the rate, what it is charged
    on (sale value or shares), any per-trade cap or minimum, how
    fractional shares are treated, the date it takes effect and the
    date read. Where the pages disagree, say so and use the one
    Alpaca applies. Cross-check the SEC rate with
    `sec_fee_rate_sell` in `config/options.yaml`; if they differ,
    record which and why, and do not edit the options file.
  - Edits: `docs/ACCOUNT-FACTS.md` (one row in the Alpaca table:
    fact, value, URLs, checked date, confidence), `config/costs.yaml`
    (an optional `sell_fees:` section; default names `sec_fee_rate`,
    `taf_per_share`, `taf_max_per_trade_usd`, refined to what the
    sources say; each with a `SOURCE` comment), `engine/broker.py`
    (`validate_costs` and `scale_costs` only), `docs/specs/sim-broker.md`, new
    `tests/test_sell_fees.py`.
  - `validate_costs` rules: absent is valid; present must be a
    mapping of known keys with non-negative finite numbers (not
    booleans); anything else raises `BrokerError`. `scale_costs`
    doubles every rate in the section like any other cost, the cap
    too, and leaves its input unchanged (a test).
  - Fails first: the section is unknown to the validator; the
    ACCOUNT-FACTS row does not exist (a test reads the file for the
    row's key words and a URL).
- [ ] **33.3** A stock or ETF sell in the simulator pays the fees, the cost model is numbered 2, and the size of the term is logged · M · closes A6, A7, A8 · needs 33.2, 24.19, 24.26, 26.11, 27.11, 26.2, 28.2
  - Item 2, second half. D?sell-fee-flat-rate, D?sell-fee-scope.
    Everything in "Contracts" for cost model 2.
  - `engine/broker.py` (the fee line and the sell branch of
    `SimBroker.submit`, `COST_MODEL`, and `sizing_buffer` only if the
    rotation test shows the buy short by the fee),
    `tests/test_broker.py`, `tests/test_sell_fees.py`, the tests that
    name `cost_model` 1, `tests/golden/moved.json` (26.2), the four
    spec docs named in Contracts, the daily-loop skill (one line) and
    its pin test, new
    `docs/experiments/analysis-sell-fees-<date>.md`.
  - The experiment file says what the builder found about 2016 to
    2024 rates (D?sell-fee-flat-rate), gives the upper bound of the
    drag per registered tuning-window rule from stored fields, and
    says no registered grid was rerun. If a bound shows a verdict
    could move, it says which and adds a `[needs-user-call]` row;
    it does not rerun.
  - Hand-worked figures for A6 are written as numbers in the test
    with the working in a comment, using the rates the config
    file holds in that test's own costs dict (not the repo file).
  - Fails first: a sell fills with the fee unchanged; `COST_MODEL`
    reads 1.
- [ ] **33.4** Tuning-window grids start the way the owner chose · M · closes A9 · needs 26.1, 26.4
  - Item 3, second half. Held on Q2.
  - Answer (a): fetch the bars before 2016-01-04 for SPY, QQQ, IWM
    and IEF from a free source, put them before the first row of
    each `data/verified/*.csv`, update each meta file and every
    check that reads `first_date` or the file hash (`pnpm
    data:validate`); the number of bars is the longest look-back of
    the rules in `config/candidates.yaml`, read from
    `engine/warmup.py` (26.4), never a second definition. If the
    free plan does not serve those dates, the chunk stops and says
    so; the answer then falls to (c) unless the owner picks (b).
  - Answer (b): new grid specs start `window.start` on the first session of 2017;
    nothing else changes; `docs/specs/grid.md` says the window and
    that its numbers are not comparable with registered ones.
  - Answer (c): the dashboard row and each tuning-window verdict
    label say rules start in cash while SPY is invested;
    `docs/specs/grid.md` says so.
  - `docs/specs/grid.md`, the data files and meta (a only),
    `tests/test_grid.py` (a first-scored-day case on made-up bars
    with and without bars before the window), `scripts/build_dashboard.py`
    (c only, after 26.1).
  - Fails first: with bars before the window a 26-week rule holds
    on the first scored day, and without them it holds cash; the
    label text is absent.
- [ ] **33.5** The rule in force and each paper candidate are rerun once on the tuning window with cash at the T-bill rate, the chosen start and cost model 2 · M · closes A10, A11 · needs 33.3, 33.4
  - Item 3, first half. Held on Q1 and Q2. D?one-round,
    D?rerun-scope. **This chunk causes reruns; whether they add to
    the attempt count and to N is Q1's answer (ADR-0011, ADR-0036).**
  - One new grid spec per registered tuning-window row in
    `docs/checkins/`, copied from the registered spec with
    `cash_rate: data/long/rf_daily.csv` added and the start of
    Q2's answer; run with `scripts/run_grid.py`; one new experiment
    entry (next free number) with the hypothesis, the pass numbers
    (the same gate: ADR-0019, ADR-0035), old and new figures per
    row, each change alone as a view (as 0021: cash alone, start
    alone, fee alone), the rows whose verdict moved, the attempt
    count read on the day and where the files were saved (A11).
    Rows already run by spec 23's 23.4 are cited, not repeated.
  - Reads bars through `engine.data` and the rate through
    `load_rate_csv`, both clamped at 2024-12-02; no holdout bar.
    `config/candidates.yaml` and `config/paper_rules.yaml` are read,
    never edited. Spec 22's grid specs are not touched.
  - Fails first: the entry file does not exist; a test reads the
    new specs and asserts each has `cash_rate`, a window that ends
    on or before 2024-12-02 and the answer's start.
