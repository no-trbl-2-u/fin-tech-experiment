# Round 8: the day-trading paper stage (2026-12-10)

Asked through the question dialog on 2026-12-10, after round 7 the same day. Answers are the owner's, as given. All are reversible. The owner asked for the questions ("ask me the four paper-stage questions now").

## Bundle 1: the four open items of ADR-0048

| # | Question | Answer |
|---|---|---|
| 1 | How large should the day-trading paper pot be inside the Alpaca paper account? | Its own virtual $2,000 (Claude's favourite, confidence 75). |
| 2 | Which loss limits should day-trading paper orders obey? | The owner asked back: "Can you explain a little about this (ELI5)". Explained in chat; re-asked as item 5. |
| 3 | What should send the day-trading paper orders during the trading session? | The owner asked back: "I'm confused, isn't the day trader just AI making my trades throughout the day?" Explained in chat (the pack is AI helping a person who approves each order; plan 29 is a fixed rule in code); re-asked as item 6. |
| 4 | Which live price feed should the day-trading paper stage use? | Free IEX real-time (Claude's favourite, confidence 65). |

## Bundle 2: the two re-asked

| # | Question | Answer |
|---|---|---|
| 5 | Which loss limits should day-trading paper orders obey? | Same as the test: 0.5% risk per trade ($10 on $2,000), at most 3 trades a day, $500 per position, the charter's drawdown stops (Claude's favourite, confidence 75). |
| 6 | What should decide and send the day-trading paper orders? | "AI picks trades in a Claude session". (Claude's favourite was the fixed rule sent by a GitHub job, confidence 60. The option said: a session open all market day, daily allowance use, no past-data test behind it.) |

## Bundle 3: what the AI answer opens

| # | Question | Answer |
|---|---|---|
| 7 | Who starts the AI day-trading paper session each market morning? | "A schedule starts it". (Claude's favourite was the owner starting it, confidence 60. The option said: that is unattended AI, which ADR-0020 rules out; needs a new ADR.) |
| 8 | What may the AI read when it picks day trades? | Typed by the owner: "Is it possible to run a sim with each? But for now, Process plus news and fillings". Read as: prices plus news and filings for now, and a comparison of the two wanted. (Claude's favourite was prices and volume only, confidence 65. The option said: reverses ADR-0012; needs a new ADR.) |
| 9 | How should the AI use the day-trader-skill pack's method? | Pack's steps, our checks (Claude's favourite, confidence 60). |

## What follows

- The answers are written as ADR-0049 (Proposed). It changes three accepted ADRs for the day-trading paper stage only (0020 item 5, 0012, 0028 item 5), so nothing is built on it until the owner accepts it.
- "A sim with each": a past-data simulation of an AI that reads news is not valid, because the model has seen that period (`CHARTER.md` s5 stage 2: AI is scored only on data after its training cutoff). The comparison can only run forward, on paper. Filed as Q-R8-1 in `docs/QUESTIONS.md`.
- Answer 9 replaces the engineering decision queued in round 7 (the pack as a reference only) for the paper stage. Plan 29's past-data test of the fixed rule is unchanged.
