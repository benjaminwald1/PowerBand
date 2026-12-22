"""Round 7: ways to cut the losses of the 60% GARCH rule."""
import sys, math, statistics, os
sys.argv=["x","none"]; sys.path.insert(0,"scripts")
g={}; exec(open("scripts/research/leverage.py").read().split('if __name__ == "__main__":')[0], g)
import garch
dates,rq,Q,run,stats,idx,vol,lev_day,COST=g["dates"],g["rq"],g["Q"],g["run"],g["stats"],g["idx"],g["vol"],g["lev_day"],g["COST"]
N=len(dates)
def gpath(horizon=5):
    G=[None]*N; ys=None
    for i in range(1,N):
        if dates[i][:4]!=dates[i-1][:4] and i>=750:
            ys=garch.fit(rq[max(1,i-2520):i]); a_,b_,v0=ys; h=v0
            for x in rq[max(1,i-2520):i]: h=v0*(1-a_-b_)+a_*x*x+b_*h
        if ys is None: continue
        h=v0*(1-a_-b_)+a_*rq[i]**2+b_*h; G[i]=math.sqrt(sum(v0+(a_+b_)**k*(h-v0) for k in range(horizon))/horizon*252)
    return G
G5=gpath(5); G1=gpath(1)
MA={}
for n in (100,200):
    m=[None]*N; s=0
    for i in range(N):
        s+=Q[i]; 
        if i>=n: s-=Q[i-n]
        if i>=n-1: m[i]=s/n
    MA[n]=m
def base(t,G=G5,maxL=3):
    return lambda i:(lambda v:1.0 if v is None else max(0,min(maxL,t/v)))(G[i] if G[i] else vol(i,63))
def sim(expo, every=5, brake=None, fastcut=False, Gd=G5, t=0.6):
    """brake: list of (drawdown, cap) - cap exposure while the account is that far below its peak.
       fastcut: check daily, lower at once, raise only on the weekly day."""
    eq=[1.0]; v=1.0; e=None; peak=1.0
    for i in range(1,N):
        want=expo(i-1)
        if brake:
            dd=v/peak-1
            for lvl,cap in brake:
                if dd<=lvl: want=min(want,cap)
        if e is None: ne=want
        elif i%every==0: ne=want
        elif fastcut and want<e-0.05: ne=want
        elif brake and want<e-0.05: ne=want
        else: ne=e
        if e is not None and ne!=e: v*=1-abs(ne-e)*COST
        e=ne; v*=1+lev_day(e,i); eq.append(v); peak=max(peak,v)
        if v<=0: eq+=[0.0]*(N-len(eq)); break
    return eq
def trend(expo,n,cap):
    return lambda i: expo(i) if MA[n][i] is None or Q[i]>=MA[n][i] else min(expo(i),cap)
B=base(0.6)
C={
 "LIVE 60% (weekly)":sim(B),
 "40% (for reference)":sim(base(0.4)),
 "QQQ":run(lambda i:1.0),
 "60%, max 2x":sim(base(0.6,maxL=2)),
 "60% + cut fast (daily), add weekly":sim(B,fastcut=True),
 "60% + 1-day forecast, cut fast":sim(base(0.6,G1),fastcut=True),
 "60% + below 200d avg: max 1x":sim(trend(B,200,1.0)),
 "60% + below 200d avg: max 0.5x":sim(trend(B,200,0.5)),
 "60% + below 100d avg: max 1x":sim(trend(B,100,1.0)),
 "60% + below 200d: 1x, cut fast":sim(trend(B,200,1.0),fastcut=True),
 "60% + brake -25%:1x":sim(B,brake=[(-0.25,1.0)]),
 "60% + brake -20%:1.5x,-35%:0.5x":sim(B,brake=[(-0.20,1.5),(-0.35,0.5)]),
 "60% + 200d:1x + brake -30%:1x":sim(trend(B,200,1.0),brake=[(-0.30,1.0)]),
 "60% + 200d:1x + cut fast + brake":sim(trend(B,200,1.0),fastcut=True,brake=[(-0.30,1.0)]),
}
Y=list(range(2000,2026)); a3=idx("2003-01-02")
print(f"{'':40s} 2003+/yr 1999+/yr worst-drop  +100%yrs  -50%yrs  worst-yr   2000-02")
for k,c in C.items():
    yr={y:(lambda I:c[I[-1]]/c[I[0]-1]-1)([i for i,d in enumerate(dates) if d[:4]==str(y)]) for y in Y}
    s=stats(c,a3-1,N); s9=stats(c,1,N); w=min(yr,key=yr.get); s0=stats(c,idx("2000-01-03")-1,a3)
    print(f"{k:40s} {s['cagr']*100:6.1f}%  {s9['cagr']*100:6.1f}%  {s9['dd']*100:7.1f}%    {sum(v>=1 for v in yr.values()):2d}       {sum(v<=-.5 for v in yr.values()):2d}     {w}:{yr[w]*100:+4.0f}%  {s0['ret']*100:+5.0f}%")
