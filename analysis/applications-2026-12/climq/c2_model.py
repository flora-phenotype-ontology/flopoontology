"""Q5: flowering calendar in the introduced against the native range of the same species, at the same climate."""
import numpy as np, pandas as pd, statsmodels.api as sm, netCDF4 as nc
d = pd.read_parquet('obs_intro.parquet'); d['doy'] = np.where(d.lat < 0, (d.doy + 182) % 365, d.doy)            # southern hemisphere shifted by half a year
ang = d.doy.values * 2 * np.pi / 365; d['s'] = np.sin(ang); d['c'] = np.cos(ang)
m = d[d.fl & (d.intro == 0)].groupby('sp')[['s', 'c']].mean(); cen = (np.arctan2(m.s, m.c) * 365 / (2 * np.pi)) % 365
d = d[d.sp.isin(cen.index)]; d['rel'] = ((d.doy.values - cen.reindex(d.sp).values + 182) % 365) - 182            # days from the species' native mean flowering day
d['cy'] = np.floor(d.lat / 2).astype(int); d['cx'] = np.floor(d.lon / 2).astype(int); K = ['sp', 'intro', 'cy', 'cx']
q = lambda p: (lambda x: np.quantile(x, p))
f = d[d.fl].groupby(K).agg(n=('rel', 'size'), med=('rel', 'median'), q10=('rel', q(.1)), q90=('rel', q(.9)), lat=('lat', 'mean'), lon=('lon', 'mean')).reset_index()
a = d.groupby(K).agg(n_all=('rel', 'size'), med_all=('rel', 'median'), a10=('rel', q(.1)), a90=('rel', q(.9))).reset_index()
g = f.merge(a, on=K); g = g[g.n >= 15]; g['dur'] = g.q90 - g.q10; g['dur_all'] = g.a90 - g.a10; g['share_fl'] = g.n / g.n_all
ds = nc.Dataset('../florawindow/climate/cru_ts4.10.1901.2025.tmp.dat.nc'); T = np.ma.filled(ds['tmp'][(1991 - 1901) * 12:(2021 - 1901) * 12].astype('float32'), np.nan).reshape(-1, 12, 360, 720).mean(0)
i = np.clip(((g.lat.values + 89.75) / 0.5).round().astype(int), 0, 359); j = np.clip(((g.lon.values + 179.75) / 0.5).round().astype(int), 0, 719)
g['mat'] = T.mean(0)[i, j]; g['seas'] = (T.max(0) - T.min(0))[i, j]; g['abslat'] = g.lat.abs(); g['logn'] = np.log10(g.n); g = g.dropna(subset=['mat'])
both = g.groupby('sp').intro.nunique(); g = g[g.sp.isin(both[both == 2].index)]
print(len(g), 'species x cell units;', g.sp.nunique(), 'species;', g.groupby('intro').size().to_dict())
g.to_csv('c2_units.tsv.gz', sep='\t', index=False); rows = []
def fit(y, ctl, tag, sub=None):
    z = (g if sub is None else g[sub]).copy(); z = z[z.groupby('sp').intro.transform('nunique') == 2]; cols = [y, 'intro'] + ctl
    z[cols] = z[cols].astype(float) - z.groupby('sp')[cols].transform('mean'); m = sm.OLS(z[y], z[['intro'] + ctl]).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(g.loc[z.index, 'sp'])[0]})
    ci = m.conf_int().loc['intro']; rows.append(dict(outcome=y, model=tag, units=len(z), species=g.loc[z.index, 'sp'].nunique(), introduced_minus_native=m.params['intro'], lo=ci[0], hi=ci[1], p=m.pvalues['intro']))
C = ['mat', 'seas', 'abslat', 'logn']
for y in ['med', 'q10', 'q90', 'dur']:
    fit(y, [], 'species fixed effect only'); fit(y, C, '+ climate, latitude, n'); fit(y, C + (['dur_all'] if y == 'dur' else ['med_all']), '+ timing of all observations (effort)')
    fit(y, C + (['dur_all'] if y == 'dur' else ['med_all']), 'same, 50+ flowering observations', g.n >= 50)
fit('med_all', C, 'control: all observations'); fit('dur_all', C, 'control: all observations'); fit('share_fl', C, 'share of observations in flower')
o = pd.DataFrame(rows); o.to_csv('c2_results.tsv', sep='\t', index=False); pd.set_option('display.width', 200); print(o.round(3).to_string(index=False))
