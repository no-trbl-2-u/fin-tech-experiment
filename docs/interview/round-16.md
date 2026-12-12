# Round 16 (2026-12-12): three rules of ADR-0064 that did not behave as meant

Asked in a cloud session's chat, as question dialogs, the same day as round 15. ADR-0064 was still Proposed and its pull request (257) was open.

Why the round was run: the rules of round 15 were run on simulated tracks (`docs/experiments/analysis-real-money-rules-2026-12-12.md`). Three did not behave as meant. The owner was asked what to do with them and chose "Interview first": hold the pull request, ask about the three rules, then update the Proposed ADR in the same pull request.

Facts given to the owner before the questions, in chat and in a published page:

- The 22% halt, measured from a track's peak, fired before the 25% track stop in every simulated path. On a fresh $2,000 the halt is at $1,560 and the stop at $1,500.
- The top-up test passed a track with no edge in about half of all months. Its "safe enough" half failed in 0 of 107 months.
- The AI tracks' gate passed a track with no skill in 8% of first months, and in 30% to 37% within 3 tries.

No favourite was marked on the three rule questions (rule 12 as it then stood); each question said so. Every question carried "Not sure yet".

## Before the round

| # | Question | Options shown | Answer |
|---|---|---|---|
| 0 | Three ADR-0064 rules misbehave in simulation. ADR-0064 is still Proposed and cannot be edited once merged. What should happen with these three rules? | Interview first (Recommended); merge as is, log questions; merge as is, no change; not sure yet. | "Interview first". |

## Bundle 1: the three rules

Each option carried numbers from the simulation. They are in the analysis file, sections 1 to 3.

| # | Question | Options shown | Answer |
|---|---|---|---|
| 1 | A live track falls. The 22% halt (from its peak) always fires before the 25% track stop. Which rule stops it? | The 22% halt sends it to paper: one rule, $1,560 on a fresh $2,000, $2,340 for a track grown to $3,000, the 25% rule deleted. Keep both: the halt pauses at $1,560 until cleared, paper only at $1,500. The 25% track stop only: no 22% halt on a live track, a track grown to $3,000 can fall $1,500 before it stops. Not sure yet. | "22% halt sends it to paper". |
| 2 | The $800 top-up test passes a no-edge ETF track in 51% of months. Which test should release the $800? | Beat SPY last month, as now: no edge 51%, beats SPY by 3% a year 55%, loses 3% a year 46%. Last month and ahead of SPY since going live: 32%, 43%, 22%. Beat SPY over the last 12 months: 53%, 67%, 39%, and no top-up in a track's first 12 months. Not sure yet. | "Beat SPY last month (as now)". |
| 3 | The AI tracks' gate lets a no-skill track reach real money within 6 months 51% to 67% of the time. Which gate? | Paper bar alone, as now: no skill 51% (stock), 67% (crypto); skilled 75%, 77%. Paper bar 2 months in a row: no skill 17%, 29%; skilled 35%, 36%. Paper bar and the pot not below $2,000: no skill 4%, 2%; skilled 71% (stock), 29% (crypto, where that skill still loses after costs). Not sure yet. | "Paper bar + pot not below $2,000". |

"Skilled" in question 3 is a mean of +0.25R a trade before costs. R is the money risked on one trade.

Knob lines (not shown in the dialogs; a miss, see below): none of the three is a dashboard knob. Each is a rule on the owner's money and changes by ADR.

## Play-back

| # | Question | Options shown | Answer |
|---|---|---|---|
| 4 | Round 16 play-back: a live track goes to paper at 22% below its peak (25% rule deleted); top-up test unchanged; AI gate adds "paper pot not below $2,000". Is this correct? | Correct; one item is wrong; not sure yet. | "Correct". |
| 5 | Interview rule 12 gives no favourite on your money questions; your standing preference asks for one on every question. Which applies in future rounds? (Process: a favourite was given.) | Favourite, with evidence (Recommended, confidence 60); no favourite on money; not sure yet. | "Favourite, with evidence". |

## What went wrong in the asking

- The knob line of round 4's feedback was left off the three questions.
- The numbers in the options of questions 2 and 3 came from scripts written for the round. They were not rebuilt by a second agent before the dialog.
- No pre-mortem was run (rule 23). Round 15's stands, and its stop conditions are still open (Q-R15-2).

## Not asked, parked

- How a top-up moves a live track's peak, now that the track stop is measured from the peak (Q-R16-1).
- How a track returns to real money after a track stop (Q-R15-1, still open).
- The pot condition was recorded as: at the end of the month that passes, the paper pot is worth at least its starting $2,000 after costs. That is how the simulation counted it. Claude's reading, confidence 80; queued for the owner in `plan/pending/plot-real-money-tracks.md`.

## Recorded as

- ADR-0064 (still Proposed), changed in the same pull request: item 4 gains the fourth gate condition; item 5 is now a track stop at 22% below the peak; item 8 is unchanged; the evidence, the numbers and the consequences are rewritten to match.
- `CHARTER.md` s1, s4 and s9; `TEST-PLAN.md` (kill table); `docs/GLOSSARY.md` (track stop, peak, R); `docs/adr/README.md`.
- `docs/QUESTIONS.md`: Q-R16-1 added; Q-R15-1 reworded.
- `docs/interview/RULES.md`: rule 12 rewritten to the owner's answer 5; the skill `fin-tech-interview` matches.
- `docs/experiments/analysis-real-money-rules-2026-12-12.md`: the simulation behind both rounds' numbers, with its row in the register.
