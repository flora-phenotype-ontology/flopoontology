"""Shared helpers: CRU TS 4.10 temperature on 2-degree cells, anomaly of the 3 months before a day, fixed-effects OLS with clustered errors."""
import numpy as np, pandas as pd, netCDF4 as nc, statsmodels.api as sm, warnings
warnings.filterwarnings('ignore')
PD = '/home/leechuck/tmp/paper-d/'
_T = {}
def grid(var='tmp'):
    import os; cache = f'/mnt/data1/leechuck/paper-e/insects/cru2deg_{var}.npy'
    if var not in _T and os.path.exists(cache): T = np.load(cache); _T[var] = (T, np.nanmean(T[12:372].reshape(30, 12, 90, 180), 0))
    if var not in _T:
        ds = nc.Dataset(PD + f'florawindow/climate/cru_ts4.10.1901.2025.{var}.dat.nc'); a = np.ma.filled(ds[var][(1990 - 1901) * 12:].astype('float32'), np.nan)
        T = np.nanmean(a.reshape(a.shape[0], 90, 4, 180, 4), axis=(2, 4)); np.save(cache + '.tmp.npy', T); os.replace(cache + '.tmp.npy', cache); _T[var] = (T, np.nanmean(T[12:372].reshape(30, 12, 90, 180), 0))
    return _T[var]
def anomaly(cy, cx, py, onset_day, months=3, var='tmp'):
    """mean anomaly (against 1991-2020) of the `months` calendar months ending with the month of onset_day in season year py"""
    T, ct = grid(var); cy = np.asarray(cy); cx = np.asarray(cx); py = np.asarray(py); onset_day = np.asarray(onset_day, float)
    i = (cy + 45).clip(0, 89); j = (cx + 90).clip(0, 179); py = py + np.floor(onset_day / 365).astype(int)   # a mean onset before 1 January or after 31 December of the season year belongs to the neighbouring calendar year
    end = np.floor((onset_day % 365) / 30.4375).astype(int).clip(0, 11); a = np.zeros(len(cy)); ok = np.ones(len(cy), bool)
    for k in range(months):
        mo = end - k; yy = py + np.floor_divide(mo, 12); mm = np.mod(mo, 12); t = (yy - 1990) * 12 + mm; ok &= (t >= 0) & (t < T.shape[0]); t = t.clip(0, T.shape[0] - 1); a += (T[t, i, j] - ct[mm, i, j]) / months
    return np.where(ok, a, np.nan)
def fe(z, y, xs, grp, cl):
    """OLS of y on xs after removing group means (grp), errors clustered on cl; returns the fitted model"""
    gid = pd.factorize(grp)[0]; x = z[[y] + xs].astype(float); x = x - x.groupby(gid).transform('mean')
    return sm.OLS(x[y], x[xs]).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(cl)[0]})
def est(z, y, xs, grp, cl, term=None):
    term = term or xs[0]; m = fe(z, y, xs, grp, cl); ci = m.conf_int().loc[term]; return float(m.params[term]), float(ci[0]), float(ci[1])
def units(sc, year, doy, minpool=50, minn=10, minyears=5, extra=None):
    """species x cell (sc, int64) x season-year onsets as in d_rain.py / s2_main.py: circular mean day per species x cell (>= minpool records),
    day relative to it, 10th percentile and median per season year (>= minn records, >= minyears years)."""
    d = pd.DataFrame({'sc': sc, 'year': year, 'doy': doy})
    if extra is not None:
        for k, v in extra.items(): d[k] = v
    ang = d.doy.values * 2 * np.pi / 365; d['s'] = np.sin(ang).astype('float32'); d['c'] = np.cos(ang).astype('float32')
    m = d.groupby('sc').agg(s=('s', 'mean'), c=('c', 'mean'), nn=('s', 'size')).reset_index(); m = m[m.nn >= minpool]
    m['cen'] = (np.arctan2(m.s, m.c) * 365 / (2 * np.pi)) % 365; m['conc'] = np.hypot(m.s, m.c); d = d.drop(columns=['s', 'c']).merge(m[['sc', 'cen', 'conc']], on='sc')
    diff = d.doy - d.cen; d['rel'] = (((diff + 182) % 365) - 182).astype('float32'); d['py'] = (d.year + (diff > 182) * 1 - (diff < -182) * 1).astype('int16')
    g = d.groupby(['sc', 'py']).agg(n=('rel', 'size'), q10=('rel', lambda x: np.quantile(x, .1)), med=('rel', 'median')).reset_index()
    g = g[g.n >= minn]; g = g[g.groupby('sc').py.transform('count') >= minyears].merge(m[['sc', 'cen', 'conc']], on='sc')
    return g, d

def fe2(z, y, xs, grp, clusters):
    """as fe, but returns {term: [estimate, [(lo, hi, se) per cluster variable in `clusters`]]}; cluster-robust sandwich with the usual small-sample factor"""
    gid = pd.factorize(grp)[0]; x = z[[y] + xs].astype(float); x = (x - x.groupby(gid).transform('mean')).values; Y = x[:, 0]; X = x[:, 1:]; XtXi = np.linalg.inv(X.T @ X); b = XtXi @ (X.T @ Y); e = Y - X @ b; N, K = X.shape; out = {t: [b[i], []] for i, t in enumerate(xs)}
    for cl in clusters:
        c = pd.factorize(cl)[0]; G = c.max() + 1; S = np.zeros((G, K)); np.add.at(S, c, X * e[:, None]); V = XtXi @ (S.T @ S) @ XtXi * (G / (G - 1)) * ((N - 1) / (N - K)); se = np.sqrt(np.diag(V))
        for i, t in enumerate(xs): out[t][1].append((b[i] - 1.96 * se[i], b[i] + 1.96 * se[i], se[i]))
    return out
def blockyear(z, year='py'):
    """6-degree block x season year: units of a region and year share weather and observers"""
    return (np.floor(z.cy / 3).astype(int) * 1000 + np.floor(z.cx / 3).astype(int)).astype(str) + '_' + z[year].astype(str)
