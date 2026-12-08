from engine import fetch as F
d="/tmp/engine-audit-proofs/s6-opus/out/"
H="date,open,high,low,close,volume\n"
open(d+"x.csv","w").write(H+"2024-01-02,10,11,9,10.5,100\n2024-01-03,10.5,11,9,10,100\n")
open(d+"y.csv","w").write(H+"2024-01-02,10,11,9,10.5,100\n2024-01-03,99,99,99,99,1\n2024-01-03,10.5,11,9,10,100\n")
r=F.compare_csv(d+"x.csv",d+"y.csv")
print("y has an extra, wrong 2024-01-03 row before the right one; expected ok=False; got", r["ok"], r)
