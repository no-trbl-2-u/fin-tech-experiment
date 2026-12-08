import sys, tempfile, yaml
from pathlib import Path
from datetime import date, datetime, timezone
sys.path[:0]=["/home/user/fin-tech-experiment/tests","/home/user/fin-tech-experiment/scripts"]
import test_daily_paper_run as T
import engine.ledger as L
from helpers import relaxed_limits
UTC=timezone.utc
tmp=Path(tempfile.mkdtemp())
(tmp/"limits.yaml").write_text(yaml.safe_dump(relaxed_limits()))
(tmp/"exp").mkdir(); (tmp/"exp"/"0001-x.md").write_text("- status: shakedown\n")
class FDT(datetime):
    cur=None
    @classmethod
    def now(cls,tz=None): return cls.cur
L.datetime=FDT
import engine.alpaca_adapter as A; A.datetime=FDT
def run(now, trading):
    FDT.cur=now
    argv=["--experiment","0001","--limits",str(tmp/"limits.yaml"),"--experiments-dir",str(tmp/"exp"),
          "--ledger",str(tmp/"p"/"ledger.jsonl"),"--stop-path",str(tmp/"STOP"),"--submit"]
    from datetime import timedelta
    data=T.FakeData(); ds=[]; d=date(2024,11,26)
    while len(ds)<300:
        if d.weekday()<5: ds.append(d)
        d-=timedelta(days=1)
    ds.sort()
    data.bars=[T.NS(timestamp=datetime(x.year,x.month,x.day,5,tzinfo=UTC),open=500.,high=501.,low=499.,close=500.+i*.1,volume=1000) for i,x in enumerate(ds)]
    return T.cli.main(argv,data_client=data,trading_client=trading,request_builder=lambda *a:a,
        order_builder=lambda o:("REQ",o.symbol,o.side,o.qty),env=T.ENV,now=now)
t=T.FakeTrading(equity=10000.0)   # pending order never shows in positions
for now in [datetime(2024,11,27,23,43,tzinfo=UTC),
            datetime(2024,11,28,23,43,tzinfo=UTC)]:
    rc=run(now,t); print(now, "rc",rc,"submitted total",len(t.submitted), [s[3] for s in t.submitted])
