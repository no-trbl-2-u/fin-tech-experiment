DRAFT — not binding. A plan for how to run round 3. It decides nothing. Answers become ADRs only after the owner gives them and accepts them.

Prepared 2026-12-03. Rules: `docs/interview/RULES.md`. Topics: `.claude/skills/fin-tech-interview/SKILL.md`, Round 3. Settled items are not re-asked (ADR-0002 to ADR-0016, rounds 0 to 2).

## Opening line for the owner

This is round 3: limits, gate numbers, pre-mortem, plan. It has 3 bundles and 12 questions. It sets the numbers that go into the charter and `config/limits.yaml`. All dollar figures use the $500 first stake (ADR-0006), with the $2,000 budget beside them (ADR-0005).

## Fixed numbers used in every option below

- Budget $2,000 (ADR-0005). First stake $500 (ADR-0006). Permanent stop $2,000 lost in total (ADR-0005).
- Percent figures are shown with dollars. "$X of $500" and "$Y of $2,000" are the same rule on the two sizes.
- Reference returns come from research, not decisions. S&P 500 fund: about 10% a year long run, about $50 a year on $500 (`research/raw/42-index-baseline.md`, Damodaran figure, confidence 65). Savings bar: about 4.25%, about $21 a year on $500 (`research/practitioner-pass.md` line 52, to re-check).

## Who picks, in one table

| Question | Owner picks or favourite allowed | Why |
|---|---|---|
| Largest position, risk per trade, daily loss stop | Owner picks, no favourite | Owner's money and risk (RULES 12) |
| Q8 yardstick | Owner picks, no favourite | What success means (RULES 12) |
| "About equal" return gap, drawdown ratio | Owner picks, no favourite | Sets how much the owner accepts giving up |
| Holdout length | Favourite allowed | Test method (RULES 11) |
| Pre-mortem | Owner first, no favourite | RULES 23 |
| Plan | Owner picks, no favourite, instinct first | Hard to reverse (RULES 13) |
| Live-stake stop, review date | Owner picks, no favourite | Owner's money and time |

---

## Bundle 1: Dollar limits

Reversibility for all four: reversible by a new ADR and an edit to `config/limits.yaml` until live trading starts. A loss already taken cannot be undone. Before the first counted run the numbers are written down and then locked for that experiment (CLAUDE.md).

### Terms to teach first (a few plain lines each)

- Stake: the money actually placed in the account. $500 first, up to $2,000.
- Equity: the account's current value.
- Position: what the account holds in one asset at one time.
- Largest position: a cap on one position, as a share of equity.
- Risk per trade: the most the account loses on one trade if the trade is exited at its planned exit price.
- Stop distance: the gap between the entry price and the planned exit price. It turns risk per trade into a position size.
- Daily loss stop: the loss in one day after which the governor refuses new orders until the next day.
- Risk governor: already in the glossary.

New glossary terms: stake, equity, position, largest position, risk per trade, stop distance, daily loss stop.

Evidence on stops, for the teaching lines: stop-losses help only if prices trend; costs and gaps erode them; position caps and portfolio caps matter more than per-trade stops (`research/raw/50-risk-sizing.md`, "Implications"). A buy-and-hold control has no per-trade stop, so risk per trade applies only to strategies that use exits. The research defaults below are rules of thumb, not validated (`research/raw/50-risk-sizing.md`, "Proposed defaults").

### R3-1. Comprehension check (teach-back). No favourite, no tag.

- Type: comprehension. Reversible: not a decision.
- Placed first so the owner has the arithmetic before R3-4. This is a deliberate exception to "decisive question first".
- Question: "If a $20 daily loss stop triggered every day, how many days until a $500 stake is gone?"
- Options: 5 days; 25 days; 100 days; Not sure yet.
- Expected answer: 25. Framing: checking my explanation, not testing the owner (RULES 20).
- If answered wrongly: re-explain with a text table of cumulative losses, then re-ask once (round 1 feedback in RULES.md).

### R3-2. Largest single position

- Type: decision. Hard-to-reverse: no (see bundle note). Owner picks. No favourite, because it is the owner's own money and risk.
- Instinct first: not required by RULES 13 for a reversible item. Ask in the dialog.
- Question: "What is the largest share of the account one position may hold?" (about 12 words)
- Order: smallest to largest.

| Option | Trade-off line (same units for all) | Evidence |
|---|---|---|
| 10% of equity | Worst case on one position: $50 of $500 ($200 of $2,000). Positions needed to be fully invested: 10. | `research/raw/50-risk-sizing.md` proposed default (10%, heuristic); `research/briefing.html` rollout limits |
| 25% of equity | Worst case on one position: $125 of $500 ($500 of $2,000). Positions needed to be fully invested: 4. | `research/raw/50-risk-sizing.md`: max positions 8 to 10 is the default, so 25% sits outside it |
| 50% of equity | Worst case on one position: $250 of $500 ($1,000 of $2,000). Positions needed to be fully invested: 2. | Same file. No source for 50%. Shown to span the range |
| 100% of equity | Worst case on one position: $500 of $500 ($2,000 of $2,000). Positions needed to be fully invested: 1. | Needed if the buy-and-hold control holds one fund (`ROADMAP.md` build order, item 5) |
| Not sure yet | Goes to QUESTIONS with what is needed: first simulator runs by position size. | |

What each answer changes: `max_position_pct` in `config/limits.yaml` (stand-in 10, not agreed). Note: a one-fund control needs a cap of 100% for that fund. A separate cap for index funds against single stocks is not asked here. It is listed under "Not asked".

### R3-3. Risk per trade

- Type: decision. Reversible until live. Owner picks. No favourite.
- Question: "What is the most one trade may lose, as a share of the account?"
- Order: smallest to largest.

| Option | Trade-off line | Evidence |
|---|---|---|
| 0.5% of equity | Loss if exited at plan: $2.50 of $500 ($10 of $2,000). Full-loss trades to lose the whole $500: 200. | `research/raw/50-risk-sizing.md`: default 0.5%, range 0.25% to 1% |
| 1% of equity | Loss if exited at plan: $5 of $500 ($20 of $2,000). Full-loss trades to lose the whole $500: 100. | Same file, top of the range |
| 2% of equity | Loss if exited at plan: $10 of $500 ($40 of $2,000). Full-loss trades to lose the whole $500: 50. | No source. Outside the researched range |
| 5% of equity | Loss if exited at plan: $25 of $500 ($100 of $2,000). Full-loss trades to lose the whole $500: 20. | No source. Outside the researched range |
| Not sure yet | Goes to QUESTIONS: needs the first runs of a strategy that uses exits. | |

What it changes: a new key in `config/limits.yaml` (none exists today). Weak point to say aloud: small risk per trade means very small orders at a $500 stake, and spread cost is a larger share of a small order. The simulator has not measured this yet.

### R3-4. Daily loss stop (dollars first)

- Type: decision. Reversible until live. Owner picks. No favourite.
- Question: "How many dollars lost in one day should stop new orders for that day?"
- Ask for the owner's number in dollars first (RULES 17), then show the options.
- Order: smallest to largest.

| Option | Trade-off line | Evidence |
|---|---|---|
| $10 a day | 2% of $500 ($40 at $2,000). Stopped days to lose the whole $500: 50. | `research/raw/50-risk-sizing.md`: daily limit 2%; `research/briefing.html` rollout limits |
| $25 a day | 5% of $500 ($100 at $2,000). Stopped days to lose the whole $500: 20. | No source. Shown to span the range |
| $50 a day | 10% of $500 ($200 at $2,000). Stopped days to lose the whole $500: 10. | `config/limits.yaml` stand-in. Not agreed |
| $100 a day | 20% of $500 ($400 at $2,000). Stopped days to lose the whole $500: 5. | No source. Shown to span the range |
| Not sure yet | Goes to QUESTIONS: needs the daily swing of the first runs. | |

What it changes: `daily_loss_stop_usd`. The permanent stop of $2,000 (ADR-0005) is unchanged by any answer.

---

## Bundle 2: What counts as passing

Reversibility: the yardstick (R3-5) is reversible by a new ADR. The three gate numbers are reversible only before the first counted run. After that they are locked for that experiment (CLAUDE.md, `docs/experiments/`). The owner should hear this before answering.

### Terms to teach first

- Yardstick: what a result is compared with. Two exist: a savings account (ADR-0002) and an S&P 500 fund (ADR-0007).
- Savings rate: what a top savings account pays a year. About 4.25% today, to re-check.
- Shortfall: how many points a year a strategy earns less than the index fund, after costs, over the same dates.
- Max drawdown: already in the glossary. Add the idea of a ratio: strategy's largest drop divided by the index fund's largest drop over the same dates.
- Holdout: already in the glossary.
- Test window: the stretch of past data a strategy is compared over.
- Gate and pass number: a stage's pass test and the figure it is tested against. Written down before the run.
- Why a short test cannot show a small gap: 1 point a year on $500 is about $0.42 a month. This is Claude's arithmetic, not from a source.

New glossary terms: yardstick, savings rate, shortfall, drawdown ratio, test window, gate, pass number.

### R3-5. Which yardstick decides success (Q8)

- Type: decision. Reversible by a new ADR. Owner picks. No favourite, because it defines what success means to the owner.
- Question: "Should the index-fund test replace the savings-account goal, or sit beside it?"
- Order: fewest tests to most tests.

| Option | Trade-off line | Evidence |
|---|---|---|
| Index test only (ADR-0002's yardstick superseded) | Return needed: about the index fund's, roughly $50 a year on $500. Savings bar of $21 a year is not tested. | ADR-0007; `research/raw/42-index-baseline.md` |
| Both must pass | Return needed: about the index fund's and at least $21 a year on $500. Both tests apply in every window. | ADR-0002, ADR-0007; `research/practitioner-pass.md` line 52 |
| Savings is the goal, index test releases money | Return needed to release money: about the index fund's, roughly $50 a year on $500. The $21 savings bar is reported only. | ADR-0002, ADR-0007 as written |
| Not sure yet | Goes to QUESTIONS (Q8 stays open). | |

What each changes: which line the charter writes under "Goal and benchmark". The first option needs a new ADR that supersedes ADR-0002. ADR-0002 is not edited (CLAUDE.md).

### R3-6. How close is "about equal" return (Q9)

- Type: decision. Reversible only before the first counted run. Owner picks. No favourite.
- Question: "How many points a year behind the index fund may a passing strategy be, after costs?"
- Order: smallest to largest. Index fund assumed at about $50 a year on $500.

| Option | Trade-off line | Evidence |
|---|---|---|
| 0 points (must match or beat) | Shortfall allowed: $0 a year on $500 ($0 on $2,000). Share of the index's return given up: 0%. | ADR-0007 reads "about equal", so a strict zero is a stricter reading |
| 1 point | Shortfall allowed: $5 a year on $500 ($20 on $2,000). Share of the index's return given up: 10%. | `research/verify/V5-strategy-edge.md` (d): Faber trend rule was 0.86 points ahead over 1901-2012 (confidence 93), so it passes at every option |
| 2 points | Shortfall allowed: $10 a year on $500 ($40 on $2,000). Share of the index's return given up: 20%. | `research/practitioner-pass.md` line 50: a trend-fund proxy (DBMF) was about 7 points behind (8% against 15%), about $35 a year on $500, so it fails at every option |
| 3 points | Shortfall allowed: $15 a year on $500 ($60 on $2,000). Share of the index's return given up: 30%. | Same two sources |
| Not sure yet | Goes to QUESTIONS: needs the first backtest gaps. | |

What each changes: the "about equal" number in the charter's stage gates and in every `docs/experiments/` entry. Weak point to say aloud: both reference results come from different periods and sources; neither was run on this project's costs.

### R3-7. How much smaller the largest drop must be (Q9)

- Type: decision. Reversible only before the first counted run. Owner picks. No favourite.
- Question: "The strategy's largest drop must be at most what share of the index fund's?"
- Order: loosest to tightest. Worked case: the index falls 30% on $500, a $150 loss.

| Option | Trade-off line | Evidence |
|---|---|---|
| 90% of the index's drop | Largest loss in that case: $135 of $150 on $500. Dollars spared: $15. | Faber 1901-2012 (51%) and DBMF proxy (59%) both pass. `research/verify/V5-strategy-edge.md` (d); `research/practitioner-pass.md` line 50 |
| 75% of the index's drop | Largest loss in that case: $112.50 of $150 on $500. Dollars spared: $37.50. | Same two. Both pass |
| 50% of the index's drop | Largest loss in that case: $75 of $150 on $500. Dollars spared: $75. | Faber 1901-2012 is 50.5% (42.24 against 83.66) and fails by half a point. DBMF proxy fails |
| 33% of the index's drop | Largest loss in that case: $50 of $150 on $500. Dollars spared: $100. | Faber 2006-2016 was about 33% (16.7 against 51), reported in a search snippet, confidence 45. DBMF fails |
| Not sure yet | Goes to QUESTIONS: needs the first backtest drawdowns. | |

What each changes: "clearly smaller" in the charter. The tighter the number, the fewer strategies pass, and the fewer attempts are needed to find a lucky one (ADR-0011 notes the false-pass risk). The index fund's own drawdowns for the window are not in the repo; the research says to compute them from data (`research/raw/42-index-baseline.md`, "Not found").

### R3-8. How much of the newest data is held back (Q9)

- Type: decision. Reversible only before the first counted run. Favourite allowed (test method).
- Question: "How much of the newest price data is held back for one final check?"
- Example window: 5 years, the ROADMAP's example. Real window not set (see "Not asked").
- Favourite (Claude's draft): 2 newest years of 5. Confidence 45. Reason: one year shows one market regime, and a slow strategy trades rarely (ADR-0006 evidence). What would change it: a vendor giving 10 or more years, then a share such as 20% would fit; or crypto data too short to hold any back (ADR-0011).
- Order: smallest to largest. The favourite goes first on the real dialog, with "(Recommended)". The table keeps the order by size.

| Option | Trade-off line | Evidence |
|---|---|---|
| 1 year of 5 | Held back: 1 year. Left to tune on: 4 years. The final check sees one market regime. | `ROADMAP.md` phase 6 stage 1; ADR-0011 |
| 2 years of 5 (Recommended) | Held back: 2 years. Left to tune on: 3 years. The final check sees up to two regimes. | Same. About 45 tries on 5 years can produce a lucky result (`ROADMAP.md`) |
| 3 years of 5 | Held back: 3 years. Left to tune on: 2 years. The final check is longer than the tuning data. | Same |
| Not sure yet | Goes to QUESTIONS (Q9). | |

---

## Bundle 3: Pre-mortem, plan, stop conditions

Run in this order. The pre-mortem comes first because the plan is hard to reverse (RULES 23). The plan comes before the stop conditions because the stop conditions refer to it.

### Terms to teach first

- Pre-mortem: picture the project six months from now, failed badly, then list what happened.
- Early-warning sign: something visible before the failure.
- Stop condition: a rule agreed in advance that ends or pauses work ("keep going unless X by date Y").
- Plan: the strategy family the project builds and tests first.
- Control strategy: a simple strategy used only for comparison. Buy and hold is one.
- Trend rule: hold an asset while its price is above its recent average, otherwise hold cash. Faber's rule is one.
- Review date: a date on which the owner checks the stop condition.
- Kill criteria: the stop conditions that end the experiment.
- Recovery maths: already in the glossary. Used in R3-11.

New glossary terms: pre-mortem, early-warning sign, stop condition, kill criteria, review date, plan, control strategy, trend rule.

### R3-9. Pre-mortem (RULES 23)

- Type: discovery. Hard-to-reverse: it precedes hard-to-reverse choices. Owner first. No favourite.
- Step 1, plain chat, before any options: "It is six months from now and this failed badly. What happened?" The owner writes reasons first. Claude shows none.
- Step 2, only after step 1, dialog: "Which two reasons should become early-warning signs with stop conditions?" Options are the owner's reasons plus Claude's, built at interview time.
- Claude's candidate list, to add after the owner's. Each has a possible sign and stop. Equal form, not decisions.

| Candidate reason | Early-warning sign | Evidence |
|---|---|---|
| A strategy passed by luck after many tries and then lost live | Attempt count high next to a pass that does not hold on the holdout | ADR-0011; `ROADMAP.md` phase 6 (about 45 tries); `research/verify/V5-strategy-edge.md` (e), 97% of persisting day traders lost |
| The governor or an outage traded real money with no one watching | A broker statement that does not match the log; failed or repeated runs | ADR-0013; ADR-0004 (Alpaca outages in 2026) |
| Paper results looked better than live would be | Paper fills at the quote with no slippage | ADR-0004 and ADR-0006 evidence (practice fills simulated from quotes) |
| The owner's attention faded after the early daily check-ins | A week with no review | `docs/interview/round-0.md`, Q6 |
| Nothing ever passed and the project ran on with no end | No pass and no review date | ADR-0007 (keep testing, no money, no end date) |
| Refills kept the experiment going after repeated losses | Second deposit | ADR-0005 (refills at the owner's discretion; the $2,000 cap is on total loss) |

Output: the owner's top two become early-warning signs and stop conditions in the charter.

### R3-10. Plan choice

- Type: decision. Hard to reverse: yes, because the build follows it. Owner picks. No favourite.
- Step 1, plain chat, before the options (RULES 13): "What is your first instinct on which approach to build first?" Record the words as given. Show no options until the owner answers.
- Question (dialog): "Which approach should be built and tested first?"
- The briefing's plans are reference, not a menu (ADR-0001). News plan C is out (ADR-0012). The two-broker idea D is already ADR-0004. Crypto plan E is covered by ADR-0010 as paper only. The options below are rebuilt from what remains. The owner may describe their own.
- Same three units in each line: monthly cost estimate, evidence of beating the index after costs, what history can test.
- Cost caveat to state: the dollar estimates are the briefing's (confidence 55). The owner's AI use is paid from the Claude allowance (ADR-0009), so the AI part is not a dollar bill.

| Option | Trade-off line | Evidence |
|---|---|---|
| Slow rules across assets, no AI in the trade loop | Cost: about $5 to $40 a month. Evidence: moderate (Faber, 1901-2012). Testable on: decades of history. | `research/verify/V5-strategy-edge.md` (d), confidence 93 for 1901-2012, 45 since 2012; `research/briefing.html` plan B |
| AI agent decides trades inside the governor's limits | Cost: about $20 to $80 a month. Evidence: none found over 6 months or more after costs. Testable on: only data after the model's training cutoff. | `research/verify/V5-strategy-edge.md` (g); `research/briefing.html` plan A; `ROADMAP.md` phase 6 stage 2 |
| Rules first, AI added later as its own test | Cost: about $5 to $40 first, then $20 to $80. Evidence: moderate for rules, none for the AI part. Testable on: decades for rules, post-cutoff data for AI. | Both files above; ADR-0010, ADR-0011 |
| Not sure yet | Goes to QUESTIONS with what is needed: first simulator runs of the controls. | |

What each changes: `PLAN.md` content in phase 5 and the first experiments. No code depends on this answer yet.

### R3-11. Live-stake stop

- Type: decision. Hard to reverse once money is lost. Owner picks. No favourite.
- Question: "At what loss on the first $500 stake does trading go back to paper?"
- Ask for the owner's dollar number first, then show options.
- Order: smallest to largest. Recovery maths is shown with each.

| Option | Trade-off line | Evidence |
|---|---|---|
| $125 lost | 25% of the $500 stake. Gain needed to recover: +33%. Share of the $2,000 permanent stop used: 6%. | Recovery maths, `docs/GLOSSARY.md`; ADR-0005 |
| $250 lost | 50% of the $500 stake. Gain needed to recover: +100%. Share of the $2,000 permanent stop used: 13%. | Same |
| $500 lost | 100% of the $500 stake. Gain needed to recover: not possible. Share of the $2,000 permanent stop used: 25%. | Same |
| No stake stop, only the $2,000 permanent stop | 400% of the first stake. Gain needed to recover: not applicable. Share of the permanent stop used: 100%. | ADR-0005, ADR-0006 |
| Not sure yet | Goes to QUESTIONS. | |

What each changes: a kill-criteria line in the charter. A refill after a stake stop still counts toward the $2,000 total (ADR-0005).

### R3-12. Review date for "no pass yet" (RULES 24)

- Type: decision. Reversible by a new ADR. Owner picks. No favourite.
- Frame: "Keep going unless X by date Y." X is Claude's assumption, to confirm in the playback: at least one asset-and-strategy pair passes the stage 1 gate (ADR-0007).
- Question: "How many months after charter signing is the first review for a stage 1 pass?"
- Order: shortest to longest. Hours assume 1 hour a week once running (`docs/interview/round-0.md`, Q6); the early daily check-ins add more.

| Option | Trade-off line | Evidence |
|---|---|---|
| 3 months | Owner hours at 1 hour a week: about 13. Real dollars at risk before the review: $0. AI use: up to half the weekly allowance. | ADR-0009; ADR-0007 (no real money before a pass) |
| 6 months | Owner hours at 1 hour a week: about 26. Real dollars at risk before the review: $0. AI use: up to half the weekly allowance. | Same |
| 12 months | Owner hours at 1 hour a week: about 52. Real dollars at risk before the review: $0. AI use: up to half the weekly allowance. ADR-0002's goal is a first year. | Same; ADR-0002 |
| Not sure yet | Goes to QUESTIONS. | |

What it changes: the kill-criteria date in the charter. ADR-0007 says that with no pass, testing continues with no money. A date that ends the work instead would refine ADR-0007 and needs a new ADR. Ask in the playback what happens at the date: continue, re-scope or stop.

---

## Not asked this round (stay OPEN)

- Test window length (Q9). Needs the data depth Alpaca's free data gives. Not found in the repo. Round 4 or a note in the playback.
- Paper account size and how dollar limits scale to it. Not read. Needed before limits run in paper.
- What the daily stop does to open positions: halt new orders only, or close.
- A separate position cap for index funds against single stocks, options and crypto.
- Drawdown halt, weekly loss limit and maximum orders a day (stand-in 20 in `config/limits.yaml`). Research suggests a drawdown halt of 10% to 15% (`research/raw/50-risk-sizing.md`); not on the skill's round 3 list.
- Cap on attempts (ADR-0011 sets counting, not a cap).
- Q4 shorting, Q6 Alpaca agreement, Q7 data and hosting.

## After the round (SKILL "After each round")

1. Play back what was decided, what is open, what Claude assumed. Wait for corrections.
2. Write `docs/interview/round-3.md`, answers as given, dated.
3. One ADR per settled answer, status Proposed, from `0000-template.md`, next number 0017. Update `docs/adr/README.md`.
4. "Not sure yet" answers go to `docs/QUESTIONS.md` with what is needed. Close Q8 and Q9 only if settled.
5. Add the new glossary terms listed in each bundle to `docs/GLOSSARY.md`.
6. Note any rule that got in the way in `docs/interview/RULES.md` feedback.
7. Then the charter draft (`docs/drafts/charter-draft.md`) can be filled for signing.

## Open points for the owner about this plan

- Bundle 1 puts a comprehension check first. This departs from "most decisive first" (RULES 5) so the arithmetic is taught before R3-4.
- R3-8 carries a Claude favourite with confidence 45. Strike it if the owner prefers no favourite on this one.
- All reference returns come from research with the confidence shown. None is a decision.
