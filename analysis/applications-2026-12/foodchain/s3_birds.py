"""Step 3: timing of birds (and bats) that eat fruit or visit flowers against temperature and against the fruiting and flowering of their food plants.
Usage: s3_birds.py birds|bats"""
import sys, os, zipfile, numpy as np, pandas as pd, netCDF4 as nc, statsmodels.api as sm
WHO = sys.argv[1]; K = ['species', 'cy', 'cx']
if WHO == 'birds' and os.path.exists('bird_buckets/done'):
    d = None; z = zipfile.ZipFile('gbif/birdeff.zip'); eff = pd.read_csv(z.open(z.namelist()[0]), sep='\t').rename(columns={'n': 'eff'})
elif WHO == 'birds':
    z = zipfile.ZipFile('gbif/birds.zip'); parts = []
    for c in pd.read_csv(z.open(z.namelist()[0]), sep='\t', quoting=3, chunksize=10_000_000, dtype={'species': 'category', 'cy': 'float32', 'cx': 'float32', 'year': 'float32', 'month': 'float32', 'day': 'float32', 'n': 'float32'}):
        c = c.dropna(); parts.append(c.astype({'cy': 'int16', 'cx': 'int16', 'year': 'int16', 'month': 'int8', 'day': 'int8', 'n': 'int32'}).assign(species=c.species.astype(str).astype('category')))
    d = pd.concat(parts, ignore_index=True); del parts; d['species'] = d.species.astype('string[pyarrow]')
    z = zipfile.ZipFile('gbif/birdeff.zip'); eff = pd.read_csv(z.open(z.namelist()[0]), sep='\t').rename(columns={'n': 'eff'})
else:
    z = zipfile.ZipFile('gbif/bats.zip'); d = pd.read_csv(z.open(z.namelist()[0]), sep='\t', quoting=3, dtype={'species': str, 'family': str, 'basisofrecord': str})
    d['cy'] = np.floor(d.decimallatitude / 2); d['cx'] = np.floor(d.decimallongitude / 2); d['n'] = 1; d = d.groupby(K + ['year', 'month', 'day'], as_index=False).n.sum()
    eff = d.groupby(['cy', 'cx', 'year'], as_index=False).n.sum().rename(columns={'n': 'eff'})
if d is not None:
  d = d.dropna(subset=K + ['year', 'month', 'day', 'n'])
  cum = np.array([0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]); mo = d.month.to_numpy().astype(int); dy = d.day.to_numpy().astype(int); ok = (mo >= 1) & (mo <= 12) & (dy >= 1) & (dy <= 31)
  d = d[ok]; mo = mo[ok]; dy = dy[ok]; leap = ((d.year.to_numpy() % 4) == 0) & (mo > 2); d['doy'] = (cum[mo - 1] + dy + leap).astype('int16')
  print(WHO, len(d), 'rows', int(d.n.sum()), 'observations', d.species.nunique(), 'species')
eff[['cy', 'cx', 'year']] = eff[['cy', 'cx', 'year']].astype(int)
def units(d):
    ang = d.doy.values * 2 * np.pi / 365; d['ws'] = np.sin(ang) * d.n; d['wc'] = np.cos(ang) * d.n
    m = d.groupby(K).agg(s=('ws', 'sum'), c=('wc', 'sum'), nn=('n', 'sum')).reset_index(); m = m[m.nn >= 50]; m['cen'] = (np.arctan2(m.s, m.c) * 365 / (2 * np.pi)) % 365; m['conc'] = np.hypot(m.s, m.c) / m.nn
    d = d.merge(m[K + ['cen', 'conc']], on=K); diff = d.doy - d.cen; d['rel'] = ((diff + 182) % 365) - 182; d['py'] = d.year + (diff > 182) * 1 - (diff < -182) * 1
    d = d.groupby(K + ['py', 'cen', 'conc', 'rel'], as_index=False).n.sum().sort_values(K + ['py', 'rel']); gk = [d[c].values for c in K + ['py']]
    d['tot'] = d.groupby(K + ['py']).n.transform('sum'); d['cum'] = d.groupby(K + ['py']).n.cumsum() / d.tot
    g = d[d.cum >= 0.1].groupby(K + ['py', 'cen', 'conc', 'tot'], as_index=False).rel.first().rename(columns={'rel': 'q10', 'tot': 'n'}); med = d[d.cum >= 0.5].groupby(K + ['py'], as_index=False).rel.first().rename(columns={'rel': 'med'}); g = g.merge(med, on=K + ['py'])
    g = g[g.n >= 10]; g = g[g.groupby(K).py.transform('count') >= 5]
    return g
if WHO == 'birds':
    import os, pyarrow as pa, pyarrow.parquet as pq
    os.makedirs('bird_buckets', exist_ok=True)
    if len(sys.argv) > 2:
        units(pd.read_parquet(f'bird_buckets/{sys.argv[2]}.parquet')).to_parquet(f'bird_buckets/g{sys.argv[2]}.parquet', index=False); sys.exit(0)
    g = pd.concat([pd.read_parquet(f'bird_buckets/g{b}.parquet') for b in range(16)], ignore_index=True)
else:
    g = units(d)

def grid(var):
    ds = nc.Dataset(f'../florawindow/climate/cru_ts4.10.1901.2025.{var}.dat.nc'); a = np.ma.filled(ds[var][(1990 - 1901) * 12:].astype('float32'), np.nan); return np.nanmean(a.reshape(a.shape[0], 90, 4, 180, 4), axis=(2, 4))
T = grid('tmp'); ct = np.nanmean(T[12:372].reshape(30, 12, 90, 180), 0)
def anomaly(cy, cx, py, onset_day):
    i = (cy + 45).clip(0, 89); j = (cx + 90).clip(0, 179); end = np.floor((onset_day % 365) / 30.4375).astype(int).clip(0, 11); a = np.zeros(len(cy)); ok = np.ones(len(cy), bool)
    for k in range(3):
        mo = end - k; yy = py + np.floor_divide(mo, 12); mm = np.mod(mo, 12); t = (yy - 1990) * 12 + mm; ok &= (t >= 0) & (t < T.shape[0]); t = t.clip(0, T.shape[0] - 1); a += (T[t, i, j] - ct[mm, i, j]) / 3
    return np.where(ok, a, np.nan)
g['mon'] = g.cen + g.groupby(K).q10.transform('mean'); g['anomT'] = anomaly(g.cy.values, g.cx.values, g.py.values, g.mon.values); g['lat'] = g.cy * 2 + 1
g = g.merge(eff, left_on=['cy', 'cx', 'py'], right_on=['cy', 'cx', 'year'], how='left').dropna(subset=['anomT', 'eff']); g['logeff'] = np.log(g.eff); g['logn'] = np.log(g.n); g['yr'] = g.py - 2016.5; g.to_parquet(f'{WHO}_groups.parquet', index=False)
def fe(z, y, xs, grp, cl):
    gid = pd.factorize(grp)[0]; x = z[[y] + xs] - z[[y] + xs].groupby(gid).transform('mean'); return sm.OLS(x[y], x[xs]).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(cl)[0]})
print('\nonset (10th percentile of records in the centred season) against temperature of the 3 preceding months')
for tag, sub in [('N 30-65', (g.lat >= 30) & (g.lat < 65)), ('N 23-30', (g.lat >= 23) & (g.lat < 30)), ('S 23-60', g.lat <= -23)]:
    for st, ss in [('seasonal (conc >= 0.5)', g.conc >= 0.5), ('weakly seasonal (0.2-0.5)', (g.conc >= 0.2) & (g.conc < 0.5)), ('all', g.conc >= 0)]:
        zz = g[sub & ss]
        if zz.species.nunique() < 15: print(f'{tag:8s} {st:26s} {zz.species.nunique()} species: too few'); continue
        for y in ('q10', 'med'):
            mm = fe(zz, y, ['anomT', 'yr', 'logn', 'logeff'], zz.species + '_' + zz.cy.astype(str) + '_' + zz.cx.astype(str), zz.species); ci = mm.conf_int().loc['anomT']
            print(f'{tag:8s} {st:26s} {y}: {mm.params["anomT"]:6.2f} d/C ({ci[0]:.2f}, {ci[1]:.2f}); {zz.species.nunique()} species, {len(zz)} units')
# ---- pairs with food plants: fruiting (feeding records) and flowering (flower visits)
tx = pd.read_csv('../flowering/data/obs-taxa.tsv', sep='\t').rename(columns={'species_taxon_id': 'sp', 'taxon': 'plant'})
def plants(path):
    p = pd.read_parquet(path).merge(tx, on='sp'); p['p_on'] = p.cen + p.q10; p['p_rel'] = p.q10 - p.groupby(['sp', 'cy', 'cx']).q10.transform('mean')
    cols = ['plant', 'cy', 'cx', 'py', 'p_on', 'p_rel', 'n', 'logeff', 'anomT'] + (['fleshy'] if 'fleshy' in p else []); return p[cols].rename(columns={'n': 'p_n', 'logeff': 'p_logeff', 'anomT': 'p_anom'})
e = pd.read_csv('edges.tsv.gz', sep='\t', usecols=['cons', 'taxon', 'part', 'group', 'cord'], dtype=str); e = e[(e.group == 'bird') if WHO == 'birds' else (e.cord == 'Chiroptera')]
fruit = e[e.part.fillna('').str.contains('fruit|fruto|seed', case=False)][['cons', 'taxon']].drop_duplicates().rename(columns={'cons': 'species', 'taxon': 'plant'}); anyfood = e[['cons', 'taxon']].drop_duplicates().rename(columns={'cons': 'species', 'taxon': 'plant'})
vis = pd.read_csv('vert_flower_edges.tsv', sep='\t', names=['species', 'plant']).drop_duplicates()
g['i_on'] = g.cen + g.q10; g['i_rel'] = g.q10 - g.groupby(K).q10.transform('mean'); rows = []
def pairs(edges, pl, tag, lat=(30, 65)):
    q = pl[(pl.cy * 2 + 1 >= lat[0]) & (pl.cy * 2 + 1 < lat[1])].merge(edges, on='plant'); p = q.merge(g[(g.lat >= lat[0]) & (g.lat < lat[1])], on=['species', 'cy', 'cx', 'py']); del q
    if not len(p): print(tag, 'no pairs'); return
    p['gap'] = ((p.i_on - p.p_on + 182) % 365) - 182; p['logpn'] = np.log(p.p_n); p['pair'] = p.species + '|' + p.plant + '|' + p.cy.astype(str) + '_' + p.cx.astype(str); p = p[p.groupby('pair').py.transform('count') >= 5]; p['mgap'] = p.groupby('pair').gap.transform('mean')
    for sub, zz in [('all pairs', p), ('seasonal birds (conc >= 0.5)', p[p.conc >= 0.5]), ('onsets within 60 days', p[p.mgap.abs() <= 60]), ('seasonal, within 60 days', p[(p.conc >= 0.5) & (p.mgap.abs() <= 60)])]:
        if zz.species.nunique() < 10: rows.append(dict(pairs=tag, subset=sub, units=len(zz), animals=zz.species.nunique())); continue
        r = dict(pairs=tag, subset=sub, units=len(zz), animals=zz.species.nunique(), plants=zz.plant.nunique(), mean_gap=zz.gap.mean())
        for y, lab in [('gap', 'gap'), ('i_rel', 'animal'), ('p_rel', 'plant')]:
            mm = fe(zz, y, ['p_anom', 'yr', 'logn', 'logpn', 'logeff', 'p_logeff'], zz.pair, zz.species); ci = mm.conf_int().loc['p_anom']; r[lab] = f'{mm.params["p_anom"]:.2f} ({ci[0]:.2f},{ci[1]:.2f})'
        rows.append(r)
fr = plants('fruit_groups.parquet'); fw = plants('../climq/d_groups.parquet')
pairs(fruit, fr, 'eats fruit or seed x fruiting onset'); pairs(fruit, fr[fr.fleshy == 1], 'eats fruit x fruiting onset, fleshy fruit'); pairs(anyfood, fr, 'any feeding record x fruiting onset'); pairs(vis, fw, 'flower visit x flowering onset'); pairs(vis, fw, 'flower visit x flowering onset, N 23-65', (23, 65)); pairs(fruit, fr, 'eats fruit x fruiting onset, S 23-60', (-60, -22))
o = pd.DataFrame(rows); o.to_csv(f's3_{WHO}_results.tsv', sep='\t', index=False); pd.set_option('display.width', 280); pd.set_option('display.max_colwidth', 60); print('\npairs in the same cell and year; days per degree of the 3 months before the plant onset'); print(o.to_string(index=False))
