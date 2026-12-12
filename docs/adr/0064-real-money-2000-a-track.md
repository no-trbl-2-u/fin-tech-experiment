# ADR-0064: Real money is $2,000 a track; each track goes live on its own gate, with a track stop at 22% below its peak, a track end under half, no experiment-wide stop and an $800 monthly top-up

- Status: Proposed (owner's answers, 2026-12-12, `docs/interview/round-15.md` and `docs/interview/round-16.md`; both play-back dialogs said the owner accepts by merging the pull request that adds this file)
- Date: 2026-12-12
- Decided by: owner

## Context

The charter put real money at a $2,000 budget (ADR-0005) and a $500 first stake (ADR-0006), with a $2,000 permanent stop (ADR-0005) and a $125 stake stop (ADR-0021). Those numbers were set on 2026-12-02 to 2026-12-04, when there was one track.

There are now three paper tracks: the daily ETF loop, the stock day trader (ADR-0049) and the crypto day trader (ADR-0056). On paper each is a virtual $2,000 that compounds (ADR-0058, ADR-0051, ADR-0056). ADR-0048, ADR-0049 and ADR-0056 each left "any real-money step" undecided.

On 2026-12-12 the owner said the plan for real money is the same shape as paper: "Start work 2k$ in each of the 3 tracks, trade, reinvest any winnings from each track back into the track", and "if any one track is continuously successful and is 'safe enough' without too many dips, I plan on putting another $800 in to it each month". Round 15 asked for the numbers that follow from that.

The rules of round 15 were then run on simulated tracks (`docs/experiments/analysis-real-money-rules-2026-12-12.md`). Three of them did not behave as meant: the 22% halt always fired before the 25% track stop; the top-up test paid a track with no edge in about half of all months; the AI tracks' gate let a track with no skill through within 6 months in 51% to 67% of runs. Round 16 put the three back to the owner with those numbers. Items 4 and 5 below are the round 16 answers; item 8 was kept as it was.

## Decision

Words used below. A **track** is one of the three: the daily ETF loop, the stock day trader, the crypto day trader. **Money put in** is the track's starting $2,000 plus every top-up paid into that track; gains and losses do not change it. **SPY money** is what the same money put in, on the same dates, would be worth held in SPY.

1. **Stake.** Each track gets $2,000 of real money, $6,000 in all at the start. A track's gains and losses stay in the track. This replaces the $500 first stake of ADR-0006 and the $2,000 budget of ADR-0005.
2. **Going live.** Real money enters a track only after that track has passed its own gate. Tracks may go live at different times. ADR-0006's minimum of one month of paper trading stands.
3. **The ETF track's gate** is the charter's, unchanged (CHARTER.md s1, ADR-0019, ADR-0035).
4. **The two AI tracks' gate** is the paper stage alone: at least 1 month on live prices and the three conditions of ADR-0037 (at least 30 paper fills, drawdown at most 0.75x SPY's on the same dates, return shortfall inside the tracking-error interval). Round 16 added a fourth condition: at the end of the month that passes, the paper pot is worth at least its starting $2,000 after costs. These two tracks may get real money without first beating the S&P 500. This changes ADR-0007 and CHARTER.md s1 for these two tracks only.
5. **Track stop.** When a live track's value is 22% below its peak, that track goes back to paper. On a fresh $2,000 that is a value of $1,560, a loss of $440. This is the 22% halt of ADR-0038: on a live track it now sends the track back to paper, where before it paused the track until the owner cleared it. It replaces ADR-0021's "$125 on the first $500"; the rest of ADR-0021 stands. Round 15 had set the track stop at 25% below the money put in; round 16 replaced that, and nothing is measured at 25% any more.
6. **Track end.** When a live track is worth less than half the money put into it (under $1,000 on $2,000), that track ends for good. The other tracks carry on.
7. **No experiment-wide stop.** ADR-0005's "$2,000 lost total, ever" is dropped. Nothing adds the three tracks' losses together.
8. **Top-up.** The owner may pay $800 a month, in total, into the best live track that passes the top-up test. The test is on that track's last 1 month of live trading:
   - successful: its return after costs is at or above SPY's over the same dates;
   - safe enough: it was not worth less than 75% of its SPY money for more than 3 days in a row, nor on more than half the days.
9. **No ceiling** on the total money put in.
10. Nothing here arms live trading, chooses a real-money broker or chooses a real-money strategy. Each still needs the owner (CHARTER.md s2, s8, s9; ADR-0013). The owner moves the money; agents never do (CLAUDE.md).

## What this replaces

Accepted ADRs are not edited. If the owner accepts this one:

- ADR-0005: the budget and the permanent stop are replaced by items 1, 7 and 9. "Refills at the owner's discretion" stands and is given a rule by item 8.
- ADR-0006: the $500 stake is replaced by item 1. The one-month paper minimum stands.
- ADR-0021: the $125 stake stop is replaced by item 5. The review date and the early-warning signs stand.
- ADR-0007 and ADR-0018: unchanged for the ETF track. For the two AI tracks, item 4 replaces "beat the index before any real money".
- ADR-0038: the 3% daily stop and the 15% de-risk are unchanged. The 22% halt keeps its number and its peak; for a live track its effect changes from a pause the owner clears to a return to paper (item 5). For the paper pots it is unchanged. The latch for the permanent stop has nothing left to latch once item 7 is built.

## Options considered

All shown in `docs/interview/round-15.md`. No favourite was given on the money questions (interview rule 12).

- Stake: keep $500 first and $2,000 in total; $2,000 a track, $6,000 in all (chosen); $2,000 in total split over the tracks; paper only.
- Going live: each track after its own gate (chosen); all three once one passes; all three now with no gate.
- AI tracks' gate, round 15: charter numbers on forward paper over 60 sessions (Claude's favourite, confidence 55); the paper bar only (chosen); charter numbers over 120 sessions. Round 16, with the simulated pass rates: the paper bar alone; the paper bar 2 months in a row; the paper bar and the pot not below $2,000 (chosen).
- Track stop, round 15: $440 (22%); $500 (25%) (chosen then); $1,000 (50%). After top-ups: a fixed $500; 25% of the money put in (chosen then). Round 16, once the halt was shown to fire first: the 22% halt sends the track to paper (chosen); keep both; the 25% track stop only, with no 22% halt on a live track.
- Experiment-wide stop: $2,000; $3,000; $6,000 were shown. The owner wrote their own rule, a floor at half the money put into a track. Asked what ends at that floor: all three tracks; all three and keep the $2,000 stop; only that track (chosen). Asked whether the $2,000 stop stays: dropped (chosen); kept at $2,000; kept at half of all money in.
- Top-up, successful: profit after costs; beats SPY after costs (chosen); the full charter gate.
- Top-up, safe enough: the owner wrote their own rule. Its unsafe day was read three ways: a dip deeper than 0.75x SPY's dip; the same with dips under 1% ignored; worth under 75% of SPY money (chosen).
- Top-up, stretch: the last 1 month (chosen); 3 months; 6 months. Round 16, with the simulated pass rates: beat SPY last month, as it was (chosen); beat SPY last month and be ahead of SPY since going live; beat SPY over the last 12 months.
- Top-up, who gets it: $800 in total to the best passer (chosen); $800 in total split among passers; $800 to each passer.
- Ceiling: $10,000; $15,600; none (chosen).

## Evidence

Where a number below was worked in the session of 2026-12-12 and is not stored in the repo, it says so.

- No rule passes the ETF gate on 2016-01-04 to 2024-12-02. The rule in force (QQQ hold, 15% volatility target) returns 2.21 against SPY's 2.46 (`results/grid-0028a.json`, first row). The one earlier pass, `results/grid-0011.json`, came from a bug (`docs/experiments/analysis-grid-0011-2026-12-06.md`).
- The AI tracks have almost no record: one stock session with 4 round trips on 2026-12-11 (`daytrade-ledger` branch) and no crypto trade the AI chose (`crypto-ledger` branch; `docs/experiments/crypto-sessions/`).
- The rule-based intraday tests on past data lost after costs in every version (`results/intraday/report-I-0001.json`, `report-I-0002.json`). They test fixed rules, not the AI (ADR-0049, Consequences), so they are not evidence for or against the AI.
- ADR-0037 calls the paper stage "a plumbing and gross-failure check, not an edge test". `TEST-PLAN.md` (power table): 3 months of paper can show only an excess over SPY of about 79% a year.
- The top-up test, measured (`docs/experiments/analysis-real-money-rules-2026-12-12.md`, section 2). On the ETF track's series, 2016 to 2024, the test passes the rule in force in 50 of 107 months, a twin with no edge in 51 and a twin that loses 3% a year in 49. The "safe enough" half failed in 0 of 107 months. A no-edge track is paid about 5.6 top-ups a year, about $4,500. Money added by a top-up earned about what SPY earned. Of the tests shown, none separates a 3%-a-year edge from none by more than 14 points.
- The track stop, measured (same file, section 1). The stop of round 15, 25% below the money put in, fired first in 0% of simulated paths; the 22% halt fired first in all of them.
- The AI tracks' gate, measured on assumed trades (same file, section 3). The paper bar alone passes a no-skill track within 6 months in 51% of stock runs and 67% of crypto runs. With the pot not below $2,000 that is 4% and 2%, against 71% and 29% for a track with a mean of +0.25R a trade before costs. At that mean the crypto track still loses after costs.
- Those numbers come from session scripts that are not stored in the repo. A second agent rebuilt the headline figures; the tables of other tests and other gates were not rebuilt. The AI numbers rest on an assumed mix of trade outcomes and on four real round trips.
- Session audit, not stored in the repo: the track stop, the track end and the top-up test exist in no code; each pot keeps its own latches (`engine/safety.py:152`, `docs/specs/governor.md`); the paper adapter refuses anything but paper (`engine/alpaca_adapter.py`).
- Weak or missing: no real record of the AI's trades long enough to say what its mean trade is; what the two AI tracks cost to trade with real money at $2,000; how a track that came back from paper behaves (Q-R15-1).

## What the numbers do

- At the start each track holds $2,000. The 15% de-risk is at a value of $1,700, the track stop at $1,560 and the track end at $1,000.
- A track that has grown to $3,000 on $2,000 put in de-risks at $2,550 and goes back to paper at $2,340. It gives back $660 and is still $340 above the money put in.
- The track stop follows the peak, so a track is back on paper long before it is worth half the money put in. The track end of item 6 is reached only by a fall through the stop (a gap, a fault), or by a track that came back to real money after a stop (Q-R15-1).
- With no experiment-wide stop, the rules allow each track to lose about 22% from its peak before it leaves real money: $440 a track and $1,320 in all if all three fall from their first $2,000. A fast fall through a stop can lose more than the rule says, and so can a track that returns to real money and falls again.
- How a top-up moves a track's peak is not decided (Q-R16-1). After 3 top-ups into one track the money put in is $4,400 and its track end is at $2,200.
- The top-up test pays a track with no edge about as often as one with a small edge: about half of all months.
- Top-ups can reach $9,600 a year.

## Consequences

- The charter's goal sentence no longer covers every track. Two of the three may trade real money without having beaten the index.
- The worst case rises from $2,000 to about half of whatever has been put in, with no fixed dollar figure.
- Nothing here is built. `config/limits.yaml` still carries `permanent_stop_usd: 2000` and the governor still enforces it for each pot. The track stop, the track end, the top-up test and its monthly report need a spec and chunks. They are queued in `plan/pending/plot-real-money-tracks.md` and held until this ADR is Accepted.
- The top-up test is kept as it was, with its measured weakness shown: it does not tell a track with an edge from one without. The top-up adds money at about the market's rate of return; it is not a reward that only skill earns.
- The fourth gate condition passes a no-skill AI track far less often, and also holds back a crypto track with a small skill, because that track loses after costs.
- A live track now leaves real money at a smaller loss ($440 on a fresh $2,000, not $500), and a track that has grown gives back less before it stops.
- Four things the rules above need are not decided: how a track returns to real money after a track stop (Q-R15-1); the early-warning signs for the owner's two pre-mortem answers, "a software or broker fault" and "a track went live on luck" (Q-R15-2); which track is "best" and what a "month" is (Q-R15-3); how a top-up moves a track's peak (Q-R16-1). They are in `docs/QUESTIONS.md`.
- `TEST-PLAN.md` and `ROADMAP.md` are edited in the same pull request to match.

## What would change this

- The owner naming other numbers.
- Any track failing its gate: it stays on paper, and this ADR's money for it is not used.
- The top-up test's pass rate on the live tracks' own months, once there are some: the measured rate here is from the ETF track's past data only.
- A stronger test for the AI tracks than the paper bar (Q-R6-1, Q-R8-1).
- The real-money broker's rules for an account of this size (CHARTER.md s9; `docs/ACCOUNT-FACTS.md`).
