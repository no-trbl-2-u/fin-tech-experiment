from datetime import date, datetime, timezone
from engine import ai_trader as a
a.session_open=lambda day: datetime(day.year,day.month,day.day,14,30,tzinfo=timezone.utc)
txt='{"session":"2026-12-04","written_at":"2026-12-03T20:00:00Z","targets":{"SPY":1'+'0'*400+'},"reason":"x"}'
dec=a.loads(txt)
try: a.Replay([dec],[date(2026,12,3),date(2026,12,4)])
except Exception as e: print("Replay raised",type(e).__name__,"(not AITraderError; forward_sim.ai_replay catches only AITraderError)")
