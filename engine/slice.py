"""The paper run's virtual $2,000 slice, measured from the ledger (S5-A, D24, chunk 24.6). Pure.

ADR-0024 trades a virtual $2,000 account inside a larger paper balance. The slice's equity is the
virtual starting amount plus the slice's own profit and loss: its cash and positions are rebuilt from
the ledger's own fills (the way engine.reconcile does), positions valued at the current price. The
starting_cash notes are not read: the slice always starts at `virtual_usd`.

This only measures. Nothing here changes what is sized, sent or refused; the governor and the safety
layer do not read it yet (24.8, held for ADR-0046). The numbers fail closed (`ok` False, `differences`
set, `equity` and `total_loss_usd` None) when the ledger's positions and the broker's differ beyond a
small tolerance, so a later reader cannot act on a slice the ledger does not explain.
"""

BROKER = "alpaca_paper"
VIRTUAL_USD = 2000.0
QTY_TOLERANCE = 1e-6


def ledger_fills(records, broker=BROKER):
    """(cash flow, positions, last fill price by symbol) from the `fill` records of `broker`."""
    cash, pos, last = 0.0, {}, {}
    for r in records:
        if r["kind"] != "fill":
            continue
        p = r["payload"]
        if broker is not None and p.get("broker") != broker:
            continue
        q, px = float(p["qty"]), float(p["price"])
        fee = float(p.get("fee", 0.0) or 0.0)
        mult = float(p.get("multiplier", 1) or 1)
        sign = 1 if p["side"] == "buy" else -1
        pos[p["symbol"]] = pos.get(p["symbol"], 0.0) + sign * q
        cash -= sign * q * mult * px + fee
        last[p["symbol"]] = px
    return cash, pos, last


def slice_state(records, broker_positions, prices, symbols=(), virtual_usd=VIRTUAL_USD,
                qty_tolerance=QTY_TOLERANCE, broker=BROKER):
    """The slice as a dict: virtual_usd, cash, positions (qty by symbol), values, equity, pnl_usd,
    total_loss_usd (virtual less equity, never below 0), ok and differences.

    `broker_positions` is what the account holds now (qty by symbol, open orders not counted).
    `prices` values the positions (a symbol with no price is valued at its last fill price). Only
    the symbols the ledger holds and `symbols` are compared with the broker's: the account may hold
    others the slice never traded."""
    cash, pos, last = ledger_fills(records, broker)
    pos = {s: q for s, q in pos.items() if abs(q) > qty_tolerance}
    cash += float(virtual_usd)
    values = {}
    for s, q in pos.items():
        px = (prices or {}).get(s)
        values[s] = q * float(px if px is not None else last[s])
    diffs = []
    for s in sorted(set(pos) | set(symbols)):
        held = float((broker_positions or {}).get(s, 0.0))
        d = held - pos.get(s, 0.0)
        if abs(d) > qty_tolerance:
            diffs.append({"item": f"position:{s}", "ledger": pos.get(s, 0.0), "broker": held, "diff": d})
    ok = not diffs
    equity = cash + sum(values.values())
    return {"virtual_usd": float(virtual_usd), "cash": cash, "positions": pos, "values": values,
            "equity": equity if ok else None,
            "pnl_usd": equity - virtual_usd if ok else None,
            "total_loss_usd": max(0.0, virtual_usd - equity) if ok else None,
            "ok": ok, "differences": diffs}
