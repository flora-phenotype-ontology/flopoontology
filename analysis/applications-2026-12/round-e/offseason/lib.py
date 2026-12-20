"""Shared functions: season windows, unit tables, climate, fixed-effect count models."""
import os, numpy as np, pandas as pd, netCDF4 as nc
CL = os.environ.get('CL', 'by')        # errors clustered by 6-degree block x season-year ('by', main) or by species ('sp')
OUT = 'results/' if CL == 'by' else 'results_sp/'; os.makedirs(OUT, exist_ok=True)
def clus(z):
    if CL == 'sp': return np.asarray(z.sp.values)
    return (np.floor(z.cy.values / 3).astype(np.int64) * 1000 + np.floor(z.cx.values / 3).astype(np.int64)) * 100 + (z.py.values.astype(np.int64) - 2000)
CRU = os.path.expanduser('~/tmp/paper-d/florawindow/climate/cru_ts4.10.1901.2025.%s.dat.nc')

def windows(pair, doy, npairs, q=0.9):
    """Shortest circular window of days that holds a share q of the given observations, per pair. Returns start day (0-364), length (days), n."""
    d = np.minimum(doy, 365) - 1
    H = np.bincount(pair.astype(np.int64) * 365 + d, minlength=npairs * 365).reshape(npairs, 365)
    C = np.cumsum(np.concatenate([H, H], 1), 1); C = np.concatenate([np.zeros((npairs, 1), C.dtype), C], 1); n = H.sum(1)
    need = np.ceil(q * n); best_len = np.full(npairs, 365); best_s = np.zeros(npairs, int); best_in = np.zeros(npairs)
    for s in range(365):
        # smallest L with C[s+L]-C[s] >= need
        tgt = C[:, s] + need
        L = (C[:, s + 1:s + 366] < tgt[:, None]).sum(1) + 1
        got = C[np.arange(npairs), np.minimum(s + L, 730)] - C[:, s]
        better = (L < best_len) | ((L == best_len) & (got > best_in))
        best_len[better] = L[better]; best_s[better] = s; best_in[better] = got[better]
    return best_s, np.minimum(best_len, 365), n

def position(doy, year, s, L):
    """For observations of a pair with window start s and length L: season year and phase.
    t = days since the window start (0..364). phase 0 = in season (t < L); 1 = late half of the off-season (after the end); 2 = early half
    (before the next start). Season year py = calendar year in which the season started for phases 0 and 1; for phase 2 the year of the season
    that follows. after = days after the season end (phase 1), before = days before the next start (phase 2)."""
    d = np.minimum(doy, 365) - 1; t = (d - s) % 365; M = 365 - L
    start_year = year - (d < s)
    phase = np.where(t < L, 0, np.where(t - L < M / 2, 1, 2)).astype(np.int8)
    py = np.where(phase == 2, start_year + 1, start_year).astype(np.int16)
    return py, phase, (t - L + 1).astype(np.int16), (365 - t).astype(np.int16)

_grid = {}
def grid(var='tmp'):
    """CRU TS 4.10 monthly on 2-degree cells from Jan 1990: array (months, 90, 180) and the 1991-2020 monthly normals (12, 90, 180)."""
    cache = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', f'cru2deg_{var}.npz')
    if var not in _grid and os.path.exists(cache):
        z = np.load(cache); _grid[var] = (z['T'], z['ct'])
    if var not in _grid:
        ds = nc.Dataset(CRU % var); a = np.ma.filled(ds[var][(1990 - 1901) * 12:].astype('float32'), np.nan)
        with np.errstate(all='ignore'): T = np.nanmean(a.reshape(a.shape[0], 90, 4, 180, 4), axis=(2, 4)); ct = np.nanmean(T[12:372].reshape(30, 12, 90, 180), 0)
        _grid[var] = (T, ct); np.savez(cache, T=T, ct=ct)
    return _grid[var]

def anomaly(cy, cx, year0, day0, ndays, var='tmp', log=False):
    """Mean anomaly (and the normal) over the months that hold the mid-days of 30-day steps from day0 (day of year, 0-based, in year0) for ndays days.
    Vectorised over units; ndays may differ between units (rounded to whole months, at least 1, at most 6)."""
    T, ct = grid(var); i = (np.asarray(cy) + 45).clip(0, 89); j = (np.asarray(cx) + 90).clip(0, 179)
    nm = np.clip(np.rint(np.asarray(ndays) / 30.4375).astype(int), 1, 6); m0 = np.floor((np.asarray(day0) + 15) / 30.4375).astype(int)
    a = np.zeros(len(i)); c = np.zeros(len(i)); ok = np.ones(len(i), bool); v = np.zeros(len(i)); cv = np.zeros(len(i))
    for k in range(6):
        use = k < nm; mo = m0 + k; yy = np.asarray(year0) + np.floor_divide(mo, 12); mm = np.mod(mo, 12); t = (yy - 1990) * 12 + mm
        good = (t >= 0) & (t < T.shape[0]); ok &= good | ~use; t = t.clip(0, T.shape[0] - 1)
        v += np.where(use, T[t, i, j], 0); cv += np.where(use, ct[mm, i, j], 0)
    if log: return np.where(ok, np.log((v + 5) / (cv + 5)), np.nan), cv
    return np.where(ok, (v - cv) / nm, np.nan), cv / nm

def demean(x, gi, ng, w=None):
    if w is None: return x - (np.bincount(gi, weights=x, minlength=ng) / np.maximum(np.bincount(gi, minlength=ng), 1))[gi]
    return x - (np.bincount(gi, weights=x * w, minlength=ng) / np.maximum(np.bincount(gi, weights=w, minlength=ng), 1e-12))[gi]

def lpm(k, n, X, grp, cluster):
    """Weighted linear probability model: share k/n on X with group fixed effects, weights n, cluster-robust SE. Returns beta, se (share points per unit of X)."""
    gi = pd.factorize(grp)[0]; ng = gi.max() + 1; ci = pd.factorize(cluster)[0]; ncl = ci.max() + 1; w = np.asarray(n, float); y = np.asarray(k, float) / w
    yd = demean(y, gi, ng, w); Xd = np.column_stack([demean(np.asarray(X[:, j], float), gi, ng, w) for j in range(X.shape[1])])
    A = np.linalg.inv((Xd * w[:, None]).T @ Xd); b = A @ ((Xd * w[:, None]).T @ yd); e = yd - Xd @ b
    S = np.column_stack([np.bincount(ci, weights=Xd[:, j] * w * e, minlength=ncl) for j in range(X.shape[1])]); V = A @ (S.T @ S) @ A * ncl / max(ncl - 1, 1)
    return b, np.sqrt(np.diag(V))

def cpois(k, n, X, grp, cluster, iters=50):
    """Poisson regression of counts k with exposure n and group fixed effects (conditional likelihood; Newton), cluster-robust SE.
    exp(beta) = ratio of the flowering share per unit of X. Groups with zero total count carry no information and are dropped. Returns beta, se, n units used, n groups used."""
    k = np.asarray(k, float); n = np.asarray(n, float); gi = pd.factorize(grp)[0]; K = np.bincount(gi, weights=k)
    keep = K[gi] > 0; k, n, X, gi0, cl = k[keep], n[keep], np.asarray(X, float)[keep], gi[keep], np.asarray(cluster)[keep]
    gi = pd.factorize(gi0)[0]; ng = gi.max() + 1; K = np.bincount(gi, weights=k, minlength=ng); X = X - X.mean(0); b = np.zeros(X.shape[1])
    for _ in range(iters):
        mu = n * np.exp(np.clip(X @ b, -30, 30)); S = np.bincount(gi, weights=mu, minlength=ng); p = mu / S[gi]; fit = K[gi] * p
        Xbar = np.column_stack([np.bincount(gi, weights=p * X[:, j], minlength=ng) for j in range(X.shape[1])])[gi]
        Xc = X - Xbar; g = Xc.T @ (k - fit); Hs = (Xc * fit[:, None]).T @ Xc; step = np.linalg.solve(Hs, g); b = b + step
        if np.abs(step).max() < 1e-9: break
    ci = pd.factorize(cl)[0]; ncl = ci.max() + 1; sc = Xc * (k - fit)[:, None]
    Sg = np.column_stack([np.bincount(ci, weights=sc[:, j], minlength=ncl) for j in range(X.shape[1])]); A = np.linalg.inv(Hs); V = A @ (Sg.T @ Sg) @ A * ncl / max(ncl - 1, 1)
    return b, np.sqrt(np.diag(V)), int(len(k)), int(ng)
