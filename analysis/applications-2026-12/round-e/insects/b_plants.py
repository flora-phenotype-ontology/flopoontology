"""Plant side. From the per-photograph flowering scores (flowering/data/obs.parquet, 64.4 M observations):
(1) plant-observer effort per 2-degree cell x year: number of plant observations and their 10th percentile / median day (effort onset);
(2) share-based flowering onset per species x cell x year (first crossing of 0.5 by the share of flowering photographs, 14-day bins, >= 3 photographs
    per bin, >= 30 photographs and >= 5 flowering; as flowering/08_share.py), for the species x cell pairs of the main model (climq/d_groups.parquet).
Writes plant_effort.parquet, plant_share.parquet."""
import numpy as np, pandas as pd, pyarrow.parquet as pq
from lib import PD
G = pd.read_parquet(PD + 'climq/d_groups.parquet', columns=['sp', 'cy', 'cx']).drop_duplicates(); pairs = np.unique(G.sp.values.astype(np.int64) * 16200 + (G.cy.values.astype(np.int64) + 45) * 180 + G.cx.values + 90)
pf = pq.ParquetFile(PD + 'flowering/data/obs.parquet'); H = []; keys = []; fls = []
for k in range(pf.metadata.num_row_groups):
    d = pf.read_row_group(k, columns=['sp', 'year', 'doy', 'lat', 'lon', 'flower']).to_pandas(); d = d[(d.year >= 2008) & (d.year <= 2025)]
    cell = (np.floor(d.lat.values / 2).astype(np.int64) + 45) * 180 + np.floor(d.lon.values / 2).astype(np.int64) + 90; yr = d.year.values.astype(np.int64); doy = d.doy.values.astype(np.int64).clip(1, 366)
    ck = (cell * 64 + yr - 2000) * 367 + doy; u, c = np.unique(ck, return_counts=True)
    H.append(pd.Series(c, index=u))
    sc = d.sp.values.astype(np.int64) * 16200 + cell; m = np.isin(sc, pairs); keys.append((sc[m] * 64 + yr[m] - 2000) * 32 + np.minimum((doy[m] - 1) // 14, 26)); fls.append(d.flower.values[m] >= 0.5)
h = pd.concat(H).groupby(level=0).sum().rename('c').rename_axis('k').reset_index(); h['doy'] = h.k % 367; h['cyk'] = h.k // 367; h = h.sort_values(['cyk', 'doy']); h['cum'] = h.groupby('cyk').c.cumsum(); h['tot'] = h.groupby('cyk').c.transform('sum')
e = h.groupby('cyk').tot.first().rename('p_eff').reset_index(); e['p_effq10'] = h[h.cum >= 0.1 * h.tot].groupby('cyk').doy.first().values; e['p_effmed'] = h[h.cum >= 0.5 * h.tot].groupby('cyk').doy.first().values
e['year'] = e.cyk % 64 + 2000; e['cy'] = (e.cyk // 64) // 180 - 45; e['cx'] = (e.cyk // 64) % 180 - 90; e.drop(columns='cyk').to_parquet('plant_effort.parquet', index=False); print('cell-years', len(e), flush=True)
key = np.concatenate(keys); fl = np.concatenate(fls); del keys, fls; gk = key // 32; b = key % 32; ug, gi = np.unique(gk, return_inverse=True); NG = len(ug); NB = 27
tot = np.bincount(gi * NB + b, minlength=NG * NB).reshape(NG, NB).astype(np.int32); fln = np.bincount(gi * NB + b, weights=fl, minlength=NG * NB).reshape(NG, NB).astype(np.int32); ntot = tot.sum(1); nfl = fln.sum(1)
def crossing(thr, mincount=3):
    share = np.where(tot >= mincount, fln / np.maximum(tot, 1), np.nan); out = np.full(NG, np.nan); prev_c = np.full(NG, np.nan); prev_s = np.full(NG, np.nan); done = np.zeros(NG, bool); seen = np.zeros(NG, bool)
    for j in range(NB):
        s = share[:, j]; v = ~np.isnan(s); c = 14 * j + 7.5; hit = v & ~done & seen & (s >= thr) & (prev_s < thr)
        out[hit] = prev_c[hit] + (thr - prev_s[hit]) / (s[hit] - prev_s[hit]) * (c - prev_c[hit]); done |= hit; done |= v & ~seen & (s >= thr); prev_c[v] = c; prev_s[v] = s[v]; seen |= v
    return out
o = pd.DataFrame({'sp': (ug // 64 // 16200).astype(np.int32), 'cell': (ug // 64) % 16200, 'year': (ug % 64 + 2000).astype(np.int16), 'p_ntot': ntot, 'p_nfl': nfl, 'p_share50': crossing(0.5), 'p_share25': crossing(0.25)})
o['cy'] = (o.cell // 180 - 45).astype(np.int16); o['cx'] = (o.cell % 180 - 90).astype(np.int16); o = o[(o.p_ntot >= 30) & (o.p_nfl >= 5) & o.p_share50.notna()].drop(columns='cell'); o.to_parquet('plant_share.parquet', index=False); print('share units', len(o), o.sp.nunique())
