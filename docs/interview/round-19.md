# Round 19 (2026-12-17): an options spread track on paper

Asked in a cloud session's chat, as question dialogs. The dialogs and the explainer page called it "round 18"; another session's round of the same day took that number (pull request 292), so this file is round 19.

Why the round was run: the owner asked "How difficult would it be to add an 'Options trader' track", was asked which shape was meant, and chose "Spreads (two legs)". The owner then asked to "start the interview round for the options spread track (paper)" and to "recommend items at medium-high risk and most money remaining invested". Every favourite below was set by that steer. Claude read "most money remaining invested" as "most of the pot sits in open positions" (confidence 70) and said so in question 12.

All twelve decisions are reversible: paper only, and nothing is sent to a broker by any of them. So no first instinct was asked for (rule 13) and no pre-mortem was run (rule 23). The decisions are Proposed in ADR-0069 and none is in force until the owner accepts it.

## Facts given to the owner before the questions

In chat and in two pages (Claude artifacts "Options spread track difficulty" and "Round 19 options spread explainer", titled round 18 when the owner saw it; both private to the owner):

- Options are in scope for the simulator and for paper (`CHARTER.md` s2, ADR-0010). The Alpaca paper account has options level 3, which allows spreads (account read 2026-12-17).
- The simulator fills one option at a time, bought only (`engine/broker.py`). The governor refuses a sale of more than is held (`engine/governor.py`, `allow_short: false`), so it refuses the sold leg of a spread today.
- Alpaca option orders: market and limit only, good for the day only, no stop order. A two-leg spread is one limit order. From 15:30 New York time on expiry day Alpaca stops new orders and may close or exercise positions (Alpaca docs, `options-trading-overview` and `options-level-3-trading`, read 2026-12-17; confidence 85).
  - Corrected after the round, from the Trading API page (`options-trading`, read 2026-12-17): an option order may also be good until cancelled, and a single option can carry a stop order. A two-leg spread cannot, so the exits of a spread are still watched by the session. No answer rests on the difference.
- Prices from Alpaca's free option feed, SPY at 717, read 2026-12-17 18:10 UTC, bought at the ask and sold at the bid:
  - Expiry 2027-01-15 (29 days), strikes $5 apart. Debit spread, buy the 717 call and sell the 722 call: pay $290, lose at most $290, gain at most $210, breaks even at 719.90. Credit spread, sell the 705 put and buy the 700 put: collect $145, lose at most $355, breaks even at 703.55.
  - Expiring the same day, strikes $1 apart, 717 and 718 calls: $47.
  - Strikes $1 apart, 29 days: $35 for the 717 and 718 calls, $100 for the 716 and 717 calls. A spread $1 wide cannot be worth more than $100, so the feed's quotes are off by about as much as the spread is worth.
- The pot's move on a day SPY goes 1% the wrong way: about 15% of the money in near-the-money debit spreads, about 9% for the credit spread above. From the same feed's deltas, one reading, every spread pointing the same way, a straight-line estimate (confidence 60).
- The charter's limits (`CHARTER.md` s4): 0.5% risk a trade ($10 on $2,000), a 3% daily loss stop ($60), exposure cut to half at 15% below the peak, a halt at 22% below the peak ($440).

## Bundle 1: what is allowed

| # | Question | Options shown | Answer |
|---|---|---|---|
| 1 | May it sell an option when a bought option in the same spread covers it? (Knob: no) | Yes, inside a spread (Recommended, confidence 85; changes if paper shows assignments the code cannot handle): needed for any spread, changes ADR-0010's no-shorting line for this pot only. No sold options: the track becomes single bought calls and puts. Not sure yet. | "Yes, inside a spread". |
| 2 | Which kinds of two-leg spread may it open? (Knob: yes) | Debit and credit (Recommended, confidence 55; changes if credit losses dominate on paper): both styles, adds a collateral check to the build. Debit only: $290 to make at most $210, smallest build. Credit only: collect $145, lose at most $355. Not sure yet. | "Debit and credit". |
| 3 | How long may a spread be held? (Knob: yes) | Days to weeks (Recommended, confidence 65; changes if gaps cause most losses on paper): expiry 2 to 6 weeks out, closed before expiry day, overnight gaps hit the pot. Same day only: flat by 15:50, cash every night. Expires today allowed: about $47 for a spread $1 wide, all or nothing by 16:00; research says retail lost money on these (confidence 55). Not sure yet. | "Days to weeks". |
| 4 | Which underlyings may it trade spreads on? (Knob: yes) | ETFs + liquid stocks (Recommended, confidence 55; changes if stock-option costs eat the gains on paper): SPY, QQQ, IWM plus the most-traded stock options, by a volume floor. SPY, QQQ, IWM only: tightest prices, the model was fitted on SPY only. Any stock with options: the average retail option spread is 12.6% (confidence 92). Not sure yet. | "ETFs + liquid stocks". |

## Bundle 2: the pot and its limits

| # | Question | Options shown | Answer |
|---|---|---|---|
| 5 | How much virtual money is in its pot? (Knob: no) | $2,000 (Recommended, confidence 75; changes if that proves too coarse on paper): same as each other track, one SPY spread $5 wide is 15% to 18% of the pot. $5,000: 6% to 7%. $10,000: 3% to 4%. Not sure yet. | "$2,000". |
| 6 | What is the most one spread may lose, as a share of the pot? (Knob: yes) | 5%, $100 (Recommended, confidence 55; changes if paper losses come in runs longer than 5): 5 losing spreads in a row reach the 22% halt. 2.5%, $50: 9 in a row; only the narrowest spreads fit. 10%, $200: 3 in a row. Not sure yet. | Typed: "5, 100, 2000 but note in the plot that if it's not too much compute power, I'd love to see in the data what 'could have been' if these numbers were different". |
| 7 | How much of the pot may sit in open spreads at once? (Knob: yes) | 75%, $1,500 (Recommended, confidence 50; changes with the first month's real daily swings): a 1% wrong-way SPY day is about -$225 (11%), a 2% day reaches the 22% halt, if all spreads point one way. 50%, $1,000: about -$150 (7.5%), a 2% day about 15%. 90%, $1,800: about -$270 (13.5%), a 2% day about 27%. Not sure yet. | "75%, $1,500". |
| 8 | At what one-day loss are new spreads blocked for the day? Charter: 3%. (Knob: yes) | 10%, $200 (Recommended, confidence 45; changes with measured daily swings): about one ordinary wrong-way day at 75% invested; closing stays allowed; the halt stays 22%. 6%, $120: would block on roughly half of wrong-way days. 3%, $60: no charter change, would block on most wrong-way days. Not sure yet. | "10%, $200". |

## Bundle 3: method and cost

| # | Question | Options shown | Answer |
|---|---|---|---|
| 9 | Who picks the spreads? (Knob: no) | AI session, daily (Recommended, confidence 75; changes if usage runs short): a scheduled Claude session each market day, the governor checks every order, a third daily session on the usage allowance. Fixed rule: no AI usage, testable on past data. Not sure yet. | "AI session, daily". |
| 10 | What is built first, paper orders or a past-data test? (Knob: no) | Paper orders first (Recommended, confidence 70; changes if a fixed rule is chosen): first paper order after about 2 to 3 build days. Past-data test first: about 4 to 6 build days before any paper order. Both at once: as crypto did, most build time in total. Not sure yet. | "Both at once". (Not the favourite.) |
| 11 | Which option price feed does it read? (Knob: no) | Free feed, $0 (Recommended, confidence 65; changes if paper fills sit far from the feed's prices after a month): quotes are altered. Paid feed, $99 a month: real quotes, needs a charter change and an answer to Q7. Not sure yet. | "Free feed, $0". |
| 12 | What happens to pot money not in spreads, about $500 at 75% invested? (Knob: yes) | Stays cash (Recommended, confidence 60; changes if the steer "most money remaining invested" meant this cash too): earns nothing, no extra build. T-bill fund (BIL): as ADR-0043 proposes for the daily track, adds a stock holding and two build chunks. Not sure yet. | "Stays cash". |

## Play-back

The twelve answers and six assumptions were listed in chat and put to the owner in a fourth dialog. Answer: "All right, record it". The assumptions:

- A. Both legs share one expiry and differ only in strike.
- B. The 15% cut to half and the 22% halt stay as the charter has them.
- C. The yardstick is the charter's SPY gate.
- D. "Liquid stocks" is a volume floor that the plan sets.
- E. The past-data test covers a written rule, because an AI cannot be scored on past dates.
- F. Real money for this track is not decided.

## Where the figures came from, and how sure they are

- The spread prices and the deltas are one reading of Alpaca's free feed. No second agent rebuilt them before the dialogs (round 16 feedback asks to say so).
- The build days (2 to 3, 4 to 6) are Claude's estimates from the crypto paper stage, 11 chunks (`plan/37-crypto-day-trading-paper-stage.md`); confidence 35 to 40.
- Question 8's "roughly half" and "most" were not measured. They assume SPY's usual daily move is about 1% and every spread points one way (confidence 30 to 55). The first month of paper marks replaces them.
- Question 6 said the narrowest spreads lose at most "$35 to $65"; question 11 said one spread "read $35 to $100 by strike". Both come from the readings above. The $100 reading is a feed error, not a price.

## Misses against `docs/interview/RULES.md`

- The knob line said yes or no and not why (round 4 feedback asks for the reason).
- The play-back was a fourth dialog (rule 10 says about three).
- No stop conditions were asked for (rule 24). The charter's apply: the halt at 22% below the peak, and the paper stage's gross-failure check (`CHARTER.md` s5 stage 3).
- Whether the AI session may read news and filings was not asked. It is Q-R19-2.

## What follows

- ADR-0069 (Proposed) records the answers. Only the owner accepts it. The charter lines it touches are listed in its Consequences and change only when it is accepted.
- No plan spec exists yet. A plot of this track carries the owner's note from question 6: show in the data what the results would have been at other limit numbers, if the compute is cheap.
- `docs/QUESTIONS.md`: Q-R19-1 (real money for a fourth track) and Q-R19-2 (news and filings).
- `docs/GLOSSARY.md`: call, put, strike, expiry, leg, spread (options), debit spread, credit spread, assignment.
