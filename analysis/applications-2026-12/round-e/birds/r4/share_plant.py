"""Bird pairs with a share-based flowering onset on the plant side: the first 14-day bin in which at least half of the
photographs of the plant species in the cell and season year show flowers (bins with at least 3 photographs; onset between bin
centres by linear interpolation), relative to the seasonal centre of the species and cell, as p_q10. Same model as b5_pairs.run.
Also: the main rows again with the three Selasphorus species that AVONET codes as sedentary counted as migrants that winter
south of 22 N (their winter ranges lie in Mexico). Writes r_share_plant.tsv and r_selasphorus.tsv."""
import sys, os, numpy as np, pandas as pd, pyarrow.parquet as pq
os.chdir('/mnt/data1/leechuck/paper-e/birds'); sys.path.insert(0, '.')
from lib import *
P = pd.read_parquet('pairs_units.parquet')
tx = pd.read_csv(PD + 'flowering/data/obs-taxa.tsv', sep='\t').rename(columns={'species_taxon_id': 'sp', 'taxon': 'plant'})
need = P[['plant', 'cy', 'cx']].drop_duplicates().merge(tx[['sp', 'plant']], on='plant')
cen = P.drop_duplicates(['plant', 'cy', 'cx'])[['plant', 'cy', 'cx', 'p_on', 'p_q10', 'py']]
fw = pd.read_parquet(PD + 'climq/d_groups.parquet')[['sp', 'cy', 'cx', 'cen']].drop_duplicates()
need = need.merge(fw, on=['sp', 'cy', 'cx']); keyset = set(zip(need.sp, need.cy, need.cx))
pf = pq.ParquetFile(PD + 'flowering/data/obs.parquet'); parts = []
spset = set(need.sp)
for k in range(pf.metadata.num_row_groups):
    d = pf.read_row_group(k, columns=['sp', 'year', 'doy', 'lat', 'lon', 'flower']).to_pandas(); d = d[(d.year >= 2008) & (d.year <= 2025) & d.sp.isin(spset)]
    d['cy'] = np.floor(d.lat / 2).astype('int16'); d['cx'] = np.floor(d.lon / 2).astype('int16'); parts.append(d[['sp', 'year', 'doy', 'cy', 'cx', 'flower']])
d = pd.concat(parts, ignore_index=True).merge(need[['sp', 'cy', 'cx', 'cen', 'plant']], on=['sp', 'cy', 'cx'])
diff = d.doy - d.cen; d['rel'] = ((diff + 182) % 365) - 182; d['py'] = d.year + (diff > 182) * 1 - (diff < -182) * 1
d['bin'] = np.floor((d.rel + 182) / 14).astype(int).clip(0, 25); d['fl'] = (d.flower >= 0.5).astype(int)
b = d.groupby(['plant', 'cy', 'cx', 'py', 'bin']).agg(tot=('fl', 'size'), nf=('fl', 'sum')).reset_index()
rows = []
for (pl, cy, cx, py), z in b.groupby(['plant', 'cy', 'cx', 'py']):
    z = z[z.tot >= 3].sort_values('bin')
    if z.tot.sum() < 30 or z.nf.sum() < 5 or len(z) < 2: continue
    s = (z.nf / z.tot).values; c = z.bin.values * 14 - 182 + 7.0
    if s[0] >= 0.5: continue
    j = np.flatnonzero((s[1:] >= 0.5) & (s[:-1] < 0.5))
    if not len(j): continue
    j = j[0]; rows.append((pl, cy, cx, py, c[j] + (0.5 - s[j]) / (s[j + 1] - s[j]) * (c[j + 1] - c[j]), int(z.tot.sum())))
S = pd.DataFrame(rows, columns=['plant', 'cy', 'cx', 'py', 'p_share', 'p_tot']); print('share onsets', len(S), S.plant.nunique(), 'plants', flush=True)
XS = ['p_anom', 'yr', 'logn', 'logpn', 'logeff', 'p_logeff']
def run(p, m, plant='p_q10'):
    z = p[p[m].notna() & p[plant].notna()].copy(); z = z[z.groupby('pair').py.transform('count') >= 5]
    r = dict(birds=z.species.nunique(), plants=z.plant.nunique(), pairs=z.pair.nunique(), units=len(z))
    if z.species.nunique() < 4 or len(z) < 200: return r
    z['by'] = byid(z); z['int'] = z[m] - z[plant]
    for y, lab in [('int', 'interval'), (m, 'bird'), (plant, 'plant')]:
        e = est(fe(z, y, XS, z.pair, z['by']), 'p_anom'); r[lab] = e['est']; r[lab + '_lo'] = e['lo']; r[lab + '_hi'] = e['hi']
    return r
Q = P.merge(S, on=['plant', 'cy', 'cx', 'py'], how='left'); main = Q[Q.step >= 0.8]
out = []
for m in ['a50', 'alog', 'sq10']:
    sub = main[main.p_share.notna()]
    out.append(dict(measure=m, plant_onset='10th percentile, all units', **run(main, m)))
    out.append(dict(measure=m, plant_onset='10th percentile, units with a share onset', **run(sub, m)))
    out.append(dict(measure=m, plant_onset='share of flowering photographs', **run(sub, m, 'p_share')))
r = pd.DataFrame(out); r.to_csv('r4/r_share_plant.tsv', sep='\t', index=False); pd.set_option('display.width', 250); print(r.round(2).to_string())
# Selasphorus counted as migrants wintering south of 22 N
sel = ['Selasphorus rufus', 'Selasphorus platycercus', 'Selasphorus sasin', 'Selasphorus calliope']
print(P[P.family == 'Trochilidae'].groupby(['species', 'mig', 'migration']).agg(units=('py', 'size'), lw=('lat_winter', 'first')).to_string())
