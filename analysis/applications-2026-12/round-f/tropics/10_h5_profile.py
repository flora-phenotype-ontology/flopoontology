"""H5 follow-up: latitude profile of the timing response to temperature, matched-precision control, difference tests, continents,
periods, thermal seasonality as moderator (post hoc). Writes results/h5_profile.tsv."""
import numpy as np, pandas as pd
from hlib import *
rng = np.random.default_rng(21); sc = {'TxS': -1.0, 'PxS': -np.log(2), 'T0xS': -1.0, 'TxSxtrop': -1.0, 'TxSxtr': -1.0}
G = G[G.slope.notna()].copy(); G['T0xS'] = G.aT0 * G.slope; xs = ['TxS', 'aT', 'PxS', 'lP']; out = []
# 1 latitude profile
edges = [0, 10, 16, 22, 26, 30, 36, 42, 50, 66]
for a, b in zip(edges[:-1], edges[1:]):
    for nm, z in [('both hemispheres', G[(G.alat > a) & (G.alat < b)]), ('north', G[(G.lat > a) & (G.lat < b)]), ('south', G[(G.lat < -a) & (G.lat > -b)])]:
        rows(out, 'latitude band', fit(z, 'share', xs), ['TxS', 'PxS'], sc, band=f'{a}-{b}', subset=nm, sd_aT=z.aT.std(), mean_abs_slope=z.slope.abs().mean() * 30.44, trange=z.trange.mean())
    print(a, b, flush=True)
# 2 difference tests in one model
for nm, z in [('tropics against 23-30 (both hemispheres)', G[G.alat < 30]), ('tropics against north 30-65', G[(G.alat < 22) | ((G.lat > 30) & (G.lat < 66))]), ('tropics against north 23-30', G[(G.alat < 22) | ((G.lat > 22) & (G.lat < 30))]), ('Americas: 8-22 N against 22-30 N', G[(G.reg == 'Americas') & (G.lat > 8) & (G.lat < 30)]), ('Asia-Australia: tropics against 23-30', G[(G.reg == 'AsiaAus') & (G.alat < 30)])]:
    z = z.copy(); tr = (z.alat < 22).astype(float); z['TxSxtrop'] = z.TxS * tr; z['aTxtrop'] = z.aT * tr
    rows(out, 'difference: tropical minus extratropical response', fit(z, 'share', ['TxS', 'TxSxtrop', 'aT', 'aTxtrop', 'PxS', 'lP']), ['TxS', 'TxSxtrop'], sc, band=nm, subset='')
# 3 matched precision: extratropical units resampled to the tropical distribution of slope precision, observations and curve steepness
T = G[G.alat < 22]
def binkey(z): return pd.cut(z.n_slope, [0, 10, 20, 40, 100, 1e9]).cat.codes * 100 + pd.cut(z.A, [0, 6, 10, 20, 1e9]).cat.codes * 10 + pd.cut(z.slope.abs() * 30.44, [-1, .02, .05, .1, .2, 9]).cat.codes
tk = binkey(T).value_counts(normalize=True)
for nm, mk in [('north 23-30', (G.lat > 22) & (G.lat < 30)), ('north 30-65', (G.lat > 30) & (G.lat < 66)), ('south 23-60', G.lat < -22)]:
    Z = G[mk].copy(); k = binkey(Z); own = k.value_counts(normalize=True); p = (k.map(tk).fillna(0) / k.map(own)).values; p = p / p.sum(); est = []
    for d in range(30):
        zz = Z.iloc[rng.choice(len(Z), len(T), p=p)].copy(); zz = zz.drop_duplicates(['gid', 'year']); r = fit(zz, 'share', xs)
        if r: est.append(-r['TxS'])
    out.append(dict(test='matched to the tropical distribution of slope precision, observations and curve steepness (30 draws of 21,200 units)', term='TxS', est=np.mean(est), lo=np.quantile(est, .025), hi=np.quantile(est, .975), band=nm, subset='range of draws, not a confidence interval'))
# 4 periods, continents, same-month temperature
for nm, z in [('tropics 2008-2021', T[T.year <= 2021]), ('tropics 2022-2025', T[T.year >= 2022]), ('tropics Americas', T[T.reg == 'Americas']), ('tropics Asia-Australia', T[T.reg == 'AsiaAus']), ('tropics, Mexico and Central America north of 8 N', T[(T.reg == 'Americas') & (T.lat > 8)]), ('tropics, South America', T[(T.reg == 'Americas') & (T.lat < 8)]),
              ('tropics, lowland proxy: mean annual temperature >= 24 C', T[T.mat >= 24]), ('tropics, cooler cells: < 24 C', T[T.mat < 24]), ('23-30 Americas', G[(G.alat > 22) & (G.alat < 30) & (G.reg == 'Americas')]), ('23-30 Asia-Australia', G[(G.alat > 22) & (G.alat < 30) & (G.reg == 'AsiaAus')]), ('23-30 Africa', G[(G.alat > 22) & (G.alat < 30) & (G.reg == 'Africa')])]:
    rows(out, 'subset', fit(z, 'share', xs), ['TxS', 'PxS'], sc, band=nm, subset='')
    rows(out, 'subset, temperature of the same month', fit(z, 'share', ['T0xS', 'aT0', 'PxS', 'lP']), ['T0xS'], sc, band=nm, subset='')
# 5 thermal seasonality (annual temperature range of the cell) as moderator - post hoc
for a, b in [(0, 4), (4, 8), (8, 12), (12, 18), (18, 26), (26, 60)]:
    rows(out, 'POST HOC annual temperature range class, all latitudes', fit(G[(G.trange >= a) & (G.trange < b)], 'share', xs), ['TxS'], sc, band=f'{a}-{b} C', subset='')
    rows(out, 'POST HOC annual temperature range class, |lat| < 30 only', fit(G[(G.trange >= a) & (G.trange < b) & (G.alat < 30)], 'share', xs), ['TxS'], sc, band=f'{a}-{b} C', subset='')
z = G[G.alat < 30].copy(); z['TxSxtr'] = z.TxS * (z.trange - 10) / 10; z['TxSxtrop'] = z.TxS * (z.alat < 22)
rows(out, 'POST HOC |lat| < 30: response at 10 C range, change per 10 C of range, and remaining tropical difference', fit(z, 'share', ['TxS', 'TxSxtr', 'TxSxtrop', 'aT', 'PxS', 'lP']), ['TxS', 'TxSxtr', 'TxSxtrop'], sc, band='', subset='')
R = pd.DataFrame(out); R.to_csv('results/h5_profile.tsv', sep='\t', index=False); pd.set_option('display.width', 280); pd.set_option('display.max_rows', 500); pd.set_option('display.max_colwidth', 70)
print(R[['test', 'band', 'subset', 'term', 'est', 'lo', 'hi', 'units', 'species', 'clusters', 'sd_aT', 'mean_abs_slope', 'trange']].round(3).to_string())
