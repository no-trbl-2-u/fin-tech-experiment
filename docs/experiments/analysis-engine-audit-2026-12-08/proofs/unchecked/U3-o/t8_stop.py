import os, tempfile
from engine.stop import is_stopped
d = tempfile.mkdtemp(dir=os.path.dirname(os.path.abspath(__file__)))
p = os.path.join(d, "STOP")
print("absent:", is_stopped(p))
open(p, "w").close(); print("file:", is_stopped(p)); os.remove(p)
os.mkdir(p); print("dir:", is_stopped(p)); os.rmdir(p)
os.symlink(os.path.join(d, "nowhere"), p); print("dangling symlink at STOP:", is_stopped(p))
print("empty str/bytes:", is_stopped(""), is_stopped(b""), "None:", is_stopped(None))
print("parent missing:", is_stopped(os.path.join(d, "nope", "STOP")))
