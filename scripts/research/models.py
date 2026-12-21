"""Round 6: model-based swing forecasts and sizing, all fitted only on data before each year."""
import sys, math, statistics
sys.argv=["x","none"]
g={}; exec(open("scripts/research/leverage.py").read().split('if __name__ == "__main__":')[0], g)
dates,rq,rf,Q,run,stats,idx=g["dates"],g["rq"],g["rf"],g["Q"],g["run"],g["stats"],g["idx"]
N=len(dates); yearstart={}
for i,d in enumerate(dates): yearstart.setdefault(int(d[:4]),i)
years=sorted(yearstart)
# ---------- GARCH(1,1) and GJR-GARCH: MLE by grid + local refine, refit each January on all prior data ----------
def garch_ll(r, a, b, gam, var0):
    om=var0*(1-a-b-gam/2)
    if om<=0: return -1e18
    h=var0; ll=0
    for x in r:
        ll+=-0.5*(math.log(h)+x*x/h)
        h=om+a*x*x+gam*x*x*(x<0)+b*h
    return ll
def fit_garch(r, gjr):
    var0=statistics.pvariance(r); best=None
    for a in (0.02,0.05,0.08,0.12):
        for b in (0.80,0.85,0.88,0.91,0.94):
            for gam in ((0,0.05,0.10,0.15) if gjr else (0,)):
                if a+b+gam/2>=0.995: continue
                ll=garch_ll(r,a,b,gam,var0)
                if best is None or ll>best[0]: best=(ll,a,b,gam)
    _,a,b,gam=best; step=0.01
    for _ in range(12):   # coordinate refine
        imp=False
        for da,db,dg in ((step,0,0),(-step,0,0),(0,step,0),(0,-step,0),(0,0,step if gjr else 0),(0,0,-step if gjr else 0)):
            na,nb,ng=a+da,b+db,gam+dg
            if na<=0 or nb<=0 or ng<0 or na+nb+ng/2>=0.995: continue
            ll=garch_ll(r,na,nb,ng,var0)
            if ll>best[0]+1e-9: best=(ll,na,nb,ng); a,b,gam=na,nb,ng; imp=True
        if not imp: step/=2
    return a,b,gam,var0
def garch_path(gjr, horizon=5):
    out=[None]*N; h=None
    for Y in years:
        s=yearstart[Y]
        if s<750: continue
        a,b,gam,var0=fit_garch(rq[max(1,s-2520):s],gjr)   # last 10 years before this year
        om=var0*(1-a-b-gam/2); pers=a+b+gam/2
        if h is None:
            h=var0
            for x in rq[max(1,s-2520):s]: h=om+a*x*x+gam*x*x*(x<0)+b*h
        e=s+ (len([d for d in dates if d[:4]==str(Y)]))
        for i in range(s,min(e,N)):
            # average forecast variance over the next `horizon` days
            f=sum(var0+(pers**k)*(h-var0) for k in range(horizon))/horizon
            out[i-1 if i>0 else 0]=math.sqrt(f*252)   # known at close of i-1... set below
            x=rq[i]; h=om+a*x*x+gam*x*x*(x<0)+b*h
            out[i]=None
    # rebuild clean: forecast available at close of day i (after seeing rq[i])
    return out
# simpler, correct indexing: compute h after day i, forecast for days i+1..i+5
def garch_fc(gjr, horizon=5):
    out=[None]*N; h=None; params=None
    for i in range(1,N):
        Y=int(dates[i][:4])
        if i==yearstart[Y] and yearstart[Y]>=750:
            params=fit_garch(rq[max(1,i-2520):i],gjr)
            if h is None:
                a,b,gam,var0=params; om=var0*(1-a-b-gam/2); h=var0
                for x in rq[max(1,i-2520):i]: h=om+a*x*x+gam*x*x*(x<0)+b*h
        if params is None: continue
        a,b,gam,var0=params; om=var0*(1-a-b-gam/2); pers=a+b+gam/2
        x=rq[i]; h=om+a*x*x+gam*x*x*(x<0)+b*h
        out[i]=math.sqrt(sum(var0+(pers**k)*(h-var0) for k in range(horizon))/horizon*252)
    return out
# ---------- 2-state Gaussian hidden Markov model (calm / stress), EM refit each January on the prior 10 years ----------
def hmm_fit(r, it=40):
    s=sorted(r); mu=[statistics.mean(r)]*2; sd=[statistics.pstdev(r)*0.7,statistics.pstdev(r)*1.8]; P=[[0.98,0.02],[0.05,0.95]]; pi=[0.8,0.2]
    T=len(r)
    for _ in range(it):
        al=[]; c=[]
        def pdf(k,x): return math.exp(-0.5*((x-mu[k])/sd[k])**2)/sd[k]
        a=[pi[k]*pdf(k,r[0]) for k in (0,1)]; z=sum(a); a=[x/z for x in a]; al.append(a); c.append(z)
        for t in range(1,T):
            a=[(al[-1][0]*P[0][k]+al[-1][1]*P[1][k])*pdf(k,r[t]) for k in (0,1)]; z=sum(a) or 1e-300; a=[x/z for x in a]; al.append(a); c.append(z)
        be=[[1,1]]*T; be=[None]*T; be[-1]=[1.0,1.0]
        for t in range(T-2,-1,-1):
            bb=[sum(P[j][k]*pdf(k,r[t+1])*be[t+1][k] for k in (0,1)) for j in (0,1)]; z=sum(bb) or 1e-300; be[t]=[x/z for x in bb]
        gm=[]
        for t in range(T):
            x=[al[t][k]*be[t][k] for k in (0,1)]; z=sum(x); gm.append([v/z for v in x])
        xi=[[1e-9,1e-9],[1e-9,1e-9]]
        for t in range(T-1):
            m=[[al[t][j]*P[j][k]*pdf(k,r[t+1])*be[t+1][k] for k in (0,1)] for j in (0,1)]; z=sum(map(sum,m)) or 1e-300
            for j in (0,1):
                for k in (0,1): xi[j][k]+=m[j][k]/z
        P=[[xi[j][k]/sum(xi[j]) for k in (0,1)] for j in (0,1)]
        for k in (0,1):
            w=sum(x[k] for x in gm); mu[k]=sum(x[k]*v for x,v in zip(gm,r))/w; sd[k]=max(1e-4,math.sqrt(sum(x[k]*(v-mu[k])**2 for x,v in zip(gm,r))/w))
        pi=gm[0]
    if sd[0]>sd[1]: mu=mu[::-1]; sd=sd[::-1]; P=[[P[1][1],P[1][0]],[P[0][1],P[0][0]]]
    return mu,sd,P
def hmm_fc():
    """Filtered next-day: predicted vol and mean, and the stress probability."""
    vol=[None]*N; mean=[None]*N; pst=[None]*N; prm=None; a=[0.8,0.2]
    for i in range(1,N):
        Y=int(dates[i][:4])
        if i==yearstart[Y] and i>=750:
            # fit on weekly-subsampled? no: daily, last 6 years, to keep EM fast
            prm=hmm_fit(rq[max(1,i-1512):i]); print("hmm",Y,[round(x*100,3) for x in prm[0]],[round(x*math.sqrt(252)*100,1) for x in prm[1]],[round(prm[2][k][k],3) for k in (0,1)],file=sys.stderr)
        if prm is None: continue
        mu,sd,P=prm
        pdf=lambda k,x: math.exp(-0.5*((x-mu[k])/sd[k])**2)/sd[k]
        pr=[a[0]*P[0][k]+a[1]*P[1][k] for k in (0,1)]
        a=[pr[k]*pdf(k,rq[i]) for k in (0,1)]; z=sum(a) or 1e-300; a=[x/z for x in a]
        nx=[a[0]*P[0][k]+a[1]*P[1][k] for k in (0,1)]
        m=sum(nx[k]*mu[k] for k in (0,1)); v=sum(nx[k]*(sd[k]**2+mu[k]**2) for k in (0,1))-m*m
        vol[i]=math.sqrt(v*252); mean[i]=m*252; pst[i]=nx[1]
    return vol,mean,pst
import statistics as st
V63=[None]*N
for i in range(63,N): V63[i]=st.pstdev(rq[i-62:i+1])*math.sqrt(252)
print("fitting GARCH...",file=sys.stderr); G=garch_fc(False); GJ=garch_fc(True)
print("fitting HMM...",file=sys.stderr); HV,HM,HP=hmm_fc()
def vt(target, volser, maxL=3, scale=None):
    def e(i):
        v=volser[i] if volser[i] is not None else V63[i]
        if v is None: return 1.0
        x=target/v
        if scale: x*=scale(i)
        return max(0.0,min(maxL,x))
    return e
# Kelly: f = (mu - r) / sigma^2, with mu shrunk toward the long-run equity premium; half-Kelly
def kelly(volser, frac, prior=0.08, w=0.0, meanser=None):
    def e(i):
        v=volser[i] if volser[i] is not None else V63[i]
        if v is None: return 1.0
        mu=prior if meanser is None or meanser[i] is None else (1-w)*prior+w*meanser[i]
        return max(0.0,min(3.0,frac*(mu-rf[i]*252)/(v*v)))
    return e
C={"QQQ":lambda i:1.0,"LIVE vt40/63d":vt(0.40,V63)}
for t in (0.30,0.40):
    C[f"vt{int(t*100)}/GARCH"]=vt(t,G); C[f"vt{int(t*100)}/GJR-GARCH"]=vt(t,GJ); C[f"vt{int(t*100)}/HMM"]=vt(t,HV)
    C[f"vt{int(t*100)}/63d x calm-prob"]=vt(t,V63,scale=lambda i:1.0 if HP[i] is None else 1-HP[i])
    C[f"vt{int(t*100)}/GJR x calm-prob"]=vt(t,GJ,scale=lambda i:1.0 if HP[i] is None else 1-HP[i])
    C[f"vt{int(t*100)}/avg(63d,GJR)"]=vt(t,[None if (a is None or b is None) else (a+b)/2 for a,b in zip(V63,GJ)])
for f in (0.5,1.0):
    C[f"Kelly{f}/GJR prior8%"]=kelly(GJ,f); C[f"Kelly{f}/HMM mean+vol"]=kelly(HV,f,w=0.5,meanser=HM)
cur={k:run(fn,5) for k,fn in C.items()}
a3=idx("2003-01-02"); a10=idx("2010-01-04")
def sharpe(c,a,b):
    r=[c[i]/c[i-1]-1-rf[i] for i in range(a,b)]; return statistics.mean(r)/statistics.pstdev(r)*math.sqrt(252)
print(f"{'':28s} 2003-now          2010-now          2003-now")
print(f"{'':28s} /yr    worst      /yr    worst      Sharpe  beat-live-yrs")
lv=cur["LIVE vt40/63d"]
for k,c in sorted(cur.items(),key=lambda kv:-stats(kv[1],a3-1,N)["cagr"]):
    s=stats(c,a3-1,N); s2=stats(c,a10-1,N)
    w=sum(1 for Y in years if Y>=2003 and (lambda I0,I1:c[I1]/c[I0-1]>lv[I1]/lv[I0-1])(yearstart[Y],(yearstart.get(Y+1,N))-1))
    print(f"{k:28s} {s['cagr']*100:5.1f}%  {s['dd']*100:6.1f}%    {s2['cagr']*100:5.1f}%  {s2['dd']*100:6.1f}%    {sharpe(c,a3,N):.2f}    {w}/24")
