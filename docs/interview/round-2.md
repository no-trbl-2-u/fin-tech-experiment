# Round 2: focus and autonomy (2026-12-02)

Asked through the question dialog. Answers are the owner's, as given. Playback confirmed by the owner the same day ("Record as is").

| # | Question | Answer |
|---|---|---|
| 1 | Stocks and ETFs in version 1? | "What's an ETF? Also, are we going to include Crypto? I'd like to fan out and see where we can find the most success" |
| 2 | Crypto in version 1? | Paper only. |
| 3 | Options in version 1? | Paper only. |
| 4 | When is shorting decided? | Not sure yet. (Claude's favourite: after the shakedown, confidence 80.) |
| 5 | Stocks and ETFs, after an explanation | "I still don't quite understand the difference, but if it helps, aside from shorting (for now anyway), I want to fan out and sim against everything I can to determine where it's best to put my money" |
| 6 | How to fan out without fooling ourselves? | Count + holdout. (Claude's favourite, confidence 85.) |
| 7 | Scope check: simulate and paper-trade every asset class, shorting excluded, real money only where the gate passes? | Yes, that's it. |
| 8 | Role of the news idea? | Dropped. (Offered: dropped; risk brake only; paper side experiment; main strategy.) |
| 9 | Approval mode for real-money orders? | "Unattended from the start, but we're going to lock in a strategy long before I put money into the account" |
| 10 | Where the paper engine runs? | "Github actions for now (which means we'll have to turn this into a public repo). Then we'll potentially switch to a rented server if speed/space becomes an issue. We also have cloudflare as an option" (Claude's favourite: GitHub Actions, confidence 65.) |
| 11 | Repo visibility for GitHub Actions? | "Keep private, but we can split certain runs with my local machine if it gets a little intense" (Claude's favourite: keep private, confidence 85.) |

## Corrected in the round

- The owner believed GitHub Actions needs a public repo. Private repos on the free plan get 2,000 minutes a month; daily runs use about 60. Claude's confidence 85, from memory of GitHub's published plan, not re-checked.

## Explained in the round

- ETF against single stock, with a worked example (Apple at about 7% of SPY).
- Fan-out cost: about 45 attempts on 5 years of data can produce a good-looking result from noise (`ROADMAP.md`, stage 1).

## Outcome

- Proposed: ADR-0010 to ADR-0014.
- Closed: Q3 (approval), Q5 (crypto).
- Still open: Q4 (shorting).
- Evidence added: `research/repo-survey.md` (open-source projects to reuse).
