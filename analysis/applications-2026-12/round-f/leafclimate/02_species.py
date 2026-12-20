#!/usr/bin/env python
"""Species table: leaf traits (flora values; predicted layer separately), growth form, lineage, native botanical countries and
their climate. Output data/species.parquet and data/species_country.parquet (long: taxon, country)."""
import csv, gzip, collections, numpy as np, pandas as pd
from common import *
csv.field_size_limit(10**9)
M = pd.read_parquet('/mnt/data1/leechuck/paper-e/macro/data/master.parquet', columns=['family', 'genus', 'lifeform_description', 'n_areas', 'region', 'continent',
    'wc_woody', 'cu_woody', 'fl_woody', 'pl_woody', 'ph_woody', 'fl_leaf_area', 'cu_leaf_area', 'pl_leaf_area', 'fl_leaf_length', 'fl_height', 'cu_height', 'fl_compound', 'cu_compound', 'photographs', 'mat', 'logmap'])
M = M.rename(columns={'mat': 'mat_macro', 'logmap': 'logmap_macro'})
LT = ['leaf_margin', 'leaf_complexity', 'leaf_apex', 'leaf_base', 'leaf_hair', 'leaf_texture', 'leaf_persistence', 'leaf_shape', 'habit', 'spines', 'leaf_arrangement']
fl = {t: {} for t in LT}; src = {}
for r in csv.DictReader(open(TV + 'labels-v6.tsv'), delimiter='\t'):
    if r['trait'] in fl:
        fl[r['trait']][r['taxon']] = r['allowed']
        if r['trait'] == 'leaf_margin': src[r['taxon']] = r['sources']
for t in LT: M['fl_' + t] = pd.Series(fl[t]).reindex(M.index)
M['margin_sources'] = pd.Series(src).reindex(M.index)
print('flora margin', len(fl['leaf_margin']), 'matched to WCVP accepted', M.fl_leaf_margin.notna().sum())
pl = {t: {} for t in LT}; pacc = {t: {} for t in LT}; pev = {}
with gzip.open(TV + 'predicted-layer/predicted-traits.tsv.gz', 'rt') as f:
    for r in csv.DictReader(f, delimiter='\t'):
        if r['trait'] in pl:
            pl[r['trait']][r['taxon']] = r['value']; pacc[r['trait']][r['taxon']] = float(r['expected_accuracy'] or 'nan')
            if r['trait'] == 'leaf_margin': pev[r['taxon']] = r['evidence']
for t in LT:
    M['pl_' + t] = pd.Series(pl[t]).reindex(M.index); M['placc_' + t] = pd.Series(pacc[t]).reindex(M.index)
M['plev_leaf_margin'] = pd.Series(pev).reindex(M.index)
print('predicted margin', len(pl['leaf_margin']), 'matched', M.pl_leaf_margin.notna().sum())
# untoothed score as in leaf-margin analysis
def untoothed(s):
    if not isinstance(s, str): return np.nan
    v = [0.0 if x == 'toothed' else 1.0 for x in s.split('|')]
    if 'lobed' in s.split('|') and 'toothed' in s.split('|') and 'entire' not in s.split('|'): return 0.0   # lobed|toothed = toothed
    st = set(s.split('|')); 
    if st <= {'entire', 'lobed'}: return 1.0
    if st == {'toothed'}: return 0.0
    return 0.5
M['fl_untoothed'] = M.fl_leaf_margin.map(untoothed); M['pl_untoothed'] = M.pl_leaf_margin.map(untoothed)
# strict entire (lobed excluded) for a second definition
M['fl_entire_strict'] = M.fl_leaf_margin.map(lambda s: np.nan if not isinstance(s, str) else (1.0 if s == 'entire' else 0.0 if 'entire' not in s.split('|') else 0.5))
# growth form
lf = M.lifeform_description.fillna('').str.lower()
h = M.fl_habit.fillna('')
hs = h.map(lambda s: frozenset(s.split('|')) if s else frozenset())
woody_fl = hs.map(lambda s: 1.0 if s and s <= {'tree', 'shrub'} else 0.0 if s == {'herb'} else np.nan)
M['woody'] = woody_fl.fillna(M.wc_woody).fillna(M.cu_woody)
M['woody_src'] = np.where(woody_fl.notna(), 'flora', np.where(M.wc_woody.notna(), 'wcvp', np.where(M.cu_woody.notna(), 'curated', 'none')))
M.loc[(M.woody > 0) & (M.woody < 1), 'woody'] = np.nan
M['woody_any'] = M.woody.fillna(M.pl_woody).fillna(M.ph_woody.round())
M['tree'] = np.where(hs.map(lambda s: 'tree' in s) | lf.str.contains('tree'), 1.0, 0.0)
M['climber'] = np.where(hs.map(lambda s: 'climber' in s) | lf.str.contains('liana|climb|scrambl'), 1.0, 0.0)
M['dicot'] = M.family.map(dicot)
M['monocot'] = M.family.isin(MONOCOT)
# binary leaf traits from flora values
def has(col, val, alt=None):
    def f(s):
        if not isinstance(s, str): return np.nan
        st = s.split('|'); return (val in st) / len(st)
    return M[col].map(f)
M['fl_compound2'] = has('fl_leaf_complexity', 'compound'); M['pl_compound2'] = has('pl_leaf_complexity', 'compound')
M['fl_acuminate'] = has('fl_leaf_apex', 'acuminate'); M['pl_acuminate'] = has('pl_leaf_apex', 'acuminate')
M['fl_hairy'] = has('fl_leaf_hair', 'hairy'); M['pl_hairy'] = has('pl_leaf_hair', 'hairy')
M['fl_coriaceous'] = has('fl_leaf_texture', 'coriaceous'); M['pl_coriaceous'] = has('pl_leaf_texture', 'coriaceous')
M['fl_fleshy'] = has('fl_leaf_texture', 'fleshy')
M['fl_evergreen'] = has('fl_leaf_persistence', 'evergreen'); M['pl_evergreen'] = has('pl_leaf_persistence', 'evergreen')
M['fl_cordate'] = has('fl_leaf_base', 'cordate')
M['fl_linear'] = has('fl_leaf_shape', 'linear')
# native ranges
ids = {}
for r in csv.DictReader(open(R + 'local-corpora/wcvp/raw/wcvp_names.csv'), delimiter='|', quoting=csv.QUOTE_NONE):
    if r['taxon_rank'] == 'Species' and r['taxon_status'] == 'Accepted': ids[r['plant_name_id']] = r['taxon_name']
C = pd.read_csv('data/country.tsv', sep='\t').set_index('country')
pairs = set(); l1 = {}
for r in csv.DictReader(open(R + 'local-corpora/wcvp/raw/wcvp_distribution.csv'), delimiter='|', quoting=csv.QUOTE_NONE):
    if r['plant_name_id'] in ids and r['area_code_l3'] and r['introduced'] != '1' and r['extinct'] != '1' and r['location_doubtful'] != '1':
        c = r['area_code_l3'].upper(); pairs.add((ids[r['plant_name_id']], c)); l1[c] = r['continent']; 
SC = pd.DataFrame(sorted(pairs), columns=['taxon', 'country']); SC = SC[SC.taxon.isin(M.index)]
pd.Series(l1).rename('continent').to_csv('data/country_continent.tsv', sep='\t', header=True, index_label='country')
SCc = SC[SC.country.isin(C.index)].copy()
for k in ('mat', 'tmin', 'tcq', 'twq', 'tseas', 'logmap', 'lat', 'area_km2', 'mat_sd'): SCc[k] = C[k].reindex(SCc.country).values
g = SCc.groupby('taxon')
for k in ('mat', 'tmin', 'tcq', 'twq', 'tseas', 'logmap', 'lat'): M[k] = g[k].mean()
M['mat_min'] = g['mat'].min(); M['mat_max'] = g['mat'].max(); M['mat_sd_max'] = g['mat_sd'].max(); M['ncountry'] = g.size(); M['range_km2'] = g['area_km2'].sum()
M['abslat'] = g['lat'].apply(lambda v: np.abs(v).mean())
M['south_share'] = g['lat'].apply(lambda v: (v < 0).mean())
SC.to_parquet('data/species_country.parquet'); M.to_parquet('data/species.parquet')
print(M.shape, 'with climate', M.mat.notna().sum(), 'corr with macro mat', M[['mat', 'mat_macro']].corr().iloc[0, 1])
print('flora margin & climate', (M.fl_untoothed.notna() & M.mat.notna()).sum())
print(pd.crosstab(M.woody.fillna(-1), [M.dicot, M.fl_untoothed.notna()]))
print(M.woody_src.value_counts())
