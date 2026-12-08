import os as _os
_BD = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # the proofs/bd folder
"""Build one long table of figures both implementers report for the same (table, design, cell, horizon).
Reads a/results.json (+ a/res_*.json for per-cell rows) and b/results.json (+ b/sweep_leads.json).
Writes pairs.csv.  Standard library only."""
import json, math, re, csv, collections, os
BD = (_BD)
OUT = os.path.join(BD, 'reconcile')
A = json.load(open(f'{BD}/a/results.json'))
B = json.load(open(f'{BD}/b/results.json'))
A_null = json.load(open(f'{BD}/a/res_null.json'))['rows']
A_sweep = json.load(open(f'{BD}/a/res_sweep.json'))['rows']
B_sweepleads = json.load(open(f'{BD}/b/sweep_leads.json'))


def canon_a(name):
    name = name.replace('tau=', 'tau=')
    return name


def canon_b(design, params, K=None):
    if design == 'B0':
        n = int(params.split('=')[1])
        return 'B0|N=168' if n == 168 else 'B0|N=K+1'
    if design == 'B5':
        return f"B5|tau={params.split('lead=')[1]}"
    if design == 'B7a':
        d, rest = params.split('|', 1)           # d=0.2|B2 H=504|m=K
        base, m = rest.rsplit('|', 1)
        return f"B7a|{base}|{d}|{m}"
    if design == 'B8':
        # NW5|H=504|m=K -> B8|B2 H=504|lag=5|m=K
        mm = re.match(r'NW(\d+)\|H=(\d+)\|(m=.*)', params)
        return f"B8|B2 H={mm.group(2)}|lag={mm.group(1)}|{mm.group(3)}"
    if design == 'B9':
        return f"B9|p={params.split('>=')[1]}"
    return f"{design}|{params}"


def canon_b_m(c):  # B5 etc. need m placed after tau: B5|tau=1.0|m=K
    return c


def b_full(design, params):
    if design == 'B5':
        lead, m = params.split('|')
        return f"B5|tau={lead.split('=')[1]}|{m}"
    return canon_b(design, params)


rows = []   # dict(table, design, m?, cell, horizon, a, b, na, nb, same_seed, kind, note)


def add(table, design, cell, horizon, a, b, na, nb, same_seed, kind='rate', note=''):
    if a is None and b is None:
        rows.append(dict(table=table, design=design, cell=cell, horizon=horizon, a=a, b=b, na=na, nb=nb,
                         same_seed=same_seed, kind=kind, gap=0.0, se=0.0, z=0.0, flag=0, note=note + ' both-none'))
        return
    if a is None or b is None:
        rows.append(dict(table=table, design=design, cell=cell, horizon=horizon, a=a, b=b, na=na, nb=nb,
                         same_seed=same_seed, kind=kind, gap=None, se=None, z=None, flag=1, note=note + ' one-side-none'))
        return
    gap = a - b
    if kind == 'rate':
        pb = (a * na + b * nb) / (na + nb)
        se = math.sqrt(max(pb * (1 - pb), 0) * (1 / na + 1 / nb))
        # if same seed (same paths) the gap should be exactly zero
        if same_seed:
            flag = 1 if abs(gap) > 1e-9 else 0
            z = None if se == 0 else gap / se
        else:
            if se == 0:
                flag = 1 if abs(gap) > 1e-9 else 0
                z = 0.0 if flag == 0 else float('inf')
            else:
                z = gap / se
                flag = 1 if abs(z) > 3 else 0
    else:
        se = None; z = None
        flag = 1 if abs(gap) > 1e-9 and same_seed else 0
    rows.append(dict(table=table, design=design, cell=cell, horizon=horizon, a=a, b=b, na=na, nb=nb,
                     same_seed=same_seed, kind=kind, gap=gap, se=se, z=z, flag=flag, note=note))


# ---------------- Table 1: null ----------------
# A: res_null rows, normal only
A1 = {}
for r in A_null:
    if r['dist'] != 'normal':
        continue
    A1[(r['design'], r['S'], r['K'], r['rho'])] = r
B1 = {}
for r in B['records']:
    if r['measure'] == 'null' and r['metric'] == 'P_any_change_by':
        c = r['cell']
        key = (r['stage'], b_full(r['design'], r['params']), c['true_sharpe_all'], c['K'], c['rho'], r['horizon'])
        B1[key] = r
# B0 name by K handled: b_full gives B0|N=K+1
for (stage, d, S, K, rho, h), rb in sorted(B1.items(), key=str):
    ra = A1.get((d, S, K, rho))
    if ra is None:
        continue
    pa = ra.get(f'P_by_{h}')
    if pa is None:
        continue
    # same-stream: B 'repro' (T=500) vs A (first 500 sessions are SIM paths): same seeds, same paths
    same = (stage == 'repro')
    add('T1_null', d, f'S={S},K={K},rho={rho}', h, pa, rb['value'], ra['paths'], rb['cell']['paths'], same,
        note=f'bstage={stage};seedA={ra["seed"]};seedB={rb["cell"]["seed"]}')

# ---------------- Table 2: power ----------------
A2 = {}
for r in A['table2_power']:
    A2[(r['design'], r['cand'], r['inc'], r['K'], r['rho'])] = r
for r in B['records']:
    if r['stage'] != 'power':
        continue
    c = r['cell']
    d = b_full(r['design'], r['params'])
    ra = A2.get((d, c['cand_sharpe'], c['inc_sharpe'], c['K'], c['rho']))
    if ra is None:
        continue
    cellname = f"{c['cand_sharpe']} v {c['inc_sharpe']},K={c['K']},rho={c['rho']}"
    same = (ra['seed'] == c['seed'])
    if r['metric'] == 'P_edge_by':
        add('T2_power', d, cellname, r['horizon'], ra[f'P_edge_by_{r["horizon"]}'], r['value'], ra['paths'], c['paths'], same,
            note=f'seedA={ra["seed"]};seedB={c["seed"]}')
    elif r['metric'] == 'P_noedge_any_by':
        add('T2_power_noedge', d, cellname, r['horizon'], ra[f'P_noedge_by_{r["horizon"]}'], r['value'], ra['paths'], c['paths'], same,
            note=f'seedA={ra["seed"]};seedB={c["seed"]}')
    elif r['metric'] in ('sessions_to_50pct', 'sessions_to_80pct'):
        k = 's50' if '50' in r['metric'] else 's80'
        add('T2_sessions', d, cellname + ':' + k, 2520, ra[k], r['value'], ra['paths'], c['paths'], same, kind='sessions',
            note=f'seedA={ra["seed"]};seedB={c["seed"]}')

# ---------------- Table 4: sweep ----------------
# (a) probabilities on the lead grid
A4 = {}
for r in A_sweep:
    A4[(r['design'], r['inc'], r['rho'], r['lead'])] = r
for r in B['records']:
    if r['stage'] != 'sweep':
        continue
    c = r['cell']
    d = b_full(r['design'], r['params'])
    ra = A4.get((d, c['inc_sharpe'], c['rho'], c['lead']))
    if ra is None:
        continue
    h = r['horizon']
    key = f'P_by_{h}'
    if key not in ra:
        continue
    add('T4_sweep_P', d, f"inc={c['inc_sharpe']},rho={c['rho']},lead={c['lead']}", h, ra[key], r['value'], ra['paths'], c['paths'],
        False, note=f'seedA={ra["seed"]};seedB={c["seed"]};same seed number but B draws T=1260 in one call, A extends a T=252 draw')
# (b) the smallest lead as reported
B4 = {}
for r in B_sweepleads:
    v = r['smallest_lead_80pct']
    B4[(b_full(r['design'], r['params']), r['inc_sharpe'], r['rho'], r['horizon'])] = None if isinstance(v, str) else v
for k, (lead, best) in A['table4_smallest_lead'].items():
    m = re.match(r'(.*)\|inc=([\d.]+)\|rho=([\d.]+)\|h=(\d+)', k)
    d, inc, rho, h = m.group(1), float(m.group(2)), float(m.group(3)), int(m.group(4))
    key = (d, inc, rho, h)
    if key in B4:
        a_ = lead
        b_ = B4[key]
        if a_ is None and b_ is None:
            note = 'both none'
        add('T4_lead', d, f'inc={inc},rho={rho}', h, a_, b_, None, None, False, kind='lead')

# ---------------- Table 5: robustness (power cell common; null cells differ) ----------------
proc_map = {('normal', None): 'normal', ('t', None): 't', ('garch', None): 'garch', ('ar', 0.1): 'ar+0.1', ('ar', -0.1): 'ar-0.1'}
A5 = collections.defaultdict(dict)
for r in A['table5_robust']:
    if r['kind'] == 'power':
        A5[(r['design'], proc_map[(r['dist'], r['phi'])])] = r
for r in B['records']:
    if r['stage'] == 'robust' and r['measure'] == 'robust_power':
        d = b_full(r['design'], r['params'])
        ra = A5.get((d, r['cell']['process']))
        if ra is None:
            continue
        add('T5_robust_power', d, f"{r['cell']['process']},1.0v0.7,K=1,rho=0.9", r['horizon'], ra[f'P_by_{r["horizon"]}'] if f'P_by_{r["horizon"]}' in ra else ra[f'P_edge_by_{r["horizon"]}'],
            r['value'], ra['paths'], r['cell']['paths'], False, note=f'seedA={ra["seed"]}')

# ---------------- Table 6: gaming ----------------
case_map = {'i_plus_1e-6': 'i_plus_1e-6_rounded', 'ii_times_1.5': 'ii_x1.5_rounded', 'iii_near_cash': 'iii_near_cash',
            'iv_copy': 'iv_exact_copy'}
Bg = {}
for r in B['records']:
    if r['stage'] == 'gaming':
        Bg[(b_full(r['design'], r['params']), r['cell']['case'])] = r
for ca, cb in case_map.items():
    ga = A['table6_gaming'][ca]
    for d, v in ga['pass_by_1000'].items():
        rb = Bg.get((d, cb))
        if rb is None:
            continue
        note = 'A rule-in-force Sharpe=%s, B rule-in-force Sharpe=%s' % (ga['inc_sharpe'], rb['cell']['inc_sharpe'])
        add('T6_gaming', d, ca, 1000, v, rb['share_passed_by_1000'], ga['paths'], rb['cell']['paths'], False, note=note)

# ---------------- Table 7: floor ----------------
Bf = {(r['n'], r['rho'], r['m']): r['floor_lead_yearly'] for r in B['floor']}
for k, v in A['floor'].items():
    m = re.match(r'inc=([\d.]+)\|n=(\d+)\|rho=([\d.]+)\|m=(\d+)', k)
    inc, n, rho, mm = float(m.group(1)), int(m.group(2)), float(m.group(3)), int(m.group(4))
    if inc != 0.0:
        continue
    kb = (n, rho, mm)
    if kb in Bf:
        add('T7_floor', 'floor', f'rho={rho},m={mm}', n, v, Bf[kb], None, None, False, kind='formula')

# ---------------- write ----------------
keys = ['table', 'design', 'cell', 'horizon', 'a', 'b', 'gap', 'se', 'z', 'na', 'nb', 'same_seed', 'kind', 'flag', 'note']
with open(f'{OUT}/pairs.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, keys)
    w.writeheader()
    for r in rows:
        w.writerow({k: r.get(k) for k in keys})
print(len(rows))
cnt = collections.Counter((r['table'], r['same_seed'], r['flag']) for r in rows)
for k in sorted(cnt, key=str):
    print(k, cnt[k])
