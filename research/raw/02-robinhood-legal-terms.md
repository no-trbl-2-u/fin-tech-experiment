# Lane 02: Robinhood legal terms on automated / programmatic access (checked 2026-12-02)

Method: downloaded PDFs from cdn.robinhood.com, extracted text with pdftotext, read clauses directly.
CA = Customer Agreement (Robinhood Financial/Securities), "Revised November 2, 2026".
CCA = Robinhood Crypto Customer Agreement, "Revised November 3, 2026".
T&C = Robinhood Terms & Conditions (PDF footer 20250822, i.e. Aug 2025; no revision date printed).

## Findings
| claim | source URL | confidence |
|---|---|---|
| CA s.29 "API & MCP": Robinhood may give third parties an API/MCP server; "You may not use the API Package or develop Licensee Products without Robinhood's express written consent (and Robinhood may decline any such request...in its sole discretion)." So only Robinhood-sanctioned API/MCP access is authorised. CCA s.20.1 has identical text. | https://cdn.robinhood.com/assets/robinhood/legal/Robinhood%20Customer%20Agreement.pdf ; https://cdn.robinhood.com/assets/robinhood/legal/Robinhood%20Crypto%20Customer%20Agreement.pdf | 90 |
| CA s.29.2: "External AI agents can place real trades and access your portfolio. If you are provided an API key(s), you should treat your API key(s) as sensitive credentials." | CA PDF above | 95 |
| CA s.4.12/credentials clause: "You agree not to allow any person access to your Account, your Account username or password, or permit any other person to give orders or instructions on your Account to Robinhood, without the prior consent of Robinhood." s.4.13 repeats it and adds "This Section does not restrict your use of an AI agent in accordance with Section 29." and "An AI agent is not a Third Party Authorized Representative". CCA 19(g): "I agree not to share my Login Credentials with any other person. I further agree not to allow any other person to trade for any RHC Account." | CA / CCA PDFs | 92 |
| CA s.29.8 "Use of AI Agents" (new, explicit): AI agent = software using AI to view account info or place orders, via API product or in-app. "you are solely responsible for your investment decisions and for any orders placed in your Account pursuant to such instructions." Account stays self-directed (s.2.3); agent output is not advice (s.2.4). CCA 20.8 mirrors it. | CA PDF | 95 |
| Erroneous automated orders: "You acknowledge that AI agents may misinterpret your prompts, generate erroneous, fabricated, or unintended outputs, experience latency, disconnection, or other malfunction... any instruction submitted to Robinhood from an authenticated session of your AI agent shall be final and binding upon you upon receipt by Robinhood, and Robinhood shall have no liability for any Losses arising out of or relating to any such error, malfunction, or unintended behavior of your AI agent." | CA s.29.8 | 95 |
| Revocation does not unwind: "You may revoke any such AI agent's access at any time; provided, however, that you shall remain bound by, and Robinhood shall have no obligation to cancel, reverse, or unwind, any instruction submitted by such agent..." | CA s.29.8 | 95 |
| Unattended operation permitted but you carry the risk: agent "may place orders, including pursuant to a task you schedule to run on a recurring basis, without presenting those orders to you for review and at times when you are not using the Platform... you may not receive the warnings, disclosures, fee or cost information, or notifications"; Robinhood has no liability for non-display. | CA s.29.8 | 95 |
| Market-abuse duty: you are "solely responsible for ensuring that all activity...through an AI agent complies with Applicable Law, including...market manipulation, spoofing, layering, wash trading, marking the close"; agent patterns "may give rise to such conduct, and you assume full responsibility...regardless of whether such conduct was intended". | CA s.29.8 | 95 |
| Margin: if Agentic Account is margin, agent orders can create margin debit; margin calls/liquidation apply "regardless of the agent's settings". | CA s.29.8 | 95 |
| Scope limit: in-app AI agent "may only place orders in an Agentic Account you have opened for that purpose and may not place orders in any other Account you hold"; also governed by "Robinhood Agents Agreement" and the Agentic Account agreement, which control on conflict. (I did not retrieve those two documents.) | CA s.29.8; help: https://robinhood.com/us/en/support/articles/agentic-trading-overview/ | 85 |
| API order risk: latency; orders via API "are not vetted until they are received by Robinhood"; Robinhood may reject; not liable for losses from "technical issues involving any API Products...(including system outages or downtime)"; during disruption "you should attempt to place orders through our App or Website, as [API/MCP] connectivity is not guaranteed." | CA s.29.5-29.7 | 93 |
| Automated Systems / System Failure: you accept risks of "interruption or delays of service, errors or omissions...system failure"; Robinhood not responsible "except to the extent such Losses result from the Indemnified Parties' violation of this Agreement, Applicable Rules, or applicable standards of conduct." (Carve-out is relevant: Robinhood's own errors are not fully excused.) | CA s.14.2, 14.3 | 90 |
| Restriction/termination: s.13 "Robinhood may at any time, at its sole discretion and without prior notice to you: (i) prohibit or restrict your access to the use of the Platform...(ii) restrict your ability to deposit or withdrawal funds, or trade securities in your Account, or (iii) terminate your Account." Reasons include "reasonable suspicion of fraud, diminished capacity, inappropriate activity". Agentic Account specifically: "Robinhood may restrict or suspend order entry into your Agentic Account, or close the Agentic Account...for security, regulatory, or operational reasons." | CA s.13, s.29.8 | 95 |
| Monitoring: if you use an AI agent, Robinhood "may record, retain, review, and use your prompts to that agent, the agent's output, its memory, the directives and run records of any scheduled task...and records of the orders" for supervision, surveillance, disputes. | CA s.35 | 92 |
| T&C (site/app terms): "Robinhood may terminate these Terms and Conditions, or suspend your access to the Service or the Content, with or without cause at any time and effective immediately"; forum conduct list includes "(j) interfere with or disrupt the Service or servers or networks connected to the Service". No explicit scraping/bot/reverse-engineering clause found in this document. | https://cdn.robinhood.com/assets/robinhood/legal/Robinhood%20Terms%20and%20Conditions.pdf | 80 |
| Help center: MCP access needs "a primary individual investing account in good standing", then a dedicated MCP/Agentic account; "Your agent can only trade with funds you deposit into this account"; agent has read access to all accounts; "You are ultimately responsible for the trades your AI agent places." Supported clients incl. Claude Code, Claude Desktop, ChatGPT, Codex, Cursor, Grok, any localhost platform. | https://robinhood.com/us/en/support/articles/agentic-trading-overview/ | 80 (secondary summarised by fetch tool) |
| Other Robinhood docs with explicit anti-bot wording are product-specific (Social User Agreement bans automated data gathering; Chain Testnet ToS bans bots/scrapers), not brokerage terms. | search results only | 55 |

## Not found / uncertain
- No clause in CA, CCA or T&C that literally says "scraping" or "bots" or "reverse engineering" for the brokerage app. Unofficial API use (e.g. reverse-engineered mobile endpoints, community libraries) is therefore not named, but is disallowed by implication: CA s.29.1 consent requirement, the credential-sharing ban, and sole-discretion restriction right (s.13). Inference, confidence 70.
- Robinhood Agents Agreement and the Agentic Account agreement (customer-facing): NOT FOUND (only an internal "friday_agent_agreement.md" test doc surfaced; not customer terms).
- Whether the crypto API key product (docs.robinhood.com/crypto) has separate developer terms: not opened.
- App Use Standards page: no automation rules, no date shown.
- Exact CA section number of credential clause (shown as unnumbered paragraph before s.4.13; labelled 4.12 only by inference).

## Implications for this project
- Use only the official MCP / official crypto API with an Agentic Account; do not use unofficial libraries or share the login with a bot. Doing so risks s.13 restriction without notice.
- Contract puts all loss from agent mistakes (bad prompts, hallucinated orders, disconnects) on the owner; no recourse for erroneous agent orders. Risk controls must live on our side: position/size caps, kill switch, daily loss limit, order sanity checks.
- Use Robinhood's trade-approval setting and fund the Agentic Account with only affordable-loss money; margin on it can liquidate "regardless of the agent's settings", so keep margin off.
- Orders unvetted until received and API availability not guaranteed: cockpit needs heartbeat monitoring and a manual fallback path.
- Robinhood records prompts and run logs; keep our own audit log and expect a surveillance review of repetitive patterns (wash trading/spoofing duty rests on us).
- Terms were revised Nov 2026; re-check before go-live since changes are by posting only.

## Tooling verdicts
- Robinhood official Trading MCP + Agentic Account: use; sanctioned path; no stated fee in terms.
- Robinhood Crypto Trading API (official keys): maybe; sanctioned by CCA s.20 but separate from agentic equities.
- Unofficial/reverse-engineered Robinhood libraries or screen-scraping: avoid; outside consent clause, account-restriction risk.
- Sharing username/password with any bot: avoid; direct breach.

## Plan pitch
Treat Robinhood as the execution endpoint only, behind our own risk gate: the agent proposes, a local rules layer (size, loss, rate limits, kill switch) approves, and only then calls the official MCP, with approval-in-app enabled during an initial live phase. Keep simulation and research entirely off Robinhood, so broker terms never constrain backtesting.

## Claims that most need independent verification
1. Content of the Robinhood Agents Agreement and Agentic Account agreement (could add restrictions or fees beyond the CA).
2. That unofficial API use is a restriction ground (inference; no explicit text).
3. Help-center statements on supported clients and account eligibility (came via summarising fetch, not read directly).
