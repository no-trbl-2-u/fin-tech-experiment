from engine import regime as rg
v=100; c=[]
for i in range(40):
    v*=1.0005; c.append([i,v])
c.append([40,v*0.90])
print(rg.worst_days(c,c,rg.tags(c),1))
