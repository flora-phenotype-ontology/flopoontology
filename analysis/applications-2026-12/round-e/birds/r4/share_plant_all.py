"""Flowering onset of the plants that birds visit, in every northern cell where the plant has units: 10th percentile of the
flowering photographs against the share-based onset (as r4/share_plant.py), each regressed on the preseason temperature within
species and cell, errors clustered by 6-degree block and year. Writes r4/r_share_plant_all.tsv."""
import sys, os, numpy as np, pandas as pd, pyarrow.parquet as pq
os.chdir('/mnt/data1/leechuck/paper-e/birds'); sys.path.insert(0, '.')
from lib import *
P = pd.read_parquet('pairs_units.parquet'); P = P[P.step >= 0.8]
tx = pd.read_csv(PD + 'flowering/data/obs-taxa.tsv', sep='\t').rename(columns={'species_taxon_id': 'sp', 'taxon': 'plant'})
plants = tx[tx.plant.isin(P.plant.unique())]
fw = pd.read_parquet(PD + 'climq/d_groups.parquet').merge(plants, on='sp'); fw = fw[(fw.cy * 2 + 1 >= 30) & (fw.cy * 2 + 1 < 65)]
cen = fw[['sp', 'cy', 'cx', 'cen']].drop_duplicates(); spset = set(cen.sp)
pf = pq.ParquetFile(PD + 'flowering/data/obs.parquet'); parts = []
for k in range(pf.metadata.num_row_groups):
    d = pf.read_row_group(k, columns=['sp', 'year', 'doy', 'lat', 'lon', 'flower']).to_pandas(); d = d[(d.year >= 2008) & (d.year <= 2025) & d.sp.isin(spset)]
    d['cy'] = np.floor(d.lat / 2).astype('int16'); d['cx'] = np.floor(d.lon / 2).astype('int16'); parts.append(d[['sp', 'year', 'doy', 'cy', 'cx', 'flower']])
d = pd.concat(parts, ignore_index=True).merge(cen, on=['sp', 'cy', 'cx'])
diff = d.doy - d.cen; d['rel'] = ((diff + 182) % 365) - 182; d['py'] = d.year + (diff > 182) * 1 - (diff < -182) * 1
d['bin'] = np.floor((d.rel + 182) / 14).astype(int).clip(0, 25); d['fl'] = (d.flower >= 0.5).astype(int)
b = d.groupby(['sp', 'cy', 'cx', 'py', 'bin']).agg(tot=('fl', 'size'), nf=('fl', 'sum')).reset_index(); rows = []
for key, z in b.groupby(['sp', 'cy', 'cx', 'py']):
    z = z[z.tot >= 3].sort_values('bin')
    if z.tot.sum() < 30 or z.nf.sum() < 5 or len(z) < 2: continue
    s = (z.nf / z.tot).values; c = z.bin.values * 14 - 182 + 7.0
    if s[0] >= 0.5: continue
    j = np.flatnonzero((s[1:] >= 0.5) & (s[:-1] < 0.5))
    if len(j): rows.append((*key, c[j[0]] + (0.5 - s[j[0]]) / (s[j[0] + 1] - s[j[0]]) * (c[j[0] + 1] - c[j[0]])))
S = pd.DataFrame(rows, columns=['sp', 'cy', 'cx', 'py', 'share']); z = fw.merge(S, on=['sp', 'cy', 'cx', 'py'])
z['unit'] = z.sp.astype(str) + '_' + z.cy.astype(str) + '_' + z.cx.astype(str); z['lat'] = z.cy * 2 + 1; z['lon'] = z.cx * 2 + 1
out = []
def one(tag, zz, y):
    zz = zz[zz.groupby('unit').py.transform('count') >= 5].copy(); zz['by'] = byid(zz)
    e = est(fe(zz, y, ['anomT', 'yr', 'logn', 'logeff'], zz.unit, zz['by']), 'anomT'); out.append(dict(set=tag, onset=y, **e, species=zz.sp.nunique(), units=len(zz)))
fa = fw.copy(); fa['unit'] = fa.sp.astype(str) + '_' + fa.cy.astype(str) + '_' + fa.cx.astype(str); fa['lat'] = fa.cy * 2 + 1; fa['lon'] = fa.cx * 2 + 1
one('all units of visited plants', fa, 'q10'); one('units with a share onset', z, 'q10'); one('units with a share onset', z, 'share')
r = pd.DataFrame(out); r.to_csv('r4/r_share_plant_all.tsv', sep='\t', index=False); print(r.round(2).to_string())
