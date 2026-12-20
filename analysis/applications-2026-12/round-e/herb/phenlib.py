"""Shared functions: climate lookup, season centring and fixed-effect regressions for dated herbarium sheets."""
import numpy as np, pandas as pd, statsmodels.api as sm
H = '/mnt/data1/leechuck/paper-e/herb/'
_T = _P = _cT = _cP = None
def climate():
    global _T, _P, _cT, _cP
    if _T is None:
        import os
        _T = np.load(H + 'cru_tmp.npy', mmap_mode='r'); _P = np.load(H + 'cru_pre.npy', mmap_mode='r')   # (1500, 360, 720), Jan 1901 ..; memory-mapped
        if not os.path.exists(H + 'cru_norm.npz'):
            a = (1961 - 1901) * 12; cT = np.zeros((12, 360, 720), np.float32); cP = np.zeros((12, 360, 720), np.float32)
            for y in range(30): cT += np.asarray(_T[a + 12 * y:a + 12 * y + 12]) / 30; cP += np.asarray(_P[a + 12 * y:a + 12 * y + 12]) / 30
            np.savez(H + 'cru_norm.npz', cT=cT, cP=cP)
        z = np.load(H + 'cru_norm.npz'); _cT, _cP = z['cT'], z['cP']
    return _T, _P, _cT, _cP
def centre(d, K, nmin=5):
    """Circular mean day of year and concentration of the flowering sheets per unit K."""
    ang = d.doy.values * 2 * np.pi / 365.25; x = d[K].copy(); x['s'] = np.sin(ang); x['c'] = np.cos(ang)
    m = x.groupby(K).agg(s=('s', 'mean'), c=('c', 'mean'), nn=('s', 'size')).reset_index(); m = m[m.nn >= nmin]
    m['cen'] = (np.arctan2(m.s, m.c) * 365.25 / (2 * np.pi)) % 365.25; m['conc'] = np.hypot(m.s, m.c)
    return m[K + ['cen', 'conc', 'nn']]
def anomalies(d, months=3, lag=0):
    """d has lat, lon, year, doy, cen.  Adds rel (days from the unit's mean flowering day), py (season year), anomT (C; mean
    of the `months` months ending in the month of the mean flowering day, minus the 1961-1990 mean of the same months and
    0.5-degree cell), anomP (log ratio of rainfall in that window to its 1961-1990 mean), normT (the 1961-1990 mean itself)."""
    T, P, cT, cP = climate(); d = d.copy()
    diff = d.doy - d.cen; d['rel'] = ((diff + 182.625) % 365.25) - 182.625
    d['py'] = d.year + (diff > 182.625) * 1 - (diff < -182.625) * 1
    i = np.floor((d.lat.values + 90) * 2).astype(int).clip(0, 359); j = np.floor((d.lon.values + 180) * 2).astype(int).clip(0, 719)
    end = np.floor(d.cen.values / 30.4375).astype(int).clip(0, 11) - lag
    at = np.zeros(len(d)); nt = np.zeros(len(d)); pw = np.zeros(len(d)); pc = np.zeros(len(d)); ok = np.ones(len(d), bool)
    for k in range(months):
        mo = end - k; yy = d.py.values + np.floor_divide(mo, 12); mm = np.mod(mo, 12); t = (yy - 1901) * 12 + mm
        good = (t >= 0) & (t < T.shape[0]); ok &= good; t = t.clip(0, T.shape[0] - 1)
        flat = t.astype(np.int64) * 259200 + i * 720 + j; o = np.argsort(flat); tv = np.empty(len(flat), np.float32); pv = np.empty(len(flat), np.float32)
        tv[o] = T.reshape(-1)[flat[o]]; pv[o] = P.reshape(-1)[flat[o]]
        at += (tv - cT[mm, i, j]) / months; nt += cT[mm, i, j] / months; pw += pv; pc += cP[mm, i, j]
    d['anomT'] = at; d['normT'] = nt; d['anomP'] = np.log((pw + 5) / (pc + 5)); d['annP'] = cP.sum(0)[i, j]
    return d[ok & np.isfinite(at) & np.isfinite(d.anomP.values)]
def block_year(z):
    return pd.factorize(np.floor(z.cy.values / 3).astype(int) * 1000000 + np.floor(z.cx.values / 3).astype(int) * 10000 + z.py.values.astype(int))[0]
def fit(z, K, cols=('anomT', 'anomP', 'yr'), y='rel', tag='', minsp=30):
    """OLS of y on cols with fixed effects K (within transformation); standard errors clustered by species."""
    cols = list(cols); z = z.dropna(subset=[y] + cols)
    gid = z.groupby(K).ngroup().values; cnt = np.bincount(gid); z = z[cnt[gid] >= 2]
    if z.spk.nunique() < minsp: return None
    gid = z.groupby(K).ngroup().values
    x = z[[y] + cols] - z[[y] + cols].groupby(gid).transform('mean')
    mm = sm.OLS(x[y], x[cols]); m = mm.fit(cov_type='cluster', cov_kwds={'groups': block_year(z)}); ci = m.conf_int()      # main: 6-degree block x season year
    ms = mm.fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(z.spk)[0]}); cs = ms.conf_int()                            # for comparison: species
    r = dict(test=tag, sheets=len(z), species=z.spk.nunique(), fe_groups=int(gid.max() + 1), clusters=int(len(np.unique(block_year(z)))))
    for c in cols:
        f = np.log(2) if c == 'anomP' else 1.0
        r[c] = m.params[c] * f; r[c + '_lo'] = ci.loc[c, 0] * f; r[c + '_hi'] = ci.loc[c, 1] * f
        if c in ('anomT', 'anomP'): r[c + '_lo_sp'] = cs.loc[c, 0] * f; r[c + '_hi_sp'] = cs.loc[c, 1] * f
    r['sd_anomT_within'] = x.anomT.std() if 'anomT' in x else np.nan
    return r
BANDS = [('N 30-65', lambda la: (la >= 30) & (la < 65)), ('N 23-30', lambda la: (la >= 23) & (la < 30)), ('tropics', lambda la: np.abs(la) < 23), ('S 23-60', lambda la: la <= -23)]
PERIODS = [('before 1950', lambda y: y < 1950), ('1950-1989', lambda y: (y >= 1950) & (y < 1990)), ('1990 onward', lambda y: y >= 1990)]
