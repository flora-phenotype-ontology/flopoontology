#!/usr/bin/env python
"""Feasibility, no trait-climate relation computed here: (a) which floras state margin for what share of their woody dicots;
(b) is an unstated margin more often entire (photograph head, genus held out, on species with and without a flora statement);
(c) coverage per botanical country."""
import csv, collections, numpy as np, pandas as pd
from common import *
M = pd.read_parquet('data/species.parquet')
# (a) species per source with any flora label, and with margin
any_src = collections.defaultdict(set); mar_src = collections.defaultdict(set)
for r in csv.DictReader(open(TV + 'labels-v6.tsv'), delimiter='\t'):
    for s in r['sources'].split('|'):
        any_src[s].add(r['taxon'])
        if r['trait'] == 'leaf_margin': mar_src[s].add(r['taxon'])
wd = set(M.index[(M.woody == 1) & M.dicot]); hd = set(M.index[(M.woody == 0) & M.dicot])
rows = []
for s in sorted(any_src, key=lambda s: -len(any_src[s])):
    a, m = any_src[s], mar_src[s]
    rows.append(dict(source=s, species=len(a), woody_dicots=len(a & wd), woody_with_margin=len(m & wd), share_woody=len(m & wd) / max(len(a & wd), 1),
                     herb_dicots=len(a & hd), herb_with_margin=len(m & hd), share_herb=len(m & hd) / max(len(a & hd), 1),
                     untoothed_woody=M.fl_untoothed.reindex(list(m & wd)).mean()))
A = pd.DataFrame(rows); A.to_csv('out/feas_sources.tsv', sep='\t', index=False, float_format='%.3f'); print(A.head(16).to_string())
# (b) photograph head
P = pd.read_csv('data/photo_leaf_bc2.tsv.gz', sep='\t'); P = P[(P.trait == 'leaf_margin')]
def pu(s):
    d = dict(x.split('=') for x in s.split(';')); return 1 - float(d['toothed'])
P['p_untoothed'] = P['values'].map(pu); P['hard'] = (P.value != 'toothed').astype(float)
P = P.sort_values('photographs', ascending=False).drop_duplicates('taxon').set_index('taxon')
M['ph_untoothed'] = P.p_untoothed.reindex(M.index); M['ph_hard'] = P.hard.reindex(M.index); M['ph_head'] = P['head'].reindex(M.index); M['ph_n'] = P.photographs.reindex(M.index)
M[['ph_untoothed', 'ph_hard', 'ph_head', 'ph_n']].to_parquet('data/photo_margin.parquet')
anyfl = set().union(*any_src.values())
M['in_flora'] = M.index.isin(anyfl)
out = []
for name, sel in (('woody dicots', (M.woody == 1) & M.dicot), ('herb dicots', (M.woody == 0) & M.dicot)):
    d = M[sel & M.ph_untoothed.notna() & (M.ph_n >= 5)]
    for lab, m in (('flora states margin', d.fl_untoothed.notna()), ('in a flora, margin not stated', d.fl_untoothed.isna() & d.in_flora), ('not in any flora', ~d.in_flora)):
        x = d[m]; out.append(dict(group=name, set=lab, n=len(x), photo_untoothed_prob=x.ph_untoothed.mean(), photo_untoothed_hard=x.ph_hard.mean(), flora_untoothed=x.fl_untoothed.mean()))
    # same, within family (family fixed effect difference stated - unstated, species in floras)
    x = d[d.in_flora].copy(); x['stated'] = x.fl_untoothed.notna().astype(float)
    x = x[x.groupby('family').stated.transform(lambda v: v.nunique() > 1)]
    dm = x[['ph_hard', 'stated']] - x.groupby('family')[['ph_hard', 'stated']].transform('mean')
    out.append(dict(group=name, set='within family: stated minus unstated (photo hard untoothed)', n=len(x), photo_untoothed_hard=(dm.ph_hard * dm.stated).sum() / (dm.stated ** 2).sum()))
    y = d[d.fl_untoothed.isin([0, 1])]
    out.append(dict(group=name, set='photo head against flora: accuracy; photo untoothed | flora toothed; | flora untoothed', n=len(y), photo_untoothed_prob=(y.ph_hard == y.fl_untoothed).mean(),
                    photo_untoothed_hard=y.ph_hard[y.fl_untoothed == 0].mean(), flora_untoothed=y.ph_hard[y.fl_untoothed == 1].mean()))
B = pd.DataFrame(out); B.to_csv('out/feas_reporting.tsv', sep='\t', index=False, float_format='%.3f'); print(B.to_string())
# (c) coverage per country
SC = pd.read_parquet('data/species_country.parquet')
for col in ('woody', 'dicot', 'fl_untoothed', 'pl_untoothed', 'ph_untoothed'): SC[col] = M[col].reindex(SC.taxon).values
w = SC[(SC.woody == 1) & SC.dicot]
cov = w.groupby('country').agg(woody_dicots=('taxon', 'size'), flora=('fl_untoothed', 'count'), pred=('pl_untoothed', 'count'), photo=('ph_untoothed', 'count'))
cov['flora_share'] = cov.flora / cov.woody_dicots; cov.to_csv('out/feas_country_coverage.tsv', sep='\t', float_format='%.3f')
print(cov.describe().T); print('countries with >=30 flora woody dicots', (cov.flora >= 30).sum(), '>=50', (cov.flora >= 50).sum(), '>=100', (cov.flora >= 100).sum())
