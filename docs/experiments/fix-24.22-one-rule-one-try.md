# Fix 24.22: one rule written two ways is one try

What changed: `engine/trials.py` compares a rule in a canonical form (`canonical_rule`) for `identity` and
`distinct_key`: notes (`reason`, `set_on`, `set_by`) left out, whole-number floats as ints, defaults
spelled out (trend 10, momentum 12, weekly 40), paper keys a strategy does not read left out. A crypto or
rotate rule, which the paper table refuses, is keyed from the same form.

Why: audit findings S4-F and S4-G. Before, `vol_target` 1 and 1.0 counted as two tries, and a `reason`
field gave a crypto rule a new key each day, which raised N and distinct N.

Result: `check` accepts a stored key in the old or the new spelling (`_legacy_key`), so a registry written
before this reads with the same N, distinct N and effective N. Counts use the stored key; no line is
rewritten. Tests: `tests/test_trials.py` (A41, A42, A43).
