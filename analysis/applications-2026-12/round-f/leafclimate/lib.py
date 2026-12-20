import numpy as np, pandas as pd
from common import *
GROUP = {'EUROPE': 'Europe', 'AFRICA': 'Africa', 'ASIA-TEMPERATE': 'Asia-Temperate', 'ASIA-TROPICAL': 'Asia-Tropical', 'PACIFIC': 'Asia-Tropical',
         'AUSTRALASIA': 'Australasia', 'NORTHERN AMERICA': 'Northern America', 'SOUTHERN AMERICA': 'Southern America', 'ANTARCTIC': 'Antarctic'}
def load():
    M = pd.read_parquet('data/species.parquet'); P = pd.read_parquet('data/photo_margin.parquet')
    for c in P: M[c] = P[c]
    return M
def countries():
    C = pd.read_csv('data/country.tsv', sep='\t').set_index('country')
    cc = pd.read_csv('data/country_continent.tsv', sep='\t').set_index('country').continent
    C['continent'] = cc.reindex(C.index); C['group'] = C.continent.map(GROUP)
    C['south_extra'] = (C.lat < -23.5).astype(float); C['north_extra'] = (C.lat > 23.5).astype(float)
    return C
def wls(X, y, w):
    X = np.column_stack([np.ones(len(y)), X]); sw = np.sqrt(w)
    return np.linalg.lstsq(X * sw[:, None], y * sw, rcond=None)[0]
def wcorr(x, y, w):
    mx, my = np.average(x, weights=w), np.average(y, weights=w)
    return np.average((x - mx) * (y - my), weights=w) / np.sqrt(np.average((x - mx) ** 2, weights=w) * np.average((y - my) ** 2, weights=w))
def boot(fn, n, B=2000, seed=1):
    rng = np.random.default_rng(seed); est = np.atleast_1d(fn(np.arange(n))); bs = []
    for _ in range(B):
        try: bs.append(np.atleast_1d(fn(rng.integers(0, n, n))))
        except Exception: pass
    bs = np.array(bs); return est, np.nanpercentile(bs, 2.5, 0), np.nanpercentile(bs, 97.5, 0)
def fmt(e, lo, hi, d=3): return f'{e:.{d}f} ({lo:.{d}f}, {hi:.{d}f})'
