#!/usr/bin/env python
"""Occurrence-based species climate from 641,883 located iNaturalist observations (obs-pred.npz): mean WorldClim MAT and
log rainfall at the observation points, species with >= 5 observations. Output data/occ_climate.parquet"""
import numpy as np, pandas as pd
from common import *
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
z = np.load(TV + 'applications/obs-pred.npz', allow_pickle=True); lat, lon, tx = z['lat'].astype(float), z['lon'].astype(float), z['taxon']
rd = lambda f: (lambda a: np.where(a < -1e30, np.nan, a))(np.array(Image.open(TV + 'applications/worldclim/' + f)).astype(np.float32))
r = np.clip(((90 - lat) * 6).astype(int), 0, 1079); c = np.clip(((lon + 180) * 6).astype(int), 0, 2159)
D = pd.DataFrame({'taxon': tx, 'occ_mat': rd('wc2.1_10m_bio_1.tif')[r, c], 'occ_logmap': np.log10(np.clip(rd('wc2.1_10m_bio_12.tif')[r, c], 10, None)), 'occ_tmin': rd('wc2.1_10m_bio_6.tif')[r, c]}).dropna()
g = D.groupby('taxon'); S = g.mean(); S['occ_n'] = g.size(); S = S[S.occ_n >= 5]; S.to_parquet('data/occ_climate.parquet'); print(len(S), S.describe().T)
