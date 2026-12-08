---
date: 2026-12-08
---

## Edit plan/README.md
~~~ old

> What was built before adoption is in
~~~
~~~ new
| 29 | An opening-range day-trading rule is tested once on past 5-minute bars against SPY, kept apart from the daily work | [29-intraday-orb-test.md](29-intraday-orb-test.md) | planned | 10 left |

> What was built before adoption is in
~~~

## Edit plan/README.md
~~~ old
- **14.6** · needs the owner's tax rate in `config/tax.yaml` · since: 2026-12-04 · until: the file exists · max_age: 14d
~~~
~~~ new
- **14.6** · needs the owner's tax rate in `config/tax.yaml` · since: 2026-12-04 · until: the file exists · max_age: 14d
- **29** · waits for the owner to accept ADR-0047 (an intraday opening-range test on past data; PROPOSED on branch plot/intraday-orb-test) · since: 2026-12-08 · until: ADR-0047 is Accepted · max_age: 14d
~~~

## Edit plan/AUDIT.md
~~~ old
- owner: accepted the call miss on 2026-12-07 (`/oversight`); A6 counts as met, spec 05 complete; ADR-0042 proposed.
~~~
~~~ new
- owner: accepted the call miss on 2026-12-07 (`/oversight`); A6 counts as met, spec 05 complete; ADR-0042 proposed.

### [ ] [needs-user-call] ADR-0047 (Proposed): accept the intraday opening-range test on past data, on your eleven terms of 2026-12-08? (29)
- category: product
- context: `docs/adr/0047-intraday-orb-test-on-past-data.md`; `docs/experiments/intraday-orb-test-2026-12-08.md` (fixed before any data is seen); plan spec 29; `docs/experiments/analysis-day-trader-skill-2026-12-08.md` section 4. ADR-0028 is not edited.
- default taken: none. Every chunk of spec 29 is held until you set ADR-0047 to Accepted. Only you set Accepted. The ADR now holds your answers of 2026-12-08 as terms 7 to 11, and says that the SIP feed is not certain: the intake's first step is a probe, and if it is refused the run waits for you.

### [x] [needs-user-call] Spec 29 questions 1, 2, 3 and 5 and the count correction: your answers of 2026-12-08, taken as written (29)
- category: money
- context: plan spec 29, Open questions; ADR-0047 terms 7 to 11; the experiment entry. No favourite was given on the questions about your money, risk or charter (interview rules, rule 12); one was offered on the count correction.
- default taken: your answers are built as given. Question 1, the virtual account: "$2,000". Question 2, the risk per trade: "Do both in sim and add a knob" (0.25% and 0.5%); the pass mark is read at 0.5% ("Read at 0.5%"); the 0.25% run is reported beside it and is not an attempt, so the attempt count stays 6. Question 3, the old cap of 3 day trades in 5 business days: "Keep no cap". Question 5, the feed: "Free full-market history", Alpaca's free SIP bars older than 15 minutes, for this test only. The count correction (a Deflated Sharpe of at least 0.95, N = 6): "Part of the pass mark".
- note: on $2,000 the 25% position cap is $500 a stock, so the two risk settings often give the same trades (confidence 70). Alpaca's own pages disagree on whether a free account is served SIP (confidence 70 that it is): the intake's first step is a probe; if it is refused, nothing is fetched on IEX by itself, and the run waits for you, with a new row here.
- owner: answered on 2026-12-08 in two question dialogs.

### [ ] [needs-user-call] Spec 29 question 4: can a pass of the intraday test count as charter stage 1 for a later real-money choice? (29)
- category: product
- context: `CHARTER.md` s5 stage 1 does not say whether a day-trading replay is that stage; ADR-0047 writes the default reading as "no, a later ADR must say so"; plan spec 29, Open questions.
- options: (a) no, a later ADR decides what a pass is worth; (b) yes, a pass is stage 1, like a daily rule's backtest.
- default taken: the default reading (a) until you answer. No favourite: it is your charter (interview rules, rule 12). It holds no chunk.

### [ ] [needs-user-call] D?orb-universe: the intraday universe and the survivorship bias it keeps (29)
- category: engineering
- context: no dated list of listed stocks exists in the repo or in free data (`research/raw/29-historical-price-data.md`; `docs/specs/data-clock-gate.md:27`); plan spec 29, Design; the experiment entry, "The universe, and its bias".
- default taken: Alpaca's asset list, active and inactive, `us_equity`, NYSE, NASDAQ or AMEX, plain tickers, drawn once and frozen. The bias left (delisted names Alpaca does not hold) most likely pushes the result up; its size is not known. Confidence 45. Chunk 29.3 checks five delisted names and records the answer.

### [ ] [needs-user-call] D?orb-grid-dials, D?orb-scan, D?orb-tradable: the six versions and the morning scan (29)
- category: engineering
- context: plan spec 29, Design; the experiment entry, "The grid" and "The morning scan".
- default taken: range 5, 15 or 30 minutes x target 1R or 2R, stop at the range midpoint (confidence 60); stage 1 on daily bars ($5, $1,000,000 dollar volume on SIP bars, a light floor there, the 20 largest gaps up), stage 2 at 09:35 on the rank sum of gap and relative volume, top 3 (confidence 50); a stock trades only with all its range bars; no end-of-day filter (confidence 50).

### [ ] [needs-user-call] D?orb-costs and D?orb-fills: intraday costs and fills (29)
- category: engineering
- context: `config/costs.yaml` was measured on SPY quotes only; plan spec 29, Design; the experiment entry, "Fills and costs".
- default taken: each fill pays the larger of `costs.yaml` and 10 bps half spread plus 5 bps slippage (`config/intraday_costs.yaml`, ASSUMPTION), gated at 1x and 2x (confidence 40); entry at the next bar's open, the stop first in a shared bar, a gap through the stop fills at the open, flat at 15:55 (confidence 75).

### [ ] [needs-user-call] D?orb-sizing, D?orb-cash-zero: how a trade is sized and how cash is read (29)
- category: engineering
- context: ADR-0047 terms 7 and 8 (your $2,000 and your risk dial); plan spec 29, Design.
- default taken: whole shares from the stop, on $2,000, at 0.5% or 0.25% of equity, cut to the $500 position cap and to cash, through the governor with `config/limits.yaml` unchanged (confidence 60); cash at zero in the gated run, T-bill beside (confidence 60). The Deflated Sharpe bar is your answer (ADR-0047 term 11), so it is not a row here.

### [ ] [needs-user-call] D?orb-sip-probe: what the intake does if a free account is refused SIP bars (29)
- category: engineering
- context: Alpaca's own pages disagree (read 2026-12-08): `https://docs.alpaca.markets/us/docs/about-market-data-api` lists "Historical data limitation: latest 15 minutes" for the free plan and "real time IEX or 15 mins delayed SIP"; `https://docs.alpaca.markets/us/docs/historical-stock-data-1` says of IEX "This is the only feed that can be used without a subscription"; plan spec 29, 29.1; ADR-0047 term 10.
- default taken: the intake asks for `feed=sip` and starts with one small probe request dated before 2024-12-03. If it is refused, the intake stops with a clear message, fetches nothing on IEX by itself, and the run waits for you (a new row here). No fallback is assumed, because your answer was conditional on the account being entitled. Confidence 70 that a free account is served SIP.

### [ ] [needs-user-call] D?orb-attempt-list, D?orb-store, D?orb-where-run, D?orb-calendar, D?orb-adjust, D?orb-entry-id: where the intraday work lives and runs (29)
- category: engineering
- context: ADR-0047 ("kept apart from the daily work"); plan spec 29, Design and Contracts.
- default taken: attempts in `results/intraday/attempts.jsonl`, refused by the daily registry (75); bars in `data/intraday/`, out of git (70); one command on your machine, no workflow (65); XNYS from `exchange_calendars` (75); split-adjusted bars (70); entry id I-0001 on its own list (70).
~~~

## Decisions
- **D?orb-grid-dials** · 2026-12-08 · (proposed) The intraday grid varies the range length (5, 15, 30 minutes) and the target (1R, 2R); the stop stays at the range midpoint. *Why:* the pack's two main settings with written defaults; the owner was shown 3 x 2 (spec 29).
- **D?orb-scan** · 2026-12-08 · (proposed) The morning scan takes the 20 largest gaps up on daily bars, then the top 3 by the rank sum of gap and relative volume at 09:35. *Why:* mechanical, price and volume only, one list for all six versions (spec 29).
- **D?orb-tradable** · 2026-12-08 · (proposed) A version trades a scanned stock only with all its range bars; a missing bar fills nothing; no end-of-day filter. *Why:* some stocks have no trade in a 5-minute bar, and no choice of days by their future (spec 29).
- **D?orb-universe** · 2026-12-08 · (proposed) Alpaca's asset list, active and inactive, NYSE, NASDAQ or AMEX, drawn once and frozen. *Why:* the least biased list buildable free; the bias left is stated (spec 29).
- **D?orb-adjust** · 2026-12-08 · (proposed) Intraday and daily bars are split-adjusted only; SPY is the verified daily file. *Why:* true share counts, no fake gaps on split days (spec 29).
- **D?orb-costs** · 2026-12-08 · (proposed) Each intraday fill pays the larger of `costs.yaml` and 10 bps half spread plus 5 bps slippage, at 1x and 2x. *Why:* `costs.yaml` was measured on SPY only (spec 29).
- **D?orb-fills** · 2026-12-08 · (proposed) Entry at the next bar's open; stop first in a shared bar; a gap through the stop fills at the open; flat at 15:55. *Why:* no fill at a price already gone (spec 29).
- **D?orb-sizing** · 2026-12-08 · (proposed) Whole shares from the stop distance, on $2,000, at 0.5% or 0.25% of equity as a dial, cut to the $500 cap and cash, through the governor with `config/limits.yaml` unchanged; the pass is read at 0.5%, the 0.25% run is not an attempt. *Why:* the owner's answers, and the charter's limits read not written (spec 29).
- **D?orb-cash-zero** · 2026-12-08 · (proposed) Cash earns nothing in the gated intraday run; a T-bill variant is reported beside. *Why:* the basis of the 2016-2024 daily grids (spec 29).
- **D?orb-sip-probe** · 2026-12-08 · (proposed) The intake asks for `feed=sip`, starts with one small probe dated before 2024-12-03, and if it is refused stops, fetches nothing on IEX by itself, and waits for the owner. *Why:* Alpaca's pages disagree on whether a free account is served SIP, and the owner's answer was conditional on entitlement (spec 29).
- **D?orb-attempt-list** · 2026-12-08 · (proposed) Intraday attempts go to `results/intraday/attempts.jsonl`, which `engine.trials.check` refuses. *Why:* ADR-0047 term 3, a separate list (spec 29).
- **D?orb-store** · 2026-12-08 · (proposed) Intraday bars live in `data/intraday/`, out of git; hashes and results in `results/intraday/`. *Why:* a few hundred MB (spec 29).
- **D?orb-where-run** · 2026-12-08 · (proposed) The intraday run is one command on the owner's machine; no workflow. *Why:* ADR-0014 allows heavy runs there; the keys are already there (spec 29).
- **D?orb-calendar** · 2026-12-08 · (proposed) Intraday sessions and early closes come from `exchange_calendars`; tests skip without it; the run refuses. *Why:* the repo's existing use (spec 29).
- **D?orb-entry-id** · 2026-12-08 · (proposed) The intraday entry is `docs/experiments/intraday-orb-test-2026-12-08.md`, id I-0001, on its own list. *Why:* it takes no number of the daily register (spec 29).
