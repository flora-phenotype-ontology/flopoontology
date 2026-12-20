"""Status, groups and positions, built without looking at flowering dates.
Per species x 2-degree cell: photographs by WCVP status of the botanical country (native / introduced / not listed), by period.
Per cell: all plant photographs by period. Per species: WCVP id, family, genus, GloNAF 2.02 regions, Red List category.
Run from this folder: TMPDIR=./tmp python 01_prep.py"""
import json, numpy as np, pandas as pd, pyarrow.parquet as pq, shapely
from shapely.geometry import shape
R = '/mnt/data2/leechuck/flopoontology/'; P = '/home/leechuck/tmp/paper-d/'
feats = json.load(open(R + 'config/wgsrpd-level3.geojson'))['features']; codes = [f['properties']['code'] for f in feats]
lon = np.arange(-180, 180, 0.1) + 0.05; lat = np.arange(-90, 90, 0.1) + 0.05; X, Y = np.meshgrid(lon, lat); mask = np.full(X.shape, -1, np.int16)
for k, f in enumerate(feats):
    g = shape(f['geometry']); x0, y0, x1, y1 = g.bounds; j = (lon >= x0) & (lon <= x1); i = (lat >= y0) & (lat <= y1)
    if not i.any() or not j.any(): continue
    sub = shapely.contains_xy(g, X[np.ix_(i, j)], Y[np.ix_(i, j)]); m = mask[np.ix_(i, j)]; m[sub] = k; mask[np.ix_(i, j)] = m
print('mask done', flush=True)
tx = pd.read_csv(P + 'flowering/data/obs-taxa.tsv', sep='\t').rename(columns={'species_taxon_id': 'sp'})
n = pd.read_csv(R + 'local-corpora/wcvp/raw/wcvp_names.csv', sep='|', usecols=['plant_name_id', 'taxon_rank', 'taxon_status', 'taxon_name', 'family', 'genus', 'lifeform_description', 'climate_description'], dtype=str)
n = n[(n.taxon_rank == 'Species') & (n.taxon_status == 'Accepted')].drop_duplicates('taxon_name')
w = pd.read_csv(R + 'local-corpora/wcvp/raw/wcvp_distribution.csv', sep='|', usecols=['plant_name_id', 'area_code_l3', 'introduced', 'extinct', 'location_doubtful'], dtype={'plant_name_id': str})
w = w[(w.extinct == 0) & (w.location_doubtful == 0)]
S = tx.merge(n, left_on='taxon', right_on='taxon_name', how='left'); print('species', len(S), 'with WCVP id', S.plant_name_id.notna().sum())
ws = w.merge(S[['sp', 'plant_name_id']].dropna(), on='plant_name_id'); ci = {c: k for k, c in enumerate(codes)}; ws['rk'] = ws.area_code_l3.map(ci); ws = ws.dropna(subset=['rk'])
status = pd.Series(ws.introduced.values, index=ws.sp.values.astype('int64') * 1000 + ws.rk.values.astype('int64')); status = status[~status.index.duplicated()]
rg = ws.groupby('sp').introduced.agg(n_native_regions=lambda s: (s == 0).sum(), n_intro_regions=lambda s: (s == 1).sum()).reset_index(); S = S.merge(rg, on='sp', how='left')
gl = pd.read_csv(P + 'forward/glonaf_species_time.tsv', sep='\t', usecols=['pid', 'n_regions']).rename(columns={'pid': 'plant_name_id', 'n_regions': 'glonaf_regions'}); gl['plant_name_id'] = gl.plant_name_id.astype(str)
S = S.merge(gl, on='plant_name_id', how='left'); S['glonaf_regions'] = S.glonaf_regions.fillna(0)
b = pd.read_csv(P + 'threat/raw/bachman.csv', usecols=['taxon_name', 'category', 'observed_threat', 'threatened'], low_memory=False).rename(columns={'threatened': 'bachman_p'}).drop_duplicates('taxon_name')
S = S.merge(b, left_on='taxon', right_on='taxon_name', how='left', suffixes=('', '_b')); S.drop(columns=['taxon_name', 'taxon_name_b'], errors='ignore').to_csv('species.tsv', sep='\t', index=False)
print(S.category.value_counts(dropna=False).to_dict(), flush=True)
pf = pq.ParquetFile(P + 'flowering/data/obs.parquet'); A = []; C = []
for k in range(pf.metadata.num_row_groups):
    d = pf.read_row_group(k, columns=['sp', 'year', 'lat', 'lon']).to_pandas(); d = d[(d.year >= 2008) & (d.year <= 2025)]
    rk = mask[np.clip(((d.lat.values + 90) * 10).astype(int), 0, 1799), np.clip(((d.lon.values + 180) * 10).astype(int), 0, 3599)].astype('int64')
    st = status.reindex(d.sp.values.astype('int64') * 1000 + rk).values; st = np.where(rk < 0, np.nan, st)
    d['cy'] = np.floor(d.lat.values / 2).astype('int16'); d['cx'] = np.floor(d.lon.values / 2).astype('int16')
    d['nat'] = st == 0; d['intro'] = st == 1; d['unl'] = np.isnan(st); d['early'] = (d.year >= 2015) & (d.year <= 2019); d['late'] = d.year >= 2022; d['one'] = 1
    A.append(d.groupby(['sp', 'cy', 'cx'])[['one', 'nat', 'intro', 'unl', 'early', 'late']].sum().reset_index()); C.append(d.groupby(['cy', 'cx'])[['one', 'early', 'late']].sum().reset_index())
    if k % 20 == 0: print(k, pf.metadata.num_row_groups, flush=True)
A = pd.concat(A).groupby(['sp', 'cy', 'cx']).sum().reset_index().rename(columns={'one': 'n_all'}); C = pd.concat(C).groupby(['cy', 'cx']).sum().reset_index().rename(columns={'one': 'N_all', 'early': 'N_early', 'late': 'N_late'})
A.to_parquet('spcell.parquet', index=False); C.to_parquet('cells.parquet', index=False); print(len(A), 'species x cell;', len(C), 'cells;', A[['n_all', 'nat', 'intro', 'unl']].sum().to_dict())
