from statistics import NormalDist as N
import math
nd=N()
for edge in (0.3,0.4,0.5):
  for a,b,lab in ((.05,.5,"1s a.05 pow50"),(.05,.2,"1s a.05 pow80"),(.05/25,.2,"1s Bonf25 pow80"),(.05/160,.2,"1s Bonf160 pow80")):
    z=nd.inv_cdf(1-a)+nd.inv_cdf(1-b)
    yrs=(z/edge)**2*(1+0*edge**2/2)  # IR t-test, Lo iid: var(SR_hat)~(1+SR^2/2)/T; for IR use 1+IR^2/2
    yrs=(z**2)*(1+edge**2/2)/edge**2
    print(edge,lab,round(yrs,1),"yrs",round(yrs*12),"months")
