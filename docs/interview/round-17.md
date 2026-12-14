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

## Still open

In plan spec 41 "Open questions": whether a read-only paper key exists; how late a ledger line reaches the page; what the copy session writes through if the Cloudflare connector stops; whether one copy a day is enough; which email logs in. None was asked this round.

Knob lines: the refresh step (15, 30 or 60 seconds) is a control on the page. Nothing else here is a dashboard knob; the host, the key and the copy change by ADR.
