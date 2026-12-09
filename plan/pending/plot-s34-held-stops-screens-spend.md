---
date: 2026-12-09
---

## Edit plan/README.md
~~~ old

> What was built before adoption is in
~~~
~~~ new
| 34 | Stops in the daily simulator, five daily screens as candidates, and an agent spend ledger, each held on the owner's word | [34-held-stops-screens-spend.md](34-held-stops-screens-spend.md) | planned | 9 left |

> What was built before adoption is in
~~~

## Edit plan/README.md
~~~ old
- **14.6** · needs the owner's tax rate in `config/tax.yaml` · since: 2026-12-04 · until: the file exists · max_age: 14d
~~~
~~~ new
- **14.6** · needs the owner's tax rate in `config/tax.yaml` · since: 2026-12-04 · until: the file exists · max_age: 14d
- **34.1** · spec 34 question 1 (stop and target fills), with 34.9, 34.2 and 34.3; the owner chose to hold them ("nothing is built until you answer the hold") · since: 2026-12-09 · until: question 1 is answered (a "no" removes the chunks) · max_age: 14d
- **34.4** · spec 34 question 2 (fresh-price re-check); the owner chose to hold it · since: 2026-12-09 · until: question 2 is answered (a "no" removes the chunk) · max_age: 14d
- **34.5** · spec 34 question 3 (sizing from the stop distance; no favourite); the owner chose to hold it · since: 2026-12-09 · until: question 3 is answered (a "no" removes the chunk) · max_age: 14d
- **34.6** · spec 34 question 4 (five daily screens); the owner chose to hold it · since: 2026-12-09 · until: question 4 is answered (a "no" removes the chunk) · max_age: 14d
- **34.7** · spec 34 question 5 (spend ledger); the owner chose to hold it · since: 2026-12-09 · until: question 5 is answered (a "no" removes the chunk) · max_age: 14d
- **34.8** · spec 34 question 6 (a scheduled plan-audit pass; no favourite); the owner chose to hold it · since: 2026-12-09 · until: question 6 is answered (a "no" removes the chunk) · max_age: 14d
~~~

## Edit plan/AUDIT.md
~~~ old
- owner: accepted the call miss on 2026-12-07 (`/oversight`); A6 counts as met, spec 05 complete; ADR-0042 proposed.
~~~
~~~ new
- owner: accepted the call miss on 2026-12-07 (`/oversight`); A6 counts as met, spec 05 complete; ADR-0042 proposed.

### [ ] [needs-user-call] Spec 34 question 1: should stop and target fills be built into the daily simulator and the paper path? (34)
- category: engineering
- context: `docs/experiments/analysis-day-trader-skill-2026-12-08.md` section 3 (U2) and question C2; plan spec 34, Design ("How a daily-bar simulator fills a stop") and Open questions. No planned rule carries a stop; without this no rule with a stop can be scored.
- options: (a) build the simulator part now (34.1, 34.9, 34.2), the paper part (34.3) when a rule with a stop is first proposed; (b) all four now; (c) none until a rule with a stop is proposed.
- default taken: none; 34.1, 34.9, 34.2 and 34.3 are held. Favourite (a) (interview rules, rule 11): the simulator part (fills, a rule key for the stop, the forward simulation) is what lets a stop exit or stop sizing be scored at all, and the paper part has no user until a rule with a stop could be in force, at least 60 forward sessions after its first scoring. Confidence 55.

### [ ] [needs-user-call] Spec 34 question 2: should the paper path re-check an order's risk on a fresh price before it sends? (34)
- category: engineering
- context: analysis U4 and C2; ADR-0017, ADR-0013 (inside both: the check only tightens, D?fresh-price); `.github/workflows/paper-run.yml:20` (the paper run sends after the close); plan spec 26 A57; plan spec 34.
- options: (a) build it now (34.4); (b) build it when the paper run sends during market hours, crypto is traded in paper, or a rule with a stop is in force; (c) do not build it.
- default taken: none; 34.4 is held. Favourite (b) (rule 11): after the close a stock's fresh price is about the close the governor already uses, so the check would catch almost nothing today. This departs from the analysis' C2, which queues U4 second. Confidence 55.

### [ ] [needs-user-call] Spec 34 question 3: should a rule with a stop be sized from the stop distance, and at what share of the risk limit? (34)
- category: money
- context: analysis U1 and C2; `CHARTER.md` s4 (risk per trade 0.5% of equity, a limit); ADR-0017, ADR-0029, `config/limits.yaml`; plan spec 29 D?orb-sizing; plan spec 34. On the $2,000 slice, 0.5% is $10 of planned loss a trade, and the governor refuses a stop order over it. For a stock outside the ETF list the 25% cap is $500 and sets the size for a stop nearer than 2%. For SPY and QQQ (exempt, cap 100%) the 0.5% limit sets the size for any stop farther than 0.5%: a full $2,000 buy with a 2% stop risks $40 and is refused.
- options, least to most risk: (a) no: rules keep target weights and the governor refuses a stop order over the limit; 34.5 is removed; a stop rule on SPY or QQQ at full weight trades only with a stop within 0.5%, so most are refused and cannot be judged on paper; (b) yes, at 0.25% ($5 a trade): a SPY buy with a 2% stop is $250, so the rule's return is scaled down beside SPY; 34.5 built after an ADR; (c) yes, at the full 0.5% ($10 a trade): a SPY or stock buy with a 2% stop is $500; every stop trade sits at the limit; 34.5 built after an ADR. A gap through the stop can lose more than the planned amount under (b) or (c).
- default taken: none; 34.5 is held. No favourite: it sets how much of your money each trade risks (interview rules, rule 12). A yes becomes an ADR.

### [ ] [needs-user-call] Spec 34 question 4: should the five daily screens be tried as candidate rules, and when? (34)
- category: engineering
- context: analysis U3 and C3; ADR-0036 (the bar's N is the registry's line count; each screen scored adds at least one line and raises the bar for every later rule); `engine/trials.py`; plan spec 21 (21.4 measures, changes nothing; it waits for spec 30's 30.1 to 30.4); plan spec 34, D?screen-scope and D?screen-exit.
- options: (a) after 21.4 has reported; (b) now; (c) after your answer to spec 25's Q-bar; (d) do not try them. Under (a), (b) or (c): 5 rules and at least 5 registry lines (10 and at least 10 if run on both SPY and QQQ, which is not the default).
- default taken: none; 34.6 is held. Favourite (a) (rule 11, on timing; which screens and exits is Claude's under ADR-0036, paper only, never in force except past the bar): the analysis' favourite, confidence 60 there; 50 here, because spec 21 only measures and a screen is still judged by ADR-0036 as it stands.

### [ ] [needs-user-call] Spec 34 question 5: should each agent run record what it spent in a ledger? (34)
- category: engineering
- context: `docs/experiments/analysis-loop-tightening-2026-12-08.md` "Loop 2", "Gaps", row "Agent cost"; ADR-0009 ("What would change this": usage running over the allowance); plan spec 34, D?spend-source, D?spend-where. Recording only.
- options: (a) yes, with a probe first (34.7); (b) not now.
- default taken: none; 34.7 is held. Favourite (a) (rule 11): without a ledger nobody can see whether ADR-0009's budget holds. Confidence 65. The ledger records tokens as a floor, not a share of your allowance, which it cannot see.

### [ ] [needs-user-call] Spec 34 question 6: should the plan-audit pass `/iterate audit` run on a schedule, and if so where, how often, and under what allowance? (34)
- category: money
- context: your dialog of 2026-12-09, "Spend ledger and scheduled audits" ("schedule audit and critique passes"); `docs/experiments/analysis-loop-tightening-2026-12-08.md` "Gaps", row "The built detectors" (`/iterate audit` 0 passes); `skills/iterate.md`; ADR-0009; ADR-0020 point 5, ADR-0032, ADR-0033; `CHARTER.md` s2 and s3; plan spec 34. Its token cost is not known: no pass has been run or measured, and no figure on record is for this pass; 34.7 would measure the first. `/critique` is not scheduled: there is no live site. Related and separate: spec 25's question 15 ((b) is the sliced code audit with planted defects); it is not reworded and holds no chunk of spec 34.
- options, least to most spend: (a) no schedule, by hand when wanted; 34.8 is removed; (b) monthly on your PC inside a session, like `pr-review` (ADR-0033); (c) weekly on your PC; (d) on GitHub Actions, unattended, at a cadence you name: needs an ADR that supersedes ADR-0020 point 5 for audits (ADR-0032 covers building only; charter s2 says no unattended AI), and a workflow you merge.
- default taken: none; 34.8 is held. No favourite: it spends your AI allowance (interview rules, rule 12). A yes becomes an ADR that names where and how often the pass runs.

### [ ] [needs-user-call] D?stop-fill, D?stop-rule, D?stop-cost, D?stop-paper: how a daily-bar simulator and the paper path fill a stop (34)
- category: engineering
- context: plan spec 34, Design; `docs/specs/sim-broker.md`; `docs/specs/sim-gap.md`; `docs/ACCOUNT-FACTS.md:46,60`; plan spec 29 D?orb-fills (the same readings on 5-minute bars).
- default taken: exits armed from the session after the entry fill (what the after-close paper run can do); a gap through the stop fills at the open; a stop inside the bar at the stop; a target at the target even on a gap up; the stop first when one bar holds both (confidence 65). A rule declares `stop_pct` and `target_pct`, fixed as prices at the signal close, and after an exit the symbol stays out until the rule's weight resets (confidence 55). A stop fill pays today's sell costs with no new number; the doubled-cost run gates fragility (confidence 50). The paper run sends the pair as one resting exit that cancels the other, after a probe of Alpaca's fractional, time-in-force and OCO rules that this plot did not make; without OCO it stops and asks (confidence 50).

### [ ] [needs-user-call] D?fresh-price: the fresh-price re-check only tightens, so it stays inside ADR-0017 and ADR-0013 (34)
- category: engineering
- context: ADR-0017 ("measured to the trade's planned exit"); ADR-0013; `engine/governor.py:248-255`; plan spec 26 A57; plan spec 34.
- default taken: an order is sent only if it passes at the price it was sized on and at a fresh price, the latest trade from Alpaca's market data dated in the signal session or later; with no such price an opening order is refused and a reducing sell is sent; the simulator is unchanged. No new ADR. Confidence 70 on the ADRs, 50 on the price source.

### [ ] [needs-user-call] D?screen-scope, D?screen-exit: the screens run on the leader's symbol, each with its own entry and exit (34)
- category: engineering
- context: analysis U3 (the pack gives no exit) and its scope question S3 (a wide list is yours); `engine/generator.py` (`regime_signals`, the cap of 3 a day); plan spec 19; plan spec 34.
- default taken: the five screens as strategy types on closes only, proposed by the generator on the leader's symbol (SPY or QQQ), so 5 rules and at least 5 registry lines (confidence 60). Each has its own entry and exit, written in spec 34 and fixed before the first scoring: 20-day breakout out on a close below the 20-day average or 20 sessions; flag out on a close below the flag's low or 10 sessions; close back above the 20-day average out on a later close below it or 10 sessions; RSI under 30 and RSI bounce out on RSI above 50 or 10 sessions (confidence 35).

### [ ] [needs-user-call] D?spend-source, D?spend-where, D?spec34-lanes: where the ledger reads and writes, and the order of spec 34 (34)
- category: engineering
- context: plan spec 34, Design and Contracts; `plan/pending/README.md` (two branches never write the same file).
- default taken: token counts from the session's own transcript, numbers only, after a probe that stops if none are found; a record is a floor, not a total (confidence 50); one new file per run under `log/spend/` on build and plot branches, and `log/spend.jsonl` only on `paper-config` (confidence 60); U2, then U4, then U1, then U3, then the ledger and the scheduled pass, all held (confidence 65).
~~~

## Decisions
- **D?stop-fill** · 2026-12-09 · (proposed) On daily bars a stop and a target are armed from the session after the entry fill; a gap through a stop fills at the open, a stop inside the bar at the stop, a target at the target even on a gap up, and the stop first when one bar holds both. *Why:* every unknown read against the rule, as spec 29's D?orb-fills, and the after-close paper run cannot arm an exit on the entry bar (spec 34). Confidence 65.
- **D?stop-rule** · 2026-12-09 · (proposed) A rule declares `stop_pct` and `target_pct`, fixed as prices at the signal close; after an exit fill the symbol stays out until the rule's weight goes to zero and comes back. *Why:* the signal close is the price all three paths know, and the re-entry rule makes the paper run and the backtest trade the same (spec 34). Confidence 55.
- **D?stop-cost** · 2026-12-09 · (proposed) A stop or target fill pays today's sell costs, with no extra stop slippage number. *Why:* no measured figure exists, measured costs are the owner's, and the doubled-cost run gates fragility (spec 34). Confidence 50.
- **D?stop-paper** · 2026-12-09 · (proposed) The paper run sends a rule's stop and target as one resting paper exit that cancels the other, governor checked, after a probe of Alpaca's rules; without such an order it stops and asks. *Why:* a close-checked exit would be a different rule from the one the simulator scores, and two separate exits could sell a holding twice (spec 34). Confidence 50.
- **D?fresh-price** · 2026-12-09 · (proposed) The paper adapter re-checks an order on a fresh price (the latest trade, dated in the signal session or later) and sends it only if both prices pass; no fresh price refuses an opening order. *Why:* it only tightens, so it stays inside ADR-0017 and ADR-0013 (spec 34). Confidence 70.
- **D?screen-scope** · 2026-12-09 · (proposed) The five daily screens run on closes only, as strategy types the generator proposes on the leader's symbol. *Why:* no new symbol, data path or registry, and 5 rules rather than 10; a wide list is the owner's scope (spec 34). Confidence 60.
- **D?screen-exit** · 2026-12-09 · (proposed) Each screen has its own entry and exit, written in spec 34 and fixed before its first scoring. *Why:* the pack gives no exit or definition, and one exit for all five would sell the oversold screens a session after entry (spec 34). Confidence 35.
- **D?spend-source** · 2026-12-09 · (proposed) The spend ledger reads token counts from the session's transcript, numbers only, after a probe; a record is a floor, not a total. *Why:* no other per-run source exists in the repo (spec 34). Confidence 50.
- **D?spend-where** · 2026-12-09 · (proposed) A spend record is a new file per run under `log/spend/` on a build or plot branch, and a line of `log/spend.jsonl` on `paper-config` for the daily loop. *Why:* no new branch, commit or push, and no shared file on `main` (spec 34). Confidence 60.
- **D?spec34-lanes** · 2026-12-09 · (proposed) Spec 34 lists U2, U4, U1, U3, then the ledger and the scheduled pass, every chunk held. *Why:* the analysis' order for C2, and the owner's hold of 2026-12-09 (spec 34). Confidence 65.
