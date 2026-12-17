# Round 18 (2026-12-17): relaxing the risk rules

Asked in a cloud session. The owner wrote: "Let's also discuss how we can relax the rules around the risk. Provide me a Claude artifact visually explaining how each risk could effect the trading and provide a questionaire at the bottom for me to amend all the risk decisions."

So the eleven questions were asked inside a Claude artifact page ("Risk dials"), not as question dialogs, at the owner's request. The owner pasted the page's answer text into chat. Two follow-ups and the play-back were then asked as one question dialog.

Misses against `docs/interview/RULES.md`, recorded as they happened:

- Rule 5: the eleven questions were a form on a page, not dialogs (the owner asked for that). Rule 10: eleven questions in one sitting, then three dialogs, not three bundles.
- Rule 8: question 1 had four options then, five after the fix below.
- Question 1's first option, "More of each pot invested", had two meanings (in the market; not earning $0), and its text named only the ETF dials although the stock and crypto dials serve the same goal. The owner asked whether the answer changed anything; it changed no dial and no recommendation. The owner then wrote: "Do the fix, split 'invested' into the two meanings". The page was changed (the goal now marks the options that move toward it, and the option is split), and the meaning was asked again in the dialog.
- Rule 13: no first instinct was asked for before the drawdown question, the one tagged hard to reverse. The owner kept the numbers as they are.
- Rule 23: no pre-mortem. Every change taken is reversible on paper; no stop conditions were set beyond the ones the two ADRs already carry.
- In chat before the page, Claude said the crypto pot's planned loss a trade was "$3 to $5" and that fees outweighed it. Wrong. The ledger gives about $6.60 planned loss at the stop and $4.82 of fees a round trip at the 50% cap. Corrected in chat before the owner answered; the page showed the right figures.
- The figures on the page were worked out by one agent and checked by a browser run of the page, not rebuilt by a second agent.

Facts given to the owner on the page, each from the ledgers to 2026-12-17 or a stored result:

- Daily ETF: pot $1,994.70, $495.51 in QQQ (25%). QQQ's 21-day volatility 40.2% a year, so the 15% target wants 37.3% and the 0.25 step rounds it down to 25%. About $1,500 idle, earning $0.
- Stock day trader: pot $1,985.23; 16 closed trades, 7 won, -$14.77; the $10 risk rule set the size of 17 of 17 buys; the 50% cap never did; worst day -$24.68 against a $60 daily stop.
- Crypto day trader: pot $1,887.84; 12 closed trades, 2 won, -$112.16, of which about $58 fees; the 50% cap set the size of 12 of 13 buys; the broker failure of 13 Dec cost -$48.84.
- The same trades at other sizes (each trade's own result scaled to the size the dial gives; not a forecast): stock risk 0.75% -$22.61, 1.0% -$34.50; crypto cap 25% -$55.91, 100% -$194.64.
- Volatility targets on 2016 to 2024 (experiment 0026; SPY 14.93% a year): 15% gives 13.99% and a worst-days ratio of 0.74; 18%, 20% and 22% give 15.17%, 16.51% and 17.92% and fail the worst-days limb (0.821, 0.865, 0.932 against 0.75).
- The T-bill fund on 2016 to 2024: about 14.0% to 14.6% a year for the rule in force (ADR-0043).
- No pot is near a drawdown line: ETF -0.3%, stock -1.8%, crypto -5.6% below its peak; half size at -15%, halt at -22%; the gate's ceiling is 25.3%.

## The eleven questions (the page)

Each decision carried a marked favourite with its reason, a confidence and what would change it, a "Not sure yet" option, a reversible tag and a knob line. "Rec." is the favourite.

| # | Question | Options shown | Answer |
|---|---|---|---|
| 1 | What should relaxing the rules get you first? (a fact about the owner; no favourite) | More of each pot invested; a bigger result on each trade; proof sooner, more trades; smaller losses while the tracks prove themselves. | "More of each pot invested". Asked again as question 12. |
| 2 | Daily ETF: which volatility target should the paper rule use? Knob: yes. | Keep 15% (Rec., confidence 70); 18%; 20%; 22%; own number. | "Keep 15%". |
| 3 | Daily ETF: should the weight round down in finer steps? Knob: yes. | Keep 25-point steps; simulate 10 and 5 first, decide after (Rec., confidence 75); switch paper to 5-point steps now. | "Simulate 10 and 5 first, decide after". |
| 4 | Daily ETF: should idle cash sit in a T-bill fund (ADR-0043)? Knob: no. | Accept ADR-0043 (Rec., confidence 80); keep cash at $0. | "Accept ADR-0043". |
| 5 | Stock day trader: how much of the pot may one trade lose? Knob: yes. | Keep 0.5%, $10 (Rec., confidence 75); 0.75%, $15; 1.0%, $20; own number. | "Keep 0.5% ($10)". |
| 6 | Stock day trader: how large may one position be? Knob: yes. | Keep 50%, $1,000 (Rec., confidence 85); 100%; 25%; own number. | "Keep 50% ($1,000)". |
| 7 | Crypto day trader: how much of the pot may sit in one coin? Knob: yes. | 25%, $500 (Rec., confidence 70); keep 50%; 100%; own number. | "25% ($500)". |
| 8 | Crypto day trader: how much of the pot may one trade lose at its stop? Knob: yes. | Keep 0.5% (Rec., confidence 80); 0.25%; 1.0%; own number. | "Keep 0.5%". |
| 9 | Every pot: at what loss in one day do new buys stop? Knob: yes. | Keep 3%, $60 (Rec., confidence 80); 5%; 2%; own number. | "Keep 3% ($60)". |
| 10 | Every pot: when does a falling pot trade at half size, and when does it halt? Knob: yes. Hard to reverse on a live track. | Keep -15% and -22%, and write them into the limits file (Rec., confidence 80); loosen to -20% and -27%; tighten to -10% and -15%. | "Keep −15% and −22%, and write them into the limits file". |
| 11 | Every pot: are the order limits real limits or stand-ins? Knob: order size yes, orders a day no. | They are limits: keep both, fix the charter's wording (Rec., confidence 85); they are stand-ins: I will set new numbers. | "They are limits: keep both, fix the charter's wording". |

The owner chose the marked favourite on all ten decisions.

## The dialog: the goal again, the play-back, the limits file

| # | Question | Options shown | Answer |
|---|---|---|---|
| 12 | Your goal answer was "More of each pot invested". Which meaning do you want recorded? (No favourite: a fact about the owner.) | No cash earning $0; more in the market; both. | "Both". |
| 13 | Play-back: accept ADR-0043 (T-bill fund), accept ADR-0063 at 25% crypto cap, 6 keeps, step simulation, charter s9 order-limits line removed. Record it? | Correct, record it (Recommended, confidence 90); correct, keep ADRs Proposed; something is wrong. | "Correct, record it (Recommended)". |
| 14 | `config/limits.yaml` is your file; agents may not edit it. May I write these lines in the same pull request? | Both edits: the 4 drawdown keys and BIL on the cap-exempt list (Recommended, confidence 85); drawdown keys only; neither, I edit it myself; not sure yet. | "Both edits (Recommended)". |

Question 12's "Both" option read: "Recorded as two goals. The T-bill fund serves one now; the in-market goal is parked until the 30-trade evidence your keeps wait on."

## The weight step, after the simulations

The first dialog for question 15 closed unanswered when the session's worker restarted. Nothing was recorded, and the same question was asked again unchanged.

| # | Question | Options shown | Answer |
|---|---|---|---|
| 15 | Step simulation is done (experiment 0030, 2016-2024, SPY 14.93% a year). Which QQQ weight step should the paper ETF rule use? | Keep 25, run 2 more sims (Recommended, confidence 60); switch paper to 10-point steps; switch paper to 5-point steps; not sure yet. | "Keep 25, run 2 more sims (Recommended)". |
| 16 | Both extra simulations ran (experiment 0031). The two periods disagree on finer steps. Which QQQ weight step should the paper ETF rule use? | Keep 25-point steps (Recommended, confidence 70); switch paper to 10-point steps; switch paper to 5-point steps; not sure yet. | "Keep 25-point steps (Recommended)". |

Figures in question 16's options, from experiment 0031: step 0.25 gives 11.78% a year and a largest drop of 25.5% on 1987 to 2015, and 14.60% with a worst-days ratio of 0.739 on 2016 to 2024 with cash at the T-bill rate; step 0.10 gives 11.82%, 37.1%, 15.70% and 0.783; step 0.05 gives 12.11%, 39.0%, 16.05% and 0.799. Dollars in QQQ on 2026-12-17: $499, $598 and $698.

## What came of it

- **Goal, as the owner gave it:** more of each pot at work, in both senses. "No cash earning $0" is served by ADR-0043. "More in the market" is parked as Q-R18-1: the owner kept the ETF target, the stock risk a trade and went down, not up, on the crypto cap.
- **ADR-0043 is Accepted** (answer 4, confirmed by answer 13). Spec 23 leaves the Held lane. BIL is on the position-cap exempt list in `config/limits.yaml` (answer 14) and in `CHARTER.md` s4.
- **ADR-0063 is Accepted with 25%**, the owner's number (answer 7, confirmed by answer 13). `config/crypto_daytrade.yaml` carries 25; the cap is $500 on a $2,000 pot. ADR-0056 stays Proposed and in force for the rest.
- **Kept, no change:** the ETF target 15% (ADR-0030 rule in force); stock risk a trade 0.5% and position cap 50% (ADR-0049, ADR-0053); crypto risk a trade 0.5% (ADR-0056 item 5); the daily loss stop 3% and the drawdown lines -15% and -22% (ADR-0038).
- **The drawdown numbers are keys in `config/limits.yaml`** (answers 10 and 14): 15, 10, 22 and 0.5, the numbers the code carried. No behaviour changes.
- **The order limits are limits** (answer 11): `CHARTER.md` s9 no longer lists them as not decided, and s4 carries them with ADR-0027. The charter is re-signed by the owner merging the pull request.
- **The step simulation ran** (answer 3): experiment 0030. Steps of 0.10 and 0.05 give 15.20% and 15.58% a year on 2016 to 2024 against SPY's 14.93% and the stored rule's 13.99%; both pass the drop limb and fail the worst-days limb (0.784 and 0.799 against 0.75). No row passes the gate. The owner then asked for two more runs (question 15): experiment 0031, the same steps with cash at the T-bill rate and on the 1987 to 2015 history. There every row passes the gate, and the finer steps add 0.04 and 0.33 of a point a year while the largest drop goes from 25.5% to 37.1% and 39.0%.
- **The weight step stays 0.25** (question 16). No rule, config or code changes for it. Q-R18-2 is closed.

Not asked and not decided: the stock pot's and the crypto pot's idle cash (ADR-0043 covers the daily run's sleeve); a change to the gate's worst-days limb; anything for real money.

## Acceptance

The two ADRs are marked Accepted on the owner's words above (answers 4, 7 and 13), as ADR-0062 and ADR-0066 were on words in chat. The charter and limits-file changes take effect when the owner merges the pull request that carries this file.
