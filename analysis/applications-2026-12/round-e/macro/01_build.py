#!/usr/bin/env python
"""Master table: every WCVP accepted species with range attributes and, per trait, the value in each layer.
Layers: cu = curated (GIFT 3, AusTraits 7.0.0, TRY 7 measured), fl = flora values, pl = predicted layer (photo+sheet, species
without a flora statement), ph = photograph head (BioCLIP 2 table, head that never saw the genus), d3 = same with DINOv3,
wc = WCVP life form (woody, annual only). Sizes log10 m (areas log10 m2). Output data/master.parquet"""
import csv, gzip, collections, sys
import numpy as np, pandas as pd
csv.field_size_limit(10**9)
R = '/mnt/data2/leechuck/flopoontology/'; TV = R + 'local-corpora/trait-vision/'; G = '/home/leechuck/tmp/paper-d/gaps/'
lk = pd.read_csv('/home/leechuck/tmp/paper-d/earth/out/name_lookup.tsv.gz', sep='\t'); LOOK = dict(zip(lk.name, lk.accepted)); del lk
M = pd.read_csv(G + 'master.tsv.gz', sep='\t', usecols=['taxon', 'family', 'genus', 'lifeform_description', 'n_areas']).drop_duplicates('taxon').set_index('taxon')
print('WCVP accepted species', len(M))
# range attributes from native botanical countries
na = pd.read_csv(G + 'native_areas.tsv.gz', sep='\t', usecols=['taxon', 'area_code_l3', 'region', 'continent'])
cc = pd.read_csv(TV + 'applications/colour-countries.tsv', sep='\t', usecols=['country', 'mat', 'logmap', 'abslat', 'elev']).rename(columns={'country': 'area_code_l3'})
na['area_code_l3'] = na.area_code_l3.str.upper(); na = na.merge(cc, on='area_code_l3', how='left')
g = na.groupby('taxon')
M['abslat'] = g.abslat.mean(); M['mat'] = g.mat.mean(); M['logmap'] = g.logmap.mean()
M['tropshare'] = (na.abslat <= 23.44).groupby(na.taxon).mean()
mode = lambda col: na.groupby(['taxon', col]).size().reset_index(name='n').sort_values(['taxon', 'n', col], ascending=[True, False, True]).drop_duplicates('taxon').set_index('taxon')[col]
M['region'] = mode('region'); M['continent'] = mode('continent')
M['n_areas'] = M.n_areas.fillna(0).astype(int)
M['rangeclass'] = pd.cut(M.n_areas, [-1, 0, 1, 3, 9, 1000], labels=['none', '1', '2-3', '4-9', '10+']).astype(str)
del na
# WCVP life form
lf = M.lifeform_description.fillna('').str.lower()
has = lambda w: lf.str.contains(w)
woody = has(r'\btree|\bshrub|liana|bamboo') & ~has('subshrub'); herb = (lf != '') & ~has(r'tree|shrub|liana|bamboo')
M['wc_woody'] = np.where(woody & ~has(r'perennial|annual|geophyte|biennial'), 1.0, np.where(herb, 0.0, np.nan))
M['wc_annual'] = np.where(lf == '', np.nan, np.where(lf.isin(['annual', 'annual or biennial', 'climbing annual', 'succulent annual', 'hemiparasitic annual', 'annual or biennial']) | (has('annual') & ~has('perennial|shrub|geophyte|tree')), 1.0, np.where(has('annual'), np.nan, 0.0)))
SIZES = ['height', 'leaf_length', 'leaf_width', 'leaf_area', 'seed_length', 'fruit_length', 'flower_diameter']
CATS = ['woody', 'annual', 'spiny', 'fleshy', 'compound']
FLESHY, DRY = {'berry', 'drupe'}, {'capsule', 'achene', 'legume', 'nut', 'follicle', 'utricle', 'caryopsis', 'schizocarp', 'silique', 'samara'}
def flag(v, yes, no):
    v = set(v)
    return 1.0 if v and v <= yes else 0.0 if v and v <= no else np.nan
def cat_flags(trait, vals):
    """vals: set of classes -> (column, value) or None"""
    if trait == 'habit': return 'woody', flag(vals, {'tree', 'shrub'}, {'herb'})
    if trait == 'woodiness': return 'woody', flag(vals, {'woody'}, {'non-woody', 'herbaceous'})
    if trait == 'life_span': return 'annual', flag(vals, {'annual'}, {'perennial', 'biennial'})
    if trait == 'spines': return 'spiny', flag(vals, {'present'}, {'absent'})
    if trait == 'fruit_type': return 'fleshy', flag(vals, FLESHY, DRY)
    if trait == 'leaf_complexity': return 'compound', flag(vals, {'compound'}, {'simple'})
    return None
# ---------- curated ----------
c = pd.read_csv(G + 'curated.tsv.gz', sep='\t', low_memory=False).set_index('taxon')
for t in ['height', 'leaf_length', 'seed_length', 'leaf_area', 'seed_mass']:
    cols = [f'{t}_{s}' for s in ('gift', 'aus', 'trym') if f'{t}_{s}' in c]
    M['cu_' + t] = c[cols].mean(axis=1).reindex(M.index)
    for s in ('gift', 'aus', 'trym'):
        if f'{t}_{s}' in c: M[f'cu{s[0]}_{t}'] = c[f'{t}_{s}'].reindex(M.index)
fm = c[['form_aus', 'form_trym', 'form_gift']].apply(lambda r: next((v for v in r if v in ('herb', 'woody')), None), axis=1)
M['cu_woody'] = fm.map({'woody': 1.0, 'herb': 0.0}).reindex(M.index)
del c
num = collections.defaultdict(lambda: collections.defaultdict(list)); cat = collections.defaultdict(lambda: collections.defaultdict(set))
for src in ('gift', 'austraits', 'try7'):
    with gzip.open(TV + f'bench-v1/refs/{src}.tsv.gz', 'rt') as f:
        for r in csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE):
            t = LOOK.get(r['taxon'])
            if not t: continue
            if r['kind'] == 'num' and r['trait'] in ('leaf_width', 'fruit_length'): num[r['trait']][t].append(float(r['value']))
            elif r['kind'] == 'cat' and r['trait'] in ('life_span', 'spines', 'fruit_type', 'leaf_complexity'):
                cat[r['trait']][t].update(r['value'].split(';'))
for t in num: M['cu_' + t] = pd.Series({k: float(np.mean(v)) for k, v in num[t].items()}).reindex(M.index)
for t in cat:
    col = cat_flags(t, {'x'})[0]
    M['cu_' + col] = pd.Series({k: cat_flags(t, v)[1] for k, v in cat[t].items()}, dtype=float).reindex(M.index)
# curated leaf size: direct area, else 0.7 x length x width (the flora convention)
M['cu_leaf_area_direct'] = M.cu_leaf_area
M['cu_leaf_area'] = M.cu_leaf_area.fillna(M.cu_leaf_length + M.cu_leaf_width - 0.1549)
# ---------- flora ----------
fl = collections.defaultdict(dict)
with open(TV + 'measure-labels-v4.tsv') as f:
    for r in csv.DictReader(f, delimiter='\t'):
        if r['trait'] in SIZES:
            t = LOOK.get(r['taxon'])
            if t: fl['fl_' + r['trait']][t] = float(r['log10_m'])
lab = collections.defaultdict(dict)
with open(TV + 'labels-v6.tsv') as f:
    for r in csv.DictReader(f, delimiter='\t'):
        t = LOOK.get(r['taxon'])
        if not t: continue
        if r['trait'] == 'absent_spines':
            v = set(r['allowed'].split('|'))
            if v == {'present'}: lab['absent_spines'][t] = 0.0
            continue
        cf = cat_flags(r['trait'], set(r['allowed'].split('|')))
        if cf: fl['fl_' + cf[0]][t] = cf[1]
for t, v in lab['absent_spines'].items(): fl['fl_spiny'].setdefault(t, v)
for k, d in fl.items(): M[k] = pd.Series(d, dtype=float).reindex(M.index)
# ---------- predicted layer ----------
ps = pd.read_csv(TV + 'predicted-layer/predicted-sizes.tsv.gz', sep='\t', quoting=csv.QUOTE_NONE, usecols=['taxon', 'trait', 'log10_value', 'evidence', 'typical_error_factor'])
ps = ps[ps.trait.isin(SIZES)]; ps['taxon'] = ps.taxon.map(LOOK); ps = ps.dropna(subset=['taxon'])
for t in SIZES:
    x = ps[ps.trait == t].drop_duplicates('taxon').set_index('taxon')
    M['pl_' + t] = pd.to_numeric(x.log10_value, errors='coerce').reindex(M.index); M['plev_' + t] = x.evidence.reindex(M.index)
pt = pd.read_csv(TV + 'predicted-layer/predicted-traits.tsv.gz', sep='\t', quoting=csv.QUOTE_NONE, usecols=['taxon', 'trait', 'value', 'evidence', 'expected_accuracy'])
pt = pt[pt.trait.isin(['habit', 'life_span', 'spines', 'fruit_type', 'leaf_complexity'])]; pt['taxon'] = pt.taxon.map(LOOK); pt = pt.dropna(subset=['taxon'])
for tr in ['habit', 'life_span', 'spines', 'fruit_type', 'leaf_complexity']:
    x = pt[pt.trait == tr].drop_duplicates('taxon').set_index('taxon'); col = cat_flags(tr, {'x'})[0]
    M['pl_' + col] = x.value.map(lambda v: cat_flags(tr, {v})[1]).reindex(M.index); M['placc_' + col] = pd.to_numeric(x.expected_accuracy, errors='coerce').reindex(M.index)
# ---------- photograph head tables ----------
for enc, pre in (('bc2', 'ph'), ('d3', 'd3')):
    p = pd.read_csv(f'data/photo_{enc}.tsv.gz', sep='\t', quoting=csv.QUOTE_NONE, low_memory=False, usecols=['taxon', 'trait', 'use', 'photographs', 'value', 'confidence', 'training_species', 'training_genus'])
    p = p[p.use == 1]; p['taxon'] = p.taxon.map(LOOK); p = p.dropna(subset=['taxon']).sort_values('photographs', ascending=False).drop_duplicates(['taxon', 'trait'])
    if pre == 'ph':
        x = p.drop_duplicates('taxon').set_index('taxon'); M['photographs'] = x.photographs.reindex(M.index)
    for t in SIZES:
        x = p[p.trait == t].set_index('taxon'); M[f'{pre}_{t}'] = pd.to_numeric(x.value, errors='coerce').reindex(M.index)
    for tr in ['habit', 'life_span', 'spines', 'fruit_type', 'leaf_complexity']:
        x = p[p.trait == tr].set_index('taxon'); col = cat_flags(tr, {'x'})[0]
        M[f'{pre}_{col}'] = x.value.map(lambda v: cat_flags(tr, {v})[1]).reindex(M.index)
        M[f'{pre}conf_{col}'] = pd.to_numeric(x.confidence, errors='coerce').reindex(M.index)
# ---------- any-record flags (for dark species) ----------
a = pd.read_csv(G + 'any_species.tsv.gz', sep='\t').set_index('taxon')
M['any_cu'] = (a.gift | a.aus | a.trym).reindex(M.index).fillna(False).astype(bool)
anyfl = set()
for fn, in (('labels-v6.tsv',), ('measure-labels-v4.tsv',)):
    with open(TV + fn) as f:
        next(f)
        for line in f:
            t = LOOK.get(line.split('\t', 1)[0])
            if t: anyfl.add(t)
M['any_fl'] = M.index.isin(anyfl)
anyp = set(pd.read_csv(TV + 'predicted-layer/predicted-traits.tsv.gz', sep='\t', quoting=csv.QUOTE_NONE, usecols=['taxon']).taxon.map(LOOK).dropna()) | set(pd.read_csv(TV + 'predicted-layer/predicted-sizes.tsv.gz', sep='\t', quoting=csv.QUOTE_NONE, usecols=['taxon']).taxon.map(LOOK).dropna())
M['any_pl'] = M.index.isin(anyp); M['any_ph'] = M.photographs.notna()
print('any', M[['any_cu', 'any_fl', 'any_pl', 'any_ph']].sum().to_dict(), 'dark', int((~(M.any_cu | M.any_fl | M.any_pl | M.any_ph)).sum()))
M.to_parquet('data/master.parquet')
rows = []
for t in SIZES + CATS + ['seed_mass']:
    rows.append({'trait': t, **{l: int(M[f'{l}_{t}'].notna().sum()) if f'{l}_{t}' in M else 0 for l in ('cu', 'fl', 'pl', 'ph', 'd3', 'wc')}})
print(pd.DataFrame(rows).to_string()); pd.DataFrame(rows).to_csv('out/layer_counts.tsv', sep='\t', index=False)
print(M[['abslat', 'mat', 'logmap', 'region', 'continent']].notna().sum())
