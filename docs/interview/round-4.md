# Round 4: charter fill-in (2026-12-04)

Asked through the question dialog. Answers are the owner's, as given. The owner chose "Record as is" on the play-back.

## Bundle 1

| # | Question | Answer |
|---|---|---|
| 1 | Q9: with all ~11 years of SPY history, how many of the newest years stay hidden as the holdout? (no favourite) | "Newest 2 years (for now). Would this make a good knob for the check-in dashboard? (Note: while asking me these questions, tell me if the value you're asking about would make a good knob for the check-in dashboard)" |
| 2 | Q10: tax rate the reports subtract from gains? (no favourite) | Show both. |
| 3 | Hours per week for check-ins once runs are weekly? | About 1 hour. |
| 4 | Where does a strategy go when it fails a stage gate? | Back one stage (Claude's favourite, confidence 70). |

Claude's answer to the knob question: the holdout is not a knob (confidence 85). Moving it after seeing results breaks the blind final check, and every move is another tuning attempt. It changes only by a new ADR.

## Bundle 2

| # | Question | Answer |
|---|---|---|
| 5 | QuantConnect as a second backtester: when? | "I just finished creating a quant connect account (whoa their plans are EXPENSIVE!), but I don't know how to connect it to Alpaca (I also don't know where to create the API_KEY secrets to create the gh action for alpaca.) But ultimately, finalists only" |
| 6 | Q4: when to test shorting on Alpaca paper? | After a long-only pass (Claude's favourite, confidence 70). |
| 7 | Stage list for the charter: 1 backtest + holdout, 2 AI on post-cutoff data, 3 paper at least 1 month, 4 $500 live. | Accept as listed (Claude's favourite, confidence 80). |

Follow-ups answered in chat: QuantConnect needs no Alpaca link for backtests; steps to add the paper keys as repository secrets were given. The owner named them `ALPACA_API_KEY` and `ALPACA_API_SECRET`; `paper-run.yml` maps them to the `APCA_*` variables the engine reads.

## Knob status (owner asked for this on every question)

| Item | Dashboard knob? |
|---|---|
| Holdout length | No |
| Tax rate | Yes, dial beside a pre-tax column |
| Owner time, failed-gate rule, stage list, QuantConnect | No |
| Shorting | Later: on/off switch, simulation only |
