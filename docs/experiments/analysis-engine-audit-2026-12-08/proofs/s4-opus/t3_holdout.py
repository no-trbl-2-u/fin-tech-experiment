import os, tempfile
from datetime import date, datetime
from engine import holdout
cases = {
 "start in holdout, end after": {"start": "2025-03-03", "end": "2027-01-05"},
 "window list in holdout->after": {"window": ["2025-03-03", "2027-01-05"]},
 "only a start in holdout": {"start": "2025-03-03"},
 "start before, end in holdout": {"start": "2020-01-02", "end": "2025-01-02"},
 "spans": {"start": "2020-01-02", "end": "2027-01-05"},
 "end == TUNING_END": {"start": "2020-01-02", "end": "2024-12-02"},
 "end 2024-12-03": {"start": "2020-01-02", "end": "2024-12-03"},
 "curve only, last point in holdout": {"curve": [["2024-11-29", 1.0], ["2025-06-02", 1.2]]},
 "grid meta tuning_end ok, results window in holdout via forward_start/last_date": {"forward_start": "2025-01-02", "last_date": "2027-01-04"},
}
for k, v in cases.items():
    print(f"{k:60s} hits={bool(holdout.holdout_hits(v))}")
# clamp boundary
class B:
    def __init__(s, d): s.date = d
print("clamp keeps:", [b.date.isoformat() for b in holdout.clamp([B(date(2024,12,2)), B(date(2024,12,3))])])
try:
    print(holdout.clamp([B(datetime(2024,12,3,15))]))
except TypeError as e:
    print("clamp datetime -> TypeError (fails closed):", e)
# split_rows / seal_file on synthetic files
D = tempfile.mkdtemp()
csvp = os.path.join(D, "X.csv"); sealed = os.path.join(D, "sealed_synth", "holdout.csv")
open(csvp, "w").write("date,open,high,low,close,volume\n2024-12-02,1,1,1,1,1\n2024-12-03,2,2,2,2,2\n 2025-01-02 ,3,3,3,3,3\n")
try:
    print("seal moved:", holdout.seal_file(csvp, sealed, source="X"))
except holdout.HoldoutError as e:
    print("seal error", e)
print(repr(open(csvp).read())); print(repr(open(sealed).read()))
print("second seal:", holdout.seal_file(csvp, sealed, source="X"))
# a dated row with time suffix / other format
for row in ["2024-12-03T00:00:00,1,1,1,1,1", "20241203,1,1,1,1,1", '"2024-12-03",1,1,1,1,1', "2024/12/03,1,1,1,1,1"]:
    try:
        print(row[:22], holdout.split_rows(["date,open", row]))
    except holdout.HoldoutError as e:
        print(row[:22], "refused:", e)
