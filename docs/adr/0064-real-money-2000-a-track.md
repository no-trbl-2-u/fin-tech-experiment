# ADR-0064: Real money is $2,000 a track; each track goes live on its own gate, with a 25% track stop, a track end under half, no experiment-wide stop and an $800 monthly top-up

- Status: Proposed (owner's answers, 2026-12-12, `docs/interview/round-15.md`; the play-back dialog said the owner accepts by merging the pull request that adds this file)
- Date: 2026-12-12
- Decided by: owner

## Context

The charter put real money at a $2,000 budget (ADR-0005) and a $500 first stake (ADR-0006), with a $2,000 permanent stop (ADR-0005) and a $125 stake stop (ADR-0021). Those numbers were set on 2026-12-02 to 2026-12-04, when there was one track.

There are now three paper tracks: the daily ETF loop, the stock day trader (ADR-0049) and the crypto day trader (ADR-0056). On paper each is a virtual $2,000 that compounds (ADR-0058, ADR-0051, ADR-0056). ADR-0048, ADR-0049 and ADR-0056 each left "any real-money step" undecided.

On 2026-12-12 the owner said the plan for real money is the same shape as paper: "Start work 2k$ in each of the 3 tracks, trade, reinvest any winnings from each track back into the track", and "if any one track is continuously successful and is 'safe enough' without too many dips, I plan on putting another $800 in to it each month". Round 15 asked for the numbers that follow from that.

## Decision

Words used below. A **track** is one of the three: the daily ETF loop, the stock day trader, the crypto day trader. **Money put in** is the track's starting $2,000 plus every top-up paid into that track; gains and losses do not change it. **SPY money** is what the same money put in, on the same dates, would be worth held in SPY.

1. **Stake.** Each track gets $2,000 of real money, $6,000 in all at the start. A track's gains and losses stay in the track. This replaces the $500 first stake of ADR-0006 and the $2,000 budget of ADR-0005.
2. **Going live.** Real money enters a track only after that track has passed its own gate. Tracks may go live at different times. ADR-0006's minimum of one month of paper trading stands.
3. **The ETF track's gate** is the charter's, unchanged (CHARTER.md s1, ADR-0019, ADR-0035).
4. **The two AI tracks' gate** is the paper stage alone: at least 1 month on live prices and the three conditions of ADR-0037 (at least 30 paper fills, drawdown at most 0.75x SPY's on the same dates, return shortfall inside the tracking-error interval). These two tracks may get real money without first beating the S&P 500. This changes ADR-0007 and CHARTER.md s1 for these two tracks only.
5. **Track stop.** When a live track's value is 25% below the money put into it ($500 on $2,000), that track goes back to paper. This replaces ADR-0021's "$125 on the first $500". The rest of ADR-0021 stands.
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
- ADR-0038: the 3% daily stop, and the 15% de-risk and the 22% halt measured from the equity peak, are unchanged. The latch for the permanent stop has nothing left to latch once item 7 is built.

## Options considered

All shown in `docs/interview/round-15.md`. No favourite was given on the money questions (interview rule 12).

- Stake: keep $500 first and $2,000 in total; $2,000 a track, $6,000 in all (chosen); $2,000 in total split over the tracks; paper only.
- Going live: each track after its own gate (chosen); all three once one passes; all three now with no gate.
- AI tracks' gate: charter numbers on forward paper over 60 sessions (Claude's favourite, confidence 55); the paper bar only (chosen); charter numbers over 120 sessions.
- Track stop: $440 (22%); $500 (25%) (chosen); $1,000 (50%). After top-ups: a fixed $500; 25% of the money put in (chosen).
- Experiment-wide stop: $2,000; $3,000; $6,000 were shown. The owner wrote their own rule, a floor at half the money put into a track. Asked what ends at that floor: all three tracks; all three and keep the $2,000 stop; only that track (chosen). Asked whether the $2,000 stop stays: dropped (chosen); kept at $2,000; kept at half of all money in.
- Top-up, successful: profit after costs; beats SPY after costs (chosen); the full charter gate.
- Top-up, safe enough: the owner wrote their own rule. Its unsafe day was read three ways: a dip deeper than 0.75x SPY's dip; the same with dips under 1% ignored; worth under 75% of SPY money (chosen).
- Top-up, stretch: the last 1 month (chosen); 3 months; 6 months.
- Top-up, who gets it: $800 in total to the best passer (chosen); $800 in total split among passers; $800 to each passer.
- Ceiling: $10,000; $15,600; none (chosen).

## Evidence

Where a number below was worked in the session of 2026-12-12 and is not stored in the repo, it says so.

- No rule passes the ETF gate on 2016-01-04 to 2024-12-02. The rule in force (QQQ hold, 15% volatility target) returns 2.21 against SPY's 2.46 (`results/grid-0028a.json`, first row). The one earlier pass, `results/grid-0011.json`, came from a bug (`docs/experiments/analysis-grid-0011-2026-12-06.md`).
- The AI tracks have almost no record: one stock session with 4 round trips on 2026-12-11 (`daytrade-ledger` branch) and no crypto trade the AI chose (`crypto-ledger` branch; `docs/experiments/crypto-sessions/`).
- The rule-based intraday tests on past data lost after costs in every version (`results/intraday/report-I-0001.json`, `report-I-0002.json`). They test fixed rules, not the AI (ADR-0049, Consequences), so they are not evidence for or against the AI.
- ADR-0037 calls the paper stage "a plumbing and gross-failure check, not an edge test". `TEST-PLAN.md` (power table): 3 months of paper can show only an excess over SPY of about 79% a year.
- The top-up test. A track worth under 75% of its SPY money is 25% or more behind SPY, and has usually reached the track stop of item 5 first. So the "safe enough" half rarely fails and the test is close to "beat SPY last month". A track with no edge does that in about half of all months (Claude's estimate in the session, confidence 70; not measured).
- Session audit, not stored in the repo: the track stop, the track end and the top-up test exist in no code; each pot keeps its own latches (`engine/safety.py:152`, `docs/specs/governor.md`); the paper adapter refuses anything but paper (`engine/alpaca_adapter.py`).
- Weak or missing: nothing measures how often a no-edge track would be topped up, how deep a track falls between its track stop and its track end, or what the two AI tracks cost to trade with real money at $2,000.

## What the numbers do

- At the start each track holds $2,000. Its track stop is at a value of $1,500 and its track end at $1,000.
- After 3 top-ups into one track the money put in is $4,400. Its track stop is at $3,300 (a loss of $1,100) and its track end at $2,200.
- With no experiment-wide stop, the most that the rules allow to be lost is about half of all the money put in: $3,000 of the first $6,000, and more with top-ups. A fast fall through a stop can lose more than the rule says.
- A track that has grown can fall a long way before the track stop fires. A track at $3,000 on $2,000 put in reaches the track stop only at $1,500. The 15% de-risk and the 22% halt (ADR-0038), measured from the track's peak, fire first: at $2,550 and $2,340.
- Top-ups can reach $9,600 a year.

## Consequences

- The charter's goal sentence no longer covers every track. Two of the three may trade real money without having beaten the index.
- The worst case rises from $2,000 to about half of whatever has been put in, with no fixed dollar figure.
- Nothing here is built. `config/limits.yaml` still carries `permanent_stop_usd: 2000` and the governor still enforces it for each pot. The track stop, the track end, the top-up test and its monthly report need a spec and chunks. They are queued in `plan/pending/plot-real-money-tracks.md` and held until this ADR is Accepted.
- Three things the rules above need are not decided: how a track returns to real money after a track stop (Q-R15-1); the early-warning signs for the owner's two pre-mortem answers, "a software or broker fault" and "a track went live on luck" (Q-R15-2); which track is "best" and what a "month" is (Q-R15-3). They are in `docs/QUESTIONS.md`.
- `TEST-PLAN.md` and `ROADMAP.md` are edited in the same pull request to match.

## What would change this

- The owner naming other numbers.
- Any track failing its gate: it stays on paper, and this ADR's money for it is not used.
- A measured rate of top-ups paid to no-edge tracks, once the top-up test is run on shuffled or paper data.
- A stronger test for the AI tracks than the paper bar (Q-R6-1, Q-R8-1).
- The real-money broker's rules for an account of this size (CHARTER.md s9; `docs/ACCOUNT-FACTS.md`).
