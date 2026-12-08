import sys
sys.path.insert(0,"/home/user/fin-tech-experiment")
from engine import trials
r={"symbol":"QQQ","strategy":"buyhold","vol_target":0.1}
a=trials.line("loop",r,("2023-06-01","2024-12-02"),run="generator",recorded="2026-12-07")
b=trials.line("forward",{**r,"cost_multiplier":1},("2026-12-03","2026-12-08"),run="0001",recorded="2026-12-08")
print(trials.counts([a,b]))
