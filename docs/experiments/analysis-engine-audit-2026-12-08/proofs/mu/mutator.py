#!/usr/bin/env python3
"""Hand-written AST mutation tester.

usage: mutator.py enumerate            -> writes points.json (all mutation points per module)
       mutator.py run [--workers N]    -> samples, runs, writes results.json (resumable)
Mutations are applied to a COPY of the repo (repo_w*/), never the real repo.
"""
import ast, copy, json, os, random, re, shutil, signal, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "repo")
SEED = 20261208
ENGINE_FIRST8 = ["backtest", "broker", "metrics", "overfit", "governor", "safety", "strategies", "grid"]
MODULES = [f"engine/{m}.py" for m in ENGINE_FIRST8] + [f"engine/{m}.py" for m in
           ["trials", "holdout", "paper_rules", "alpaca_adapter", "ledger", "tax", "stop"]] + \
          [f"scripts/{m}.py" for m in ["loop_decision", "loop_scorecard", "forward_sim", "daily_paper_run", "loop_fence"]]
CAP = {m: (60 if m.split("/")[1][:-3] in ENGINE_FIRST8 else 30) for m in MODULES}
# stage 1 ran with smaller caps (backtest 30, first-eight 20, others 12); stage 2 raised them to the spec (nested samples)

CMP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq}
ARITH = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult}
LOGCALLS = {"print", "warn", "warning", "info", "debug", "error", "exception", "critical", "log",
            "add_argument", "add_parser", "ArgumentParser", "write", "format"}


def callname(n):
    f = n.func
    return f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else "")


def excluded_ids(tree):
    """ids of nodes inside docstrings, annotations, logging/argparse calls, f-strings, __repr__, raise msgs."""
    ex = set()

    def add(n):
        for c in ast.walk(n):
            ex.add(id(c))
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)):
            b = n.body
            if b and isinstance(b[0], ast.Expr) and isinstance(getattr(b[0], "value", None), ast.Constant) \
                    and isinstance(b[0].value.value, str):
                add(b[0])
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if n.name in ("__repr__", "__str__"):
                add(n)
            for a in n.args.args + n.args.kwonlyargs + n.args.posonlyargs:
                if a.annotation is not None:
                    add(a.annotation)
            if n.returns is not None:
                add(n.returns)
        if isinstance(n, ast.AnnAssign):
            add(n.annotation)
        if isinstance(n, ast.Call) and callname(n) in LOGCALLS:
            add(n)
        if isinstance(n, ast.JoinedStr):
            add(n)
        if isinstance(n, ast.Raise) and n.exc is not None:
            # keep the Raise itself mutable (raise removal) but not message contents
            for c in ast.walk(n.exc):
                ex.add(id(c))
    return ex


def is_strish(n):
    return isinstance(n, ast.JoinedStr) or (isinstance(n, ast.Constant) and isinstance(n.value, (str, bytes)))


def points(tree):
    """Return list of (kind, node, detail). Deterministic order (ast.walk)."""
    ex = excluded_ids(tree)
    pts = []
    sub_const = set()  # constants handled as index shifts
    for n in ast.walk(tree):
        if isinstance(n, ast.Subscript):
            sl = n.slice
            cands = []
            if isinstance(sl, ast.Constant) and isinstance(sl.value, int) and not isinstance(sl.value, bool):
                cands.append(sl)
            elif isinstance(sl, ast.UnaryOp) and isinstance(sl.op, ast.USub) and isinstance(sl.operand, ast.Constant):
                cands.append(sl)
            elif isinstance(sl, ast.Slice):
                for b in (sl.lower, sl.upper):
                    if isinstance(b, ast.Constant) and isinstance(b.value, int) and not isinstance(b.value, bool):
                        cands.append(b)
                    elif isinstance(b, ast.UnaryOp) and isinstance(b.op, ast.USub) and isinstance(b.operand, ast.Constant):
                        cands.append(b)
            for c in cands:
                for x in ast.walk(c):
                    sub_const.add(id(x))
                if id(n) not in ex:
                    pts.append(("index", c, None))
    for n in ast.walk(tree):
        if id(n) in ex:
            continue
        if isinstance(n, ast.Compare):
            for i, op in enumerate(n.ops):
                if type(op) in CMP:
                    pts.append(("cmp", n, i))
        elif isinstance(n, ast.BinOp) and type(n.op) in ARITH:
            if not (is_strish(n.left) or is_strish(n.right)):
                pts.append(("arith", n, None))
        elif isinstance(n, ast.AugAssign) and type(n.op) in ARITH:
            if not is_strish(n.value):
                pts.append(("arith", n, None))
        elif isinstance(n, ast.BoolOp):
            pts.append(("boolop", n, None))
        elif isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            pts.append(("not", n, None))
        elif isinstance(n, ast.Constant) and id(n) not in sub_const:
            v = n.value
            if isinstance(v, bool) or (isinstance(v, (int, float)) and not isinstance(v, bool)):
                pts.append(("const", n, None))
        elif isinstance(n, ast.Return) and n.value is not None and not isinstance(n.value, ast.Constant):
            pts.append(("return", n, None))
        elif isinstance(n, ast.Raise):
            pts.append(("raise", n, None))
        elif isinstance(n, ast.If) and not n.orelse and len(n.body) == 1 and \
                isinstance(n.body[0], (ast.Return, ast.Raise, ast.Continue, ast.Break)):
            pts.append(("guard", n, None))
    return pts


def const_mut(v):
    if isinstance(v, bool):
        return not v
    if v == 0:
        return 1
    if v == 1:
        return 0
    if v == 252:
        return 365
    if isinstance(v, float):
        return v + 1.0 if abs(v) >= 1 or v == 0 else v * 2 if False else v + 1.0
    return v + 1


def default_for(val):
    if isinstance(val, (ast.List, ast.ListComp)):
        return ast.List(elts=[], ctx=ast.Load())
    if isinstance(val, (ast.Dict, ast.DictComp)):
        return ast.Dict(keys=[], values=[])
    if isinstance(val, (ast.Compare, ast.BoolOp)):
        return ast.Constant(False)
    if isinstance(val, ast.BinOp):
        return ast.Constant(0.0)
    return ast.Constant(None)


def apply(tree, idx):
    """Mutate (in place) the tree's idx-th point. Returns (kind, line)."""
    pts = points(tree)
    kind, n, d = pts[idx]
    if kind == "cmp":
        n.ops[d] = CMP[type(n.ops[d])]()
    elif kind == "arith":
        n.op = ARITH[type(n.op)]()
    elif kind == "boolop":
        n.op = ast.Or() if isinstance(n.op, ast.And) else ast.And()
    elif kind == "not":
        _replace(tree, n, n.operand)
    elif kind == "const":
        n.value = const_mut(n.value)
    elif kind == "index":
        if isinstance(n, ast.Constant):
            n.value = n.value + 1
        else:  # -k -> -(k+1)
            n.operand.value = n.operand.value + 1
    elif kind == "return":
        n.value = default_for(n.value)
    elif kind == "raise":
        _replace(tree, n, ast.Pass())
    elif kind == "guard":
        n.test = ast.Constant(False)
    ast.fix_missing_locations(tree)
    return kind, n.lineno


def _replace(tree, old, new):
    for p in ast.walk(tree):
        for f, v in ast.iter_fields(p):
            if v is old:
                setattr(p, f, new)
                return
            if isinstance(v, list):
                for i, x in enumerate(v):
                    if x is old:
                        v[i] = new
                        return


def seg(src, n):
    s = ast.get_source_segment(src, n)
    if s is None:
        s = ast.unparse(n)
    s = " ".join(s.split())
    return s[:160]


def describe(src, tree, idx):
    kind, n, d = points(tree)[idx]
    line = n.lineno
    full_line = src.splitlines()[line - 1].strip()
    return kind, line, seg(src, n) if kind not in ("guard",) else seg(src, n.test), full_line


def mutated_snippet(src, tree, idx):
    """Return (kind, line, original_code, mutated_code) by unparse of the smallest changed unit."""
    t2 = ast.parse(src)
    kind, n0, d = points(t2)[idx]
    orig = ast.unparse(n0) if kind != "guard" else "if " + ast.unparse(n0.test) + ": " + ast.unparse(n0.body[0])
    line = n0.lineno
    kind2, _ = apply(t2, idx)
    # find what to unparse: re-find same position node
    if kind == "not":
        mut = ast.unparse(n0.operand)
    elif kind == "raise":
        mut = "pass"
    elif kind == "guard":
        mut = "if False: " + ast.unparse(n0.body[0])
    else:
        mut = ast.unparse(n0)
    return kind, line, " ".join(orig.split())[:200], " ".join(mut.split())[:200], t2


# ---------- test selection ----------
def import_graph(root):
    """module key (engine/x, scripts/x) -> set of module keys it imports statically (incl. lazy imports)."""
    mods = {}
    for d in ("engine", "scripts"):
        for f in os.listdir(os.path.join(root, d)):
            if f.endswith(".py"):
                mods[f"{d}/{f[:-3]}"] = os.path.join(root, d, f)
    names = {k.split("/")[1]: k for k in mods}
    g = {}
    for k, p in mods.items():
        deps = set()
        try:
            t = ast.parse(open(p, encoding="utf-8").read())
        except Exception:
            g[k] = deps
            continue
        for n in ast.walk(t):
            if isinstance(n, ast.Import):
                for a in n.names:
                    parts = a.name.split(".")
                    if parts[0] == "engine" and len(parts) > 1 and f"engine/{parts[1]}" in mods:
                        deps.add(f"engine/{parts[1]}")
                    elif a.name in names:
                        deps.add(names[a.name])
            elif isinstance(n, ast.ImportFrom):
                if n.module == "engine" or (n.level and not n.module):
                    for a in n.names:
                        if f"engine/{a.name}" in mods:
                            deps.add(f"engine/{a.name}")
                elif n.module and n.module.split(".")[0] == "engine" and len(n.module.split(".")) > 1:
                    deps.add(f"engine/{n.module.split('.')[1]}")
                elif n.module in names:
                    deps.add(names[n.module])
                elif n.level and n.module and f"engine/{n.module}" in mods:
                    deps.add(f"engine/{n.module}")
        g[k] = deps
    return g


def test_deps(root):
    """test file -> set of module keys directly named (import or string mention like 'scripts/x.py' / engine.x)."""
    g = import_graph(root)
    out = {}
    for f in sorted(os.listdir(os.path.join(root, "tests"))):
        if not (f.startswith("test_") and f.endswith(".py")):
            continue
        src = open(os.path.join(root, "tests", f), encoding="utf-8").read()
        try:
            t = ast.parse(src)
        except Exception:
            continue
        direct = set()
        for k in g:
            name = k.split("/")[1]
            if re.search(rf"(from\s+engine\s+import\s+[^\n]*\b{name}\b)|(engine\.{name}\b)|(^\s*import\s+{name}\b)|"
                         rf"(^\s*from\s+{name}\s+import)|(import_module\(\s*['\"]{name}['\"])|(['\"]{name}\.py['\"])|(scripts/{name}\.py)",
                         src, re.M):
                direct.add(k)
        # parse-level too
        for n in ast.walk(t):
            if isinstance(n, ast.Import):
                for a in n.names:
                    if a.name.split(".")[0] in {k.split('/')[1] for k in g}:
                        for k in g:
                            if k.split("/")[1] == a.name.split(".")[0]:
                                direct.add(k)
        out[f] = direct
    return g, out


def closure(g, start):
    seen, st = set(), list(start)
    while st:
        x = st.pop()
        if x in seen:
            continue
        seen.add(x)
        st.extend(g.get(x, ()))
    return seen


def tests_for(module_key, g, td, bad_files):
    direct, trans = [], []
    for f, ds in td.items():
        if f in bad_files:
            continue
        if module_key in ds:
            direct.append(f)
        elif any(module_key in closure(g, [d]) for d in ds):
            trans.append(f)
    return direct, trans


# ---------- running ----------
def load_json(p, default):
    return json.load(open(p)) if os.path.exists(p) else default


def build_points():
    out = {}
    for m in MODULES:
        src = open(os.path.join(SRC, m), encoding="utf-8").read()
        tree = ast.parse(src)
        pts = points(tree)
        out[m] = len(pts)
    json.dump(out, open(os.path.join(HERE, "points.json"), "w"), indent=1)
    return out


def sample(m, n):
    k = min(n, CAP[m])
    r = random.Random(f"{SEED}:{m}")
    perm = list(range(n))
    r.shuffle(perm)          # nested samples: first k of one seeded permutation
    return sorted(perm[:k])


def run_one(wdir, m, idx, testfiles, timeout, deselect):
    path = os.path.join(wdir, m)
    orig = open(os.path.join(SRC, m), encoding="utf-8").read()
    kind, line, o, mu, t2 = mutated_snippet(orig, None, idx)
    open(path, "w", encoding="utf-8").write(ast.unparse(t2) + "\n")
    pyc = os.path.join(os.path.dirname(path), "__pycache__")
    if os.path.isdir(pyc):
        for f in os.listdir(pyc):
            if f.startswith(os.path.basename(m)[:-3] + "."):
                os.remove(os.path.join(pyc, f))
    cmd = [sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", "--no-header", "-o", "addopts="] + \
          [f"tests/{f}" for f in testfiles] + [a for d in deselect for a in ("--deselect", d)]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0")
    t0 = time.time()
    p = subprocess.Popen(cmd, cwd=wdir, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
    status = None
    try:
        out, _ = p.communicate(timeout=timeout)
        rc = p.returncode
        tail = out.decode("utf-8", "replace").strip().splitlines()[-1:] if out else []
        status = "survived" if rc == 0 else "killed"
        how = "tests passed" if rc == 0 else ("test failed" if rc == 1 else f"pytest rc={rc}")
        failed = [l for l in (out.decode("utf-8", "replace").splitlines()) if l.startswith("FAILED") or l.startswith("ERROR")][:1]
        if failed:
            how = failed[0][:140]
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        status, how = "killed", "timeout"
    finally:
        # restore
        open(path, "w", encoding="utf-8").write(orig)
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except Exception:
            pass
    return dict(module=m, index=idx, line=line, kind=kind, original=o, mutated=mu, result=status,
                how=how, secs=round(time.time() - t0, 1), tests=testfiles)


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    workers = 3
    only = None
    for i, a in enumerate(sys.argv):
        if a == "--workers":
            workers = int(sys.argv[i + 1])
        if a == "--only":
            only = sys.argv[i + 1].split(",")
    if cmd == "enumerate":
        print(json.dumps(build_points(), indent=1))
        return
    pts = build_points()
    bad = load_json(os.path.join(HERE, "baseline.json"), {})
    bad_files = set(bad.get("excluded_files", []))
    deselect = bad.get("deselect", [])
    times = bad.get("file_times", {})
    g, td = test_deps(SRC)
    wdirs = []
    for w in range(workers):
        wd = os.path.join(HERE, f"repo_w{w}")
        if not os.path.exists(wd):
            shutil.copytree(SRC, wd, ignore=shutil.ignore_patterns("__pycache__"))
        wdirs.append(wd)
    res_path = os.path.join(HERE, "results.json")
    results = load_json(res_path, [])
    done = {(r["module"], r["index"]) for r in results}
    jobs = []
    for m in MODULES:
        if only and m not in only and m.split("/")[1][:-3] not in only:
            continue
        direct, trans = tests_for(m.replace(".py", ""), g, td, bad_files)
        tf = sorted(direct, key=lambda f: times.get(f, 1)) + sorted(trans, key=lambda f: times.get(f, 1))
        base = sum(times.get(f, 1.0) for f in tf)
        timeout = max(5 * base, 15)
        for idx in sample(m, pts[m]):
            if (m, idx) not in done:
                jobs.append((m, idx, tf, timeout))
    random.Random(SEED).shuffle(jobs)   # interleave modules so a stop at any time leaves every module with a seeded subsample
    print(f"{len(jobs)} jobs", flush=True)
    import threading, queue
    q = queue.Queue()
    for j in jobs:
        q.put(j)
    lock = threading.Lock()

    def worker(wd):
        while True:
            try:
                m, idx, tf, to = q.get_nowait()
            except queue.Empty:
                return
            try:
                r = run_one(wd, m, idx, tf, to, deselect)
            except Exception as e:  # mutation couldn't be built
                r = dict(module=m, index=idx, line=0, kind="?", original="", mutated="", result="error", how=repr(e)[:150], secs=0, tests=tf)
            r["timeout_s"] = round(to, 1)
            with lock:
                results.append(r)
                json.dump(results, open(res_path, "w"), indent=0)
                print(m, idx, r["line"], r["kind"], r["result"], r["secs"], flush=True)
    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(worker, wdirs))


if __name__ == "__main__":
    main()
