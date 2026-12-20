"""Step 3. Per species x cell: name, family, flora traits, native or introduced in the WGSRPD level-3 region (WCVP), median coordinates.
Writes data/pairmeta.parquet."""
import json, numpy as np, pandas as pd, shapely
from shapely.geometry import shape
R = '/mnt/data2/leechuck/flopoontology/'
P = pd.read_parquet('data/pairs.parquet'); o = pd.read_parquet('data/obs_pairs.parquet', columns=['pair', 'lat', 'lon'])
m = o.groupby('pair').agg(lat=('lat', 'median'), lon=('lon', 'median')).reset_index(); P = P.merge(m, on='pair'); del o
feats = json.load(open(R + 'config/wgsrpd-level3.geojson'))['features']; codes = [f['properties']['code'] for f in feats]
P['rk'] = -1
for k, f in enumerate(feats):
    g = shape(f['geometry']); x0, y0, x1, y1 = g.bounds; c = ((P.lon >= x0) & (P.lon <= x1) & (P.lat >= y0) & (P.lat <= y1) & (P.rk < 0)).values
    if c.any():
        hit = shapely.contains_xy(g, P.lon.values[c], P.lat.values[c]); idx = np.flatnonzero(c)[hit]; P.loc[P.index[idx], 'rk'] = k
P['region'] = [codes[k] if k >= 0 else '' for k in P.rk]
tx = pd.read_csv('/home/leechuck/tmp/paper-d/flowering/data/obs-taxa.tsv', sep='\t').rename(columns={'species_taxon_id': 'sp'}); P = P.merge(tx, on='sp', how='left')
n = pd.read_csv(R + 'local-corpora/wcvp/raw/wcvp_names.csv', sep='|', usecols=['plant_name_id', 'taxon_rank', 'taxon_status', 'taxon_name', 'family', 'lifeform_description'], dtype=str); n = n[(n.taxon_rank == 'Species') & (n.taxon_status == 'Accepted')].drop_duplicates('taxon_name')
w = pd.read_csv(R + 'local-corpora/wcvp/raw/wcvp_distribution.csv', sep='|', usecols=['plant_name_id', 'area_code_l3', 'introduced', 'extinct', 'location_doubtful'], dtype={'plant_name_id': str})
w = w[(w.extinct == 0) & (w.location_doubtful == 0)].merge(n[['plant_name_id', 'taxon_name']], on='plant_name_id')
st = w.groupby(['taxon_name', 'area_code_l3']).introduced.min().reset_index().rename(columns={'taxon_name': 'taxon', 'area_code_l3': 'region', 'introduced': 'intro'})
P = P.merge(st, on=['taxon', 'region'], how='left'); P['in_wcvp'] = P.taxon.isin(n.taxon_name)
P['status'] = np.where(P.intro == 0, 'native', np.where(P.intro == 1, 'introduced', np.where(P.in_wcvp & (P.region != ''), 'not listed in region', 'unknown')))
P = P.merge(n[['taxon_name', 'family', 'lifeform_description']].rename(columns={'taxon_name': 'taxon', 'family': 'wcvp_family'}), on='taxon', how='left')
t = pd.read_csv(R + 'local-corpora/trait-vision/applications/species-traits.tsv', sep='\t', usecols=['taxon', 'family', 'growth', 'annual', 'climber', 'succulent', 'height', 'mat'])
P = P.merge(t, on='taxon', how='left'); P['family'] = P.family.fillna(P.wcvp_family)
P.to_parquet('data/pairmeta.parquet', index=False)
print(len(P), P.status.value_counts().to_dict(), 'growth', P.growth.value_counts().to_dict(), 'annual', P.annual.value_counts().to_dict(), 'family known', int(P.family.notna().sum()))
