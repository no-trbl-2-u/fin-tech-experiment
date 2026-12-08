# Round 6: crypto, the simulation's time, and the three suggestions (2026-12-08)

Asked through the question dialog on 2026-12-08 UTC (the evening of 2026-12-07 Eastern). Answers are the owner's, as given. The suggestions come from `docs/experiments/analysis-loop-tightening-2026-12-08.md`. The owner's last message of the session: "I'm going to sleep right now so handle everything on your tonight".

All ten decisions are reversible. None needed a first-instinct question (RULES 13) or a pre-mortem (RULES 23). Each test below has a kill line in the analysis file (RULES 24).

## Bundle 1: crypto, first pass

| # | Question | Answer |
|---|---|---|
| 1 | Which should I start first: the crypto setup or the interview on the three suggestions? | "Both in parallel". (Claude's favourite was the interview first, confidence 70.) |
| 2 | What should crypto do in the paper stage? | Typed by the owner: "For now, simulate only, but ultimately, I don't want them separate. I want it being traded alongside the other trades using the same 2k". (Claude's favourite was simulate only, confidence 65.) |
| 3 | Bitcoin's daily bar closes at 00:00 UTC, after the 21:23 UTC sim. When should the sim read it? | The owner asked back: "Does it make sense to move the other daily sim since eventually I want them being traded alongside each other?" Not an answer; re-asked as item 4 with that option added. |

## Bundle 2: crypto, second pass

| # | Question | Answer |
|---|---|---|
| 4 | When should the one daily sim run, given stocks and Bitcoin will share the same $2,000? | Move it past 00:00 UTC (Claude's favourite, confidence 65). |
| 5 | On weekdays, is your PC on and able to run the daily loop at about 7:30 pm ET? | "Yes, most weekdays". (A fact about the owner; no favourite.) |
| 6 | Where should the crypto plan and code land in the repo? | New branch, own pull request (Claude's favourite, confidence 85). |

## Bundle 3: the three suggestions

The dialog closed unanswered the first time: the session's container restarted. Nothing was recorded from it. The same four questions were asked again, unchanged.

| # | Question | Answer |
|---|---|---|
| 7 | How should the daily loop judge a challenger rule against the rule in force? | Measure a paired test first (Claude's favourite, confidence 65). ADR-0036 stays until the owner sees the numbers. |
| 8 | Should I run the vol-target test at 18%, 20% and 22% on both history windows? | Run it now (Claude's favourite, confidence 70). Corrected in item 12. |
| 9 | How should idle cash be treated in the simulation and the paper account? | T-bill fund in both (Claude's favourite, confidence 75). |
| 10 | May I test whether trading less often raises after-tax return? | Test only, decide later (Claude's favourite, confidence 60). ADR-0025 stays. |

## Bundle 4: play-back and corrections

| # | Question | Answer |
|---|---|---|
| 11 | Is my six-line summary of today's decisions right, so I can record it? | "Right as written". (No favourite: it checked Claude's summary.) |
| 12 | The vol-target test costs 6 attempts (3 values on 2 windows), not the 3 I said. Still run it? | Run all 6 (Claude's favourite, confidence 75). |
| 13 | From 14 March the sim finishes about 8:15 pm ET. Is your PC on at 8:30 pm ET on weekdays? | "Yes, most weekdays". (A fact about the owner; no favourite.) |
| 14 | Where should round 6's notes, proposed ADRs and experiment 0026 land in the repo? | Two new pull requests (Claude's favourite, confidence 75). |

## Facts given before asking

- Paper account: $100,000, 0 fills, one $497.51 QQQ order pending (Alpaca paper account, read 2026-12-08; confidence 95).
- The rule in force returns 2.212 against SPY 2.457 on 2016-2024. Sizing costs 1.790 of return, tax 0.480, idle cash 0.157, costs 0.015 (`docs/experiments/analysis-loop-tightening-2026-12-08.md`; confidence 85).
- The ADR-0036 bar needs an observed yearly Sharpe of 4.08 at 60 forward sessions, 2.28 at one year and 1.58 at three; the best measured here is 1.09 (`results/analysis-loop-tightening-2026-12-08/power.json`; confidence 65). This is the new fact that reopened a decision accepted two days earlier; ADR-0036 names it as a reason to revisit.
- Crypto: in scope for the simulator and paper (ADR-0010). Experiment 0012 failed the drop limb (1.6x to 3.2x SPY's against 0.75x). The Bitcoin baseline has read "no bars" on every scheduled run, because the sim runs at 21:23 UTC and the day's bar completes at 00:00 UTC (`daily-sim:forward/2026-12-07.json`).
- BIL and BTC/USD are active and tradable in the Alpaca paper account (asset lookup, 2026-12-08; confidence 95).

## What Claude got wrong and corrected in the round

- Said the vol-target test was 3 new trials. The register counts each window's rows (experiment 0016: 4 rows, 4 attempts), so it is 6. Asked again as item 12.
- Said the loop would move to about 7:30 pm ET. That holds only in winter. In daylight time 00:10 UTC is 8:10 pm ET. Asked as item 13.
- The analysis file said nothing in the repo records whether the real account is taxable. `docs/ACCOUNT-FACTS.md` does: Alpaca individual live accounts are taxable only (confidence 75). The live venue itself is not decided (ADR-0004). The file is corrected in this pull request.
- The analysis file asked whether its cash-rate reruns count as attempts. The register already answers it: experiment 0021 calls such side readings "Views (not attempts)". Not asked.
- The knob line the owner asked for in round 4 ("Knob? yes/no, why" on every question) was left off every question. Claude's proposals are below, not asked.

## Knob status (Claude's proposal, not asked)

| Item | Dashboard knob? |
|---|---|
| Vol target level | Yes: one number on a rule already shown. |
| Paired test on or off | No, until its numbers exist. |
| Idle cash in a T-bill fund | Yes: on or off, so both readings can be compared. |
| Rebalance step or frequency | Yes, once the grid can vary it. |
| Sim time | No. |
| Crypto simulated or traded | No: a scope decision, not a dial. |

## Play-back

Decided: paired test measured first, ADR-0036 unchanged; vol-target test run on both windows, 6 attempts; idle cash in a T-bill fund in the simulation and in paper; turnover tested only, ADR-0025 unchanged; crypto simulated only for now, then traded inside the same $2,000 as the other trades; one daily simulation, moved past 00:00 UTC, with the loop at about 7:30 pm ET in winter and 8:30 pm ET in summer.

Open: whether the paired test replaces limb 4 of ADR-0036 (waits on its numbers); whether turnover may be tuned for tax (waits on the test and a new ADR); the open questions of plan spec 20 (ETH, weekends, who adds the crypto line); the knob proposals above.

Assumed: the idle-cash decision needs a paper run that holds two symbols, which is a plan spec and not a switch. The owner confirmed the summary as written.

## Records

- ADR-0043 (Proposed): idle cash sits in a T-bill fund, from item 9.
- ADR-0044 (Proposed): crypto is simulated first, then traded inside the same sleeve, from item 2.
- ADR-0045 (Proposed): one daily simulation, after 00:00 UTC, from items 4, 5 and 13.
- No ADR for items 7, 8, 10 and 12: each is a test Claude may run (ADR-0030), and ADR-0036 and ADR-0025 stand.
- Plan spec 20 (merged, pull request 112): the sim time move and crypto as a candidate.
- Experiments 0026 and 0027, the vol-target test, one number per window as the register does: branch `build/voltarget-0026`.
- Plan specs for the paired test, the turnover test and the idle-cash work: branch `claude/new-session-3snd1h`.
