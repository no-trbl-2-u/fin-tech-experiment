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
- **29.10** · questions 1, 2, 3 and 5 of spec 29 (account size, risk per trade, day-trade cap, data feed): the run needs them · since: 2026-12-08 · until: the owner answers questions 1, 2, 3 and 5 · max_age: 14d
~~~

## Edit plan/AUDIT.md
~~~ old
- owner: accepted the call miss on 2026-12-07 (`/oversight`); A6 counts as met, spec 05 complete; ADR-0042 proposed.
~~~
~~~ new
- owner: accepted the call miss on 2026-12-07 (`/oversight`); A6 counts as met, spec 05 complete; ADR-0042 proposed.

### [ ] [needs-user-call] ADR-0047 (Proposed): accept the intraday opening-range test on past data, on your six terms of 2026-12-08? (29)
- category: product
- context: `docs/adr/0047-intraday-orb-test-on-past-data.md`; `docs/experiments/intraday-orb-test-2026-12-08.md` (fixed before any data is seen); plan spec 29; `docs/experiments/analysis-day-trader-skill-2026-12-08.md` section 4. ADR-0028 is not edited.
- default taken: none. Every chunk of spec 29 is held until you set ADR-0047 to Accepted. Only you set Accepted.

### [ ] [needs-user-call] Spec 29 question 1: the virtual account size for the intraday replay (29)
- category: money
- context: ADR-0024's $2,000 is the daily paper slice and does not bind a separate past-data test by itself; with whole shares and the 25% position cap a smaller account rounds more; plan spec 29, Open questions.
- options, smallest to largest: (a) $2,000, at most $500 a position; (b) $25,000, at most $6,250 a position; (c) $100,000, the paper account's balance, at most $25,000 a position.
- default taken: none. No favourite: this is about your own money (interview rules, rule 12). Chunk 29.10 is held on it.

### [ ] [needs-user-call] Spec 29 question 2: the risk per trade for the intraday replay, at or under the charter's 0.5% (29)
- category: money
- context: `CHARTER.md` s4 and ADR-0017 cap risk per trade at 0.5% of equity; the replay sizes each trade from its stop; plan spec 29, Open questions.
- options, least to most risk: (a) 0.25% of equity ($5 a trade on $2,000); (b) 0.5%, the ceiling ($10 a trade on $2,000).
- default taken: none. No favourite: risk is yours (interview rules, rule 12). Chunk 29.10 is held on it.

### [ ] [needs-user-call] Spec 29 question 3: should the intraday replay obey a cap of 3 day trades in 5 business days? (29)
- category: product
- context: a real margin account under $25,000 was limited this way (FINRA Rule 4210); a web check on 2026-12-08 found the cap replaced by an intraday margin rule from 2026-06-04 (FINRA Regulatory Notice 26-10, confidence 92); it is checked again before any real-money reading (first live stake $500, ADR-0006); plan spec 29, Open questions.
- options: (a) no cap, every scanned signal is traded; (b) the cap, at most 3 entries in any 5 business days.
- default taken: none. No favourite: it is a scope choice (interview rules, rule 12). Chunk 29.10 is held on it.

### [ ] [needs-user-call] Spec 29 question 4: can a pass of the intraday test count as charter stage 1 for a later real-money choice? (29)
- category: product
- context: `CHARTER.md` s5 stage 1 does not say whether a day-trading replay on IEX bars is that stage; ADR-0047 writes the default reading as "no, a later ADR must say so"; plan spec 29, Open questions.
- options: (a) no, a later ADR decides what a pass is worth; (b) yes, a pass is stage 1, like a daily rule's backtest.
- default taken: the default reading (a) until you answer. No favourite: it is your charter (interview rules, rule 12). It holds no chunk.

### [ ] [needs-user-call] Spec 29 question 5: IEX bars only, or Alpaca's free historical SIP bars, for the intraday test? (29)
- category: product
- context: `CHARTER.md` s3 reads "Free only (IEX data, GitHub Actions)"; Alpaca's Basic plan lists SIP history older than 15 minutes at no fee, while a paper-only account is entitled to IEX data only (`docs/experiments/analysis-day-trader-skill-2026-12-08/sources.md` item 4); IEX holds about 2.5% of trades; plan spec 29, Open questions.
- options: (a) IEX only, as the charter names it; (b) free historical SIP bars, if the account is entitled to them, recorded by a new ADR.
- default taken: 29.1 is built for IEX with the feed as a flag. No favourite: it is your charter (interview rules, rule 12). Chunk 29.10 is held on it.

### [ ] [needs-user-call] D?orb-universe: the intraday universe and the survivorship bias it keeps (29)
- category: engineering
- context: no dated list of listed stocks exists in the repo or in free data (`research/raw/29-historical-price-data.md`; `docs/specs/data-clock-gate.md:27`); plan spec 29, Design; the experiment entry, "The universe, and its bias".
- default taken: Alpaca's asset list, active and inactive, `us_equity`, NYSE, NASDAQ or AMEX, plain tickers, drawn once and frozen. The bias left (delisted names Alpaca does not hold) most likely pushes the result up; its size is not known. Confidence 45. Chunk 29.3 checks five delisted names and records the answer.

### [ ] [needs-user-call] D?orb-grid-dials, D?orb-scan, D?orb-tradable: the six versions and the morning scan (29)
- category: engineering
- context: plan spec 29, Design; the experiment entry, "The grid" and "The morning scan".
- default taken: range 5, 15 or 30 minutes x target 1R or 2R, stop at the range midpoint (confidence 60); stage 1 on daily bars ($5, $1,000,000 IEX dollar volume, the 20 largest gaps up), stage 2 at 09:35 on the rank sum of gap and relative volume, top 3 (confidence 50); a stock trades only with all its range bars; no end-of-day filter (confidence 50).

### [ ] [needs-user-call] D?orb-costs and D?orb-fills: intraday costs and fills (29)
- category: engineering
- context: `config/costs.yaml` was measured on SPY quotes only; plan spec 29, Design; the experiment entry, "Fills and costs".
- default taken: each fill pays the larger of `costs.yaml` and 10 bps half spread plus 5 bps slippage (`config/intraday_costs.yaml`, ASSUMPTION), gated at 1x and 2x (confidence 40); entry at the next bar's open, the stop first in a shared bar, a gap through the stop fills at the open, flat at 15:55 (confidence 75).

### [ ] [needs-user-call] D?orb-dsr-bar, D?orb-sizing, D?orb-cash-zero: how a pass is read (29)
- category: engineering
- context: ADR-0047 term 5 (the count is corrected for); ADR-0036 uses 0.95; plan spec 29, Design.
- default taken: a version passes the three limbs at 1x and 2x and has a Deflated Sharpe of at least 0.95 with N from the intraday list, 6 here (confidence 55); whole shares from the stop, through the governor with `config/limits.yaml` unchanged (confidence 60); cash at zero in the gated run, T-bill beside (confidence 60).

### [ ] [needs-user-call] D?orb-attempt-list, D?orb-store, D?orb-where-run, D?orb-calendar, D?orb-adjust, D?orb-entry-id: where the intraday work lives and runs (29)
- category: engineering
- context: ADR-0047 ("kept apart from the daily work"); plan spec 29, Design and Contracts.
- default taken: attempts in `results/intraday/attempts.jsonl`, refused by the daily registry (75); bars in `data/intraday/`, out of git (70); one command on your machine, no workflow (65); XNYS from `exchange_calendars` (75); split-adjusted bars (70); entry id I-0001 on its own list (70).
~~~

## Decisions
- **D?orb-grid-dials** · 2026-12-08 · (proposed) The intraday grid varies the range length (5, 15, 30 minutes) and the target (1R, 2R); the stop stays at the range midpoint. *Why:* the pack's two main settings with written defaults; the owner was shown 3 x 2 (spec 29).
- **D?orb-scan** · 2026-12-08 · (proposed) The morning scan takes the 20 largest gaps up on daily bars, then the top 3 by the rank sum of gap and relative volume at 09:35. *Why:* mechanical, price and volume only, one list for all six versions (spec 29).
- **D?orb-tradable** · 2026-12-08 · (proposed) A version trades a scanned stock only with all its range bars; a missing bar fills nothing; no end-of-day filter. *Why:* thin IEX bars, and no choice of days by their future (spec 29).
- **D?orb-universe** · 2026-12-08 · (proposed) Alpaca's asset list, active and inactive, NYSE, NASDAQ or AMEX, drawn once and frozen. *Why:* the least biased list buildable free; the bias left is stated (spec 29).
- **D?orb-adjust** · 2026-12-08 · (proposed) Intraday and daily bars are split-adjusted only; SPY is the verified daily file. *Why:* true share counts, no fake gaps on split days (spec 29).
- **D?orb-costs** · 2026-12-08 · (proposed) Each intraday fill pays the larger of `costs.yaml` and 10 bps half spread plus 5 bps slippage, at 1x and 2x. *Why:* `costs.yaml` was measured on SPY only (spec 29).
- **D?orb-fills** · 2026-12-08 · (proposed) Entry at the next bar's open; stop first in a shared bar; a gap through the stop fills at the open; flat at 15:55. *Why:* no fill at a price already gone (spec 29).
- **D?orb-sizing** · 2026-12-08 · (proposed) Whole shares from the stop distance, cut to the cap and cash, through the governor with `config/limits.yaml` unchanged. *Why:* the charter's limits, read not written (spec 29).
- **D?orb-cash-zero** · 2026-12-08 · (proposed) Cash earns nothing in the gated intraday run; a T-bill variant is reported beside. *Why:* the basis of the 2016-2024 daily grids (spec 29).
- **D?orb-dsr-bar** · 2026-12-08 · (proposed) An intraday version also needs a Deflated Sharpe of at least 0.95, N from the intraday list. *Why:* the repo's own count correction, the value ADR-0036 uses (spec 29).
- **D?orb-attempt-list** · 2026-12-08 · (proposed) Intraday attempts go to `results/intraday/attempts.jsonl`, which `engine.trials.check` refuses. *Why:* ADR-0047 term 3, a separate list (spec 29).
- **D?orb-store** · 2026-12-08 · (proposed) Intraday bars live in `data/intraday/`, out of git; hashes and results in `results/intraday/`. *Why:* a few hundred MB (spec 29).
- **D?orb-where-run** · 2026-12-08 · (proposed) The intraday run is one command on the owner's machine; no workflow. *Why:* ADR-0014 allows heavy runs there; the keys are already there (spec 29).
- **D?orb-calendar** · 2026-12-08 · (proposed) Intraday sessions and early closes come from `exchange_calendars`; tests skip without it; the run refuses. *Why:* the repo's existing use (spec 29).
- **D?orb-entry-id** · 2026-12-08 · (proposed) The intraday entry is `docs/experiments/intraday-orb-test-2026-12-08.md`, id I-0001, on its own list. *Why:* it takes no number of the daily register (spec 29).
