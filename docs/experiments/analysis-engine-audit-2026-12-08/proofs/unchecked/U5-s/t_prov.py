import sys, tempfile, subprocess, os
from pathlib import Path
R="/home/user/fin-tech-experiment"
sys.path.insert(0,R)
from engine import provenance as pv
t=Path(tempfile.mkdtemp())
def g(*a): return subprocess.run(["git",*a],cwd=t,capture_output=True,text=True)
g("init","-q"); g("config","user.email","a@b"); g("config","user.name","n")
(t/"engine").mkdir(); (t/"scripts").mkdir(); (t/"config").mkdir()
(t/"engine/a.py").write_text("x=1\n"); (t/"config/c.yaml").write_text("a: 1\n"); (t/".gitignore").write_text("engine/local_*.py\n")
g("add","-A"); g("commit","-qm","i")
pv.ROOT=t
print("clean:",pv.engine_commit()[:8],pv.engine_dirty())
(t/"config/c.yaml").write_text("a: 2\n"); print("config changed -> dirty:",pv.engine_dirty())
g("checkout","-q","--","config")
(t/"engine/local_x.py").write_text("y=2\n"); print("ignored engine file -> dirty:",pv.engine_dirty())
(t/"engine/b.py").write_text("y=2\n"); print("untracked engine file -> dirty:",pv.engine_dirty())
os.remove(t/"engine/b.py")
# staged-only vs commit: change then 'git update-index --assume-unchanged'
(t/"engine/a.py").write_text("x=99\n"); g("update-index","--assume-unchanged","engine/a.py"); print("assume-unchanged edit -> dirty:",pv.engine_dirty())
# ROOT inside a bigger repo but not itself a repo
sub=t/"engine"/"nested"; sub.mkdir(); pv.ROOT=sub
print("nested non-repo root -> commit of outer repo:",pv.engine_commit()[:8])
# not a repo
n=Path(tempfile.mkdtemp()); pv.ROOT=n
print("no git:",pv.engine_commit(),pv.engine_dirty())
