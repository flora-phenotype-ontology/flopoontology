#!/usr/bin/env python
"""Share of untoothed species per botanical country and growth form, with the estimators F (flora values), C (flora + photograph
head corrected for misclassification), C-d3, PH (photograph head alone, corrected), A (AusTraits; Australia). Output out/country_P.tsv
and out/error_rates.tsv"""
import numpy as np, pandas as pd
from lib import *
M = load(); C = countries()
d3 = pd.read_csv('data/photo_margin_d3.tsv.gz', sep='\t').sort_values('photographs', ascending=False).drop_duplicates('taxon').set_index('taxon')
M['d3_hard'] = (d3.value != 'toothed').astype(float).reindex(M.index)
# AusTraits
A = pd.read_csv('data/austraits_leaf.tsv.gz', sep='\t'); A = A[(A.trait_name == 'leaf_margin') & (A.entity_type == 'species')]
def au(s): v = [0.0 if x.startswith('toothed') else 1.0 for x in s.split()]; return np.mean(v)
a = A.assign(u=A.value.map(au)).groupby('taxon_name').u.mean(); a = a.where(a.isin([0, 1]), 0.5)
M['au_untoothed'] = a.reindex(M.index)
print('AusTraits margin taxa', len(a), 'matched', M.au_untoothed.notna().sum())
both = M[M.au_untoothed.notna() & M.fl_untoothed.notna()]; print('AusTraits vs flora values: n', len(both), 'agree (both certain)', ((both.au_untoothed == both.fl_untoothed)[both.au_untoothed.isin([0, 1]) & both.fl_untoothed.isin([0, 1])]).mean())
M['grp'] = np.where(M.dicot & (M.woody == 1), 'woody', np.where(M.dicot & (M.woody == 0), 'herb', None))
M['tree_d'] = M.dicot & (M.woody == 1) & (M.tree == 1)
# error rates of the heads on species with certain flora values, by growth form and MAT band
rows = []
for g in ('woody', 'herb'):
    for head in ('ph_hard', 'd3_hard'):
        d = M[(M.grp == g) & M.fl_untoothed.isin([0, 1]) & M[head].notna()]
        for band, m in [('all', d.mat > -99), ('<10', d.mat < 10), ('10-18', (d.mat >= 10) & (d.mat < 18)), ('18-24', (d.mat >= 18) & (d.mat < 24)), ('>=24', d.mat >= 24)]:
            x = d[m]; rows.append(dict(group=g, head=head, mat_band=band, n=len(x), tpr=x[head][x.fl_untoothed == 1].mean(), fpr=x[head][x.fl_untoothed == 0].mean(), n_unt=(x.fl_untoothed == 1).sum(), n_tooth=(x.fl_untoothed == 0).sum()))
E = pd.DataFrame(rows); E.to_csv('out/error_rates.tsv', sep='\t', index=False, float_format='%.3f'); print(E.to_string())
er = {(r.group, r['head']): (r.tpr, r.fpr) for _, r in E[E.mat_band == 'all'].iterrows()}
SC = pd.read_parquet('data/species_country.parquet'); SC = SC[SC.country.isin(C.index)]
for c in ('grp', 'tree_d', 'fl_untoothed', 'ph_hard', 'd3_hard', 'au_untoothed', 'family', 'fl_entire_strict'): SC[c] = M[c].reindex(SC.taxon).values
out = []
for g, sel in (('woody', SC.grp == 'woody'), ('tree', SC.tree_d == True), ('herb', SC.grp == 'herb')):
    eg = 'herb' if g == 'herb' else 'woody'
    for c, d in SC[sel].groupby('country'):
        st = d.fl_untoothed.notna(); r = dict(country=c, growth=g, N=len(d), n_fl=int(st.sum()), P_F=d.fl_untoothed.mean(), P_F_strict=d.fl_entire_strict.mean(), n_au=int(d.au_untoothed.notna().sum()), P_A=d.au_untoothed.mean())
        for head, tag in (('ph_hard', 'C'), ('d3_hard', 'Cd3')):
            tpr, fpr = er[(eg, head)]; u = d[~st & d[head].notna()]; al = d[d[head].notna()]
            pu = np.clip((u[head].mean() - fpr) / (tpr - fpr), 0, 1) if len(u) else np.nan
            s = st.mean(); r['n_un_' + tag] = len(u); r['P_un_' + tag] = pu
            r['P_' + tag] = (s * d.fl_untoothed.mean() if st.sum() else 0) + (1 - s) * pu if len(u) >= 5 else np.nan
            if tag == 'C': r['n_ph'] = len(al); r['P_PH'] = np.clip((al[head].mean() - fpr) / (tpr - fpr), 0, 1) if len(al) else np.nan; r['P_PH_raw'] = al[head].mean() if len(al) else np.nan
        out.append(r)
O = pd.DataFrame(out).join(C, on='country'); O.to_csv('out/country_P.tsv', sep='\t', index=False, float_format='%.4f')
print(O.groupby('growth')[['N', 'n_fl', 'n_ph', 'P_F', 'P_C', 'P_Cd3', 'P_PH', 'P_A']].agg(['count', 'median']).T)
M[['au_untoothed', 'd3_hard']].to_parquet('data/extra_margin.parquet')
