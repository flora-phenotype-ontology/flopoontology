#!/usr/bin/env python
"""Climate of every WCVP botanical country (level 3) from WorldClim 2.1 at 10 arc-min: area-weighted mean and SD of MAT (bio1),
coldest-month minimum (bio6), warmest-quarter mean (bio10), coldest-quarter mean (bio11), temperature seasonality (bio4),
rainfall (bio12), plus area and latitude. Output data/country.tsv"""
import json, numpy as np, pandas as pd
from common import *
from PIL import Image
from matplotlib.path import Path as MP
Image.MAX_IMAGE_PIXELS = None
W = TV + 'applications/worldclim/'
rd = lambda f: (lambda a: np.where(a < -1e30, np.nan, a))(np.array(Image.open(W + f)).astype(np.float32))
G = {k: rd(f'wc2.1_10m_bio_{n}.tif') for k, n in (('mat', 1), ('tmin', 6), ('twq', 10), ('tcq', 11), ('tseas', 4), ('map', 12), ('pdq', 17), ('pwm', 13))}
rr, cc = np.meshgrid(np.arange(1080), np.arange(2160), indexing='ij'); rr, cc = rr.ravel(), cc.ravel()
land = ~np.isnan(G['mat'][rr, cc]); rr, cc = rr[land], cc[land]
glat, glon = 90 - (rr + 0.5) / 6, (cc + 0.5) / 6 - 180
code = np.full(len(glat), '', dtype='U3')
feats = json.load(open('/home/leechuck/tmp/flopo-trait-vision/geo/level3.geojson'))['features']
for f in feats:
    g = f['geometry']
    for poly in (g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]):
        outer = np.array(poly[0], float)
        idx = np.flatnonzero((glon >= outer[:, 0].min()) & (glon <= outer[:, 0].max()) & (glat >= outer[:, 1].min()) & (glat <= outer[:, 1].max()) & (code == ''))
        if len(idx) == 0: continue
        hit = MP(outer).contains_points(np.column_stack([glon[idx], glat[idx]]))
        for hole in poly[1:]: hit &= ~MP(np.array(hole, float)).contains_points(np.column_stack([glon[idx], glat[idx]]))
        code[idx[hit]] = f['properties']['LEVEL3_COD']
print('land cells', len(code), 'assigned', (code != '').mean())
w = np.cos(np.radians(glat)); cellkm2 = (111.32 / 6) ** 2
rows = []
for c in sorted(set(code) - {''}):
    m = code == c; ww = w[m]; r = {'country': c, 'cells': int(m.sum()), 'area_km2': float(ww.sum() * cellkm2), 'lat': float(np.average(glat[m], weights=ww)), 'lon': float(np.average(glon[m], weights=ww))}
    for k, g in G.items():
        v = g[rr[m], cc[m]]; ok = ~np.isnan(v)
        mu = np.average(v[ok], weights=ww[ok]); r[k] = float(mu); r[k + '_sd'] = float(np.sqrt(np.average((v[ok] - mu) ** 2, weights=ww[ok])))
    rows.append(r)
C = pd.DataFrame(rows); C['logmap'] = np.log10(C['map'].clip(lower=10))
C.to_csv('data/country.tsv', sep='\t', index=False, float_format='%.4f'); print(C.describe().T[['count', 'mean', 'min', 'max']])
