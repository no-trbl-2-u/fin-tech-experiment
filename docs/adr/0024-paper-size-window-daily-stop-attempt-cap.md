# ADR-0024: Paper size $2,000, all available history, daily stop blocks buys, 50 attempts per check-in

- Status: Accepted (owner, 2026-12-04); daily stop value superseded by ADR-0038
- Date: 2026-12-03
- Decided by: owner

## Decision

- **Paper size:** the engine trades a virtual $2,000 inside the $100,000 Alpaca paper account. The owner could not find Alpaca's reset option.
- **Test window (Q9):** all available history for each asset. For Alpaca's free data, ETFs go back to 2016; crypto is shorter. The holdout is still the newest 2 years (ADR-0019) unless the owner changes it.
- **Daily stop (ADR-0017):** when it triggers, new buys are blocked. Open positions stay, and sells are still allowed. This is the current governor behaviour.
- **Attempt cap:** at most 50 knob combinations per check-in grid. Each one counts as an attempt (ADR-0011).

## Options considered

- Paper size: virtual $500; virtual $2,000 (chosen); reset the account to $2,000.
- Window: 5 years; 10 years; all available (chosen).
- Daily stop: block new buys only (chosen); close everything.
- Cap: 50 (chosen); 200; no cap.

## Evidence

- `docs/ACCOUNT-FACTS.md`: free history from 2016.
- `ROADMAP.md` phase 6: about 45 tries on 5 years can produce a lucky result.

## Consequences

- Holdout as a share of the window: the 2-year holdout is about 18% of 11 years, against 40% of the 5-year example in ADR-0019. Q9 keeps this open for the owner to confirm.
- Paper size in the code: the paper runner caps buying power at $2,000 regardless of the $100,000 balance.
- Grid runner: refuses specs with more than 50 combinations.

## What would change this

The owner resetting the paper balance; data with deeper history.
