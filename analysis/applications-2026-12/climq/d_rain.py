"""Q4: flowering onset against temperature and rainfall of the preceding 3 months, by latitude band; season centred per species x cell."""
import numpy as np, pandas as pd, pyarrow.parquet as pq, netCDF4 as nc, statsmodels.api as sm, json
pf = pq.ParquetFile('../flowering/data/obs.parquet'); fl = []; eff = []
for k in range(pf.metadata.num_row_groups):
    d = pf.read_row_group(k, columns=['sp', 'year', 'doy', 'lat', 'lon', 'flower']).to_pandas(); d = d[(d.year >= 2008) & (d.year <= 2025)]
    d['cy'] = np.floor(d.lat / 2).astype('int16'); d['cx'] = np.floor(d.lon / 2).astype('int16')
    eff.append(d.groupby(['cy', 'cx', 'year']).size().rename('eff').reset_index()); fl.append(d.loc[d.flower >= 0.5, ['sp', 'year', 'doy', 'cy', 'cx']])
eff = pd.concat(eff).groupby(['cy', 'cx', 'year']).eff.sum().reset_index(); d = pd.concat(fl, ignore_index=True); del fl
ang = d.doy.values * 2 * np.pi / 365; d['s'] = np.sin(ang); d['c'] = np.cos(ang); K = ['sp', 'cy', 'cx']
m = d.groupby(K).agg(s=('s', 'mean'), c=('c', 'mean'), nn=('s', 'size')).reset_index(); m = m[m.nn >= 50]
m['cen'] = (np.arctan2(m.s, m.c) * 365 / (2 * np.pi)) % 365; m['conc'] = np.hypot(m.s, m.c)                      # concentration: 1 = one sharp season, 0 = all year
d = d.merge(m[K + ['cen', 'conc']], on=K); diff = d.doy - d.cen
d['rel'] = ((diff + 182) % 365) - 182; d['py'] = d.year + (diff > 182) * 1 - (diff < -182) * 1                    # season year
g = d.groupby(K + ['py', 'cen', 'conc']).agg(n=('rel', 'size'), q10=('rel', lambda x: np.quantile(x, .1)), med=('rel', 'median')).reset_index(); g = g[g.n >= 10]
g = g[g.groupby(K).py.transform('count') >= 5]
def grid(var):
    ds = nc.Dataset(f'../florawindow/climate/cru_ts4.10.1901.2025.{var}.dat.nc'); a = np.ma.filled(ds[var][(1990 - 1901) * 12:].astype('float32'), np.nan)
    return np.nanmean(a.reshape(a.shape[0], 90, 4, 180, 4), axis=(2, 4))                                                       # months since Jan 1990, 2-degree cells
T, P = grid('tmp'), grid('pre'); ct = np.nanmean(T[12:372].reshape(30, 12, 90, 180), 0); cp = np.nanmean(P[12:372].reshape(30, 12, 90, 180), 0)
i = (g.cy.values + 45).clip(0, 89); j = (g.cx.values + 90).clip(0, 179)
onset_day = (g.cen + g.groupby(K).q10.transform('mean')) % 365; end = np.floor(onset_day / 30.4375).astype(int).clip(0, 11)
at = np.zeros(len(g)); pw = np.zeros(len(g)); pc = np.zeros(len(g)); ok = np.ones(len(g), bool)
for k in range(3):
    mo = end - k; yy = g.py.values + np.floor_divide(mo, 12); mm = np.mod(mo, 12); t = (yy - 1990) * 12 + mm; good = (t >= 0) & (t < T.shape[0]); ok &= good; t = t.clip(0, T.shape[0] - 1)
    at += (T[t, i, j] - ct[mm, i, j]) / 3; pw += P[t, i, j]; pc += cp[mm, i, j]
g['anomT'] = at; g['anomP'] = np.log((pw + 5) / (pc + 5)); g['annP'] = cp.sum(0)[i, j]; g['lat'] = g.cy * 2 + 1
g = g[ok].merge(eff, left_on=['cy', 'cx', 'py'], right_on=['cy', 'cx', 'year'], how='left').dropna(subset=['anomT', 'anomP', 'eff'])
g['logeff'] = np.log(g.eff); g['logn'] = np.log(g.n); g['yr'] = g.py - 2016.5; g.to_parquet('d_groups.parquet', index=False)
def fit(z, tag):
    if z.sp.nunique() < 30: return
    gid = pd.factorize(z.sp.astype(str) + '_' + z.cy.astype(str) + '_' + z.cx.astype(str))[0]; cols = ['q10', 'anomT', 'anomP', 'yr', 'logn', 'logeff']
    x = z[cols] - z[cols].groupby(gid).transform('mean'); mdl = sm.OLS(x.q10, x[cols[1:]]).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(z.sp)[0]}); ci = mdl.conf_int()
    return dict(subset=tag, units=len(z), species=z.sp.nunique(), cells=len(z[['cy', 'cx']].drop_duplicates()), per_C=mdl.params['anomT'], T_lo=ci.loc['anomT', 0], T_hi=ci.loc['anomT', 1],
                per_doubling_rain=mdl.params['anomP'] * np.log(2), P_lo=ci.loc['anomP', 0] * np.log(2), P_hi=ci.loc['anomP', 1] * np.log(2), sdT=x.anomT.std(), sdP=x.anomP.std())
S = g.conc >= 0.5; rows = []
for tag, sub in [('N 30-65', (g.lat >= 30) & (g.lat < 65)), ('N 23-30', (g.lat >= 23) & (g.lat < 30)), ('tropics', g.lat.abs() < 23), ('tropics, under 1,000 mm', (g.lat.abs() < 23) & (g.annP < 1000)), ('tropics, 1,000 mm or more', (g.lat.abs() < 23) & (g.annP >= 1000)),
                 ('S 23-60', (g.lat <= -23)), ('S 23-60, under 800 mm', (g.lat <= -23) & (g.annP < 800)), ('S 23-60, 800 mm or more', (g.lat <= -23) & (g.annP >= 800)), ('N 30-65, under 500 mm', (g.lat >= 30) & (g.lat < 65) & (g.annP < 500))]:
    for st, ss in [('', S), (' (all species)', S | True)]:
        r = fit(g[sub & ss], tag + st)
        if r: rows.append(r)
o = pd.DataFrame(rows); o.to_csv('d_results.tsv', sep='\t', index=False); pd.set_option('display.width', 220); print(o.round(2).to_string(index=False))
