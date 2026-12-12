# Round 15 (2026-12-12): real money a track, the stops and the monthly top-up

Asked in a cloud session's chat, as question dialogs, after a read-only audit of what the repo lacks before real money. The audit sized everything at the charter's $500 first stake. The owner then wrote: "Start work 2k$ in each of the 3 tracks, trade, reinvest any winnings from each track back into the track. Was that the idea when you planned these?" and, a little later: "if any one track is continuously successful and is 'safe enough' without too many dips, I plan on putting another $800 in to it each month".

Facts given to the owner before the questions: on paper each of the three tracks is a virtual $2,000 that compounds (ADR-0058, ADR-0051, ADR-0056); for real money the charter said $2,000 in total and a $500 first stake (ADR-0005, ADR-0006).

No favourite was marked on the money questions (rule 12). Every question carried "Not sure yet" and a knob line.

## Before the round

| # | Question | Answer |
|---|---|---|
| 0a | "Which real-money setup do you intend?" Options: keep the charter, $500 first (marked Recommended); $2,000 per track, $6,000 total; $2,000 total split over tracks; I meant paper only. | "$2,000 per track, $6,000 total". |
| 0b | "Should I draft the ADR that records it?" Options: draft it after an interview (Recommended); draft now, numbers left open; not now. | "Draft it after an interview". |

Note: 0a marked a favourite on a money question. That broke rule 12. The owner chose against the favourite.

## Bundle 1: the money frame

| # | Question | Options shown | Answer |
|---|---|---|---|
| 1 | When may real money enter a track? | Each track after its own gate; all three once one passes; all three now, no gate; not sure yet. | "Each track after its own gate". |
| 2 | What total real loss, across all tracks and top-ups, ends the experiment for good? | $2,000 (today's number); $3,000; $6,000; not sure yet. | Typed: "Once any track dips below $1k in total assets, the experiment is over (or 50% of total invested if I end up putting more money in any track)". |
| 3 | What loss in one $2,000 track sends that track back to paper? | $440 (22%); $500 (25%); $1,000 (50%); not sure yet. | "$500 (25%)". |

## Bundle 2: the top-up test and the AI tracks' gate

| # | Question | Options shown | Answer |
|---|---|---|---|
| 4 | Which measure makes a live track "successful" enough for the $800 top-up? | Profit after costs; beats SPY after costs; full charter gate; not sure yet. | "Beats SPY after costs". |
| 5 | Which measure makes a track "safe enough", without too many dips? | Drop at most 0.75x SPY's; never 15% below its peak; no 3% daily stop hit; not sure yet. | Typed: "Staying 0.75x below the SPY for more than 3 consecutive days or more than 50% of the time. (Does that make sense? I made that up)". |
| 6 | Over what stretch of live trading must both tests hold before each $800 top-up? | The last 1 month; 3 months; 6 months; not sure yet. | "The last 1 month". |
| 7 | What is the gate for the two AI tracks, which cannot be tested on past data? (Engineering and test method: a favourite was given.) | Charter numbers on forward paper over 60 sessions (Recommended, confidence 55); paper bar only, 1 month and 30 fills; charter numbers over 120 sessions; not sure yet. | "Paper bar only: 1 month, 30 fills". |

Answer 5 had two readings. Both were shown in chat with a dollar example each, and the question was asked again in bundle 3.

## Bundle 3: readings and amounts

| # | Question | Options shown | Answer |
|---|---|---|---|
| 8 | Your "safe enough" rule fails a track after more than 3 unsafe days in a row or over half the month. What is an unsafe day? | Dip deeper than 0.75x SPY's dip; the same with dips under 1% ignored; worth under 75% of SPY money; not sure yet. | "Worth under 75% of SPY money". |
| 9 | A live track falls under half the money put into it (under $1,000 on $2,000). What ends? | All three tracks, for good; all three, and keep the $2,000 stop; only that track, for good; not sure yet. | "Only that track, for good". |
| 10 | Is the monthly $800 paid to each track that passes, or once in total? | $800 total, to the best passer; $800 total, split among passers; $800 to each passing track; not sure yet. | "$800 total, to the best passer". |
| 11 | Is there a ceiling on total real money put in, start plus top-ups? | $10,000; $15,600; no ceiling; not sure yet. | "No ceiling". |

## Play-back

The summary shown: $2,000 a track; each track live after its own gate; the AI tracks' gate is the paper bar; a $500 track stop; a track ends under half the money put in; $800 a month to the best passer; no ceiling. Two things the evidence says were stated with it: the "safe" half of the top-up test rarely fails, because a track 25% behind SPY has usually hit the track stop first, so in practice the test is "beat SPY last month", which a track with no edge does in about half of all months (Claude's estimate, confidence 70); and the paper bar proves plumbing, not an edge (ADR-0037).

| # | Question | Options shown | Answer |
|---|---|---|---|
| 12 | Is this summary of round 15 correct? | Correct; correct, with a change; not sure yet. | "Correct". |
| 13 | Does the $2,000 experiment-wide loss stop (ADR-0005) stay? | Dropped; kept at $2,000; kept at half of all money in; not sure yet. | "Dropped". |
| 14 | After top-ups, is the track stop a fixed $500 or 25% of the money put into that track? | Fixed $500; 25% of money put in; not sure yet. | "25% of money put in". |
| 15 | Pre-mortem: it is June 2027 and this failed badly. What happened? (Pick any, or type your own.) | A track went live on luck; top-ups chased a lucky month; a software or broker fault; I stopped watching. | "A software or broker fault", "A track went live on luck". |

## Not asked, parked

- How a track returns to real money after a track stop (Q-R15-1).
- The early-warning signs and stop conditions for the two pre-mortem answers (Q-R15-2). Rule 23 asks for them; the round was already at four dialogs.
- Which track is "best" when more than one passes, and what a "month" is (Q-R15-3).

## Recorded as

- ADR-0064 (Proposed): real money is $2,000 a track; each track goes live on its own gate; a 25% track stop; a track ends under half the money put in; no experiment-wide stop; $800 a month to the best passing track; no ceiling.
- `CHARTER.md` s1, s3, s4, s5 and s9 edited in the same pull request. The owner signs by merging it.
- `docs/QUESTIONS.md`: Q-R15-1, Q-R15-2, Q-R15-3.
- `docs/GLOSSARY.md`: track, money put in, track stop, track end, top-up, SPY money.
- `plan/pending/plot-real-money-tracks.md`: the readings Claude took, queued for the owner.
