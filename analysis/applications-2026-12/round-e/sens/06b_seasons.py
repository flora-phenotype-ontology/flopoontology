"""Question 2, second pass: temperature of the preseason, the cold season, the autumn and the summer before it, jointly, with the rain of each season.
Units whose preseason starts 0-2 months after the cold season (spring flowering). -> results/seasons.tsv"""
import numpy as np, pandas as pd, lib
rng = np.random.default_rng(6); g = lib.load(); g = g[(g.conc >= .5) & (g.lat.abs() >= 23) & (g.lat < 65) & (g.wgap >= 0) & (g.wgap <= 2)].copy()
G = {v: np.load(f'data/cru2_{v}.npy') for v in ['tmp', 'pre']}; NT = G['tmp'].shape[0]; clim = {v: np.nanmean(G[v][12:372].reshape(30, 12, 90, 180), 0) for v in G}
i = (g.cy.values + 45).clip(0, 89); j = (g.cx.values + 90).clip(0, 179); tb = (g.t0 - 3 - g.wgap).values
def blockT(t1): return sum(G['tmp'][(t1 - k).clip(0, NT - 1), i, j] - clim['tmp'][(t1 - k) % 12, i, j] for k in range(3)) / 3
def blockP(t1): return np.log((sum(G['pre'][(t1 - k).clip(0, NT - 1), i, j] for k in range(3)) + 5) / (sum(clim['pre'][(t1 - k) % 12, i, j] for k in range(3)) + 5))
for nm, t1 in [('win', tb), ('aut', tb - 3), ('sum', tb - 6)]: g['T_' + nm] = blockT(t1); g['P_' + nm] = blockP(t1)
g = g[(tb - 8) >= 0].dropna(subset=['T_sum', 'P_sum']); print(len(g), g.sp.nunique()); print('check winter block', np.abs(g.T_win - g.aTwin).max())
tax = pd.read_csv('/home/leechuck/tmp/paper-d/flowering/data/obs-taxa.tsv', sep='\t'); st = pd.read_csv('/mnt/data2/leechuck/flopoontology/local-corpora/trait-vision/applications/species-traits.tsv', sep='\t', usecols=['taxon', 'growth', 'annual'], quotechar='\x07')
tax = tax.merge(st, on='taxon', how='left').drop_duplicates('species_taxon_id').rename(columns={'species_taxon_id': 'sp'}); g = g.merge(tax[['sp', 'growth', 'annual']], on='sp', how='left')
TT = ['anomT', 'T_win', 'T_aut', 'T_sum']; PP = ['P_win', 'P_aut', 'P_sum']; rows = []
x = g[TT] - g[TT].groupby(g.gid).transform('mean'); print(x.corr().round(2))
def run(z, tag, y='q10', add=[], plac=0):
    r = lib.fit(z, y, TT + PP + lib.BASE + add)
    for t in TT + PP: rows.append(lib.row(tag, r, t))
    if plac and r:
        pl = pd.DataFrame([{t: lib.fit(lib.shuffle_years(z, TT + PP + ['anomP'], rng), y, TT + PP + lib.BASE)[t] for t in TT} for _ in range(plac)])
        for t in TT: rows.append(dict(test=tag + f' | placebo ({plac} draws; mean, min, max)', term=t, est=pl[t].mean(), lo=pl[t].min(), hi=pl[t].max(), species=r['species'], units=r['units']))
for hem, H in [('N', g[g.lat > 0]), ('S', g[g.lat < 0])]:
    for lo, hi in [(-40, -5), (-5, 0), (0, 5), (5, 10), (10, 40)]:
        z = H[(H.Twin >= lo) & (H.Twin < hi)]; tag = f'{hem} | cold-season mean {lo} to {hi} C'
        run(z, tag, plac=10); run(z, tag + ' | + effort onset', add=['eff_q10']); run(z, tag + ' | equal numbers', y='s10_q10'); run(z, tag + ' | share-based onset', y='share50')
        run(z[z.growth == 'woody'], tag + ' | woody (flora value)'); run(z[z.growth == 'herb'], tag + ' | herb (flora value)'); run(z[z.annual == 1], tag + ' | annual (flora value)'); run(z[(z.growth == 'herb') & (z.annual == 0)], tag + ' | perennial herb (flora value)')
        run(z[z.annP < 600], tag + ' | under 600 mm rain'); run(z[z.annP >= 600], tag + ' | 600 mm rain or more')
        r = lib.fit(z, 'q10', TT + lib.BASE); [rows.append(lib.row(tag + ' | without rain of the earlier seasons', r, t)) for t in TT]
o = pd.DataFrame(rows); o.to_csv(lib.OUT + 'seasons.tsv', sep='\t', index=False)
p = o[o.term.isin(TT)].assign(v=lambda d: d.est.round(2).astype(str) + ' [' + d.lo.round(2).astype(str) + ',' + d.hi.round(2).astype(str) + ']').pivot_table(index=['test', 'species', 'units'], columns='term', values='v', aggfunc='first', sort=False)[TT]
pd.set_option('display.width', 250, 'display.max_colwidth', 90, 'display.max_rows', 2000); print(p.to_string())
