import json, collections
R = json.load(open('stage_sweep.json'))
curves = collections.defaultdict(dict)
for r in R:
    c = r['cell']
    curves[(r['design'], r['params'], c['inc_sharpe'], c['rho'], r['horizon'])][c['lead']] = r['value']
def smallest(cv):
    xs = sorted(cv); 
    if cv[xs[0]] >= 0.8: return f"<={xs[0]}"
    for a, b in zip(xs, xs[1:]):
        if cv[a] < 0.8 <= cv[b]:
            return round(a + (0.8 - cv[a]) / (cv[b] - cv[a]) * (b - a), 2)
    return f">{xs[-1]}"
out = {k: smallest(v) for k, v in curves.items()}
json.dump([dict(design=k[0], params=k[1], inc_sharpe=k[2], rho=k[3], horizon=k[4], smallest_lead_80pct=v) for k, v in out.items()], open('sweep_leads.json', 'w'), indent=0)
import sys
for k in sorted(out):
    if k[1].endswith('m=K') or k[1].startswith('N=2') or k[1].startswith('post') or k[1]=='N=168':
        pass
sel = ['m=K','m=168']
for d, par in sorted({(k[0], k[1]) for k in out}):
    row = []
    for inc in (0.0, 0.7):
        for rho in (0.5, 0.9):
            row.append("/".join(str(out[(d, par, inc, rho, h)]) for h in (252, 504, 1260)))
    print(d, par, " | ".join(row))
