# Lane 45 - Operational architecture for an unattended trading bot
Checked 2026-12-02. Only pages I actually opened are cited.

## Findings
| Claim | Source | Conf |
|---|---|---|
| FIA (July 2024) lists pre-trade controls: max order size ("fat-finger"), max intraday position, price tolerance, cancel-on-disconnect, kill switches; plus price collars, repeated-execution limits, message throttles, self-match prevention, post-trade analysis. Says controls should be reviewed regularly and settable via API; mentions AI as an evolving technology | https://fia.org/sites/default/files/2024-07/FIA_WP_AUTOMATED%20TRADING%20RISK%20CONTROLS_FINAL_0.pdf (read via pdftotext) | 90 |
| FIA kill switch definition: immediately disables all trading for a participant, blocks new orders, cancels working orders; may still allow risk-reducing orders. Own-built kill switch encouraged | same PDF, s1.5 | 90 |
| FIA: a message throttle should never reject a cancel request | same PDF, s3.4 | 90 |
| FINRA 15-09: kill switch should disable an algo "in a minimal number of steps"; document and review risk parameters; independent QA; testing separated from production; change management with archived code versions; alerts and reconciliations to catch unintended results; limited pilot for new code; one-page summary of each strategy's intent | https://www.finra.org/rules-guidance/notices/15-09 (summary via fetch tool, not verbatim) | 75 |
| SEC Rule 15c3-5 requires pre-trade controls for erroneous orders, credit/capital thresholds, duplicative orders, plus annual review (applies to broker-dealers, not retail; useful as a checklist only) | https://www.sec.gov/files/rules/final/2010/34-63241.pdf (only one line readable) | 55 |
| Alpaca order statuses: new, partially_filled, filled, done_for_day, canceled, expired, replaced, pending_cancel, pending_replace (+ rarer accepted, pending_new, rejected, suspended...). Cancel is rejected in pending_replace. Docs recommend streaming for order state | https://docs.alpaca.markets/docs/orders-at-alpaca | 85 |
| Alpaca client_order_id: <=128 chars, auto-generated if omitted; docs do NOT say how duplicates behave | https://docs.alpaca.markets/reference/postorder | 85 |
| Robinhood crypto API: a third-party mirror of the OpenAPI spec says client_order_id is a UUID idempotency key (repeat returns original order); the 429 status exists. Not verified on official docs (docs.robinhood.com page returned no content) | search result https://apis.io/apis/robinhood/robinhood-orders-api/ (not opened) | 40 |
| Robinhood crypto rate limit: conflicting third-party claims (100/min, 300 burst vs "undocumented") | https://jamestford.github.io/pyhood/rate-limits/ (search snippet only) | 25 |
| Windows Task Scheduler triggers include at boot, at logon, at time/daily, idle, on event | https://learn.microsoft.com/en-us/windows/win32/taskschd/task-scheduler-start-page | 90 |
| Task Scheduler settings exist for: StartWhenAvailable (run after missed time), WakeToRun, RestartCount/RestartInterval, MultipleInstances (IgnoreNew/Queue/Parallel), RunOnlyIfNetworkAvailable, ExecutionTimeLimit (default 3 days), AllowStartIfOnBatteries | https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/new-scheduledtasksettingsset | 90 |
| Windows DPAPI (.NET ProtectedData) encrypts with user or machine scope, no key management needed | https://learn.microsoft.com/en-us/dotnet/standard/security/how-to-use-data-protection | 90 |
| Hetzner Cloud: cheapest shared plan CPX02 1 vCPU/1 GB/20 GB EUR 5.49/mo (Helsinki, ex VAT); CPX12 2 GB EUR 9.99; CPX22 2 vCPU/4 GB EUR 16.99; CPX02 order button showed unavailable | https://www.hetzner.com/cloud/regular-performance/ and https://www.hetzner.com/cloud/ | 80 |
| Healthchecks.io: free tier 20 jobs, 100 log entries per job; Business $20/mo adds SMS/phone credits (dead-man-switch ping service) | https://healthchecks.io/pricing/ | 85 |

## Not found / uncertain
- Official Robinhood docs for client_order_id idempotency, rate limits, order states (docs.robinhood.com returned empty). Nothing on the Robinhood stock/options MCP's idempotency or limits was checked (other lane).
- Alpaca duplicate-ID behaviour: undocumented on pages read; must test in paper.
- FIA-vs-AI specifics: AI is mentioned only in the introduction; no AI-specific control found.
- Not opened: AWS/Azure/DigitalOcean pricing, Windows service (NSSM/sc.exe) docs, Windows Credential Manager docs, Windows Update restart behaviour. NOT FOUND within effort budget.
- Home-PC uptime/failure statistics: NOT FOUND (reasoning below is design inference).

## Implications for this project
- Where to run: a home Windows PC fails through sleep, Windows Update reboots, power/ISP outages and the owner closing the lid. Task Scheduler can mitigate (StartWhenAvailable, restart on failure, IgnoreNew) but cannot make it reliable. Because the bot only needs a few API calls per day and no low latency, a EUR 5-10/month VPS (Hetzner-class) is enough, running one scheduled job or small service; keep the PC for development and the dashboard. (Inference from sources above.)
- Tag every order with a client-generated unique ID created and persisted BEFORE sending. After any timeout or 5xx, query by that ID before retrying; never blind-retry. Idempotency semantics must be tested per broker, since docs are silent or unverified.
- Model orders as a persisted state machine (created, submitted, accepted, partial, filled, canceled, rejected, unknown) plus an append-only event log (JSON lines or SQLite insert-only); reconcile positions, cash and open orders with the broker at start, after every cycle and daily, and halt on any mismatch.
- Pre-trade checks to implement (FIA/15c3-5 list translated): max order notional, max position per symbol and total exposure, price tolerance vs last quote, duplicate-order guard, max orders per day/minute, daily loss limit, allow-list of symbols, market-hours check, stale-data check, never cancel-throttled. Kill switch = one file/flag/dashboard button that cancels working orders and blocks new risk-increasing orders, callable independent of the agent. Robinhood's per-order app approval is a free extra human gate in the early phase.
- Secrets: keep out of the repo and out of the agent's context; DPAPI/Credential Manager on Windows, env vars/systemd credentials on VPS; use least-privilege API keys where the broker allows. Alerting: dead-man-switch ping (Healthchecks free tier) after each successful cycle, plus push/email on halts, mismatches, rejects.

## Tooling verdicts
- Hetzner-class VPS: use (maybe) - EUR 5.49-9.99/mo; check stock and EU/US region and latency not critical.
- Windows Task Scheduler: maybe - fine for development/paper phase with restart settings; not for live money unattended.
- Healthchecks.io: use - free for 20 jobs; $5-20 paid optional.
- Windows DPAPI / Credential Manager: use on the PC; VPS needs a Linux equivalent.
- SQLite append-only log: use - zero cost (design choice, not sourced).
- Alpaca paper API: maybe as a test double for the order state machine - free (pricing not checked).

## Plan pitch
Build a small "execution core" separate from the AI agent: the agent only proposes orders as structured JSON; the core validates against hard risk limits, assigns persisted client IDs, submits, tracks state, logs append-only, reconciles, and owns the kill switch. The same core runs in the simulator against recorded data, so the controls get tested before any real money. Run it as a scheduled job on a cheap VPS with a dead-man-switch ping.

## Claims that most need independent verification
1. Robinhood's real idempotency behaviour for client_order_id and its rate limits (third-party sources only, conflicting).
2. That Robinhood's MCP/stock order path exposes any client ID at all (not checked here).
3. FINRA 15-09 details above come from a summarised fetch, not verbatim text.
