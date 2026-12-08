"""Alert fires / stays quiet. Synthetic ledger records only."""
import os
import sys
import tempfile

import yaml

ROOT = "."
sys.path.insert(0, ROOT + "/scripts")
import alerts  # noqa: E402

base = [{"seq": 1, "kind": "decision", "payload": {}}]


def kinds(new, failed=False, stop=False):
    s = alerts.summarize_ledger(base + new, base, stop_flag=stop, failed=failed, experiment="0001")
    return alerts.alert_kinds(s)


# F: order accepted, later rejected/expired at Alpaca (refresh_pending's order_final note): no alert
print("F rejected later:", kinds([{"seq": 2, "kind": "note", "payload": {"msg": "order_final", "status": "rejected",
                                                                      "filled_qty": 0.0, "broker": "alpaca_paper"}}]))
print("F expired later :", kinds([{"seq": 2, "kind": "note", "payload": {"msg": "order_final", "status": "expired",
                                                                      "filled_qty": 0.0, "broker": "alpaca_paper"}}]))
# refusal at submit: alerts
print("refusal         :", kinds([{"seq": 2, "kind": "refusal", "payload": {"source": "alpaca", "reasons": ["x"]}}]))
# stop flag
print("stop            :", kinds([], stop=True))
print("failed          :", kinds([], failed=True))
print("clean           :", kinds([{"seq": 2, "kind": "decision", "payload": {}}]))

# The workflow wiring: which jobs does `alert` wait on, and is persist-ledger's failure covered?
wf = yaml.safe_load(open(ROOT + "/.github/workflows/paper-run.yml"))
jobs = wf["jobs"]
print("alert.needs =", jobs["alert"]["needs"], "| alert.if =", jobs["alert"]["if"])
print("persist-ledger.if =", jobs["persist-ledger"]["if"])
print("alert EXPERIMENT env =", [s for s in jobs["alert"]["steps"] if s.get("id") == "build"][0]["env"]["EXPERIMENT"])

# alert key: experiment blank on a schedule -> key built with 'exp:None'
s1 = alerts.summarize_ledger([], [], failed=True, experiment="")
s2 = alerts.summarize_ledger([], [], failed=True, experiment="0001")
print("key sched vs manual same failure:", alerts.alert_key(s1), alerts.alert_key(s2))
