"""Round 5 (2026-12-21): variants of the live volatility target: target 25-40%, 21/63-day and EWMA swing estimates,
trend overlays (100/200-day average), daily vs weekly, plus a walk-forward pick-the-best. Run from the repo root."""
import sys, math, statistics
sys.argv=["x","none"]
g={}; exec(open("scripts/research/leverage.py").read().split('if __name__ == "__main__":')[0], g)
dates,rq,Q,run,stats,idx=g["dates"],g["rq"],g["Q"],g["run"],g["stats"],g["idx"]
N=len(dates)
# precompute vols
def rollvol(n):
    out=[None]*N
    for i in range(n,N): out[i]=statistics.pstdev(rq[i-n+1:i+1])*math.sqrt(252)
    return out
V={n:rollvol(n) for n in (10,21,63,126)}
def ewma(lam):
    out=[None]*N; v=None
    for i in range(1,N):
        v=rq[i]**2 if v is None else lam*v+(1-lam)*rq[i]**2
        out[i]=math.sqrt(v*252) if i>40 else None
    return out
E={l:ewma(l) for l in (0.94,0.97)}
def MA(n):
    out=[None]*N; s=0
    for i in range(N):
        s+=Q[i]
        if i>=n: s-=Q[i-n]
        if i>=n-1: out[i]=s/n
    return out
M={n:MA(n) for n in (100,200)}
def mk(target, maxL, volf, trend=None, off=0.0):
    def e(i):
        v=volf(i)
        if v is None: return 1.0
        x=max(0.0,min(maxL,target/v))
        if trend and M[trend][i] and Q[i]<M[trend][i]: x=min(x,off)
        return x
    return e
C={}
for t in (0.25,0.30,0.35,0.40):
    C[f"vt{t}/63d"]=mk(t,3,lambda i:V[63][i])
    C[f"vt{t}/21d"]=mk(t,3,lambda i:V[21][i])
    C[f"vt{t}/max21,63"]=mk(t,3,lambda i:None if V[63][i] is None else max(V[21][i],V[63][i]))
    C[f"vt{t}/ewma94"]=mk(t,3,lambda i:E[0.94][i])
    C[f"vt{t}/ewma97"]=mk(t,3,lambda i:E[0.97][i])
    for n in (100,200):
        for off in (0.0,0.5,1.0):
            C[f"vt{t}/63d+ma{n}off{off}"]=mk(t,3,lambda i:V[63][i],n,off)
            C[f"vt{t}/ewma97+ma{n}off{off}"]=mk(t,3,lambda i:E[0.97][i],n,off)
C["QQQ"]=lambda i:1.0
C["trend3x/ma200"]=lambda i:1.0 if M[200][i] is None else (3.0 if Q[i]>=M[200][i] else 0.0)
curves={}
for k,f in C.items():
    for ev in (1,5):
        if k=="QQQ" and ev==5: continue
        curves[(k,ev)]=run(f,ev)
a3=idx("2003-01-02")
rows=[]
for k,c in curves.items():
    s=stats(c,1,N); s3=stats(c,a3-1,N); s0=stats(c,idx("2000-01-03")-1,a3)
    rows.append((s["cagr"],k,s,s3,s0))
rows.sort(reverse=True)
print("Fixed settings, whole record 1999-now (hindsight):")
for r in rows[:25]+[x for x in rows if x[1][0] in ("QQQ","vt0.3/63d")]:
    k=r[1]; print(f"{r[2]['cagr']*100:5.1f}%/yr dd {r[2]['dd']*100:6.1f}% | 2003+ {r[3]['cagr']*100:5.1f}% dd {r[3]['dd']*100:6.1f}% | 2000-02 {r[4]['ret']*100:6.1f}%  {k[0]} {'daily' if k[1]==1 else 'weekly'}")
# walk-forward: each year pick best setting by prior 4 yrs cagr / or by cagr with dd constraint
yr=lambda y:[i for i,x in enumerate(dates) if x[:4]==str(y)]
def walk(keys,Y0=2003,score=lambda s:s["cagr"]):
    chain=1; eq=[1]; picks=[]
    for Y in range(Y0,int(dates[-1][:4])+1):
        te=yr(Y); tr=[i for i,x in enumerate(dates) if str(Y-4)<=x[:4]<str(Y)]
        b=max(keys,key=lambda k:score(stats(curves[k],tr[0],tr[-1]+1)))
        c=curves[b]; chain*=c[te[-1]]/c[te[0]-1]; picks.append((Y,b[0]))
        for j in te: eq.append(eq[-1]*c[j]/c[j-1])
    yrs=sum(len(yr(Y)) for Y in range(Y0,int(dates[-1][:4])+1))/252
    pk,dd=1,0
    for v in eq: pk=max(pk,v); dd=min(dd,v/pk-1)
    return (chain**(1/yrs)-1)*100, dd*100, picks
keys=[k for k in curves if k[0]!="QQQ"]
for Y0 in (2003,):
    c,d,p=walk(keys,Y0); print(f"\nWalk-forward pick-best {Y0}+: {c:.1f}%/yr dd {d:.1f}%"); print(" ",p[-8:])
    c,d,p=walk(keys,Y0,lambda s:s["cagr"]+0.5*s["dd"]); print(f"Walk-forward cagr+0.5dd {Y0}+: {c:.1f}%/yr dd {d:.1f}%")
    c,d,p=walk([("vt0.3/63d",5)],Y0); print(f"Current live rule {Y0}+: {c:.1f}%/yr dd {d:.1f}%")
print("\nBest by return per unit of worst drop (whole record):")
for r in sorted(rows,key=lambda r:-r[2]['cagr']/abs(r[2]['dd']))[:12]:
    k=r[1]; print(f"{r[2]['cagr']*100:5.1f}%/yr dd {r[2]['dd']*100:6.1f}% | 2003+ {r[3]['cagr']*100:5.1f}% dd {r[3]['dd']*100:6.1f}% | 2000-02 {r[4]['ret']*100:6.1f}%  {k[0]} {'daily' if k[1]==1 else 'weekly'}")
print("\ntrend3x:",[ (f"{r[2]['cagr']*100:.1f}", f"{r[2]['dd']*100:.1f}", f"{r[3]['cagr']*100:.1f}") for r in rows if r[1][0]=="trend3x/ma200"])
