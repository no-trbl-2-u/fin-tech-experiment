# Round 3: limits, gates, pre-mortem, plan (2026-12-03)

Asked through the question dialog, except the pre-mortem and the plan instinct, which were asked in plain chat first (RULES 13, 23). Answers are the owner's, as given. The owner chose "Record as is".

## Bundle 1: dollar limits

| # | Question | Answer |
|---|---|---|
| 1 | Comprehension check: a $20 daily stop triggered every day; days until $500 is gone? | 25 days. Correct. |
| 2 | Largest share of the account one position may hold? | "I'll say 25% for now, but we can turn this into a dial on the dashboard" |
| 3 | Most one trade may lose if exited at its planned exit? | "Not sure, let's go with 0.5% but we can turn this into a dial on the dashboard" |
| 4 | Dollars lost in one day that stop new orders for that day? | "Not sure yet, let's go with 10%, but this would also make a great dial for the dashboard" |
| 5 | Follow-up: the 25% cap blocks the one-fund SPY control. How to handle it? | Exempt broad index ETFs. |
| 6 | Follow-up: daily stop as 10% of equity or a fixed $50? | 10% of equity. |

## Bundle 2: what counts as passing

| # | Question | Answer |
|---|---|---|
| 7 | Q8: should the S&P 500 test replace the savings-account goal or sit beside it? | Index test only. |
| 8 | How many points a year behind the S&P 500 may a passing strategy be? | 0 points. |
| 9 | A passing strategy's largest drop must be at most what share of the S&P 500's? | 75% of index drop. |
| 10 | How much of the newest data is held back? | 2 of 5 years (Claude's favourite, confidence 45). |

## Bundle 3: pre-mortem, plan, stop conditions

Question 11, pre-mortem, plain chat: "It is June 2027 and the experiment failed badly. What happened?" Owner's reasons, as given:

- I thought too small and didn't expand the simulation enough
- I wasn't able to determine a means of refining the engine architecture better
- I fell behind on AI technology and wasn't using the latest tools
- I wasn't able to refine and enhance the AI agents/skills/memory/etc. enough to use the engine well enough
- I didn't invest enough money to start with
- I didn't do enough research about the stock market and gambled on something I didn't understand
- I didn't ask enough questions as to the state of our simulator before we went live
- The stock market just doesn't do well enough and I never invested enough money to short companies
- Crypto ends up taking a plunge in general
- "I'm sure there's more but all these come to mind. I'm noticing almost all of these reasons are on me"

Claude then added: a lucky pass after many tries; paper looking better than live; an unattended bug or outage; attention fading; no end date; refills after losses.

| # | Question | Answer |
|---|---|---|
| 12 | Which two failure themes become warning signs with stop rules? | Engine/AI not good enough; Drift: no attention, no end. |
| 13 | Plan instinct (plain chat, before options) | "I'm not smart or educated enough on the matter to decide rules first. I want to build everything that is deterministic first. All the infrastructure that will be needed if I want to eventually have this 'simulator dashboard with knobs representing variables' idea I'm shooting for as a means for this daily (for now, weekly later, eventually monthly) check-in." |
| 14 | Which approach is built first? | "'Same, plus AI trial on paper' is what I'm leaning towards", with a question about the API key and the owner's check-in design (below). |
| 15 | Plan as clarified: infrastructure + dial-dashboard check-ins, plus an AI paper trial inside sessions (no API key, no unattended AI). Record? | Yes, record it. |
| 16 | Dashboard shows only tuning years; the 2 held-back years are used once on one finalist. | Agree. |
| 17 | Loss on the first $500 real stake that sends trading back to paper? | $125 lost. |
| 18 | First review date if nothing has passed? | 3 months after the charter is signed. |
| 19 | At the review date with no pass, what happens? | Re-scope. |

The owner's check-in design, as given: "Before the check-ins the simulators are run with several different variable combinations for you to collect the data. During the check in, you create a claude dashboard artifact where the knobs represent the variables. There can be a section in the artifact with 'This is what did the best and why I think that is'. And then alongside the artifact, you can ask me whatever questions you think would be important for the check-in"

## Explained in the round

- The governor is code, not a person (`engine/governor.py`).
- An API key and separate API billing are needed only for Claude to run unattended outside a session (confidence 85, not checked).
- Every knob combination is one attempt (ADR-0011).

## Outcome

- Proposed: ADR-0017 to ADR-0021.
- Closed: Q8. Q9 partly closed (test window length still open).
- Settled from the tooling list: T8 (AI only inside sessions).
