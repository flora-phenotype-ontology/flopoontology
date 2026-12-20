"""Step 1. Observation-level table for the species x 2-degree cells that have enough data.
Input: ~/tmp/paper-d/flowering/data/obs.parquet (64.4 M deduplicated observations, scores of the phenology head).
Keeps 2008-2025, |latitude| >= 23, species x cell pairs with >= 200 observations of which >= 100 score flower >= 0.5.
Output: data/obs_pairs.parquet (pair, year, doy, flower/bud/fruit as 0-100), data/pairs.parquet (pair, sp, cy, cx, n, nfl)."""
import os, numpy as np, pandas as pd, pyarrow.parquet as pq
SRC = os.path.expanduser('~/tmp/paper-d/flowering/data/obs.parquet')
pf = pq.ParquetFile(SRC); tot = []
def rg(k, cols):
    d = pf.read_row_group(k, columns=cols).to_pandas(); d = d[(d.year >= 2008) & (d.year <= 2025) & (d.lat.abs() >= 23)]
    d['cy'] = np.floor(d.lat / 2).astype('int16'); d['cx'] = np.floor(d.lon / 2).astype('int16'); return d
for k in range(pf.metadata.num_row_groups):
    d = rg(k, ['sp', 'year', 'lat', 'lon', 'flower']); d['fl'] = d.flower >= 0.5
    tot.append(d.groupby(['sp', 'cy', 'cx']).agg(n=('fl', 'size'), nfl=('fl', 'sum')).reset_index())
t = pd.concat(tot).groupby(['sp', 'cy', 'cx'])[['n', 'nfl']].sum().reset_index()
print('observations 2008-2025 outside tropics', t.n.sum(), 'species', t.sp.nunique(), 'pairs', len(t), flush=True)
p = t[(t.n >= 200) & (t.nfl >= 100)].reset_index(drop=True); p['pair'] = np.arange(len(p), dtype='int32'); p.to_parquet('data/pairs.parquet', index=False)
print('kept pairs', len(p), 'species', p.sp.nunique(), 'observations', p.n.sum(), flush=True)
out = []
for k in range(pf.metadata.num_row_groups):
    d = rg(k, ['sp', 'year', 'doy', 'lat', 'lon', 'flower', 'fruit', 'bud']).merge(p[['sp', 'cy', 'cx', 'pair']], on=['sp', 'cy', 'cx'])
    out.append(pd.DataFrame({'pair': d.pair.values, 'year': d.year.values.astype('int16'), 'doy': d.doy.values.astype('int16'), 'lat': d.lat.values.astype('float32'), 'lon': d.lon.values.astype('float32'),
        'flower': np.rint(d.flower.values * 100).astype('uint8'), 'fruit': np.rint(d.fruit.values * 100).astype('uint8'), 'bud': np.rint(d.bud.values * 100).astype('uint8')}))
o = pd.concat(out, ignore_index=True).sort_values(['pair', 'year', 'doy']); o.to_parquet('data/obs_pairs.parquet', index=False, row_group_size=2_000_000); print('rows', len(o))
