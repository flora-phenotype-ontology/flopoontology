#!/usr/bin/env python
"""Large-herbivore richness per WCVP botanical country from PHYLACINE 1.2.1 range rasters (current and present-natural).
Herbivores: terrestrial, diet >= 90% plants, mass >= 10 kg (470 species; 180 extinct in prehistory). Per country: number of
species whose range touches the country (union) and mean number of species per raster cell, for >=10 kg, >=100 kg, >=1000 kg.
Output out/herbivores_by_country.tsv"""
import json, os
import numpy as np, pandas as pd, rasterio
from rasterio.features import rasterize
from rasterio.warp import transform_geom
D = 'ext/phylacine/'
H = pd.read_csv(D + 'herbivores.tsv', sep='\t')
with rasterio.open(D + 'Current/' + H['Binomial.1.2'][0] + '.tif') as r: tr, shape, crs = r.transform, r.shape, r.crs
print(crs, shape)
feats = json.load(open('ext/tdwg/level3.geojson'))['features']
codes = [f['properties']['LEVEL3_COD'] for f in feats]
lab = np.zeros(shape, dtype=np.int32); masks = {}
for i, f in enumerate(feats):
    g = transform_geom('EPSG:4326', crs, f['geometry'])
    m = rasterize([(g, 1)], out_shape=shape, transform=tr, all_touched=True, dtype='uint8').astype(bool)
    masks[codes[i]] = m
stack = {}
for k in ('Current', 'Present_natural'):
    a = np.zeros((len(H),) + shape, dtype=bool); miss = 0
    for j, b in enumerate(H['Binomial.1.2']):
        p = f'{D}{k}/{b}.tif'
        if not os.path.exists(p) or os.path.getsize(p) == 0: miss += 1; continue
        with rasterio.open(p) as r: a[j] = r.read(1) > 0
    stack[k] = a; print(k, 'missing files', miss, 'species with any cell', int(a.any(axis=(1, 2)).sum()))
mass = H['Mass.g'].values
rows = []
for c, m in masks.items():
    if m.sum() == 0: rows.append({'area': c, 'cells': 0}); continue
    r = {'area': c, 'cells': int(m.sum())}
    for k, tag in (('Current', 'cur'), ('Present_natural', 'pn')):
        sub = stack[k][:, m]                      # species x cells of the country
        for thr, t in ((1e4, '10'), (1e5, '100'), (1e6, '1000')):
            s = sub[mass >= thr]
            r[f'{tag}{t}_union'] = int(s.any(axis=1).sum()); r[f'{tag}{t}_mean'] = float(s.sum(axis=0).mean())
    rows.append(r)
T = pd.DataFrame(rows)
T.to_csv('out/herbivores_by_country.tsv', sep='\t', index=False, float_format='%.3f')
print(T.describe().T.to_string())
print(T.sort_values('pn10_union', ascending=False).head(15).to_string())
