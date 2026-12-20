"""Year-to-year units: species x cell x calendar month x year with >= 5 observations, in species-cell-months with >= 3 such years.
Adds climate of the 3 preceding months (and, as placebo, the 3 following months), ONI of the 6 preceding months, and the slope of the
species-cell share curve at that calendar month estimated from the other years. Writes data/ym.parquet."""
import numpy as np, pandas as pd
g = pd.read_parquet('data/counts.parquet'); g = g[g.A >= 5].copy()
g['gid'] = pd.factorize(g.sp.astype('int64') * 1000000 + (g.cy.astype('int64') + 64) * 4096 + (g.cx.astype('int64') + 128) * 16 + g.month)[0]
g = g[g.groupby('gid').year.transform('size') >= 3].copy(); print('units', len(g), 'species', g.sp.nunique(), flush=True)
g['share'] = g.F / g.A; t = ((g.year.values - 1990) * 12 + g.month.values - 1); iy = g.cy.values + 45; ix = g.cx.values + 90
clim = np.load('data/clim_pre.npy'); AN = {v: np.load(f'data/anom_{v}.npy') for v in ['pre', 'tmp', 'tmn', 'cld']}; nt = AN['pre'].shape[0]
def win(arr, offs):                                 # mean anomaly over months t+o for o in offs (NaN beyond the series)
    out = np.zeros(len(g), 'float64'); ok = np.ones(len(g), bool)
    for o in offs:
        tt = t + o; v = (tt >= 0) & (tt < nt); ok &= v; out += arr[np.clip(tt, 0, nt - 1), iy, ix]
    out /= len(offs); out[~ok] = np.nan; return out
def lograin(offs):
    a = win(AN['pre'], offs) * len(offs); c = np.zeros(len(g))
    for o in offs: c += clim[(g.month.values - 1 + o) % 12, iy, ix]
    return np.log((a + c + 5) / (c + 5))                                                     # +5 mm keeps dry-season ratios finite
pre3 = [-3, -2, -1]; post3 = [1, 2, 3]
g['lP'] = lograin(pre3); g['aT'] = win(AN['tmp'], pre3); g['aTmn'] = win(AN['tmn'], pre3); g['aC'] = win(AN['cld'], pre3)
g['lP_post'] = lograin(post3); g['aT_post'] = win(AN['tmp'], post3); g['lP1'] = lograin([-1]); g['lP6'] = lograin([-6, -5, -4, -3, -2, -1]); g['lP0'] = lograin([0]); g['aT0'] = win(AN['tmp'], [0])
g['aTmn1'] = win(AN['tmn'], [-1]); g['lP_46'] = lograin([-6, -5, -4])
# ONI (3-month running means, centred); monthly series index by centre month
o = pd.read_csv('enso/oni.txt', sep=r'\s+'); seas = ['DJF', 'JFM', 'FMA', 'MAM', 'AMJ', 'MJJ', 'JJA', 'JAS', 'ASO', 'SON', 'OND', 'NDJ']; o['mon'] = o.SEAS.map({s: i + 1 for i, s in enumerate(seas)})
oni = np.full(nt + 24, np.nan); k = (o.YR.values - 1990) * 12 + o.mon.values - 1; v = (k >= 0) & (k < len(oni)); oni[k[v]] = o.ANOM.values[v]; np.save('data/oni_monthly.npy', oni)
g['oni6'] = np.nanmean(np.stack([oni[np.clip(t + d, 0, len(oni) - 1)] for d in range(-6, 0)]), 0); g['oni0'] = oni[t]; g['oni12'] = np.nanmean(np.stack([oni[np.clip(t + d, 0, len(oni) - 1)] for d in range(-12, 0)]), 0)
# slope of the species-cell share curve at the calendar month, from the other years (share per day)
allc = pd.read_parquet('data/counts.parquet'); allc['ukey'] = allc.sp.astype('int64') * 65536 + (allc.cy.astype('int64') + 64) * 256 + (allc.cx.astype('int64') + 128); g['ukey'] = g.sp.astype('int64') * 65536 + (g.cy.astype('int64') + 64) * 256 + (g.cx.astype('int64') + 128)
allc = allc[allc.ukey.isin(g.ukey.unique())]
tot = allc.groupby(['ukey', 'month'])[['A', 'F']].sum(); ty = allc.groupby(['ukey', 'month', 'year'])[['A', 'F']].sum()
def loo(month_shift):
    mm = ((g.month.values - 1 + month_shift) % 12) + 1
    T = tot.reindex(pd.MultiIndex.from_arrays([g.ukey.values, mm])).fillna(0).values; Y = ty.reindex(pd.MultiIndex.from_arrays([g.ukey.values, mm, g.year.values])).fillna(0).values   # same calendar year left out (approximation at the December-January edge)
    A = T[:, 0] - Y[:, 0]; F = T[:, 1] - Y[:, 1]; return np.where(A >= 5, F / np.maximum(A, 1), np.nan), A
sp_, ap = loo(1); sm_, am = loo(-1); s0, a0 = loo(0)
g['slope'] = (sp_ - sm_) / 60.875; g['s_loo'] = s0; g['n_slope'] = np.minimum(ap, am)
C = pd.read_parquet('data/clim_cells.parquet'); g = g.merge(C[['cy', 'cx', 'annP', 'pseas', 'pphase', 'mat', 'trange', 'drymonths']], on=['cy', 'cx'], how='left').dropna(subset=['annP'])
g['lat'] = g.cy * 2 + 1.0; g['lon'] = g.cx * 2 + 1.0; g['block'] = (np.floor(g.lat / 6) * 1000 + np.floor(g.lon / 6)).astype(int); g['by'] = pd.factorize(g.block.astype(str) + '_' + g.year.astype(str))[0]
g['reg'] = np.where(g.lon < -30, 'Americas', np.where(g.lon < 60, 'Africa', 'AsiaAus')); g['ry'] = pd.factorize(g.reg + '_' + g.year.astype(str))[0]
g.to_parquet('data/ym.parquet', index=False)
b = pd.cut(g.lat, [-60, -30, -22, 0, 22, 30, 66]); print(g.groupby(b, observed=True).agg(units=('share', 'size'), species=('sp', 'nunique'), groups=('gid', 'nunique'), obs=('A', 'sum'), share=('share', 'mean'), slope_ok=('slope', lambda x: x.notna().mean()), years=('year', 'nunique')))
tr = g[g.lat.abs() < 23]; print(tr.groupby('reg').agg(units=('share', 'size'), species=('sp', 'nunique'), obs=('A', 'sum'))); print(tr.groupby('year').size().to_dict()); print(tr.groupby(pd.cut(tr.annP, [0, 1000, 2000, 9000])).agg(units=('share', 'size'), species=('sp', 'nunique'), blocks=('block', 'nunique')))
