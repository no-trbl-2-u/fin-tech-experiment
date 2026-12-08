from h import *
import copy
n=10
ds=days(n)
ra=[0.0,0.01,0.01,0.01,0.01,0.0,0.0,0.0,0.0,0.0]
rb=[0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0]
bm=[0.0,0.005]+[0.0]*8
f=fwd(n,[(R2,True,ra),(R1,False,rb)],bm)
# change on ds[4] close: R1 -> R2
d=[dec(ds[4],"changed",R1,R2,3)]
c=ls.score(d,f)
ch=c["changes"][0]
# hand: from ds[4] close to last: ra: ds5..9 = 0 returns => 0; so new return 0.0
print("new",ch["new_rule"]["return"],"old",ch["old_rule"]["return"],"bench",ch["benchmark"]["return"],"helped",ch["helped"],"days_scored",ch["days_scored"],"from",ch["from_date"],ch["status"])
# change dated before forward start
d=[dec("2026-12-01","changed",R1,R2,3)]
ch=ls.score(d,f)["changes"][0]; print("pre-start change:",ch["status"],ch["new_rule"]["return"],ch["days_scored"])
# change on a weekend date between
d=[dec("2026-12-05","changed",R1,R2,3)]
ch=ls.score(d,f)["changes"][0]; print("weekend:",ch["from_date"],ch["status"])
# decision AFTER last forward day
d=[dec("2026-12-30","changed",R1,R2,3)]
ch=ls.score(d,f)["changes"][0]; print("after:",ch["status"])
# stale forward vs newer decisions (kept), forward 10 days, decisions say forward_days 15
d=[dec("2026-12-24","kept",R2,R2,3,15)]
c=ls.score(d,f); print("stale: luck fwd days",c["luck"]["forward_days"],"rule",c["luck"]["label"],"rule_note",c["luck"]["rule_note"])
# forward_start mismatch
g=copy.deepcopy(f); g["forward_start"]="2020-01-02"
try: print("fwd_start mismatch accepted:",ls.score([],g)["forward"]["forward_start"])
except Exception as e: print("rej",e)
# gap: remove a middle day from all curves, set days
g=copy.deepcopy(f)
for cu in [g["benchmark_curve"]]+[r["curve"] for r in g["results"]]: del cu[4]
g["days"]=9
try: ls.score([],g); print("gap (missing weekday ds[4]) accepted")
except Exception as e: print("gap rej",e)
# dup / ooo / nan / diff length
for name,mut in [("dup",lambda g:g["benchmark_curve"].__setitem__(3,list(g["benchmark_curve"][2]))),
                 ("nan",lambda g:g["results"][0]["curve"][3].__setitem__(1,float("nan"))),
                 ("short",lambda g:g["results"][0]["curve"].pop()),
                 ("ooo",lambda g:g["results"][0]["curve"].reverse())]:
    g=copy.deepcopy(f); mut(g)
    try: ls.score([],g); print(name,"ACCEPTED")
    except Exception as e: print(name,"rej:",str(e)[:70])
# rule added later: rule with curve of shorter length
g=copy.deepcopy(f); g["results"].append({"rule":{"symbol":"QQQ","strategy":"momentum"},"label":"m","current":False,"curve":g["results"][0]["curve"][5:]})
try: ls.score([],g); print("late rule ACCEPTED")
except Exception as e: print("late rule rej:",str(e)[:90])
