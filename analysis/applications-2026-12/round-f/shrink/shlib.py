"""Shared functions of agent shrink: climate windows, fixed-effect regressions with clustered errors."""
import numpy as np, pandas as pd, statsmodels.api as sm
H = '/mnt/data1/leechuck/paper-e/herb/'; W = '/mnt/data1/leechuck/paper-f/shrink/'
_c = None
def climate():
    global _c
    if _c is None:
        T = np.load(H + 'cru_tmp.npy', mmap_mode='r'); P = np.load(H + 'cru_pre.npy', mmap_mode='r'); z = np.load(H + 'cru_norm.npz')
        _c = (T, P, z['cT'], z['cP'])
    return _c
def window(lat, lon, tend, months):
    """Temperature anomaly (C, against the 1961-1990 mean of the same months), log rainfall ratio and the 1961-1990 mean
    temperature of the `months` months ending in absolute month tend (0 = Jan 1901).  NaN outside 1901-2025 or at sea."""
    T, P, cT, cP = climate(); n = len(lat)
    i = np.floor((lat + 90) * 2).astype(int).clip(0, 359); j = np.floor((lon + 180) * 2).astype(int).clip(0, 719)
    at = np.zeros(n); nt = np.zeros(n); pw = np.zeros(n); pc = np.zeros(n); ok = np.ones(n, bool)
    for k in range(months):
        t = tend - k; good = (t >= 0) & (t < T.shape[0]); ok &= good; t = t.clip(0, T.shape[0] - 1); mm = np.mod(t, 12)
        flat = t.astype(np.int64) * 259200 + i * 720 + j; o = np.argsort(flat); tv = np.empty(n, np.float32); pv = np.empty(n, np.float32)
        tv[o] = T.reshape(-1)[flat[o]]; pv[o] = P.reshape(-1)[flat[o]]
        at += (tv - cT[mm, i, j]) / months; nt += cT[mm, i, j] / months; pw += pv; pc += cP[mm, i, j]
    aP = np.log((pw + 5) / (pc + 5)); bad = ~ok | ~np.isfinite(at) | ~np.isfinite(aP) | (np.abs(at) > 30)
    at[bad] = np.nan; aP[bad] = np.nan; nt[bad] = np.nan
    return at, aP, nt
def site(lat, lon):
    T, P, cT, cP = climate(); i = np.floor((lat + 90) * 2).astype(int).clip(0, 359); j = np.floor((lon + 180) * 2).astype(int).clip(0, 719)
    mat = cT.mean(0)[i, j].astype(float); ap = cP.sum(0)[i, j].astype(float); warm = np.sort(cT, 0)[-3:].mean(0)[i, j].astype(float)
    bad = ~np.isfinite(mat) | (np.abs(mat) > 60); mat[bad] = np.nan; ap[bad] = np.nan; warm[bad] = np.nan
    return mat, ap, warm
def demean(z, cols, groups):
    """Within transformation for one or two sets of fixed effects (alternating projections for two)."""
    x = z[cols].astype(float).copy()
    if len(groups) == 1: return x - x.groupby(groups[0]).transform('mean')
    for it in range(60):
        prev = x.values.copy()
        for g in groups: x = x - x.groupby(g).transform('mean')
        if np.abs(x.values - prev).max() < 1e-9: break
    return x
def fe_fit(z, y, cols, fe, cluster, tag='', extra=None):
    """OLS of y on cols with fixed effects fe (list of arrays or column names); cluster-robust errors.  Returns a dict."""
    cols = list(cols); z = z.dropna(subset=[y] + cols).copy()
    groups = []
    for f in fe:
        g = pd.factorize(z[f] if isinstance(f, str) else pd.MultiIndex.from_frame(z[list(f)]))[0]; groups.append(g)
    cnt = np.bincount(groups[0]); keep = cnt[groups[0]] >= 2; z = z[keep]; groups = [pd.factorize(g[keep])[0] for g in groups]
    if len(z) < 50: return None
    x = demean(z, [y] + cols, groups)
    cl = pd.factorize(z[cluster] if isinstance(cluster, str) else pd.MultiIndex.from_frame(z[list(cluster)]))[0]
    m = sm.OLS(x[y].values, x[cols].values).fit(cov_type='cluster', cov_kwds={'groups': cl}); ci = m.conf_int()
    r = dict(test=tag, outcome=y, sheets=len(z), species=z.species.nunique(), units=int(groups[0].max() + 1), clusters=int(cl.max() + 1), sd_y_within=float(x[y].std()))
    for k, c in enumerate(cols):
        r[c] = m.params[k]; r[c + '_lo'] = ci[k, 0]; r[c + '_hi'] = ci[k, 1]; r[c + '_sdw'] = float(x[c].std())
    if extra: r.update(extra)
    return r
def pct(b): return (10 ** b - 1) * 100            # log10 slope -> percent change
