import json, sys
sys.path.insert(0, "/home/user/fin-tech-experiment/scripts")
import pr_review_input as r
OLD = "# S\n## Goal\nA\n## Chunks\n- 1\n"
def fake(pull, pages, texts, calls):
    def run(args):
        calls.append(args)
        u = args[1] if args[0] == "api" and args[1] != "--paginate" else args[3]
        if u.endswith("/pulls/7"): return json.dumps(pull).encode()
        if "/files" in u: return json.dumps(pages).encode()
        if "/contents/" in u:
            sha = u.split("ref=")[1]; return texts[sha].encode()
        raise AssertionError(u)
    return run
pull = {"head": {"sha": "H"}, "base": {"sha": "B"}, "changed_files": 3}
pages = [[{"filename": "a.py", "status": "modified"}, {"filename": "plan/20-x.md", "status": "modified"}],
         [{"filename": "b.py", "status": "added"}]]
c = []
print("chunk-only edit:", r.answer(7, fake(pull, pages, {"B": OLD, "H": OLD + "- 2\n"}, c), "H"))
print("design edit:", r.answer(7, fake(pull, pages, {"B": OLD, "H": OLD.replace("A", "Z")}, c), "H"))
print("missing page:", r.answer(7, fake(pull, pages[:1], {"B": OLD, "H": OLD}, c), "H"))
print("moved head:", r.answer(7, fake(pull, pages, {"B": OLD, "H": OLD}, c), "OLDSHA"))
print("flat list:", r.answer(7, fake(pull, pages[0] + pages[1], {"B": OLD, "H": OLD}, c), "H"))
print("no expect-head:", r.answer(7, fake(pull, pages, {"B": OLD, "H": OLD}, c), None))
pull0 = {"head": {"sha": "H"}, "base": {"sha": "B"}, "changed_files": 0}
print("empty PR:", r.answer(7, fake(pull0, [], {}, c), "H"))
# 3001 files: GitHub lists max 3000; changed_files says 3001
big = {"head": {"sha": "H"}, "base": {"sha": "B"}, "changed_files": 3001}
print("over 3000:", r.answer(7, fake(big, [[{"filename": f"f{i}.py", "status": "added"} for i in range(3000)]], {}, c), "H"))
