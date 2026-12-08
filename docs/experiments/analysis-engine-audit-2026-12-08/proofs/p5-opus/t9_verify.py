"""verify-data.yml logic: fetch to 'yesterday', compare against a sealed (clamped) verified file."""
import io, sys, contextlib, shutil
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace as NS
sys.path.insert(0, "scripts")
import fetch_bars
S = Path("/tmp/engine-audit-proofs/p5-opus/t9"); shutil.rmtree(S, ignore_errors=True); S.mkdir()
ds, d = [], date(2024, 11, 25)
while d <= date(2024, 12, 10):
    if d.weekday() < 5: ds.append(d)
    d += timedelta(days=1)
ver = ["date,open,high,low,close,volume"] + [f"{x},100,101,99,100,5" for x in ds if x <= date(2024, 12, 2)]
(S / "verified.csv").write_text("\n".join(ver) + "\n")
class Fake:
    def get_stock_bars(self, req):
        return {"SPY": [NS(timestamp=datetime(x.year, x.month, x.day, 5, tzinfo=timezone.utc), open=100, high=101, low=99, close=100, volume=7) for x in ds]}
o = io.StringIO()
with contextlib.redirect_stdout(o):
    rc = fetch_bars.main(["--start", "2024-11-25", "--end", "2024-12-10", "--ignore-volume", "--adjustment", "all",
                          "--out", str(S / "f.csv"), "--compare", str(S / "verified.csv")], client=Fake(), request_builder=lambda *a: a)
print("exit", rc, "|", [l for l in o.getvalue().splitlines() if "only in" in l][:2], "|", o.getvalue().splitlines()[-1])
