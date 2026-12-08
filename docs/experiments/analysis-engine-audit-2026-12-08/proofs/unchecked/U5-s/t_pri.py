import sys, json
sys.path.insert(0,"/home/user/fin-tech-experiment/scripts")
import pr_review_input as p
base="# T\n\n## Chunks\n- c1\n\n## Design\nD\n"
def fake(files, head="H1", base_sha="B", count=None, texts=None, log=None, push_after_pull=None):
    def run(args):
        if log is not None: log.append(args)
        u=args[1] if args[0]=="api" and args[1]!="--paginate" else args[3]
        if "/files" in " ".join(args): return json.dumps([files]).encode()
        if "/contents/" in u:
            sha=u.split("ref=")[1]; return texts[sha].encode()
        return json.dumps({"head":{"sha":head},"base":{"sha":base_sha},"changed_files":len(files) if count is None else count}).encode()
    return run
f=[{"filename":"plan/10-x.md","status":"modified"},{"filename":"engine/a.py","status":"modified"}]
print("A chunk only:",p.answer(1,fake(f,texts={"B":base,"H1":base.replace("c1","c1 ok")})))
print("B design:",p.answer(1,fake(f,texts={"B":base,"H1":base.replace("D","DD")})))
print("C count short:",p.answer(1,fake(f,count=3,texts={"B":base,"H1":base})))
# race: PR pushed after pull read: files list is of newer head H2 (design edit), texts fetched at H1 (old head) -> compare
texts={"B":base,"H1":base.replace("c1","c1 ok"),"H2":base.replace("D","DD")}
print("D race (files from H2, texts at H1):",p.answer(1,fake(f,head="H1",texts=texts)),"-- texts at H2 would be hold")
# E: spec modified path with trailing case difference
print("E uppercase:",p.answer(1,fake([{"filename":"PLAN/10-x.md","status":"modified"}],texts={"B":base,"H1":base.replace("c1","c1 ok")})))
# F: removed spec
print("F removed:",p.answer(1,fake([{"filename":"plan/10-x.md","status":"removed"}],texts={})))
print("G empty:",p.answer(1,fake([],texts={})))
