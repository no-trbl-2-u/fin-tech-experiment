# ADR-0066: The cockpit is a login-gated site on Cloudflare that only reads, with the paper key held as a Cloudflare secret and Robinhood copied in once a day

- Status: Accepted (owner, chat, 2026-12-14: "merge the PR and accept ADR-0066"; proposed the same day on the owner's dialog answers, `docs/interview/round-17.md`)
- Date: 2026-12-14
- Decided by: owner

## Context

The owner asked for one website that shows the three tracks together and one by one, live and day by day, with each track's architecture. Nothing in the repository is deployed, the stack is Python and GitHub Actions (ADR-0014, ADR-0015), and no credential is held anywhere but GitHub's secrets and the owner's PC (`agents.md` "Operational secrets"). A hosted site, a browser language and a broker key kept at a third company are each new, and `plan/bearings.md` says a change to the stack needs a new ADR. Hosting cost is undecided (Q7).

Words used below. A **Worker** is a small program Cloudflare runs for each request. A **Worker secret** is a value Cloudflare keeps for a Worker and never shows again. **Cloudflare Access** is Cloudflare's login page in front of a site. **D1** is Cloudflare's small database. **GET** is the web's read request; it changes nothing at the other end.

## Decision

1. **Host.** The cockpit runs as one Cloudflare Worker with static files, on Cloudflare's free plan. Any paid plan is a new decision (Q7).
2. **Read only.** The Worker answers GET and nothing else. Its upstream addresses are a fixed list in the code: Alpaca's paper trading address, Alpaca's market data address and GitHub's raw file address. It sends no order and cancels none.
3. **The paper key.** The Alpaca paper key and secret are stored as Worker secrets. The owner enters them in Cloudflare. No agent reads, writes or asks for them. No live key is stored there; that would be a new decision.
4. **Login.** Cloudflare Access protects the Worker. Only the owner's email passes.
5. **Deploy.** Cloudflare's own Git integration builds the `cockpit/` folder from `main`. No Cloudflare token is stored in GitHub. Preview deployments stay off.
6. **Language.** The cockpit is plain HTML, CSS and JavaScript with no framework and no package installed at run time. Python stays the language of the engine and the runners.
7. **Real money.** A scheduled Claude session reads both Robinhood accounts once a day through the owner's connector and writes each account's value, cash and positions to a D1 table. It stores the last four digits of an account number, never the number. It sends no order.
8. **Polling.** The page asks for fresh broker data every 15 to 60 seconds; the owner picks the step on the page.

## Options considered

- Host: a Claude artifact (shown first and recommended; chosen at first, then replaced by the owner once the facts below were shown); a Cloudflare Worker with Access (chosen); a static GitHub Pages site (no live broker read).
- Ledger copy, had the artifact stayed: at the end of each trading session; hourly; daily; by hand. The owner answered "let's plans the cloudflare one instead".
- The paper key: stored in Cloudflare (chosen, recommended); no key, ledgers only (orders and prices not live).
- Robinhood: a companion Claude artifact (recommended); left off for now; a daily Claude copy (chosen).
- Robinhood accounts: the account agents may trade only (recommended); both accounts (chosen).
- Refresh: polling every 15 to 60 seconds (chosen, recommended); a sub-second stream; minutes, from ledgers.

## Evidence

- A Claude artifact page may not fetch another host (the artifact server's page rules, read 2026-12-14), so it cannot read the ledgers on GitHub by itself. Confidence 95.
- The repository is public (GitHub's API, 2026-12-14; ADR-0060), so a Worker reads the ledger branches with no token. Confidence 95.
- Cloudflare's free plan allows 100,000 requests a day and 10 ms of CPU a request, and requests for static files are free (Cloudflare's "Limits" and "Pricing" pages, read 2026-12-14). One open tab polling every 15 seconds is about 5,760 requests a day. Confidence 90.
- Cloudflare Access can protect a single Worker on every address it has (Cloudflare's "Cloudflare Access" page for Workers, read 2026-12-14). Confidence 90.
- Cloudflare's Git integration deploys a Worker on each push to the chosen branch (Cloudflare's "Builds" page, read 2026-12-14). Confidence 90.
- Weak: whether an Alpaca Trading API paper key can be made read-only. Alpaca documents read-only keys for its Broker API only (`credential-management`, read 2026-12-14). Confidence 60 that a paper key cannot.
- Weak: Robinhood offers no key-based read of a stock account. Confidence 70; not checked against Robinhood's own pages.
- Weak: GitHub's raw host serves a file up to about 5 minutes old. Confidence 75; plan chunk 41.11 measures it.
- Not measured: the Claude usage of the daily copy against ADR-0009.

## Consequences

- The owner has one address to open, on any device, that needs no Claude session to stay current.
- A broker key now lives at a third company. It is a paper key: a leak risks no real money, and anyone holding it could place or cancel paper orders in the shared paper account and disturb the three tracks' records.
- The Worker cannot place an order even if its page is attacked, because no route sends anything but GET to a fixed address. This rests on the code, so tests pin it (plan 41, A9 to A11).
- `plan/bearings.md` changes: "Live at", "Surface", "Auth" and "Hosting". The deploy gate stops being a skip.
- Real-money figures are up to a day old, and each copy costs one Claude session.
- The owner's personal Robinhood account's value and positions are stored in the owner's Cloudflare account.
- ADR-0022's cockpit stage 2 ("a static page in the repo") is replaced by this hosted page; stage 3 (a deployed app the owner adjusts trading from) stays later and is not this.

## What would change this

- A paid plan becomes necessary, or Cloudflare's free limits change.
- The owner wants to act from the page (adjust, pause, stop). That ends "read only" and needs its own ADR.
- A real-money key would be needed on the Worker.
- Alpaca offers a read-only paper key: the stored key is swapped for it.
- The daily copy's usage does not fit ADR-0009, or the Cloudflare connector it writes through stops working.
