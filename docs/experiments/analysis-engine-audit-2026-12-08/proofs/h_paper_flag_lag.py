"""Finding H: the paper run's week-end flag against the simulator's, same Friday close."""
import datetime as dt, importlib.util, types
spec = importlib.util.spec_from_file_location("dpr", "scripts/daily_paper_run.py")
dpr = importlib.util.module_from_spec(spec); spec.loader.exec_module(dpr)
bar = types.SimpleNamespace(date=dt.date(2026, 12, 4))           # a Friday
now = dt.datetime(2026, 12, 4, 23, 47, tzinfo=dt.timezone.utc)   # the paper run, after Friday's close
print("paper run, Friday evening: week_end =", dpr.week_end_flag([bar], now))
nxt = dt.date(2026, 12, 7)                                        # the simulator knows the next session
print("simulator, same Friday close: week_end =", bar.date.isocalendar()[:2] != nxt.isocalendar()[:2])
mb = types.SimpleNamespace(date=dt.date(2026, 11, 30))
mnow = dt.datetime(2026, 11, 30, 23, 47, tzinfo=dt.timezone.utc)
print("paper run, 30 Nov evening: month_end =", dpr.month_end_flag([mb], mnow), "| simulator: True")
