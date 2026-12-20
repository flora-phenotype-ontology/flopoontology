"""Library: onset groups (species x 2-degree cell x year), temperature anomalies, fixed-effect slopes."""
import numpy as np, pandas as pd

CELL = 2.0
NJ = int(360 / CELL); NI = int(180 / CELL)
CRU0 = 1991   # first year of data/cru_tmp.npy

def cell_id(lat, lon):
    ci = np.clip(np.floor((lat + 90) / CELL).astype(np.int32), 0, NI - 1)
    cj = np.clip(np.floor((lon + 180) / CELL).astype(np.int32), 0, NJ - 1)
    return ci * NJ + cj

def cell_center(cid):
    return (cid // NJ) * CELL - 90 + CELL / 2, (cid % NJ) * CELL - 180 + CELL / 2

def load_cru(path='data/cru_tmp.npy'):
    """-> monthly mean temperature on the 2-degree grid, shape (months, NI*NJ), plus the 1991-2020 monthly climatology (12, cells)."""
    a = np.load(path, mmap_mode='r'); T = a.shape[0]; f = int(CELL / 0.5)
    out = np.full((T, NI * NJ), np.nan, np.float32)
    for t in range(T):
        x = np.asarray(a[t]).reshape(NI, f, NJ, f)
        with np.errstate(all='ignore'):
            out[t] = np.nanmean(x, axis=(1, 3)).reshape(-1)
    return out

def month_index(year, d):
    """Continuous month index (0 = Jan 1991) of day-of-year d (may be <1: previous year)."""
    return (year - CRU0) * 12 + np.floor((np.asarray(d, float) - 1) / 30.4375).astype(int)

def groups(df, thr, k_sub=None, seed=1, col='flower', year_lo=2008, year_hi=2025):
    """Per species x cell x year onset estimates from observations with df[col] >= thr.
    Returns a table: sp, cell, year, n, q10, med, wmed (effort-weighted median), effort (all observations in that cell-year)."""
    d = df[(df.year >= year_lo) & (df.year <= year_hi)]
    cid = cell_id(d.lat.values, d.lon.values)
    cy = (cid.astype(np.int64) * 64 + (d.year.values - 2000))
    ucy, inv = np.unique(cy, return_inverse=True)
    week = np.minimum((d.doy.values - 1) // 7, 52)
    eff = np.bincount(inv * 53 + week, minlength=len(ucy) * 53).reshape(-1, 53).astype(np.float32)
    ntot = eff.sum(1)
    sel = d[col].values >= thr
    sp = d.sp.values[sel].astype(np.int64); c = cid[sel].astype(np.int64); yr = d.year.values[sel].astype(np.int64); doy = d.doy.values[sel].astype(np.int64)
    w = 1.0 / eff[inv[sel], week[sel]]; iy = inv[sel]
    key = (sp * 16200 + c) * 64 + (yr - 2000)
    rng = np.random.default_rng(seed)
    order = np.lexsort((rng.random(len(key)), key)) if k_sub else np.lexsort((doy, key))
    key, sp, c, yr, doy, w, iy = key[order], sp[order], c[order], yr[order], doy[order], w[order], iy[order]
    start = np.flatnonzero(np.r_[True, key[1:] != key[:-1]]); n = np.diff(np.r_[start, len(key)])
    if k_sub:
        rank = np.arange(len(key)) - np.repeat(start, n)
        keep = (rank < k_sub) & np.repeat(n >= k_sub, n)
        key, sp, c, yr, doy, w, iy = key[keep], sp[keep], c[keep], yr[keep], doy[keep], w[keep], iy[keep]
        o = np.lexsort((doy, key)); key, sp, c, yr, doy, w, iy = key[o], sp[o], c[o], yr[o], doy[o], w[o], iy[o]
        start = np.flatnonzero(np.r_[True, key[1:] != key[:-1]]); n = np.diff(np.r_[start, len(key)])
    q = lambda p: doy[start + np.rint(p * (n - 1)).astype(np.int64)]
    def wmedian(w):
        w = np.asarray(w, np.float64)      # the running sum spans all records: single precision loses the weights of a unit
        cw = np.cumsum(w); base = np.repeat(cw[start] - w[start], n); gtot = np.repeat(np.add.reduceat(w, start), n)
        hit = np.flatnonzero((cw - base) / gtot >= 0.5); g_of = np.repeat(np.arange(len(start)), n)
        first = np.full(len(start), len(key)); np.minimum.at(first, g_of[hit], hit)
        return doy[np.minimum(first, len(key) - 1)].astype(float)
    wm = wmedian(w)
    effc = np.maximum(eff, eff.max(1, keepdims=True) / 10)          # effort curve floored at a tenth of its peak: bounded correction
    wm10 = wmedian(1.0 / effc[iy, np.minimum((doy - 1) // 7, 52)])
    return pd.DataFrame({'sp': sp[start].astype(np.int32), 'cell': c[start].astype(np.int32), 'year': yr[start].astype(np.int16), 'n': n.astype(np.int32),
        'q10': q(0.1).astype(np.float32), 'med': q(0.5).astype(np.float32), 'wmed': wm.astype(np.float32), 'wmed10': wm10.astype(np.float32),
        'logeff': np.log(ntot[np.searchsorted(ucy, (c[start] * 64 + (yr[start] - 2000)))]).astype(np.float32)})

def add_temperature(g, Tm, onset='med', win=3, species_window=False):
    """Adds anom (mean anomaly of the `win` months ending in the month of the species x cell mean onset; relative to 1991-2020)
    and tclim (the same window's mean 1991-2020 temperature). Window from the species x cell mean onset, or from the species-wide mean onset."""
    g = g.copy(); T = Tm.shape[0]
    clim = np.nanmean(Tm[(1991 - CRU0) * 12:(2021 - CRU0) * 12].reshape(30, 12, -1), axis=0)     # 12 x cells
    key = ['sp'] if species_window else ['sp', 'cell']
    m = g.groupby(key)[onset].transform('mean').values
    end = np.floor((m - 1) / 30.4375).astype(int)            # month 0-11 of the mean onset
    a = np.zeros(len(g), np.float32); cl = np.zeros(len(g), np.float32); ok = np.ones(len(g), bool)
    cell = g.cell.values; year = g.year.values.astype(int)
    for k in range(win):
        mo = end - k; yy = year + np.floor_divide(mo, 12); mm = np.mod(mo, 12); t = (yy - CRU0) * 12 + mm
        good = (t >= 0) & (t < T); ok &= good
        v = np.where(good, Tm[np.clip(t, 0, T - 1), cell], np.nan)
        a += (v - clim[mm, cell]); cl += clim[mm, cell]
    g['anom'] = np.where(ok, a / win, np.nan); g['tclim'] = np.where(ok, cl / win, np.nan); g['mean_onset'] = m
    return g.dropna(subset=['anom'])

def demean(x, gi, ng):
    cnt = np.bincount(gi, minlength=ng); return x - (np.bincount(gi, weights=x, minlength=ng) / np.maximum(cnt, 1))[gi]

def fe_fit(y, X, grp, cluster):
    """OLS with group fixed effects (within transformation) and cluster-robust (CR1) standard errors. X: (n, p). Returns beta, se."""
    gi = pd.factorize(grp)[0]; ng = gi.max() + 1; ci = pd.factorize(cluster)[0]; nc = ci.max() + 1
    yd = demean(np.asarray(y, float), gi, ng); Xd = np.column_stack([demean(np.asarray(X[:, j], float), gi, ng) for j in range(X.shape[1])])
    beta = np.linalg.lstsq(Xd, yd, rcond=None)[0]; e = yd - Xd @ beta
    S = np.column_stack([np.bincount(ci, weights=Xd[:, j] * e, minlength=nc) for j in range(X.shape[1])])
    A = np.linalg.inv(Xd.T @ Xd); V = A @ (S.T @ S) @ A * nc / max(nc - 1, 1)
    return beta, np.sqrt(np.diag(V))

def species_slopes(g, ycol, xcols, minn=20, mincells=1):
    """Per species: within species x cell regression of ycol on xcols (group-demeaned). Returns rows with slope (first xcol), se, n, cells."""
    gi = pd.factorize(g.sp.astype(np.int64) * 16200 + g.cell)[0]; ng = gi.max() + 1
    yd = demean(g[ycol].values.astype(float), gi, ng); Xd = np.column_stack([demean(g[c].values.astype(float), gi, ng) for c in xcols])
    sp = g.sp.values; order = np.argsort(sp, kind='stable'); sps = sp[order]
    st = np.flatnonzero(np.r_[True, sps[1:] != sps[:-1]]); en = np.r_[st[1:], len(sps)]
    rows = []
    for a, b in zip(st, en):
        if b - a < minn: continue
        idx = order[a:b]; X = Xd[idx]; y = yd[idx]; G = len(np.unique(gi[idx]))
        if X[:, 0].std() < 0.05: continue
        try:
            XtX = X.T @ X; beta = np.linalg.solve(XtX, X.T @ y)
        except np.linalg.LinAlgError: continue
        e = y - X @ beta; dof = len(y) - X.shape[1] - G
        if dof < 5: continue
        s2 = (e @ e) / dof; se = np.sqrt(s2 * np.linalg.inv(XtX)[0, 0])
        rows.append((sps[a], beta[0], se, len(y), G, g.mean_onset.values[idx].mean()))
    return pd.DataFrame(rows, columns=['sp', 'slope', 'se', 'n_obs', 'n_groups', 'mean_onset'])

def random_effects(b, se):
    """DerSimonian-Laird random-effects mean. Returns mean, se, tau, I2."""
    b = np.asarray(b); v = np.asarray(se) ** 2; w = 1 / v; m = (w * b).sum() / w.sum(); Q = (w * (b - m) ** 2).sum(); k = len(b)
    tau2 = max(0.0, (Q - (k - 1)) / (w.sum() - (w ** 2).sum() / w.sum())); w2 = 1 / (v + tau2); m2 = (w2 * b).sum() / w2.sum()
    return m2, np.sqrt(1 / w2.sum()), np.sqrt(tau2), max(0, (Q - (k - 1)) / Q) if Q > 0 else 0.0
