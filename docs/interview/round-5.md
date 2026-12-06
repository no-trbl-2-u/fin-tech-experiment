# Round 5: options fills and the QuantConnect cross-check (2026-12-06)

Asked through the question dialog, for the open questions of plan specs 05 and 06. Answers are the owner's, as given. The owner asked to go through the choices again one at a time after a visual explainer (claude.ai artifact "Round 5 choices"); every first answer was kept, so the one-at-a-time answers are the record.

All five are reversible. None needed a first-instinct question (RULES 13).

## Bundle 1: spec 05, options fill model

| # | Question | Answer |
|---|---|---|
| 1 | Where should the simulator's option prices come from, within free data only? | Both: model prices for long backtests, Alpaca's free indicative quotes from February 2024 to check the model (Claude's favourite, confidence 60). Kept on the 1:1 pass. |
| 2 | At what price does a simulated option order fill? | Far side: buy at the ask, sell at the bid, plus fees (Claude's favourite, confidence 65). "Yes to knob." Kept on the 1:1 pass. |
| 5 | Expiry and fees, as Claude assumed: in the money pays its difference, out of the money is worth $0; no commission, a few cents a contract in regulatory fees. | "Yes, both hold." |

## Bundle 2: spec 06, QuantConnect cross-check

| # | Question | Answer |
|---|---|---|
| 3 | How should a finalist be re-run on QuantConnect, within free tools only? | Free cloud: Claude writes the port, the owner pastes it into QuantConnect's free web editor and runs it, about 10 minutes per finalist (Claude's favourite, confidence 65). Kept on the 1:1 pass. |
| 4 | How big a gap between QuantConnect's result and ours blocks a finalist until it is explained? | More than 1 point a year of return, or more than 3 points of largest drop (Claude's favourite, confidence 55). "Your recommendation, yes to knob." Kept on the 1:1 pass. |

## Facts given before asking

- Alpaca's free options data is the indicative feed, derived from OPRA and not real quotes; history starts February 2024 (docs.alpaca.markets/us/docs/historical-option-data, read 2026-12-06). Tuning data ends 2024-12-02, so about 10 months overlap.
- QuantConnect: Free plan $0 with one cloud backtest node; local LEAN CLI needs a paid organisation; Researcher $84 a month (`research/raw/19-lean-quantconnect.md`). `CHARTER.md` s3 allows free tools only.
- Retail option spreads average about 12.6% (`research/raw/41-options-evidence.md`).

## Knob status

| Item | Dashboard knob? |
|---|---|
| Option price source | No |
| Option fill price | Yes (owner) |
| QuantConnect method | No |
| QuantConnect gap limit | Yes (owner) |

## Play-back

Decided: the five answers above. Open: nothing. Assumed: nothing beyond item 5, which the owner confirmed.

## Records

- ADR-0040 (Proposed): options fill model, from items 1, 2 and 5.
- ADR-0041 (Proposed): QuantConnect cross-check method and gap limit, from items 3 and 4.
