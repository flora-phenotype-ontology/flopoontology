"""Feasibility: species and units per trait class in each region (no model). -> out/coverage.tsv"""
import numpy as np, pandas as pd, tlib
g = tlib.load(); rows = []
TR = ['woody', 'annual', 'wind_family', 'wind_form', 'geophyte', 'a_bulb', 'a_corm', 'a_tuber', 'a_rhizome', 'a_corolla_tube', 'f_tubular', 'f_tubular_strict', 'a_zygo', 'zygo_family', 'f_beecolour', 'f_redbluepurple', 'f_deciduous', 'f_green']
for reg, z in list(g.groupby('region')) + [('N 30-65', g[g.region.isin(['NAm', 'Eur', 'EAs'])])]:
    for t in TR:
        for v in (0, 1):
            m = z[t] == v; rows.append(dict(region=reg, trait=t, value=v, species=z[m].sp.nunique(), units=int(m.sum())))
    rows.append(dict(region=reg, trait='all', value=1, species=z.sp.nunique(), units=len(z)))
    for k, n in z.drop_duplicates('sp').wind_group.value_counts().items(): rows.append(dict(region=reg, trait='wind_group=' + k, value=1, species=n, units=int((z.wind_group == k).sum())))
o = pd.DataFrame(rows); o.to_csv('out/coverage.tsv', sep='\t', index=False)
pd.set_option('display.width', 250, 'display.max_rows', 500); print(o.pivot_table(index=['trait', 'value'], columns='region', values='species', aggfunc='first').to_string())
N = g[g.region.isin(['NAm', 'Eur', 'EAs'])].drop_duplicates('sp'); print('N species', len(N), 'statements>=10', (N.n_statements >= 10).sum(), 'perennial herbs', ((N.woody == 0) & (N.annual == 0)).sum(), 'with underground statement', ((N.woody == 0) & (N.annual == 0) & (N.a_underground == 1)).sum())
print(pd.crosstab(N.f_tubular, N.a_corolla_tube)); print(pd.crosstab(N.a_zygo, N.zygo_family)); print(pd.crosstab(N.wind_family, N.wind_form))
