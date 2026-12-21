"""GARCH(1,1) swing forecast (stdlib only). Used by exposure.py; tested in scripts/research/models.py (round 6).
Daily variance follows  h[t+1] = omega + alpha * r[t]^2 + beta * h[t],  with omega set so the long-run variance
equals the sample variance (variance targeting). alpha and beta are fitted by maximum likelihood (grid, then a
coordinate search). The forecast is the average variance expected over the next `horizon` trading days, annualised."""
import math, statistics

def loglik(r, a, b, var0):
    om = var0 * (1 - a - b)
    if om <= 0: return -1e18
    h, ll = var0, 0.0
    for x in r:
        ll -= 0.5 * (math.log(h) + x * x / h); h = om + a * x * x + b * h
    return ll

def fit(r):
    var0 = statistics.pvariance(r)
    best = max(((loglik(r, a, b, var0), a, b) for a in (0.02, 0.05, 0.08, 0.12) for b in (0.80, 0.85, 0.88, 0.91, 0.94) if a + b < 0.995))
    _, a, b = best; step = 0.01
    for _ in range(12):
        moved = False
        for da, db in ((step, 0), (-step, 0), (0, step), (0, -step)):
            na, nb = a + da, b + db
            if na <= 0 or nb <= 0 or na + nb >= 0.995: continue
            ll = loglik(r, na, nb, var0)
            if ll > best[0] + 1e-9: best, a, b, moved = (ll, na, nb), na, nb, True
        if not moved: step /= 2
    return a, b, var0

def forecast(r, horizon=5):
    """r: daily returns, oldest first (about 10 years). Returns (annualised swing forecast, alpha, beta, long-run swing)."""
    a, b, var0 = fit(r); om = var0 * (1 - a - b); h = var0
    for x in r: h = om + a * x * x + b * h          # h is now tomorrow's variance
    f = sum(var0 + (a + b) ** k * (h - var0) for k in range(horizon)) / horizon
    return math.sqrt(f * 252), a, b, math.sqrt(var0 * 252)
