"""Step 5. Human phenology annotations of iNaturalist observations (GBIF download 10.15468/dl.3a2pzw, field reproductiveCondition) joined to the
scored observations by date and coordinates (4 decimals); kept when the key is unique on both sides. Writes data/annot.parquet."""
import os, numpy as np, pandas as pd, pyarrow.parquet as pq
a = pd.read_csv('gbif/dl/0009585-261214114630708.csv', sep='\t', usecols=['catalognumber', 'species', 'decimallatitude', 'decimallongitude', 'year', 'month', 'day', 'reproductivecondition'], dtype={'reproductivecondition': 'category', 'species': 'category', 'year': 'int16', 'month': 'int8', 'day': 'int8', 'catalognumber': 'int64', 'decimallatitude': 'float32', 'decimallongitude': 'float32'})
cum = np.array([0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]); leap = ((a.year.values % 4) == 0) & (a.month.values > 2); a['doy'] = (cum[a.month.values - 1] + a.day.values + leap).astype('int16')
def key(year, doy, lat, lon): return (year.astype(np.int64) * 400 + doy.astype(np.int64)) * 10**13 + (np.rint(lat.astype(np.float64) * 1e4).astype(np.int64) + 900000) * 3600001 + (np.rint(lon.astype(np.float64) * 1e4).astype(np.int64) + 1800000)
a['key'] = key(a.year.values, a.doy.values, a.decimallatitude.values.astype(np.float32), a.decimallongitude.values.astype(np.float32))
cats = a.reproductivecondition.cat.categories; code = a.reproductivecondition.cat.codes.values
for col, word in [('h_flower', 'flowers'), ('h_bud', 'flower buds'), ('h_fruit', 'fruits or seeds'), ('h_none', 'no flowers or fruits')]: a[col] = np.array([word in c.split('|') for c in cats])[code]
print('annotated', len(a), 'flowers', int(a.h_flower.sum()), 'none', int(a.h_none.sum()), flush=True)
a = a[~a.key.duplicated(keep=False)]; print('unique key', len(a), flush=True); keys = np.sort(a.key.values)
pf = pq.ParquetFile(os.path.expanduser('~/tmp/paper-d/flowering/data/obs.parquet')); out = []
for k in range(pf.metadata.num_row_groups):
    d = pf.read_row_group(k, columns=['sp', 'year', 'doy', 'lat', 'lon', 'flower', 'fruit', 'bud']).to_pandas(); d['key'] = key(d.year.values, d.doy.values, d.lat.values, d.lon.values)
    i = np.searchsorted(keys, d.key.values).clip(0, len(keys) - 1); out.append(d[keys[i] == d.key.values])
d = pd.concat(out, ignore_index=True); d = d[~d.key.duplicated(keep=False)]
m = d.merge(a[['key', 'catalognumber', 'species', 'h_flower', 'h_bud', 'h_fruit', 'h_none']], on='key'); m['species'] = m.species.astype(str); m['cy'] = np.floor(m.lat / 2).astype('int16'); m['cx'] = np.floor(m.lon / 2).astype('int16')
tx = pd.read_csv(os.path.expanduser('~/tmp/paper-d/flowering/data/obs-taxa.tsv'), sep='\t').rename(columns={'species_taxon_id': 'sp'}); m = m.merge(tx, on='sp', how='left')
def genus(x):
    c = x.astype('category'); g = np.array([str(v).split(' ')[0] for v in c.cat.categories] + ['']); return g[c.cat.codes.values]
same = genus(m.taxon) == genus(m.species); print('matched', len(m), 'same genus', round(same.mean(), 3), flush=True)
m = m[same]
m.drop(columns=['key']).to_parquet('data/annot.parquet', index=False); print('kept', len(m), 'flowers', int(m.h_flower.sum()), 'none', int(m.h_none.sum()))
