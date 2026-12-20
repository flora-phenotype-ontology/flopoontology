"""H2: does seasonality of flowering fall towards the equator at fixed rainfall seasonality? Both definitions. Writes results/h2.tsv."""
import numpy as np, pandas as pd, sys
from tlib import *
out = []
for kind in ['share', 'rate']:
    U = units(kind); U['lat10'] = U.alat / 10; U['trange10'] = U.trange / 10
    T = U[U.alat < 23].copy(); xs = ['lat10', 'pseas', 'trange10', 'logn']
    sets = {'all': T, 'woody': T[T.woody == 1], 'herb': T[T.woody == 0], 'Americas': T[T.reg == 'Americas'], 'AsiaAus': T[T.reg == 'AsiaAus'], 'meanshare<0.6': T[T.meanshare < 0.6], 'woody_pred': T[T.ph_woody == 1], 'herb_pred': T[T.ph_woody == 0]}
    for nm, z in sets.items():
        if len(z) < 100: continue
        out += rows('family FE', fe_ols(z, 'ex', xs, 'family', 'block'), xs, kind=kind, subset=nm)
        if kind == 'share': out += rows('family FE + mean share', fe_ols(z, 'ex', xs + ['meanshare'], 'family', 'block'), ['lat10', 'pseas'], kind=kind, subset=nm)
        g = z.groupby('sp').alat.agg(['size', 'min', 'max']); keep = g[(g['size'] >= 3) & (g['max'] - g['min'] >= 8)].index; zz = z[z.sp.isin(keep)]
        if zz.sp.nunique() >= 20:
            out += rows('species FE (>=3 cells, >=8 deg)', fe_ols(zz, 'ex', xs, 'sp', 'block'), xs, kind=kind, subset=nm)
        g = z.groupby('sp').alat.agg(['size']); zz = z[z.sp.isin(g[g['size'] >= 2].index)]
        out += rows('species FE (>=2 cells)', fe_ols(zz, 'ex', xs, 'sp', 'block'), xs, kind=kind, subset=nm)
    # other index definitions (no permutation null): raw index, date concentration
    if kind == 'share':
        for y in ['r', 'conc_dates']: out += rows(f'family FE, outcome {y}', fe_ols(T, y, xs, 'family', 'block'), ['lat10', 'pseas'], kind=kind, subset='all')
    else: out += rows('family FE, outcome rr', fe_ols(T, 'rr', xs, 'family', 'block'), ['lat10', 'pseas'], kind=kind, subset='all')
    # including the subtropical belts, to show the gradient outside the tropics with the same model
    Z = U[U.alat < 31]; out += rows('family FE, |lat|<31', fe_ols(Z, 'ex', xs, 'family', 'block'), xs, kind=kind, subset='all')
    # equatorial aseasonal cells
    for la, ps in [(5, .2), (5, .3), (9, .2), (23, .2)]:
        E = T[(T.alat <= la) & (T.pseas < ps)]
        if len(E): out.append(dict(test=f'units |lat|<={la}, rain seasonality<{ps}: share with permutation p<0.05', term='share_sig', est=(E.pp < .05).mean(), n=len(E), species=E.sp.nunique(), clusters=E.block.nunique(), kind=kind, subset=f'median excess {E.ex.median():.3f}; share excess>0.2 {(E.ex > .2).mean():.3f}; cells {E.groupby(["cy", "cx"]).ngroups}'))
    # binned description: excess by latitude band x rain seasonality class
    T['lb'] = pd.cut(T.alat, [0, 6, 12, 18, 23]); T['pb'] = pd.cut(T.pseas, [0, .2, .4, .6, 1]); b = T.groupby(['lb', 'pb'], observed=True).agg(n=('ex', 'size'), species=('sp', 'nunique'), ex_mean=('ex', 'mean'), ex_median=('ex', 'median'), sig=('pp', lambda x: (x < .05).mean())).reset_index(); b['kind'] = kind
    b.to_csv(f'results/h2_bins_{kind}.tsv', sep='\t', index=False); print(b.to_string())
R = pd.DataFrame(out); R.to_csv('results/h2.tsv', sep='\t', index=False); pd.set_option('display.width', 250); pd.set_option('display.max_rows', 500); pd.set_option('display.max_colwidth', 90)
print(R[R.term.isin(['lat10', 'pseas', 'share_sig'])][['kind', 'test', 'subset', 'term', 'est', 'lo', 'hi', 'n', 'species', 'clusters']].round(3).to_string())
