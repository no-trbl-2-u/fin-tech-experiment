# Round 17 (2026-12-14): the cockpit site

Asked in a cloud session's chat, as question dialogs. The owner had asked for "a website I can go to that shows me all three tracks combined, separately at high level, separately at the low level in real time, and the architecture of each track with similarities and differences of each. I want to know how much money they're winning/losing in real-time, but I also want to see the trends day-to-day over time".

Misses against `docs/interview/RULES.md`, recorded as they happened: no question carried "Not sure yet" (rule 9); the favourites carried a reason but not always a confidence level and what would change it (rule 11); the round ran to five bundles (rule 10); no first instinct was asked for before the host and key questions, which are harder to reverse (rule 13). The decisions below are Proposed in ADR-0066 and none is in force until the owner accepts it.

Facts given to the owner before or inside the questions:

- The three tracks share one Alpaca paper account; orders are told apart by the `client_order_id` prefix.
- A Claude artifact keeps one address and is updated in place, and polls the owner's connectors itself (confidence 85).
- Cloudflare drawbacks as first stated: a broker key stored there; Alpaca keys are trade-capable with no read-only scope (confidence 65, unverified); Robinhood has no key-based read (confidence 70); more parts to run.
- A Claude artifact page cannot read GitHub, so the ledgers would have to be copied in by a Claude session.
- Robinhood has two accounts: the default personal account, and the one nicknamed MCP, the only one agents may trade, holding $0.

## Bundle 1: what the site is

| # | Question | Options shown | Answer |
|---|---|---|---|
| 1 | "Real-time" P&L for the three tracks: what refresh rate is required? | Poll 15-60 s (Recommended); streaming, sub-second; minutes, from ledgers. | "Poll 15-60 s". |
| 2 | Where does the site live? | Claude artifact (Recommended); Cloudflare Worker + Access; GitHub Pages, static. | "If it's a Claude artifact Will it just update over and over or will it be a new one each time? And what's the drawback or risk of the cloudflare one?" |
| 3 | "Low level" per track: which records must the page show live? | Orders, fills, positions; agent decisions; session trace; governor + limits (several may be chosen). | "Orders, fills, positions", "Governor + limits", "Agent decisions". |
| 4 | Scope of money shown? | Paper only (Recommended); paper now, real-money slots; paper + Robinhood now. | "All 3". |

## Bundle 2: the two answers that needed a second question

| # | Question | Options shown | Answer |
|---|---|---|---|
| 5 | Which host? (The artifact keeps one address and updates in place; Cloudflare's three drawbacks were in the question.) | Claude artifact (Recommended); Cloudflare Worker + Access; artifact now, Cloudflare later. | "Claude artifact". Replaced by question 7's answer. |
| 6 | Money scope: you answered "All 3". Which meaning? | Paper + real slots + Robinhood now (Recommended); all 3 tracks, paper only; paper + empty real slots. | "Paper + real slots + Robinhood now". |

## Bundle 3: after the checks

| # | Question | Options shown | Answer |
|---|---|---|---|
| 7 | The page cannot read GitHub, so a Claude session must copy the ledgers in. How often? Each run counts against ADR-0009. | End of each trading session (Recommended); new hourly scheduled task; new once-daily scheduled task; manual for now. | "let's plans the cloudflare one instead". |
| 8 | Which Robinhood account does the real-money panel read? | MCP account only (Recommended); both accounts. | "Both accounts". |

## Bundle 4: the Cloudflare plan

| # | Question | Options shown | Answer |
|---|---|---|---|
| 9 | A Cloudflare Worker cannot read Robinhood (confidence 70). How should real money be shown? | Companion Claude artifact (Recommended); leave real money off for now; daily Claude copy. | "Daily Claude copy". |
| 10 | Live data needs the Alpaca paper key stored as a Cloudflare Worker secret, typed in by you, behind a login, read routes only. Store the paper key there? | Yes, paper key in Cloudflare (Recommended); no key, ledgers only. | "Yes, paper key in Cloudflare". |
| 11 | What should this session deliver for the Cloudflare cockpit? | Plan only (Recommended); plan, then build now; visual page only. | "Plan, design system, and wireframes". |

## Bundle 5: the wireframes

The owner asked, on seeing the wireframes: "the top 'Overview/ETF/Stock/etc' buttons. Instead, can you give me a few Tabs options?" Four were drawn on the canvas.

| # | Question | Options shown | Answer |
|---|---|---|---|
| 12 | Which tab style replaces the pill buttons on every wireframe board? | D. Two levels (Recommended, confidence 70); A. Underline tabs; B. Segmented control; C. Folder tabs. | "C. Folder tabs". |

The question was asked twice: the first dialog carried text previews the owner could not read ("I don't see anything in the options in this question tool"). A wireframe choice, not an ADR matter; it is in the design system as the Tabs component.

## What came of it

- ADR-0066 (Proposed, then Accepted the same day; see "Acceptance" below): the host, the read-only rule, the paper key, the login, the deploy route, the daily Robinhood copy.
- Plan spec 41. Plotted as held until ADR-0066 was Accepted; the hold was dropped in the same pull request when the owner accepted it.
- A design system and wireframes, as Claude artifacts named in the pull request.

## Acceptance

After the pull request's checks passed, the owner wrote in chat (2026-12-14): "merge the PR and accept ADR-0066" and "Designs look good". ADR-0066 is Accepted on those words. The design system and the wireframes stand as shown, with folder tabs.

## Bundle 6: phone navigation and motion

After acceptance the owner wrote (2026-12-14): "Let's discuss the mobile designs (mobile screen). I don't love that we have to swipe through the tabs at the top. Can you propose a few different ideas as an alternative?", "Can you include some animations/movement/more tactile designs? More visuals, less words?" and "Once I land on the mobile design tab alternative, let's create a mockup claude artifact so I can see what it would feel like (Both in desktop and in mobile)". Four phone navigation options were drawn on the canvas as boards that respond to a tap.

| # | Question | Options shown | Answer |
|---|---|---|---|
| 13 | Four phone navigation ideas are on the wireframes canvas. Which one replaces the swipe tabs on the phone? | A. Bar + track switch (Recommended); B. Bar + track fan; C. One button + sheet; D. Side rail. | "B. Bar + track fan". |
| 14 | You asked for more animation, tactile feel, more visuals and fewer words. Where should that apply? | Mockup only (Recommended); mockup and wireframes; wireframes only. | "Mockup and wireframes". |

The owner chose against the marked favourite on both.

While the rework ran the owner added, in chat: "in the desktop view, can we lean into the folder feel and just get a thin border around the panel? So the what's showing in the tab feels a little more encapsulated?" Taken as an instruction, not asked back: on desktop the folder tabs join one panel with a thin border.

Design choices, not ADR matters. They change the wireframes, the design system and a new click-through mockup (a Claude artifact, sample numbers only). Plan spec 41 is unchanged: its chunks build to the wireframes as they stand when each chunk starts.

## Bundle 7: chart marks and the reason behind each event

On the mockup's track chart the owner asked (2026-12-14): "Is there anyway to get more information on the chart? Points of interest, buy/sell steps?"

| # | Question | Options shown | Answer |
|---|---|---|---|
| 15 | Which extra information should the Cockpit track chart show? Pick any number. | Trade markers (Recommended); crosshair readout (Recommended); price levels; session marks. | All four, and typed: "I would also like to click in to a buy/sell/stop-out and governor refusal (or AI agent interjection/decision) in order to get the "why". Was it a rule? Explain the rule. Was it the agent? Explain the decision. If that data isn't already logged for you to build the cockpit with, that'll have to be another conversation we have while we build the cockpit". |
| 16 | Where should the chart marks be added? | Mockup first (Recommended); mockup, wireframes, design system; design system rule only. | "Mockup, wireframes, design system". |

Design choices, not ADR matters. The mockup, the wireframes and the design system now carry chart marks (buy, sell, stop-out, refusal, agent note), a crosshair, level lines, session marks and a sheet that opens from any mark, tape row or decision card and shows who asked, what the governor said, what the broker did and the reason. All text in them is sample text.

What is logged today for that sheet, from a read of the code and the three ledger branches the same day (not a decision; the owner said this is a later conversation):

- Logged with a reason: stock and crypto buy decisions (the decision file's `reason` and `inputs` are copied into the ledger `decision` line, linked to the order and fills by `client_order_id`); an agent's early sell on stock; crypto target sells (`note` `target_sell` with `reason`); the daily loop's keep-or-change of the ETF rule (`paper-config:log/decisions.jsonl`).
- Logged in part: a refusal carries `codes` and `reasons` as sentences, without the limit, the value and the order's size as separate fields (`engine/governor.py`, `scripts/daytrade_order.py`); the ETF `decision` line carries the rule label and target weights but not the inputs behind the weight (`scripts/daily_paper_run.py`); a crypto stop fill and an end-of-day flatten carry no reason field, only an id suffix (`-stop`, `-f-`); a stock bracket leg fill carries `leg`, and none is on the branch yet.
- Not logged: an agent's "hold". Stops are never moved on either day-trading track, so there is no such event.
- Local only (git-ignored), so the cockpit's Worker cannot read them: candidates, departures, estimates and session notes under `data/` and parts of `results/`.

## After bundle 7: the mockup, by the owner's hand and word

The owner edited the mockup on its own page: the first tab reads "Traders", and ETF, Stock and Crypto left the desktop tab row (a track opens from its card on Traders). Asked what should happen with the desktop tabs, the owner typed (2026-12-14): "Yeah, I edited directly from the mockup to remove the "sub tabs" from the main tab. However, once you click in, there's no obvious way to get back to the traders tab, so add a pretty obvious "(x)" in the upper right hand corner of the panel so the user knows how to get out of the specific sub-panel (ie. stock/etf/crypto)". On where it goes: "For now, mockup only. Once we get the mockup 100% aligned with me, we'll propogate".

Then, in chat: "this is absolutely perfect for me", and two more instructions: "Can a user click into a piece of the architecture in order to understand it better? (Just render a card with visuals underneat the animated track with the details and visual)" and "Also, no need for the moving line underneath".

Done in the mockup only: a round close button at the upper right of a track panel on desktop (Esc does the same); on the Architecture view a card under the lanes for the picked step, with a short text, three facts and a picture, and earlier and later buttons; the refresh progress line is gone. "The moving line underneath" was read as that progress line at the panel's lower edge (Claude's reading, confidence 75).

So the mockup is now ahead of the wireframes and the design system on four points: the name "Traders", four desktop tabs with the close button, the architecture card, no progress line. They follow when the owner says the mockup is settled.

## Bundle 8: the merge and the propagation

| # | Question | Options shown | Answer |
|---|---|---|---|
| 17 | PR #267 holds only the interview notes of today's design answers. Should I merge PR #267 once its checks pass? | Merge when green (Recommended); not yet; I merge it myself. | "Merge when green". |
| 18 | The mockup is ahead of the wireframes and the design system on four points (the name "Traders", four desktop tabs with the close button, the architecture detail card, no refresh line). You said to propagate once the mockup is 100% aligned. Is it? | Not yet, I'll review first (Recommended); yes, propagate now; propagate design only. | "Yes, propagate now". |

Both checks had already passed, so auto-merge could not be switched on; PR #267 was merged directly on that answer (merge commit `9baba58`). The four points went onto the wireframes and into the design system the same day. The plan side is `plan/pending/plot-reason-sheet.md`: three chunks added to plan spec 41 (chart marks, the reason sheet, the architecture step card) and one open question.

## Bundle 9: the references and the build

PR #268 (the three chunks of bundle 8) was merged on the owner's word, in chat: "merge PR #268 when green" (merge commit `deba8d8`).

Then, in chat (2026-12-14): "Okay, did we do a proper plot pointing to these references? If so, spawn subagents to get this all built. Use the appropriate models for each. While it's building, ask me whatever is needed to get this site configured".

The answer to the first sentence was no: plan spec 41 and the two pending plots named the mockup, the wireframes and the design system in words only, and no link or copy was in the repository. Put right the same day: `design/handoff/2026-12-14/` holds the three artifacts byte for byte with their links and versions, and `plan/pending/plot-the-handoff.md` adds the pointer to plan spec 41 and one chunk for the port map. The build of plan spec 41 was started on that instruction, after the references were in (Claude's reading of "If so": the owner wants the build to run against the references, so the references came first; confidence 80).

## Bundle 10: landing, the site's name, login, and what the build needs

| # | Question | Options shown | Answer |
|---|---|---|---|
| 19 | PR #269 holds only the design references and the plan pointer. How should the work land? | Merge #269 when green, then one build PR (Recommended); everything in #269; one PR per chunk. | "Merge #269 when green, then one build PR". |
| 20 | Chunk 41.5 is the only large chunk. Which model builds it? | Sonnet build + Sonnet reviewer (Recommended); Opus build + Sonnet reviewer. | "Opus build + Sonnet reviewer". |
| 21 | What should the Cloudflare Worker be called? | cockpit (Recommended); fin-tech-cockpit; my own domain. | "fin-tech-cockpit". |
| 22 | Who may log in, and how? | Only me, emailed one-time code (Recommended); only me, Google sign-in; me plus other people. | "Only me, emailed one-time code". |
| 23 | Cloudflare Access runs on the Zero Trust Free plan, which wants a payment method on file. Acceptable? | Yes, I add a card, $0 plan (Recommended); already set up; no card on Cloudflare. | "Already set up". |
| 24 | Who creates the D1 database for the real-money page? | Claude, through your Cloudflare connector (Recommended); I create it myself. | "Claude, through your Cloudflare connector". |
| 25 | How often is the Robinhood copy made? | Once a day after the stock close (Recommended); twice a day; build it, do not schedule yet. | "Once a day after the stock close". |
| 26 | The reason sheet can only show what the ledgers log today. What now? | Ship with what is logged (Recommended); plot the ledger changes now; add refusal fields in this build. | "Plot the ledger changes now". |

PR #269 was merged on answer 19 after both checks passed (merge commit `0d11654`). Answer 25 settles open question 4 of plan spec 41, and answer 22 its question 5 (the owner still sets the email in Cloudflare; it is not written in the repository). Answer 26: the reason sheet is built on what is logged, and the missing ledger fields are plotted on their own, with no code in this build.

## Bundle 11: the key, the copy's schedule, and one isolation exception

| # | Question | Options shown | Answer |
|---|---|---|---|
| 27 | Which Alpaca paper key goes into Cloudflare? Alpaca's documents show no read-only key for the Trading API and do not say whether a paper account can hold two keys. | The existing paper key (Recommended); I check Alpaca for a second key first. | "The existing paper key". |
| 28 | Who creates the schedule of the daily Robinhood copy once the copy skill is merged? | Claude creates it, paused until I say go (Recommended); Claude creates it and switches it on; I create it myself. | "Claude creates it and switches it on". |
| 29 | Five isolation tests fail because `scripts/cockpit_limits.py` reads the stock and crypto day-trader configs to write the site's limits file. May it be named as a second read-only exception? | Yes, read-only exception with a guard test (Recommended); no, keep isolation as it is. | "Yes, read-only exception with a guard test". |

Answer 27 settles open question 1 of plan spec 41 (the key is stored as it is; the Worker sends `GET` only). Answer 28 changes the spec's "The owner starts the schedule": Claude creates the scheduled task after the merge, with the Robinhood and Cloudflare connectors only, and it runs from the first market day. Answer 29 is in the three isolation tests and in `tests/test_cockpit_limits_isolation.py`.

Done outside the repository on answer 24: the D1 database `fin-tech-cockpit` was created through the owner's Cloudflare connector, then its one table `real_money` and one index from `cockpit/schema.sql`. The table is empty.

Found while building: the architecture texts of the mockup were samples and several were wrong against the code (the stock track's first entry time, "nothing held overnight", the crypto flatten's time and who starts it, the governor's number of checks). The site draws `cockpit/public/architecture.json`, which is checked against the code; the mockup artifact still shows the old sample texts.

## Bundle 12: when the build pull request opens and who merges it

The owner wrote: "open the build PR when the last builder finishes" and "Do you need anything from me or do you see this being able to go live right away?"

| # | Question | Options shown | Answer |
|---|---|---|---|
| 30 | A reviewer found 6 defects in the overview and track views. When should the build pull request open? | After the fixes (Recommended); right after the last builder. | "After the fixes". |
| 31 | The build pull request: who merges it? | Claude merges when green (Recommended); I merge it myself. | "Claude merges when green". |

## Bundle 13: the first build failed (2026-12-15)

The owner tapped Deploy in Cloudflare after pull request 274 merged. The first build stopped in `scripts/write-commit.mjs`: a manual deploy sets the build's commit variable to a value that is not a sha, and the script treated that as fatal. The owner asked: "You should have cloudflare access, could you add the env vars? Also, did this fail because of that?" Answer given: no, the build script was at fault, and a session does not add the two secrets (the rule in `CLAUDE.md`; the connector also has no tool for it). The script now never stops a build.

| # | Question | Options shown | Answer |
|---|---|---|---|
| 32 | The build fix goes up as a new pull request. Who merges it? | Claude merges when green (Recommended); I merge it myself. | "Claude merges when green". |
| 33 | On the Cloudflare create screen, which toggles did you set before tapping Deploy? | Access ON, Preview builds OFF; left as they were; not sure. | "Access ON, Preview builds OFF". |

Also on 2026-12-15: the scheduled task of the daily real-money copy was created and switched on (weekdays 16:37 New York). The account does not let a session attach connectors to a scheduled task, so the owner adds the Robinhood and Cloudflare connectors to it by hand; until then it runs without them and writes nothing.

## Still open

In plan spec 41 "Open questions": how late a ledger line reaches the page (measured in 41.11); what the copy session writes through if the Cloudflare connector stops. The other three were answered in bundles 10 and 11.

The reason sheet (question 15): which of the gaps above to close, and where (the ledger line, a new field, or a recompute in the browser from `limits.json`). The owner set this aside for the build. It is an open question of plan spec 41 (added by `plan/pending/plot-reason-sheet.md`).

Knob lines: the refresh step (15, 30 or 60 seconds) is a control on the page. Nothing else here is a dashboard knob; the host, the key and the copy change by ADR.
