"""Spec 42, chunk 42.1: the one list of the fields spec 42 adds to ledger records, and a helper that drops them.

Every later chunk of spec 42 (and the options chunks 42.?osp-*) compares a path "before" and "after" the new field
with drop_added_fields: the request to the broker, the order of the records and every record apart from the added
fields must be equal. Add a field here, nowhere else.
"""
import copy

# (record kind, note msg or None, field, writers). writers is "all", or "etf" for the daily ETF run (broker
# "alpaca_paper") only, because the options pot's decision has always carried its own `inputs`.
ADDED_FIELDS = (
    ("refusal", None, "facts", "all"),               # all four writers (42.2 to 42.4, 42.?osp-refusal-facts)
    ("refusal", None, "order_size", "all"),
    ("decision", None, "inputs", "etf"),             # ETF weight inputs (42.5)
    ("order", None, "why", "all"),                   # exit reason on a sell (42.6); an options order never gets it
    ("note", "close_request", "why", "all"),         # options close_request why (42.?osp-close-why)
    ("note", "dry_run", "why", "all"),               # the dry run of an options close carries it too
)
HOLD_MSG = "agent_hold"                              # a whole note: a hold is a new line, not an added field (42.9)
ETF_BROKER = "alpaca_paper"


def _drop_one(rec):
    kind, p = rec.get("kind"), rec.get("payload")
    if not isinstance(p, dict):
        return rec
    for k, msg, field, writers in ADDED_FIELDS:
        if k != kind or (msg is not None and p.get("msg") != msg):
            continue
        if writers == "etf" and p.get("broker") != ETF_BROKER:
            continue
        p.pop(field, None)
    return rec


def drop_added_fields(records):
    """A copy of one record, or of a list of records, without the fields spec 42 adds.

    A whole agent_hold note is dropped from a list (it is a new line). The hash and seq are left as they were: a
    record the helper has changed is compared, never verified.
    """
    if isinstance(records, dict):
        return _drop_one(copy.deepcopy(records))
    return [_drop_one(copy.deepcopy(r)) for r in records
            if not (r.get("kind") == "note" and (r.get("payload") or {}).get("msg") == HOLD_MSG)]
