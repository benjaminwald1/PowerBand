"""Round 8: where the guard money waits (T-bills, IEF, TLT, gold, mixes), and checking the guard daily. 2007 to now."""
import sys, math, json, os
sys.argv=["x","none"]; sys.path.insert(0,"scripts")
g={}; exec(open("scripts/research/leverage.py").read().split('if __name__ == "__main__":')[0], g)
import garch
dates,rq,rf,Q,stats,idx,vol,lev_day,COST,ma=g["dates"],g["rq"],g["rf"],g["Q"],g["stats"],g["idx"],g["vol"],g["lev_day"],g["COST"],g["ma"]
N=len(dates)
E=os.path.expanduser("~/clones/PowerBand/.local/learn/etf")
def ret(t):
    P=json.load(open(f"{E}/{t}.json")); last=None; out=[0.0]*N; prev=None
    for i,d in enumerate(dates):
        p=P.get(d,last)
        if p is not None and prev is not None: out[i]=p/prev-1
        if p is not None: prev=p; last=p
    return out
R={t:ret(t) for t in ("IEF","TLT","GLD","SHY")}
R["SGOV"]=rf
R["IEF+GLD"]=[(a+b)/2 for a,b in zip(R["IEF"],R["GLD"])]
R["TLT+GLD"]=[(a+b)/2 for a,b in zip(R["TLT"],R["GLD"])]
G=[None]*N; ys=None
for i in range(1,N):
    if dates[i][:4]!=dates[i-1][:4] and i>=750:
        ys=garch.fit(rq[max(1,i-2520):i]); a_,b_,v0=ys; h=v0
        for x in rq[max(1,i-2520):i]: h=v0*(1-a_-b_)+a_*x*x+b_*h
    if ys is None: continue
    h=v0*(1-a_-b_)+a_*rq[i]**2+b_*h; G[i]=math.sqrt(sum(v0+(a_+b_)**k*(h-v0) for k in range(5))/5*252)
M=[None]*N
for i in range(200,N): M[i]=ma(i,200)
def want(i):
    v=G[i] or vol(i,63); e=1.0 if v is None else max(0,min(3,0.6/v))
    return min(e,0.5) if M[i] and Q[i]<M[i] else e
def sim(rest, daily_guard=False, a=None, b=None):
    eq=[1.0]; v=1.0; e=None
    for i in range(a,b):
        w=want(i-1)
        if e is None or i%5==0: ne=w
        elif daily_guard and w<e-1e-9 and M[i-1] and Q[i-1]<M[i-1]: ne=w   # guard trips mid-week: cut now
        else: ne=e
        if e is not None and ne!=e: v*=1-abs(ne-e)*COST
        e=ne
        r = lev_day(e,i) if e>=1 else e*rq[i]+(1-e)*R[rest][i]
        v*=1+r; eq.append(v)
    return eq
a=idx("2007-01-03"); b=idx("2026-11-27")+1
def yrs(c):
    out={}
    for Y in range(2007,2026):
        I=[j for j in range(a,b) if dates[j][:4]==str(Y)]
        out[Y]=c[I[-1]-a+1]/c[I[0]-a]-1
    return out
print(f"{'parking spot / guard':32s} 2007-now/yr  worst drop  +100%yrs  -50%yrs  2008    2022")
for rest in ("SGOV","SHY","IEF","TLT","GLD","IEF+GLD","TLT+GLD"):
    for dg in (False,True):
        c=sim(rest,dg,a,b); s=stats(c,0,len(c)); y=yrs(c)
        print(f"{rest+(' + daily guard' if dg else ''):32s} {s['cagr']*100:6.1f}%    {s['dd']*100:7.1f}%     {sum(x>=1 for x in y.values()):2d}       {sum(x<=-.5 for x in y.values()):2d}    {y[2008]*100:+4.0f}%  {y[2022]*100:+4.0f}%")
