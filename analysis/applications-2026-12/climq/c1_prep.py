"""Flowering observations (score >= 0.9) with WGSRPD level-3 region and native / introduced status (WCVP)."""
import json, numpy as np, pandas as pd, pyarrow.parquet as pq, shapely
from shapely.geometry import shape
R = 'REPO/'
feats = json.load(open(R + 'config/wgsrpd-level3.geojson'))['features']; codes = [f['properties']['code'] for f in feats]
lon = np.arange(-180, 180, 0.1) + 0.05; lat = np.arange(-90, 90, 0.1) + 0.05; X, Y = np.meshgrid(lon, lat); mask = np.full(X.shape, -1, np.int16)
for k, f in enumerate(feats):
    g = shape(f['geometry']); x0, y0, x1, y1 = g.bounds; j = (lon >= x0) & (lon <= x1); i = (lat >= y0) & (lat <= y1)
    if not i.any() or not j.any(): continue
    sub = shapely.contains_xy(g, X[np.ix_(i, j)], Y[np.ix_(i, j)]); m = mask[np.ix_(i, j)]; m[sub] = k; mask[np.ix_(i, j)] = m
tx = pd.read_csv('../flowering/data/obs-taxa.tsv', sep='\t').rename(columns={'species_taxon_id': 'sp'})
n = pd.read_csv(R + 'local-corpora/wcvp/raw/wcvp_names.csv', sep='|', usecols=['plant_name_id', 'taxon_rank', 'taxon_status', 'taxon_name'], dtype=str); n = n[(n.taxon_rank == 'Species') & (n.taxon_status == 'Accepted')]
w = pd.read_csv(R + 'local-corpora/wcvp/raw/wcvp_distribution.csv', sep='|', usecols=['plant_name_id', 'area_code_l3', 'introduced', 'extinct', 'location_doubtful'], dtype={'plant_name_id': str})
w = w[(w.extinct == 0) & (w.location_doubtful == 0)].merge(n, on='plant_name_id').merge(tx, left_on='taxon_name', right_on='taxon')
ci = {c: k for k, c in enumerate(codes)}; w['rk'] = w.area_code_l3.map(ci); w = w.dropna(subset=['rk'])
both = w.groupby('sp').introduced.nunique(); w = w[w.sp.isin(both[both == 2].index)]          # species with a native and an introduced range
status = dict(zip(zip(w.sp, w.rk.astype(int)), w.introduced)); spset = set(w.sp); print(len(spset), 'species with native and introduced regions')
pf = pq.ParquetFile('../flowering/data/obs.parquet'); out = []
for k in range(pf.metadata.num_row_groups):
    d = pf.read_row_group(k, columns=['sp', 'year', 'doy', 'lat', 'lon', 'flower']).to_pandas(); d = d[d.sp.isin(spset) & (d.year >= 2008) & (d.year <= 2025)]
    d['rk'] = mask[np.clip(((d.lat.values + 90) * 10).astype(int), 0, 1799), np.clip(((d.lon.values + 180) * 10).astype(int), 0, 3599)]
    d['intro'] = [status.get(x, -1) for x in zip(d.sp.values, d.rk.values)]; d = d[d.intro >= 0]
    d['fl'] = d.flower >= 0.9; out.append(d[['sp', 'year', 'doy', 'lat', 'lon', 'rk', 'intro', 'fl']])
d = pd.concat(out, ignore_index=True); d.to_parquet('obs_intro.parquet', index=False)
print(len(d), 'observations;', d.groupby('intro').size().to_dict(), 'flowering', d[d.fl].groupby('intro').size().to_dict())
