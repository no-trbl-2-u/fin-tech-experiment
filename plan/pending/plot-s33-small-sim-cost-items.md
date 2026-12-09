---
date: 2026-12-09
---

## Edit plan/README.md
~~~ old

> What was built before adoption is in
~~~
~~~ new
| 33 | Each paper gap says what kind it is, the simulator charges the sell-side fees, and the tuning-window grids wait on two answers about cash and start | [33-small-sim-and-cost-items.md](33-small-sim-and-cost-items.md) | planned | 5 left |

> What was built before adoption is in
~~~

## Edit plan/README.md
~~~ old
- **14.6** · needs the owner's tax rate in `config/tax.yaml` · since: 2026-12-04 · until: the file exists · max_age: 14d
~~~
~~~ new
- **14.6** · needs the owner's tax rate in `config/tax.yaml` · since: 2026-12-04 · until: the file exists · max_age: 14d
- **33.4** · Q2 (your charter s5 scope): how a tuning-window grid starts, with earlier bars, a later window start, or a label · since: 2026-12-09 · until: the owner answers spec 33 question 2 · max_age: 14d
- **33.5** · Q1 and Q2: whether a rerun counts as an attempt (changes how hard ADR-0036 limb 4 is) and how the grid starts · since: 2026-12-09 · until: the owner answers spec 33 questions 1 and 2 · max_age: 14d
~~~

## Edit plan/AUDIT.md
~~~ old
- owner: accepted the call miss on 2026-12-07 (`/oversight`); A6 counts as met, spec 05 complete; ADR-0042 proposed.
~~~
~~~ new
- owner: accepted the call miss on 2026-12-07 (`/oversight`); A6 counts as met, spec 05 complete; ADR-0042 proposed.

### [ ] [needs-user-call] Spec 33 question 1: does a rerun of a registered rule on a new cash basis count as an attempt? (33)
- category: product
- context: `docs/experiments/analysis-loop-tightening-2026-12-08.md` question 4 ("Do the cash-rate reruns in this file count toward the attempt count?", never asked; 0021 calls such side readings "Views (not attempts)", which is evidence for option (a)); experiment 0021 (counted, 154 to 155); `engine/trials.py` (`counts`: N is every line; `results/grid-NNNN.json` files feed it) and ADR-0036 limb 4; spec 23's open question on cash-on reruns is the same question (edited below to hold option (a) as its interim default) and spec 22's reference rows default to not counted; plan spec 33, Open questions.
- options: (a) not counted, reruns kept as analysis files outside the registry; (b) counted only when a rule is chosen, changed or kept because of the rerun; (c) counted, each rerun combination a numbered experiment (at most 9, so N rises by at most 9). (d) Not sure yet.
- default taken: none. Chunks 33.4 and 33.5 are held. Hard to reverse, so rule 13 applies: ask the owner's first instinct in plain chat before the options. The plot gives no favourite. Knob? No, a counting rule.

### [ ] [needs-user-call] Spec 33 question 2: how should a tuning-window grid start, given SPY is invested from day one? (33)
- category: product
- context: `CHARTER.md` s5 stage 1 ("all available history"); the ETF files in `data/verified/` start on 2016-01-04, the window's first day, so the grid's warmup (18.11) has nothing to read; experiment 0021 measured the start alone on the long history only (0.1 points in the gap); plan spec 33, Open questions.
- options: (a) fetch bars before 2016-01-04 from a free source (not confirmed to exist); (b) start new grids on the first session of 2017 (a shorter scored window, numbers not comparable with registered ones); (c) leave the start and label every tuning-window verdict. (d) Not sure yet.
- default taken: none. 33.4 and 33.5 are held. It defines what stage 1 scores, which is your charter (s5). Hard to reverse, so rule 13 applies: ask the owner's first instinct in plain chat before the options. The plot gives no favourite. Knob? No.

### [ ] [needs-user-call] D?gap-cause-now, D?gap-cause-fields: tag the cause of each paper gap now, with the fields chosen (33)
- category: engineering
- context: candidate "Paper sizing" (score 3.5, "waits until paper fills exist"); `docs/specs/sim-gap.md`; `docs/specs/alpaca-adapter.md` "Fills of a dollar buy"; ADR-0037; plan spec 33 chunk 33.1. There are 0 paper fills today.
- default taken: build the tags now, overriding the candidate's own note that it waits until paper fills exist, on ledgers the adapter's own fake client writes; fields `order_qty`, `filled_qty_total`, `qty_gap`, `causes` (`notional`, `partial`) on each row and `cause_counts` on the report; schema stays 1; nothing is priced differently. Confidence 70 (the choice) and 65 (the fields). To change it: make 33.1 wait for the first real fills, or rename the fields.

### [ ] [needs-user-call] D?sell-fee-config, D?sell-fee-flat-rate, D?sell-fee-scope: how the sell-side SEC and TAF fees enter the simulator (33)
- category: engineering
- context: candidate "Costs left out" (score 4.5; about 0.3 bps a sell, 5 to 7 bps a year, no verdict flips; not checked by the plot); spec 14 (14.3 and 14.4 own the cost model, closed; its decision that `config/costs.yaml` is not edited was for its own chunks); the `crypto:` section of `config/costs.yaml` (ADR-0010; its comment cites ADR-0023 D10 for the cadence), ADR-0040; `plan/README.md` ("measured costs" are the owner's); plan spec 33 chunks 33.2 and 33.3.
- default taken: an optional `sell_fees` section in `config/costs.yaml` (confidence 65), one current rate over all history with a note on the older ones (70), `us_equity` sells only (80). No rate is written by the plot: the builder reads Alpaca, SEC and FINRA pages and records URL and date in `docs/ACCOUNT-FACTS.md`. The doubled-cost run doubles `sell_fees` like every other cost (ADR-0036 limb 6, read literally; not a decision). `COST_MODEL` becomes 2 (spec 34's 34.1, held, raises it again after 33.3); stored results are not rewritten and no registered grid is rerun. Doubt: if you read "measured costs" as covering any edit to `config/costs.yaml`, say so and 33.2 and 33.3 go on the Held lane or move to a new file.

### [ ] [needs-user-call] `plan/README.md` line 39 cites `CHARTER.md` s9 for "measured costs", and s9 lists no costs (33)
- category: product
- context: `plan/README.md` lines 38-40 ("Not in this queue, and only by the owner's ADR: the live adapter, measured costs, shorting (`CHARTER.md` s9, `docs/QUESTIONS.md`)"); `CHARTER.md` s9 lists no costs and `docs/QUESTIONS.md` has no cost entry; the same phrase is in spec 14 and `docs/specs/sim-broker.md`; plan spec 33 chunks 33.2 and 33.3.
- default taken: a regulator's published rate (SEC fee, TAF) is a sourced fact like `commission_usd` in `config/costs.yaml` ("sourced", `docs/ACCOUNT-FACTS.md`), not a measured cost (measured spread and slippage), so 33.2 and 33.3 are not held. Confidence 70. The plot does not edit `plan/README.md`. Ask: should the line's citation of `CHARTER.md` s9 be corrected, and does "measured costs" cover a sourced rate?

### [ ] [needs-user-call] D?one-round, D?rerun-scope, D?spec33-lanes: one rerun round, at most 9 rows, no Asap chunk (33)
- category: engineering
- context: plan spec 33 chunk 33.5; `config/candidates.yaml` and `config/paper_rules.yaml` (read only); spec 23's 23.4 runs the rule in force twice, once with `cash_rate` on and once with the idle share in BIL.
- default taken: when released, one round carries the cash basis, the start and cost model 2 together, with each change's effect alone shown as a view (confidence 75); the rule in force and each paper candidate with a registered tuning-window row, one combination each (55); 33.1 to 33.3 in table order, 33.4 and 33.5 held, no Asap chunk (85). Reruns add to the attempt count and N as question 1 says.
~~~

## Edit plan/23-idle-cash-in-tbill-fund.md
~~~ old
- Do cash-on reruns of registered rules count as attempts? The
  2026-12-08 analysis asked this (its question 4). Default in this
  spec: the cross-check (A6) is an analysis and adds no attempt,
  and cash-on numbers are labelled, not registered as new rules.
~~~
~~~ new
- Do cash-on reruns of registered rules count as attempts? The
  2026-12-08 analysis asked this (its question 4). Asked as spec
  33's question 1 (the plot gives no favourite). Until it is
  answered, 23.4's cross-check (A6) is an analysis file outside
  the registry and adds no attempt, which is option (a) there, and
  cash-on numbers are labelled, not registered as new rules. If
  33.5 has run, 23.4 cites its row.
~~~

## Decisions
- **D?gap-cause-now** · 2026-12-09 · (proposed) The cause tags of the gap report are built now on ledgers the adapter's fake client writes, not after the first paper fills. *Why:* the ledger already holds the inputs and the tags only read it. Confidence 70.
- **D?gap-cause-fields** · 2026-12-09 · (proposed) A gap row gains `order_qty`, `filled_qty_total`, `qty_gap` and `causes` (`notional`, `partial`); the report gains `cause_counts`; `schema` stays 1. *Why:* fields only added, no price moves. Confidence 65.
- **D?sell-fee-config** · 2026-12-09 · (proposed) The sell-side regulatory fees are an optional `sell_fees` section of `config/costs.yaml`, with sources in `docs/ACCOUNT-FACTS.md`; no rate in code. *Why:* `costs_used` then names them and the crypto section is the precedent. Confidence 65.
- **D?sell-fee-flat-rate** · 2026-12-09 · (proposed) One current fee rate is applied over all history, as the other costs are. *Why:* the term is a few basis points; a dated schedule is more than the effect. Confidence 70.
- **D?sell-fee-scope** · 2026-12-09 · (proposed) The term applies to `us_equity` sells only; options and crypto keep their own fees. *Why:* ADR-0040 and ADR-0023 D10 already model them. Confidence 80.
- **D?one-round** · 2026-12-09 · (proposed) The tuning-window reruns of spec 33 are one round carrying cash, start and cost model 2, with each change shown alone as a view. *Why:* each round adds to N if reruns count. Confidence 75.
- **D?rerun-scope** · 2026-12-09 · (proposed) The rerun covers the rule in force and each paper candidate with a registered tuning-window row, at most 9 combinations. *Why:* those are the rules the loop chooses among. Confidence 55.
- **D?spec33-lanes** · 2026-12-09 · (proposed) Spec 33 has no Asap chunk; 33.4 and 33.5 are held on questions 1 and 2. *Why:* nothing is urgent, and both wait on the owner. Confidence 85.
