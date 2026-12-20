"""Adds monthly climate anomalies (CRU TS 4.10, 2-degree cells, against 1991-2020) to the units -> data/units.parquet."""
import numpy as np, pandas as pd
g = pd.read_parquet('data/units_base.parquet'); K = ['sp', 'cy', 'cx']
G = {v: np.load(f'data/cru2_{v}.npy') for v in ['tmp', 'pre', 'tmn', 'tmx']}; NT = G['tmp'].shape[0]
clim = {v: np.nanmean(G[v][12:372].reshape(30, 12, 90, 180), 0) for v in G}
i = (g.cy.values + 45).clip(0, 89); j = (g.cx.values + 90).clip(0, 179)
mq = g.groupby(K).q10.transform('mean').values; onset_abs = g.cen.values + mq                      # mean onset day, may be < 0 or >= 365
g['onset_day'] = onset_abs % 365; g['mean_q10'] = mq
end_ref = np.floor((onset_abs % 365) / 30.4375).astype(int).clip(0, 11)                           # reference script: month of the year, year = season year
end_fix = np.floor(onset_abs / 30.4375).astype(int)                                                # corrected: month counted from January of the season year
g['wrap'] = (end_fix < 0) | (end_fix > 11)
def anom(var, t):
    ok = (t >= 0) & (t < NT); tt = t.clip(0, NT - 1); a = G[var][tt, i, j] - clim[var][tt % 12, i, j]; a[~ok] = np.nan; return a
def raw(var, t):
    ok = (t >= 0) & (t < NT); tt = t.clip(0, NT - 1); a = G[var][tt, i, j].astype('float64'); a[~ok] = np.nan; return a
for nm, end in [('ref', end_ref), ('fix', end_fix)]:
    t0 = (g.py.values - 1990) * 12 + end
    g[f'anomT_{nm}'] = sum(anom('tmp', t0 - k) for k in range(3)) / 3
    g[f'anomP_{nm}'] = np.log((sum(raw('pre', t0 - k) for k in range(3)) + 5) / (sum(clim['pre'][(t0 - k) % 12, i, j] for k in range(3)) + 5))
t0 = (g.py.values - 1990) * 12 + end_fix; g['t0'] = t0
for k in range(12): g[f'aT{k}'] = anom('tmp', t0 - k)
for w in (1, 2, 4, 6): g[f'anomP_w{w}'] = np.log((sum(raw('pre', t0 - k) for k in range(w)) + 5) / (sum(clim['pre'][(t0 - k) % 12, i, j] for k in range(w)) + 5))
for nm, col in [('med', 'med'), ('q90', 'q90')]:                                                    # windows ending in the month of the mean peak and mean end
    e = np.floor((g.cen.values + g.groupby(K)[col].transform('mean').values) / 30.4375).astype(int); tt = (g.py.values - 1990) * 12 + e
    g[f'anomT_{nm}'] = sum(anom('tmp', tt - k) for k in range(3)) / 3
    g[f'anomP_{nm}'] = np.log((sum(raw('pre', tt - k) for k in range(3)) + 5) / (sum(clim['pre'][(tt - k) % 12, i, j] for k in range(3)) + 5))
g['anomTmn'] = sum(anom('tmn', t0 - k) for k in range(3)) / 3; g['anomTmx'] = sum(anom('tmx', t0 - k) for k in range(3)) / 3
g['Tpre'] = sum(clim['tmp'][(t0 - k) % 12, i, j] for k in range(3)) / 3                             # normal temperature of the preseason
# winter: the coldest three consecutive months of the cell, last complete block before the preseason starts
ct = clim['tmp']; blk = np.stack([(ct[m] + ct[(m + 1) % 12] + ct[(m + 2) % 12]) / 3 for m in range(12)]); first = np.nanargmin(np.where(np.isnan(blk), 99, blk), 0)
L = (first[i, j] + 2) % 12; ws = t0 - 2; tb = ws - 1 - ((ws - 1 - L) % 12); g['wgap'] = ws - 1 - tb
g['aTwin'] = sum(anom('tmp', tb - k) for k in range(3)) / 3
g['Twin'] = np.nanmin(blk, 0)[i, j]; g['mat'] = np.nanmean(ct, 0)[i, j]; g['trange'] = (np.nanmax(ct, 0) - np.nanmin(ct, 0))[i, j]; g['annP'] = clim['pre'].sum(0)[i, j]
cp = clim['pre']; g['pseas'] = (cp.std(0) / np.maximum(cp.mean(0), 1))[i, j]; g['lat'] = g.cy * 2 + 1; g['lon'] = g.cx * 2 + 1
g['logeff'] = np.log(g.eff.clip(lower=1)); g['logn'] = np.log(g.n); g['yr'] = g.py - 2016.5
g.to_parquet('data/units.parquet', index=False); print(g.shape, g.sp.nunique()); print(g.wrap.mean(), g[g.lat < -23].wrap.mean()); print(g.isna().mean().round(3).to_string())
