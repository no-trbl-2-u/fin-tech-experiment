"""Does a challenger with `fragile: null` (forward_sim writes null when the rule does not lead the benchmark at
base costs) pass the not_fragile limb? And with no `fragile` key? Real loop_decision.evidence(). Seed 9."""
import sys

import numpy as np

from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import loop_decision as ld  # noqa: E402

eq = C.gen_equity(np.random.default_rng(9), 1, 2, 100, [0.0, 6.0], 0.5)[0]
for mark in (False, None, True, "absent"):
    fd = C.fdoc_for(eq, 100, C.sessions(100))
    if mark == "absent":
        del fd["results"][1]["fragile"]
    else:
        fd["results"][1]["fragile"] = mark
    ev = ld.evidence([], C.INCUMBENT, C.cand_rule(0), fd, {"n": 2, "effective": 2})
    L = ev["limbs"]["not_fragile"]
    print(f"fragile={mark!r}: not_fragile ok={L['ok']} value={L['value']!r} passed={ev['passed']}")
