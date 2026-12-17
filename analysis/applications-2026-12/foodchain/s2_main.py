"""Step 2: timing of butterflies and moths against temperature, and against the flowering of their food plants in the same cell and year."""
import numpy as np, pandas as pd, pyarrow.parquet as pq, netCDF4 as nc, statsmodels.api as sm
d = pd.read_parquet('lep_obs.parquet'); d = d[(d.year >= 2008) & (d.year <= 2025)]
d['cy'] = np.floor(d.lat / 2).astype('int16'); d['cx'] = np.floor(d.lon / 2).astype('int16')
eff = d.groupby(['cy', 'cx', 'year']).size().rename('eff').reset_index(); print(len(d), 'observations; stages', d.stage.value_counts().to_dict(), 'iNaturalist share', round(d.inat.mean(), 2))
d = d[d.stage == 0]; ang = d.doy.values * 2 * np.pi / 365; d['s'] = np.sin(ang); d['c'] = np.cos(ang); K = ['sp', 'cy', 'cx']
m = d.groupby(K).agg(s=('s', 'mean'), c=('c', 'mean'), nn=('s', 'size')).reset_index(); m = m[m.nn >= 50]; m['cen'] = (np.arctan2(m.s, m.c) * 365 / (2 * np.pi)) % 365; m['conc'] = np.hypot(m.s, m.c)
d = d.merge(m[K + ['cen', 'conc']], on=K); diff = d.doy - d.cen; d['rel'] = ((diff + 182) % 365) - 182; d['py'] = d.year + (diff > 182) * 1 - (diff < -182) * 1
g = d.groupby(K + ['py', 'cen', 'conc']).agg(n=('rel', 'size'), q10=('rel', lambda x: np.quantile(x, .1)), med=('rel', 'median')).reset_index(); g = g[g.n >= 10]; g = g[g.groupby(K).py.transform('count') >= 5]
def grid(var):
    ds = nc.Dataset(f'../florawindow/climate/cru_ts4.10.1901.2025.{var}.dat.nc'); a = np.ma.filled(ds[var][(1990 - 1901) * 12:].astype('float32'), np.nan); return np.nanmean(a.reshape(a.shape[0], 90, 4, 180, 4), axis=(2, 4))
T = grid('tmp'); ct = np.nanmean(T[12:372].reshape(30, 12, 90, 180), 0)
def anomaly(cy, cx, py, onset_day):
    i = (cy + 45).clip(0, 89); j = (cx + 90).clip(0, 179); end = np.floor((onset_day % 365) / 30.4375).astype(int).clip(0, 11); a = np.zeros(len(cy)); ok = np.ones(len(cy), bool)
    for k in range(3):
        mo = end - k; yy = py + np.floor_divide(mo, 12); mm = np.mod(mo, 12); t = (yy - 1990) * 12 + mm; ok &= (t >= 0) & (t < T.shape[0]); t = t.clip(0, T.shape[0] - 1); a += (T[t, i, j] - ct[mm, i, j]) / 3
    return np.where(ok, a, np.nan)
g['mon'] = g.cen + g.groupby(K).q10.transform('mean'); g['anomT'] = anomaly(g.cy.values, g.cx.values, g.py.values, g.mon.values); g['lat'] = g.cy * 2 + 1
g = g.merge(eff, left_on=['cy', 'cx', 'py'], right_on=['cy', 'cx', 'year'], how='left').dropna(subset=['anomT', 'eff']); g['logeff'] = np.log(g.eff); g['logn'] = np.log(g.n); g['yr'] = g.py - 2016.5
names = pd.read_csv('lep_species.tsv', sep='\t'); g = g.merge(names, on='sp'); g.to_parquet('lep_groups.parquet', index=False)
def fe(z, y, xs, grp, cl):
    gid = pd.factorize(grp)[0]; x = z[[y] + xs] - z[[y] + xs].groupby(gid).transform('mean'); m = sm.OLS(x[y], x[xs]).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(cl)[0]}); return m
print('\nLepidoptera onset (10th percentile of adult records) against temperature, species x cell fixed effects')
for tag, sub in [('N 30-65', (g.lat >= 30) & (g.lat < 65)), ('N 23-30', (g.lat >= 23) & (g.lat < 30)), ('S 23-60', g.lat <= -23)]:
    for st, ss in [('seasonal species', g.conc >= 0.5), ('all', g.conc >= 0)]:
        z = g[sub & ss]
        if z.sp.nunique() < 30: continue
        for y in ('q10', 'med'):
            m = fe(z, y, ['anomT', 'yr', 'logn', 'logeff'], z.sp.astype(str) + '_' + z.cy.astype(str) + '_' + z.cx.astype(str), z.sp); ci = m.conf_int().loc['anomT']
            print(f'{tag:8s} {st:17s} {y}: {m.params["anomT"]:6.2f} d/C ({ci[0]:.2f}, {ci[1]:.2f}); {z.sp.nunique()} species, {len(z)} units')
# ---- pairs with food plants
pl = pd.read_parquet('../climq/d_groups.parquet'); tx = pd.read_csv('../flowering/data/obs-taxa.tsv', sep='\t').rename(columns={'species_taxon_id': 'sp', 'taxon': 'plant'}); pl = pl.merge(tx, on='sp')
pl['p_on'] = pl.cen + pl.q10; pl['p_mon'] = pl.cen + pl.groupby(['sp', 'cy', 'cx']).q10.transform('mean'); pl = pl.rename(columns={'n': 'p_n', 'logeff': 'p_logeff', 'anomT': 'p_anom'})[['plant', 'cy', 'cx', 'py', 'p_on', 'p_mon', 'p_n', 'p_logeff', 'p_anom', 'conc']].rename(columns={'conc': 'p_conc'})
host = pd.read_csv('edges.tsv.gz', sep='\t', usecols=['cons', 'taxon', 'group']); host = host[host.group == 'lepidoptera'][['cons', 'taxon']].rename(columns={'cons': 'species', 'taxon': 'plant'}).drop_duplicates(); host['edge'] = 'host plant'
fl = pd.read_csv('lep_flower_edges.tsv', sep='\t', names=['species', 'plant']); fl = fl[fl.species != fl.plant]; fl['edge'] = 'flower visit'
ng = host.assign(gen=host.plant.str.split().str[0]).groupby('species').gen.nunique().rename('host_genera')
g['i_on'] = g.cen + g.q10
out = []
for edges in (host, fl):
    p = g.merge(edges, on='species').merge(pl, on=['plant', 'cy', 'cx', 'py']); p['gap'] = ((p.i_on - p.p_on + 182) % 365) - 182; out.append(p)
p = pd.concat(out).merge(ng, on='species', how='left'); p = p[(p.lat >= 30) & (p.lat < 65)]; p['logpn'] = np.log(p.p_n); p['pair'] = p.species + '|' + p.plant + '|' + p.cy.astype(str) + '_' + p.cx.astype(str)
p = p[p.groupby('pair').py.transform('count') >= 5]; p['i_rel'] = p.q10; p['p_rel'] = ((p.p_on - p.p_mon + 182) % 365) - 182; p.to_parquet('pairs.parquet', index=False)
print('\nPairs in the same cell and year, N 30-65: gap = insect onset minus plant flowering onset; temperature of the 3 months before the plant onset')
rows = []
for tag, z in [('host plant', p[p.edge == 'host plant']), ('host plant, insect on one host genus', p[(p.edge == 'host plant') & (p.host_genera == 1)]), ('host plant, insect on 5+ host genera', p[(p.edge == 'host plant') & (p.host_genera >= 5)]),
               ('flower visit', p[p.edge == 'flower visit']), ('host plant, insect flies after plant flowers', p[(p.edge == 'host plant') & (p.groupby('pair').gap.transform('mean') > 0)]),
               ('host plant, insect flies before plant flowers', p[(p.edge == 'host plant') & (p.groupby('pair').gap.transform('mean') <= 0)])]:
    if z.species.nunique() < 20: continue
    r = dict(pairs=tag, units=len(z), insects=z.species.nunique(), plants=z.plant.nunique(), mean_gap=z.gap.mean())
    for y, lab in [('gap', 'gap'), ('i_rel', 'insect'), ('p_rel', 'plant')]:
        m = fe(z, y, ['p_anom', 'yr', 'logn', 'logpn', 'logeff', 'p_logeff'], z.pair, z.species); ci = m.conf_int().loc['p_anom']; r[lab + '_per_C'] = m.params['p_anom']; r[lab + '_lo'] = ci[0]; r[lab + '_hi'] = ci[1]
    rows.append(r)
o = pd.DataFrame(rows); o.to_csv('s2_results.tsv', sep='\t', index=False); pd.set_option('display.width', 250); print(o.round(2).to_string(index=False))
