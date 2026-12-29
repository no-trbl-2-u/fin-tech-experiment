# Spec: the cockpit site (what it is, how it goes live)

Code: `cockpit/` (`cockpit/src/worker.js`, `cockpit/src/routes.js`, `cockpit/src/commit.js`, `cockpit/scripts/write-commit.mjs`, `cockpit/wrangler.jsonc`, `cockpit/public/`), `scripts/deploy-check-cloudflare.mjs`. Status: draft. Written on 2026-12-14 for chunk 41.10 of plan spec 41 (`plan/41-cockpit.md`, acceptance A20 and A21). ADR-0066 (Accepted) sets the host and the login. The owner's answers of 2026-12-14 are in `docs/interview/round-17.md`, bundle 10. This spec decides nothing that an ADR or the charter did not; where the plan leaves a choice (how the commit reaches `/api/health`, how the check is matched) it says so under "Decided in this chunk".

Words used here:

- **Cockpit**: the one-page site that shows the paper tracks, the limits and the copied real-money rows. It only reads.
- **Worker**: a Cloudflare Worker. This one is named `fin-tech-cockpit` and lives at `fin-tech-cockpit.<the account's subdomain>.workers.dev`. There is no custom domain.
- **Access**: Cloudflare Access, the login that stands in front of the Worker.
- **Workers Builds**: Cloudflare's own Git integration. It builds and deploys the Worker when `main` changes. No Cloudflare token is kept in GitHub and no workflow file is involved.
- **Check run**: the line Workers Builds adds to a commit on GitHub for each build it starts.
- **Secret**: a Worker secret, typed into Cloudflare. The two are `APCA_API_KEY_ID` and `APCA_API_SECRET_KEY`.

## What it is

- One Worker (`cockpit/src/worker.js`) and static files (`cockpit/public/`). The page needs no build step.
- Every Worker route is `GET`. Any other method is answered 405 before anything else runs (`cockpit/test/worker.test.mjs`, A9).
- The broker key never leaves the Worker. It goes only to the two Alpaca hosts, as headers.
- The repository is public (ADR-0060). The site is not: Access is the only thing that keeps it private. Nothing secret is in the repository.

## Routes

The route table is `cockpit/src/routes.js` (`ROUTES`). That file is the source. This table is a summary and is not tested against it.

| Route | Upstream | Needs the key |
|---|---|---|
| `/api/live`, `/api/orders`, `/api/fees`, `/api/account-history` | Alpaca paper API | yes |
| `/api/bars` | Alpaca market data | yes |
| `/api/ledger/etf`, `/api/ledger/stock`, `/api/ledger/crypto`, `/api/loop-decisions`, `/api/stop-flag` | `raw.githubusercontent.com` | no |
| `/api/analytics/stock`, `/api/analytics/crypto`, `/api/analytics/options` | `raw.githubusercontent.com`: the day files of `main:results/daytrade/analytics/`, `main:results/cryptotrade/analytics/` and `main:results/spreadtrade/analytics/` (the options pot), last 10 UTC days | no |
| `/api/real` | the D1 table `real_money` | no (D1 binding `DB`) |
| `/api/health` | none: `{commit, time, version}` | no |
| any other path | a file of `cockpit/public/` | no |

The analytics routes accept no query key. The ten dates are the Worker's own clock (today in UTC and the nine days before), never the browser's. They answer `{"days":[{"date":"YYYY-MM-DD","file":{...}}, ...]}`, newest first. A day with no file (404) is left out, so no session in ten days is `{"days":[]}`. Any other upstream failure, or a file that is not JSON, fails the whole route in the Worker's own words. The answer is kept for 5 minutes.

Only `/api/*` reaches the Worker (`run_worker_first` in `cockpit/wrangler.jsonc`). Every other path is a static file.

## Contracts

- `GET` only; a path outside the table is 404; a query key outside `after`, `symbols`, `from`, or a value outside its pattern, is 400. Plan spec 41, Contracts.
- No secret, key, account id, account number or email address is in `cockpit/`, in this spec, in a test fixture or in a log line. The Worker logs nothing (`"observability": {"enabled": false}`).
- `wrangler.jsonc` keeps `workers_dev: true`, `preview_urls: false`, no `routes`, no custom domain. A node test guards it (`cockpit/test/golive.test.mjs`).
- `cockpit/public/` holds no data file but `limits.json` and `architecture.json`. The same test guards it.
- The two secrets are set in Cloudflare and nowhere else. They are never a build variable, never in `wrangler.jsonc`, never in chat.

## Money at work

`core.exposure(orders, fees, startUsd, {track, from, to, now, ...})` says how much of a track's pot was invested, one row a day, from the broker's order list alone. "Invested" is the cost basis of the open positions from `replay`. No price is read, no route is added, the Worker is unchanged.

- The window is 09:30 to 16:00 New York for the stock track (the regular session, daylight saving handled, not the entry window) and the UTC day for the ETF and crypto tracks. A crypto row also holds `session`: the same figures over 13:00 to 21:00 UTC. Today's window ends at `now`; a window that has not opened has no figure (`null`), not a zero.
- A row: `day, windowStart, windowEnd, windowMs, partial, potUsd, avgInvestedUsd, peakInvestedUsd, inMarketShare, avgIdleUsd`. The average is time-weighted. The share is the part of the window with any position open. `potUsd` is cash plus cost basis at the window's start; idle is that less the average invested.
- A position whose cost basis is under one cent is fee dust (a coin's buy fee is taken in the coin) and counts as closed.
- A position carried in from before the window counts from its start.

Each track view has a "Money at work" panel: the latest day's four figures (average invested in dollars and as a share of the pot, peak, time in market, average idle) and one bar a day for the last 14 days, bar height being average invested over the pot. Tests: `cockpit/test/exposure.test.mjs`, `cockpit/test/atwork.test.mjs`.

## Passed over

`core.passedOver(file)` reads the `passed_over` list of one day file of `/api/analytics/stock` or `/api/analytics/crypto` and returns `{date, rows, count, gained, sumR, withResult, forCash}`. A row is `{symbol, seenUtc, outcome, why, resultR, resultPct, exitKind, missing}`, in the file's own order.

- `why` is the record's `reason`, else its `refusal_code`, else "No reason on record". The code is shown as the file has it.
- A record with no `result_r` gets `missing`: the `why` sentence of the file's `missing` entry for `"passed_over " + symbol` (the first one, an entry for `result_r` first). The same symbol can be passed over twice and the file does not say which record, so each gets the first sentence.
- `gained` counts `result_r > 0`. `sumR` adds the `result_r` that are not null. A null is no result, never a zero.
- `forCash` counts `reason` "cap" and `refusal_code` "cash_short". Day files written before the skip log have no `outcome` key on any record. Then `forCash` is null and the header says the day's file holds no reasons.

The stock and crypto track views have a "Passed over" panel after "Money at work". The ETF track has no skip log. The panel shows the latest day with a file. A row of buttons picks any of the last ten UTC days, with or without a file. A day with no file says "No skip log for this day". A line holds the symbol, the time seen, why it was passed and what it would have made in R and percent. The column head says hypothetical. The page keeps the pick in `uiState.skipDay` for each track, so a poll's redraw keeps it. The panel is a `ui.card` of its analytics panel, so it follows the live, stale and dead marks. A failed route shows "No answer from" and "No record yet", not "No skip log".

## The options view (`#options`)

The options spread pot is the fourth track. Its view reads the broker's spread orders (core `replaySpreads`, `markSpreads`, `spreadDays`) and the pot's own ledger (`spread-ledger`, `/api/ledger/options`), and since plan 41's options chunks also its day files (`/api/analytics/options`, the panel `analytics-options`). Every number and reason word is a string or value of one of those records; where a record holds none the page says "No record yet" or "No reason on record". `cockpit/test/options-why.test.mjs` and `options-panels.test.mjs` fail when a `data-from-record` text is in no fixture record.

- `core.spreadRecords(ledger)` reads the ledger once: `{events, marks, shadows, guardRuns, holds, assignments, latches}`. An event is `{id: 'options-seq-<seq>', seq, at, track: 'options', kind: open|close|refusal|hold|assignment|guard, unit, symbol, coid, noOrder, ledgerSeqs, records}`. An order's own line gives its id; the `decision` line (open), the `close_request` note (close), the fills and the `order_final` note join it by `client_order_id`. A close request no order followed is its own close event with `noOrder`.
- The feed's cards (orders, refusals, close requests, holds, assignments) and the guard-run cards are buttons with `data-event-id` and open the reason sheet (`views/why.js`, its options branch). The sheet shows the open decision's reason and inputs, a refusal's codes, reasons, `facts` and `order_size` (and the shadow unit it was kept as), a close request's `reason` and `why` (kind, rule, mark, target and stop nets, exit_by, source session or guard), a hold's reason and inputs, an assignment's activity and the halt note it set, and a guard run's due, closed, left open, codes and outcome. A record with no reason shows "No reason on record".
- "Unit value over time": one line for each unit of the `marks` notes (a record value, its basis) and one dashed for each shadow unit, marked hypothetical.
- "Guard runs and latches": each `guard_run` note and each `safety_latch_set` or `safety_latch_cleared` note, with the assignment that came before a latch.
- "Money at work": `core.spreadRisk(orders, start, days)`, the dollars at risk in the held spreads (no mark in it) over the pot's equity at each 00:00 UTC and now.
- "Day report": `core.optionsDay(file)` of one day file, picked as "Passed over" is (`uiState.skipDay.options`). It shows the shadow units (what a refusal for a limit would have made, hypothetical, in no figure), the file's own sentence for why `passed_over` is empty, the units closed or open, the departures from the skill and what the file says it could not work out.

## Where the limits come from

`scripts/cockpit_limits.py` writes `cockpit/public/limits.json` from the governor and the two day-trader configs. The file is committed and a test fails when it differs from a fresh run (plan spec 41, A2). The site deploys from `main`, so the limits it shows are `main`'s. The file holds numbers, and the repository is public, so it is not a secret; behind Access it is also not reachable without the login.

The ledgers check also needs one schedule: the daily ETF run writes a fill's ledger line at its next run, not when the order fills, so a filled ETF order that the ledger already names is waiting until that run is next due plus one hour, then red. The schedule is `schedules.etf_order_run` of `cockpit/public/architecture.json`; `scripts/cockpit_architecture.py` fails unless it is the one cron line of `.github/workflows/paper-run.yml`. Without the file an ETF fill gets the ten minutes of any fill.

## The commit in `/api/health`

`/api/health` answers `{commit, time}` and, when bound, `version`. `commit` is `env.GIT_SHA` if one is set, else `COMMIT` from `cockpit/src/commit.js`.

- Cloudflare's build variables are not visible to the Worker at run time. Source: `/workers/ci-cd/builds/configuration/` ("Build variables will not be accessible at runtime").
- Workers Builds puts the commit in the build variable `WORKERS_CI_COMMIT_SHA`. Source: `/workers/ci-cd/builds/configuration/#default-variables`.
- So the build command is `node scripts/write-commit.mjs` (root directory `/cockpit`). It writes `cockpit/src/commit.js` in the build container from that variable. Wrangler then bundles the Worker with it. The committed `commit.js` exports `"unknown"`; the written one is never committed.
- Why this and not `npx wrangler deploy --var GIT_SHA:$WORKERS_CI_COMMIT_SHA`: that flag is not documented as working with Workers Builds, and it cannot be tried without deploying. The file route is plain Node and is tested here (`cockpit/test/commit.test.mjs`). It rests on one documented fact: the root directory "defines where the build command will be run" (`/workers/ci-cd/builds/configuration/`).
- A value that is not 7 to 64 hex characters is never written into source. A manual deploy from the dashboard sets one (the first build, 2026-12-15, stopped on it under the first version of the script). The script then asks git for the clone's `HEAD`; with no sha from git either it leaves `commit.js` as it is and `/api/health` says `unknown`. The stamp never stops a build.

## `pnpm deploy:check`

`pnpm deploy:check` runs `scripts/deploy-check-cloudflare.mjs`. The kit's `scripts/deploy-check.mjs` (other providers) is unchanged and no longer called. It reads `GET /repos/{owner}/{repo}/commits/{sha}/check-runs?filter=latest` for HEAD (or `--sha`), with no token for this public repository (`GITHUB_TOKEN` or `GH_TOKEN` is used when set, and never printed).

| Exit | Meaning |
|---|---|
| 0 | Cloudflare's check succeeded; or no Cloudflare check exists and nothing under `cockpit/` changed in the commit (the watch paths skip the build); or HEAD is on a branch other than `main` (Cloudflare builds `main` only; `--any-branch` checks anyway) |
| 1 | Cloudflare's check failed (failure, timed out, cancelled, action required, stale) |
| 2 | the check was still running at `--timeout` (default 600 s) |
| 3 | GitHub could not be read, or bad flags |
| 4 | no Cloudflare check found within `--absent-wait` (default 180 s) and `cockpit/` changed: "no check found yet" |

- The Cloudflare check is matched loosely, because the check's name is shown only in a screenshot in the docs (`/workers/ci-cd/builds/git-integration/github-integration/#check-run`): the app slug `cloudflare-workers-and-pages`, or a name that holds `fin-tech-cockpit`, `workers builds` or `cloudflare workers`. The patterns are the one constant `MATCH`. The script prints each check it matched.
- `--since <rev>` takes the changed files of `<rev>..sha`, for a push of several commits (Cloudflare judges a whole push, not one commit).
- Tests: `scripts/__tests__/deploy-check-cloudflare.test.mjs`, run by `tests/test_cockpit_deploy_check.py`. They use canned answers and no network.
- It does not read `/api/health`: from outside, that address answers Access's login page, not JSON. The owner checks the commit by hand (runbook step 7).

## What the repo guards, and what only the owner can check

| | Guarded in the repo | Only the owner can check |
|---|---|---|
| A20 | the commit file and its script (`commit.test.mjs`); `/api/health` falls back to it; `deploy:check` decides from a check run (`deploy-check-cloudflare.test.mjs`) | that a push to `main` is live in 10 minutes and `/api/health` names it (runbook step 7) |
| A21 | `wrangler.jsonc` has `preview_urls: false`, `workers_dev: true`, no route, no custom domain; `public/` holds no data file but `limits.json` and `architecture.json` (`golive.test.mjs`) | that Access is on and a signed-out browser sees Cloudflare's login and no number (runbook step 7) |

Static files are served by Cloudflare behind the same Access gate as the Worker: "Access still protects the application and its assets" (`/workers/configuration/cloudflare-access/`, "`ctx.access` limitations"). What would not be gated: a second address that Access does not cover (a preview or version URL, a custom domain, a second `workers.dev` Worker), and anything the repository itself publishes (the repository is public, so `limits.json` is readable on GitHub whatever Access says). That is why previews are off and no route is set.

## The runbook: the owner's steps

Do the steps in this order. Access goes on BEFORE the secrets are entered, so the site is never reachable with a working key and no login. Between the first deploy (step 1) and Access (step 3) the site answers, but with no key: the key routes answer 503 "missing secret" and the static files are the ones in the public repository.

The dashboard moves its menus from time to time. Where a step says "check on the screen", the docs did not settle it; do what the step says either way.

Never type the key or the email into chat, a file, a log or a build variable. Type them only into the Cloudflare forms named below. Nothing in this runbook asks for an account id.

### 1. Connect the repository to a new Worker

Source: `/workers/ci-cd/builds/`, `/workers/ci-cd/builds/configuration/`, `/workers/ci-cd/builds/build-branches/`, `/workers/ci-cd/builds/build-watch-paths/`.

1. Cloudflare dashboard > Workers & Pages > Create application > Import a repository (the GitHub app is "Cloudflare Workers & Pages"). Allow it on `no-trbl-2-u/fin-tech-experiment` only.
2. Project name: `fin-tech-cockpit` (it becomes the Worker's name; it must match `name` in `cockpit/wrangler.jsonc`).
3. Production branch: `main`.
4. Root directory: `/cockpit` (where `wrangler.jsonc` is).
5. Build command: `node scripts/write-commit.mjs`.
6. Deploy command: `npx wrangler deploy` (the default; leave it).
7. Build variables: none. Do not put a key here.
8. Create and deploy.
9. Then Workers & Pages > `fin-tech-cockpit` > Settings > Build:
   - Branch control: untick the box for preview builds ("Enable Preview Builds" in the docs), so only pushes to `main` build.
   - Build watch paths: include `cockpit/*`, exclude nothing.

What you should see: the first build ends green under Deployments, and GitHub shows a check from Cloudflare on the next commit to `main` that changes `cockpit/`. A push that changes nothing in `cockpit/` starts no build and adds no check.

Check on the screen:

- Watch paths. The docs show examples written from the repository root (`project-a/*`), so `cockpit/*` should be right, but whether a root directory changes that is not stated (confidence about 60). Test: push a change under `cockpit/`; if no build starts, set the include to `*` (every push builds, which costs build minutes but breaks nothing; the free plan has 3,000 a month) and tell Claude.
- Whether the build needs a `package.json` for Wrangler. The docs say Workers Builds uses the Wrangler version in your `package.json`, and never say it is required (confidence about 55). `cockpit/` has none. If the first build fails with a message about Wrangler or `package.json`, tell Claude; the fix is a `cockpit/package.json` that pins `wrangler`, which Claude adds.
- The first build's log should end with `commit.js written for <seven characters>`. If it says the variable is not set, the page will answer `unknown` as its commit; tell Claude.

### 2. Confirm the database binding

Source: `/d1/get-started/`, `/workers/wrangler/configuration/`.

The D1 database `fin-tech-cockpit` already exists. Its binding (`DB`) and its table come from chunk 41.9, in `cockpit/wrangler.jsonc`, not from a dashboard form.

1. Workers & Pages > `fin-tech-cockpit` > Settings > Bindings.
2. Look for a D1 database binding named `DB` pointing at `fin-tech-cockpit`.

What you should see: the binding is listed after the build that includes chunk 41.9's change. Before that chunk lands, the list has no `DB` and `/api/real` answers 501; that is expected. Do not add the binding by hand if the file will add it: the next deploy would take it over.

### 3. Switch Access on, with one policy and one email

Source: `/changelog/post/2025-10-03-one-click-access-for-workers/`, `/changelog/post/2025-12-03-reusable-access-policies/`, `/workers/configuration/cloudflare-access/`, `/cloudflare-one/setup/`.

Your Cloudflare account already has Zero Trust set up.

1. Workers & Pages > `fin-tech-cockpit` > Settings > Domains & Routes (a newer "Domains" tab holds the same controls; check on the screen).
2. On the `workers.dev` line, click Enable Cloudflare Access.
3. Click Manage Cloudflare Access. The policy is named `fin-tech-cockpit - Production`. Set it to one Allow rule: Selector "Emails", value: your own email. Type it here, in Cloudflare; it is never written in the repository. No other rule, no "everyone", no email domain.
4. Make sure the one-time PIN login is on: Zero Trust > Settings > Authentication > Login methods > One-time PIN. Add it if it is missing.
5. On the Preview or Version URLs line: it should say Disabled. If it does not, click Disable. `cockpit/wrangler.jsonc` sets `preview_urls: false`, so each deploy keeps it off. Do not enable Access on previews instead; there should be no preview address at all.

What you should see: Access shows as enabled on the `workers.dev` line, the policy lists exactly one email, and Preview/Version URLs show Disabled.

Check on the screen:

- Whether one-time PIN is wired up by the one-click button. The docs say the PIN provider can be added at any time in Zero Trust and do not say the button adds it (confidence about 80). Step 4 covers either case.
- Anyone can still read `limits.json` on GitHub (the repository is public). Access does not change that.

### 4. Enter the two key values (only after step 3)

Source: `/workers/configuration/secrets/`.

1. Workers & Pages > `fin-tech-cockpit` > Settings > Variables and Secrets > Add.
2. Type: Secret. Name `APCA_API_KEY_ID`. Value: the key id of the existing Alpaca paper key. Add.
3. Again: Type: Secret. Name `APCA_API_SECRET_KEY`. Value: the secret of the same key. Add.
4. Click Deploy to apply them.

What you should see: both names listed with their values hidden. A deploy never deletes a secret (`/workers/wrangler/configuration/`), so they stay. Use "Secret", not "Text": a plain-text variable is overwritten by the next deploy and is not hidden.

Never put these two values under Build variables.

### 5. First-visit checks

Source: this spec's Contracts; A9, A20, A21.

Open `https://fin-tech-cockpit.<your subdomain>.workers.dev/`.

1. Signed out (a private window): you must see Cloudflare's login (A21), and no number, chart or page content. If you see the cockpit page or any number, stop: go to step 6 and turn it off, then tell Claude.
2. Enter your email, then the code Cloudflare emails you. The page loads.
3. Open `/api/health` while signed in. It must answer JSON with `commit` equal to the first seven or more characters of the current `main` commit (GitHub shows it), and a `time`. This is A20. `unknown` means the build command did not run (step 1 check).
4. Push (or merge) a small change under `cockpit/`. Within 10 minutes `/api/health` names the new commit. Run `pnpm deploy:check` on `main`; it exits 0.
5. A non-GET answers 405. In a signed-in browser console: `fetch('/api/health', {method: 'POST'}).then(r => r.status)` gives 405.
6. Check also: Workers & Pages > `fin-tech-cockpit` > Settings > Domains & Routes shows no custom domain or route, and the preview address from step 3 is Disabled.

### 6. Turn it off, and rotate the key

To turn the site off at once, any one of:

- Settings > Domains & Routes > `workers.dev` > Disable (source: `/workers/configuration/routing/workers-dev/`). The address stops answering. `cockpit/wrangler.jsonc` says `workers_dev: true`, so the next deploy turns it back on; to keep it off, tell Claude, who changes the file.
- Settings > Variables and Secrets: delete both secrets. The page then loads (still behind Access) but every key route answers 503 "missing secret" and shows no broker number.
- Delete the Worker (Settings, at the bottom; check on the screen), which also stops the builds.

To rotate the key:

1. In Alpaca, regenerate the paper key. Assume the old pair stops working at once (the Alpaca docs do not say; confidence 20 that it keeps working).
2. Settings > Variables and Secrets > edit each of the two secrets > paste the new value > Deploy.
3. The same key is also used by the GitHub Actions secrets and your PC's `.env`; update those too, or the paper loop stops.

What you should see: the page works again within a minute of the deploy.

## Limits worth knowing (Cloudflare free plan)

Source: `/workers/platform/limits/`, `/workers/static-assets/billing-and-limitations/`, `/workers/ci-cd/builds/limits-and-pricing/`.

- Requests that reach the Worker: 100,000 a day (every `/api/*` call counts, because `run_worker_first` sends them there); CPU 10 ms a request; 50 outside calls a request. Static files are free and do not count.
- Builds: 3,000 build minutes a month, one build at a time, 20 minutes each.
- D1 free: 5 million rows read and 100,000 rows written a day. Past a limit the query fails until 00:00 UTC.

## Decided in this chunk

- The commit mechanism is the written `commit.js` file, not a `--var` flag. It can be shown working without a deploy.
- The new deploy script is `scripts/deploy-check-cloudflare.mjs`, not `scripts/deploy-check.mjs`: the kit's file of that name (other providers) exists and is left as it was. `scripts/deploy-none.mjs` is removed; `package.json` and `agents.md` point at the new script.
- A commit on a branch other than `main` exits 0 with a note, because Cloudflare builds `main` only.
- No `cockpit/package.json` is added (see runbook step 1, check on the screen).
- The runbook puts Access before the secrets, so the order is: connect, database, Access, secrets, checks.

## Not decided here

- Whether the owner wants the key to be a second paper key just for the site. The plan's open question 1 (a read-only paper key) is unchanged: the site holds the existing key and relies on its `GET`-only routes.
- A `POST /api/real` route if the Cloudflare connector stops (plan spec 41, open question 3). It needs the owner's word.
