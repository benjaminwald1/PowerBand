"""Round 9: all-stock versions (never hold T-bills: exposure never below 1x QQQ)."""
import sys
src=open("scripts/research/losses.py").read().split("B=base(0.6)")[0]
g={}; exec(src,g)
base,sim,trend,run,stats,idx,dates,N=g["base"],g["sim"],g["trend"],g["run"],g["stats"],g["idx"],g["dates"],g["N"]
def floor(expo,f=1.0): return lambda i:max(f,expo(i))
B=base(0.6)
C={
 "LIVE 60% + guard 0.5x (uses T-bills)":sim(trend(B,200,0.5)),
 "QQQ only (1x always)":run(lambda i:1.0),
 "All-stock: 60%, never below 1x":sim(floor(B)),
 "All-stock: 60%, min 1x, guard 1x":sim(trend(floor(B),200,1.0)),
 "All-stock: 40%, min 1x, guard 1x":sim(trend(floor(base(0.4)),200,1.0)),
 "All-stock: 80%, min 1x, guard 1x":sim(trend(floor(base(0.8)),200,1.0)),
 "All-stock: 60%, min 1x, guard 1x (100d)":sim(trend(floor(B),100,1.0)),
}
Y=list(range(2000,2026)); a3=idx("2003-01-02")
print(f"{'':42s} 2003+/yr 1999+/yr worst-drop +100%yrs -50%yrs  2000-02  2008  2022")
for k,c in C.items():
    yr={y:(lambda I:c[I[-1]]/c[I[0]-1]-1)([i for i,d in enumerate(dates) if d[:4]==str(y)]) for y in Y}
    s=stats(c,a3-1,N); s9=stats(c,1,N); s0=stats(c,idx("2000-01-03")-1,a3)
    print(f"{k:42s} {s['cagr']*100:6.1f}%  {s9['cagr']*100:6.1f}%  {s9['dd']*100:7.1f}%    {sum(v>=1 for v in yr.values()):2d}      {sum(v<=-.5 for v in yr.values()):2d}   {s0['ret']*100:+5.0f}%  {yr[2008]*100:+4.0f}% {yr[2022]*100:+4.0f}%")
