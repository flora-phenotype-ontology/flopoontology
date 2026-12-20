"""Shared functions: units, CRU temperature anomalies and trends on the 2-degree grid, fixed-effects regression."""
import glob, numpy as np, pandas as pd, netCDF4 as nc, statsmodels.api as sm
PD = '/home/leechuck/tmp/paper-d/'; K = ['species', 'cy', 'cx']; Y0 = 1980
MEAS = ['q10', 'sq10', 'a50', 'alog', 'amean', 't50', 't25', 'tlog', 'med', 'mean', 'smean']
LAB = {'a50': 'share crosses 50% of the arrival step', 'alog': 'logistic fit of share around arrival, 50% of step', 'amean': 'mean day of share within 45 days of arrival', 'q10': '10th percentile of records (earlier analysis)', 'sq10': '10th percentile of the share of bird records', 't50': 'share crosses 50% of seasonal amplitude', 't25': 'share crosses 25% of seasonal amplitude',
       'tlog': 'logistic fit of share, 50% level', 'med': 'median day of records', 'mean': 'mean day of records', 'smean': 'mean day of the share'}
_T = {}
def cru():
    if not _T:
        import warnings; warnings.simplefilter('ignore'); ds = nc.Dataset(PD + 'florawindow/climate/cru_ts4.10.1901.2025.tmp.dat.nc'); v = ds['tmp']; t0 = (Y0 - 1901) * 12; parts = []
        for a0 in range(t0, v.shape[0], 60):
            a = np.ma.filled(v[a0:a0 + 60].astype('float32'), np.nan); parts.append(np.nanmean(a.reshape(a.shape[0], 90, 4, 180, 4), axis=(2, 4)))
        T = np.concatenate(parts); ct = np.nanmean(T[(1991 - Y0) * 12:(2021 - Y0) * 12].reshape(30, 12, 90, 180), 0)
        _T['T'] = T; _T['ct'] = ct
    return _T['T'], _T['ct']
def anomaly(cy, cx, py, onset_day):
    """onset_day is counted from 1 January of the season year py and may be negative or above 365. mean temperature anomaly (against 1991-2020) of the month of the mean onset and the two months before it"""
    T, ct = cru(); cy = np.asarray(cy); cx = np.asarray(cx); py = np.asarray(py); i = (cy + 45).clip(0, 89); j = (cx + 90).clip(0, 179); od = np.asarray(onset_day, float); py = py + np.floor(od / 365).astype(int); end = np.floor((od % 365) / 30.4375).astype(int).clip(0, 11); a = np.zeros(len(cy)); ok = np.ones(len(cy), bool)   # a date before 1 January or after 31 December of the season year belongs to the neighbouring calendar year
    for k in range(3):
        mo = end - k; yy = py + np.floor_divide(mo, 12); mm = np.mod(mo, 12); t = (yy - Y0) * 12 + mm; ok &= (t >= 0) & (t < T.shape[0]); t = t.clip(0, T.shape[0] - 1); a += (T[t, i, j] - ct[mm, i, j]) / 3
    return np.where(ok, a, np.nan)
def window_trend(y0=1980, y1=2025):
    """change in degrees C between y0 and y1 (linear trend x span) of the 3-month mean temperature ending in month m; array [12, 90, 180]"""
    T, ct = cru(); out = np.full((12, 90, 180), np.nan); yrs = np.arange(y0, y1 + 1); x = yrs - yrs.mean()
    for m in range(12):
        ser = np.stack([np.mean([T[(y - Y0) * 12 + m - k] for k in range(3)], 0) for y in yrs if (y - Y0) * 12 + m - 2 >= 0]); xx = x[-len(ser):] - x[-len(ser):].mean()
        out[m] = (xx[:, None, None] * (ser - ser.mean(0))).sum(0) / (xx ** 2).sum() * (y1 - y0)
    return out
def units():
    g = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob('bird_buckets/u*.parquet'))], ignore_index=True); g['lat'] = g.cy * 2 + 1; g['lon'] = g.cx * 2 + 1; g['yr'] = g.py - 2016.5; g['logn'] = np.log(g.n); g['logeff'] = np.log(g.eff.clip(lower=1))
    t = pd.read_csv('bird_traits.tsv', sep='\t'); w = pd.read_csv('bird_winter.tsv', sep='\t'); g = g.merge(t, on='species', how='left').merge(w[['species', 'winter_share', 'lat_winter', 'lat_summer']], on='species', how='left')
    g['mig'] = np.select([g.migration == 1, g.migration == 2, (g.migration == 3) & (g.winter_share < 0.03), g.migration == 3], ['resident', 'partial', 'long', 'short'], default='unknown'); return g
def fe(z, y, xs, grp, cl):
    gid = pd.factorize(grp)[0]; x = z[[y] + xs] - z[[y] + xs].groupby(gid).transform('mean'); return sm.OLS(x[y], x[xs]).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(cl)[0]})
def est(m, v):
    ci = m.conf_int().loc[v]; return dict(est=round(m.params[v], 3), lo=round(ci[0], 3), hi=round(ci[1], 3))
def region(lat, lon):
    lat = np.asarray(lat, float); lon = np.asarray(lon, float)
    return np.select([(lat >= 15) & (lon >= -170) & (lon < -100), (lat >= 15) & (lon >= -100) & (lon < -50), (lat >= 30) & (lon >= -25) & (lon < 60), (lat >= 15) & (lon >= 60), (lat < 0) & (lon >= 110), (lat < 0) & (lon >= 0) & (lon < 60), (lat < 15) & (lon < -30)],
                     ['W North America', 'E North America', 'Europe', 'Asia', 'Australasia', 'S Africa', 'Latin America'], default='other')
def byid(z):
    """cluster: 6-degree block x season year (units of a region and year share weather and observers)"""
    return (np.floor((z.cy * 2 + 1) / 6).astype(int).astype(str) + '_' + np.floor((z.cx * 2 + 1) / 6).astype(int).astype(str) + '_' + z.py.astype(str))
def est2(z, y, xs, grp, v, sp='species'):
    """estimate with 95% interval from errors clustered by block x year (main) and by species (lo_sp, hi_sp)"""
    a = fe(z, y, xs, grp, byid(z)); b = fe(z, y, xs, grp, z[sp]); ca = a.conf_int().loc[v]; cb = b.conf_int().loc[v]
    return dict(est=round(a.params[v], 3), lo=round(ca[0], 3), hi=round(ca[1], 3), lo_sp=round(cb[0], 3), hi_sp=round(cb[1], 3))
