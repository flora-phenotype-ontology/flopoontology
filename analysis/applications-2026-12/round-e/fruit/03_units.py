"""Build phase units once: flowering (score >= 0.5), fruiting (>= 0.55), bud (>= 0.5), effort per cell-year, and the centres.
Writes units_flower.parquet, units_fruit.parquet, units_bud.parquet, effort.parquet, effort_onset.parquet; reproduces the two published numbers.
usage: python 03_units.py effort | flower | fruit | bud | report"""
import sys, os, numpy as np, pandas as pd, flib as F
what = sys.argv[1]
if what == 'effort':
    d = F.load(['cy', 'cx', 'year', 'doy']); print(len(d), flush=True); F.effort(d).to_parquet('effort.parquet', index=False)
    key = (d.cy.values.astype(np.int64) + 64) * 100000 + (d.cx.values.astype(np.int64) + 128) * 100 + (d.year.values - 2000); gi, n, q = F.gq(key, d.doy.values, (.1, .5))   # effort onset: 10th pct and median day of ALL plant observations
    pd.DataFrame({'cy': (gi // 100000 - 64).astype('int16'), 'cx': (gi // 100 % 1000 - 128).astype('int16'), 'year': (gi % 100 + 2000).astype('int16'), 'eff_q10': q[:, 0], 'eff_med': q[:, 1]}).to_parquet('effort_onset.parquet', index=False)
elif what == 'report':
    rows = []
    for name in ('flower', 'fruit', 'bud'):
        g = pd.read_parquet(f'units_{name}.parquet'); N = (g.lat >= 30) & (g.lat < 65); S = g.lat <= -23
        for tag, b in [('N 30-65', N), ('N 30-65 conc>=0.5', N & (g.conc >= .5)), ('S 23-60', S), ('S 23-60 conc>=0.5', S & (g.conc >= .5))]:
            rows.append(F.fit(g[b], 'q10', ['anomT', 'anomP', 'yr', 'logn', 'logeff'], f'{name} {tag} (earlier window)')); rows.append(F.fit(g[b], 'q10', ['aT', 'aP', 'yr', 'logn', 'logeff'], f'{name} {tag}'))
    F.show(rows).to_csv('r03_reproduce.tsv', sep='\t', index=False)
else:
    col, thr = {'flower': ('flower', 50), 'fruit': ('fruit', 55), 'bud': ('bud', 50)}[what]; C = F.Clim(); eff = pd.read_parquet('effort.parquet')
    d = F.load(['sp', 'year', 'doy', 'cy', 'cx'], F.W([col], lambda x: x[col] >= thr)); print(what, len(d), flush=True)
    g = F.units(d, qs=(.1, .25, .5, .75, .9), names=('q10', 'q25', 'med', 'q75', 'q90')); del d
    g['mq10'] = g.groupby(F.K).q10.transform('mean'); g['lat'] = g.cy * 2 + 1
    g['anomT'], g['anomP'] = C.win(g, g.cen + g.mq10, mod=True)                                    # as in the earlier scripts
    g['aT'], g['aP'] = C.win(g, g.cen + g.mq10)                                                    # month counted without wrapping
    g = g.merge(eff, left_on=['cy', 'cx', 'py'], right_on=['cy', 'cx', 'year'], how='left').drop(columns='year'); g['logeff'] = np.log(g.eff); g['logn'] = np.log(g.n); g['yr'] = g.py - 2016.5
    g.to_parquet(f'units_{what}.parquet', index=False); print(what, 'units', len(g), 'species', g.sp.nunique())
