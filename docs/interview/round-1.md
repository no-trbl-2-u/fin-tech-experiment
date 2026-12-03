# Round 1: goal and money (2026-12-02)

Asked through the question dialog. Answers are the owner's, as given. Playback confirmed by the owner the same day ("Record as is").

| # | Question | Answer |
|---|---|---|
| 1 | Comprehension check: what did the research find about AI agents against an index fund? | First "Not sure yet" (twice). After the explainer page: "No proof agents win". Correct. |
| 2 | Budget: the most real money that will ever go into this experiment? | $2,000. (Offered: $500, $2,000, $5,000, not sure yet.) |
| 3 | Top-ups after losses? | "I'll refill as seen fit". (Offered: never; once, by a new ADR; any time; not sure yet.) |
| 4 | Permanent stop: total dollars lost at which the experiment ends for good? | $2,000. (Offered: $1,000, $2,000, $4,000, not sure yet.) |
| 5 | Recovery maths: what gain is needed after a 50% fall? | First "Not sure yet", then "I don't fully understand this question", then "50% gain" after the explainer page. After a text diagram: "+100%". Correct. |
| 6 | Paper-trading period before real money? | "1 month, but this is a top priority for me". (Claude's favourite: 3 months, confidence 60.) |
| 7 | Which part is the priority? | "We're going to start paper trading ASAP (maybe by tomorrow). And then I want to wait a while before we do real trades (maybe a whole month). But getting an engine going is my top priority" |
| 8 | First live stake out of the $2,000? | $500. (Offered: $200, $500, $2,000, not sure yet.) |
| 9 | Monthly ceiling for data, hosting and AI costs? | "You can use about half of my Claude ultra usage a week, so that's quite a bit of tokens. Data and hosting, we'll talk about when we get there" |
| 10 | Build a paper-only engine on Alpaca now, before the charter? | Build now, paper only. (Claude's favourite, confidence 75.) |
| 11 | Which index fund is the benchmark? | S&P 500 (SPY/VOO). (Claude's favourite, confidence 80.) |
| 12 | What does "beat the index fund" mean? | Same return, smaller drops. (Offered: higher return after costs; same return, smaller drops; higher return and smaller drops; not sure yet.) |
| 13 | If no strategy ever beats the index fund? | Keep testing, no money. (Offered: hold the index instead; keep testing, no money; stop entirely; not sure yet.) |
| 14 | How do the $2,000 stop and refills interact? | $2,000 lost total, ever. |

## Said outside the dialog

- "Let's make sure the 'success' of the simulators (and then the paper trader ...) is dependent upon the index funds. I'm not trading a dime until we beat the index funds"

## Explainer used

Page "Losses and Agents" (claude.ai artifact, private): recovery maths and the AI-agent evidence from `research/verify/V5-strategy-edge.md`.

## Outcome

- Proposed: ADR-0005 (money), ADR-0006 (first live stake), ADR-0007 (index gate), ADR-0008 (paper engine before charter), ADR-0009 (AI usage budget).
- Open: Q7, Q8, Q9 in `docs/QUESTIONS.md`.
