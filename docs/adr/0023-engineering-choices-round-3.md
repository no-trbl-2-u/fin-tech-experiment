# ADR-0023: Fractional shares, stored price data, weekly heartbeat, daily crypto, simple options model

- Status: Accepted (owner, 2026-12-04)
- Date: 2026-12-03
- Decided by: owner, on Claude's proposals

## Decision

- D12: orders use fractional shares (Alpaca supports them from $1). Claude's favourite, confidence 85.
- T3: each run fetches its bars and caches them in Actions. A verified CSV per symbol is kept in the repo. The owner's words: "Potentially a live db in the future or an sqlite database locally. Depends on its growth." Confidence 70.
- T12: a weekly checker workflow opens a GitHub issue if an expected run did not happen. Confidence 70.
- D10: crypto runs on the same daily cadence as stocks. Confidence 65.
- D11: options use a simple fill model of our own. NautilusTrader is revisited if that model misleads. Confidence 65.

## Evidence

- Shakedown 0001: about 10% of the cash sat idle with whole shares.
- `docs/ACCOUNT-FACTS.md`: fractional shares from $1; free data limited to 200 calls a minute.
- `research/repo-survey.md`: NautilusTrader for realistic options fills.

## What would change this

- Alpaca data terms forbidding stored copies.
- Repo size growth (move to SQLite or a database).
- Crypto results that need intraday runs.
- Options simulations that diverge from paper fills.
