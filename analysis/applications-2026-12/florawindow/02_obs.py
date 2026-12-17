"""Observations of species with a flora flowering window, inside the flora's region (0.1-degree mask of WGSRPD level 3)."""
import json, numpy as np, pandas as pd, pyarrow.parquet as pq, shapely
from shapely.geometry import shape
g = json.load(open('REPO/config/wgsrpd-level3.geojson'))
CN = set('CHC CHH CHI CHM CHN CHQ CHS CHT CHX TAI'.split())
NA = set('ABT ALA ARI ARK ASK BRC CAL CNT COL DEL FLA GEO IDA ILL INI IOW KAN KTY LAB LOU MAI MAN MAS MIC MIN MNT MRY MSI MSO NBR NCA NDA NEB NEV NFL NSC NUN NWH NWJ NWM NWT NWY OHI OKL ONT ORE PEI PEN QUE RHO SAS SCA SDA TEN TEX UTA VER VRG WAS WDC WIS WVA WYO YUK'.split())
lon = np.arange(-180, 180, 0.1) + 0.05; lat = np.arange(-90, 90, 0.1) + 0.05
X, Y = np.meshgrid(lon, lat); mask = np.zeros(X.shape, np.uint8)
for f in g['features']:
    c = f['properties']['code']; r = 1 if c in CN else 2 if c in NA else 0
    if not r: continue
    geom = shape(f['geometry']); x0, y0, x1, y1 = geom.bounds
    j = (lon >= x0) & (lon <= x1); i = (lat >= y0) & (lat <= y1)
    sub = shapely.contains_xy(geom, X[np.ix_(i, j)], Y[np.ix_(i, j)])
    m = mask[np.ix_(i, j)]; m[sub] = r; mask[np.ix_(i, j)] = m
print('mask cells', (mask == 1).sum(), (mask == 2).sum())
w = pd.read_csv('windows.tsv', sep='\t'); w = w[w.source.isin(['eflora-foc', 'eflora-fna'])]
tx = pd.read_csv('../flowering/data/obs-taxa.tsv', sep='\t')
sp_cn = set(tx[tx.taxon.isin(w[w.source == 'eflora-foc'].taxon)].species_taxon_id); sp_na = set(tx[tx.taxon.isin(w[w.source == 'eflora-fna'].taxon)].species_taxon_id)
print('species matched: FoC', len(sp_cn), 'FNA', len(sp_na))
pf = pq.ParquetFile('../flowering/data/obs.parquet'); out = []
for k in range(pf.metadata.num_row_groups):
    d = pf.read_row_group(k, columns=['sp', 'year', 'doy', 'lat', 'lon', 'flower', 'fruit']).to_pandas()
    d = d[d.sp.isin(sp_cn | sp_na) & (d.year >= 2008) & (d.year <= 2025)]
    r = mask[np.clip(((d.lat.values + 90) * 10).astype(int), 0, 1799), np.clip(((d.lon.values + 180) * 10).astype(int), 0, 3599)]
    keep = ((r == 1) & d.sp.isin(sp_cn).values) | ((r == 2) & d.sp.isin(sp_na).values)
    d = d[keep].assign(region=r[keep]); out.append(d)
d = pd.concat(out, ignore_index=True); d.to_parquet('obs_region.parquet', index=False)
print(len(d), 'observations;', d.groupby('region').sp.nunique().to_dict(), d.groupby('region').size().to_dict())
