#!/usr/bin/env python
"""Species table for the syndromes tests: every WCVP accepted species with native range, island class, climate, and per
layer the traits used (fl = flora values, cw = closed-world spine statements from the flora statements, cu = curated,
ph = photograph head). Output data/species.parquet and data/areas.parquet (species x botanical country)."""
import csv, gzip, collections, re, sys
import numpy as np, pandas as pd
csv.field_size_limit(10**9)
R = '/mnt/data2/leechuck/flopoontology/'; TV = R + 'local-corpora/trait-vision/'; G = '/home/leechuck/tmp/paper-d/gaps/'

# --- island classes of WCVP level-3 botanical countries (fixed in hypotheses.md before outcomes) ---
OCEANIC = set('''ASC AZO BER CNY CVI MDR SEL STH TDC GAL JNF DSV HAW EAS PIT MRQ SCI TUA TUB CKI NUE SAM TON FIJ WAL TOK TUV GIL
PHX LIN NRU MRS CRL MRN WAK HBI MCS KZN OGA VAN SCZ NFK KER MAQ CRZ KEG HMD MPE ASP GGI COM MAU REU ROD ALD CGS LDV MDV XMS COO
CPI MXI MCI'''.split())
FRAGMENT = set('MDG NZN NZS NWC SEY SOC CTM ATP'.split())
CONTISL = set('''ALU AND BAH BAL BIS BOR CAY CHH COR CUB CYP DOM EAI FAL FOR GNL GRB HAI ICE IRE JAM JAP JAW KRI KUR LEE LSI
MOL NCB NFL NLA NNS NWG PHI PUE SAK SAR SCS SGE SIC SOL SRL SUL SUM SVA SWC TAI TAS TCI TRT VNA WIN ARU PEI'''.split())

M = pd.read_csv(G + 'master.tsv.gz', sep='\t', usecols=['taxon', 'family', 'genus', 'lifeform_description']).drop_duplicates('taxon').set_index('taxon')
na = pd.read_csv(G + 'native_areas.tsv.gz', sep='\t', usecols=['taxon', 'area_code_l3', 'region', 'continent', 'lat'])
na['area'] = na.area_code_l3.str.upper()
cc = pd.read_csv(TV + 'applications/colour-countries.tsv', sep='\t', usecols=['country', 'mat', 'logmap', 'abslat', 'elev']).rename(columns={'country': 'area'})
na = na.merge(cc, on='area', how='left')
na['cls'] = np.where(na.area.isin(OCEANIC), 'oceanic', np.where(na.area.isin(FRAGMENT), 'fragment', np.where(na.area.isin(CONTISL), 'contisl', 'mainland')))
g = na.groupby('taxon')
M['n_areas'] = g.size(); M['abslat'] = g.abslat.mean(); M['lat'] = g.lat.mean(); M['mat'] = g.mat.mean(); M['logmap'] = g.logmap.mean(); M['elev'] = g.elev.mean()
cls = na.groupby('taxon').cls.agg(lambda s: '|'.join(sorted(set(s))))
M['island'] = cls.map(lambda s: s if '|' not in s else 'mixed')
mode = lambda col: na.groupby(['taxon', col]).size().reset_index(name='n').sort_values(['taxon', 'n', col], ascending=[True, False, True]).drop_duplicates('taxon').set_index('taxon')[col]
M['continent'] = mode('continent'); M['region'] = mode('region'); M['area1'] = mode('area')
M['n_continents'] = na.groupby('taxon').continent.nunique()
na[['taxon', 'area', 'continent', 'cls']].to_parquet('data/areas.parquet')
M = M[M.n_areas.notna()]
print('species with native range', len(M)); print(M.island.value_counts().to_string())
lf = M.lifeform_description.fillna('').str.lower()
woody = lf.str.contains(r'\btree|\bshrub|liana|bamboo') & ~lf.str.contains('subshrub'); herb = (lf != '') & ~lf.str.contains(r'tree|shrub|liana|bamboo')
M['wc_woody'] = np.where(woody & ~lf.str.contains(r'perennial|annual|geophyte|biennial'), 1.0, np.where(herb, 0.0, np.nan))

# --- flora values (labels v6) ---
COLS = ['white', 'yellow', 'purple', 'pink', 'red', 'green', 'blue', 'orange', 'brown']
FLESHY, DRY = {'berry', 'drupe'}, {'capsule', 'achene', 'legume', 'nut', 'follicle', 'utricle', 'caryopsis', 'schizocarp', 'silique', 'samara'}
lab = collections.defaultdict(dict); src = {}
for r in csv.DictReader(open(TV + 'labels-v6.tsv'), delimiter='\t'):
    if r['trait'] in ('flower_colour', 'habit', 'corolla_shape', 'fruit_type', 'spines', 'leaf_arrangement', 'life_span'):
        lab[r['trait']][r['taxon']] = set(r['allowed'].split('|')); src[(r['trait'], r['taxon'])] = r['sources']
def flag(v, yes, no): return 1.0 if v and v <= yes else 0.0 if v and v <= no else np.nan
idx = M.index
col = lab['flower_colour']
M['fl_colour'] = pd.Series({t: '|'.join(sorted(v)) for t, v in col.items()}).reindex(idx)
M['fl_colour_src'] = pd.Series({t: src[('flower_colour', t)] for t in col}).reindex(idx)
for c in COLS: M['fl_' + c] = pd.Series({t: float(c in v) for t, v in col.items()}).reindex(idx)
M['fl_woody'] = pd.Series({t: flag(v, {'tree', 'shrub'}, {'herb'}) for t, v in lab['habit'].items()}).reindex(idx)
M['fl_habit_src'] = pd.Series({t: src[('habit', t)] for t in lab['habit']}).reindex(idx)
M['fl_tubular'] = pd.Series({t: float('tubular' in v or 'salverform' in v) for t, v in lab['corolla_shape'].items()}).reindex(idx)
M['fl_fleshy'] = pd.Series({t: flag(v, FLESHY, DRY) for t, v in lab['fruit_type'].items()}).reindex(idx)
M['fl_spiny'] = pd.Series({t: flag(v, {'present'}, {'absent'}) for t, v in lab['spines'].items()}).reindex(idx)
M['fl_opposite'] = pd.Series({t: flag(v, {'opposite'}, {'alternate'}) for t, v in lab['leaf_arrangement'].items()}).reindex(idx)
M['fl_annual'] = pd.Series({t: flag(v, {'annual'}, {'perennial', 'biennial'}) for t, v in lab['life_span'].items()}).reindex(idx)
ms = pd.read_csv(TV + 'measure-labels-v4.tsv', sep='\t', usecols=['taxon', 'trait', 'log10_m'])
for t in ('seed_length', 'flower_diameter', 'petal_length', 'height', 'fruit_length'):
    M['fl_' + t] = ms[ms.trait == t].drop_duplicates('taxon').set_index('taxon').log10_m.reindex(idx)

# --- closed-world spinescence from the flora statements ---
VEG = re.compile(r'whole plant|stem|branch|shoot|leaf|leaflet|petiole|stipule|bark|trunk|twig')
SPQ = re.compile(r'^spiny|spine-tipped|spinose|thorny|prickly|armed|aculeat')
n_all = collections.Counter(); n_veg = collections.Counter(); pos_any = set(); pos_stem = set(); neg = set()
with open(TV + 'pilot-assertions-v5.tsv') as f:
    for r in csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE):
        if r['rank'] != 'species': continue
        k = (r['taxon'], r['source']); e = r['entity'].lower(); q = r['qlabel'].lower(); n_all[k] += 1
        veg = bool(VEG.search(e)) and 'fruit' not in e and 'seed' not in e
        if veg: n_veg[k] += 1
        isent = e in ('thorn', 'prickle', 'spine') or 'thorn' in e or 'prickle' in e
        if isent:
            if (q == 'absent' and r['negated'] == '0') or (q == 'present' and r['negated'] == '1'): neg.add(k)
            elif r['negated'] == '0': pos_any.add(k); pos_stem.add(k)
        elif veg and SPQ.search(q) and 'unarmed' not in q:
            if r['negated'] == '1': neg.add(k)
            else:
                pos_any.add(k)
                if e in ('whole plant', 'stem', 'branch', 'shoot', 'trunk', 'twig') or 'stem' in e or 'branch' in e: pos_stem.add(k)
        elif veg and 'unarmed' in q and r['negated'] == '0': neg.add(k)
rows = [(t, s, n_all[(t, s)], n_veg[(t, s)], int((t, s) in pos_any), int((t, s) in pos_stem), int((t, s) in neg)) for (t, s) in n_all]
S = pd.DataFrame(rows, columns=['taxon', 'source', 'n_all', 'n_veg', 'pos_any', 'pos_stem', 'neg'])
S.to_parquet('data/spine_by_source.parquet')
print('species x source', len(S), 'positive', S.pos_any.sum(), 'stem', S.pos_stem.sum(), 'explicit negative', S.neg.sum())
# one row per species: the source with most vegetative statements is the stratum; positive if any source is positive
S = S.sort_values(['taxon', 'n_veg', 'source'], ascending=[True, False, True])
a = S.groupby('taxon').agg(cw_source=('source', 'first'), cw_nveg=('n_veg', 'max'), cw_nall=('n_all', 'sum'), cw_spiny=('pos_any', 'max'), cw_spiny_stem=('pos_stem', 'max'), cw_neg=('neg', 'max'))
for c in a: M[c] = a[c].reindex(idx)
ok = M.cw_nveg >= 5
for c in ('cw_spiny', 'cw_spiny_stem'): M.loc[~ok.fillna(False), c] = np.nan
print('closed-world species (>=5 vegetative statements)', int(ok.sum()), 'spiny', M.cw_spiny.sum(), 'stem', M.cw_spiny_stem.sum())

# --- curated ---
lk = pd.read_csv('/home/leechuck/tmp/paper-d/earth/out/name_lookup.tsv.gz', sep='\t'); LOOK = dict(zip(lk.name, lk.accepted)); del lk
cat = collections.defaultdict(lambda: collections.defaultdict(set)); num = collections.defaultdict(lambda: collections.defaultdict(list))
for s in ('gift', 'austraits', 'try7'):
    with gzip.open(TV + f'bench-v1/refs/{s}.tsv.gz', 'rt') as f:
        for r in csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE):
            t = LOOK.get(r['taxon'], r['taxon'])
            if r['kind'] == 'cat': cat[r['trait']][t] |= set(r['value'].split('|'))
            elif r['trait'] == 'seed_length':
                try: num['seed_length'][t].append(float(r['value']))
                except ValueError: pass
M['cu_spiny'] = pd.Series({t: flag(v, {'present'}, {'absent'}) for t, v in cat['spines'].items()}).reindex(idx)
hb = {t: flag(v, {'tree', 'shrub'}, {'herb'}) for t, v in cat['habit'].items()}
for t, v in cat['woodiness'].items():
    if t not in hb or np.isnan(hb[t]): hb[t] = flag(v, {'woody'}, {'non-woody', 'herbaceous'})
M['cu_woody'] = pd.Series(hb).reindex(idx)
M['cu_fleshy'] = pd.Series({t: flag(v, FLESHY, DRY) for t, v in cat['fruit_type'].items()}).reindex(idx)
M['cu_seed_length'] = pd.Series({t: float(np.mean(v)) for t, v in num['seed_length'].items()}).reindex(idx)
for c in COLS: M['cu_' + c] = pd.Series({t: float(c in v) for t, v in cat['flower_colour'].items()}).reindex(idx)

# --- photograph head (genus held out where the genus is in the floras) ---
P = pd.read_csv('data/photo_bc2.tsv.gz', sep='\t')
P = P[P.use == 1]
def pv(trait): return P[P.trait == trait].drop_duplicates('taxon').set_index('taxon')
p = pv('spines'); M['ph_spiny'] = (p.value == 'present').astype(float).reindex(idx); M['ph_spiny_conf'] = p.confidence.reindex(idx); M['ph_n'] = p.photographs.reindex(idx)
M['ph_spiny_p'] = p['values'].str.extract(r'present=([0-9.]+)')[0].astype(float).reindex(idx)
p = pv('habit'); M['ph_woody'] = p.value.map({'tree': 1.0, 'shrub': 1.0, 'herb': 0.0}).reindex(idx)
p = pv('flower_colour'); M['ph_colour'] = p.value.reindex(idx); M['ph_colour_conf'] = p.confidence.reindex(idx)
for c in COLS: M['ph_p_' + c] = p['values'].str.extract(c + r'=([0-9.]+)')[0].astype(float).reindex(idx)
p = pv('corolla_shape'); M['ph_tubular'] = p.value.isin(['tubular', 'salverform']).astype(float).reindex(idx)
p = pv('fruit_type'); M['ph_fleshy'] = p.value.map(lambda v: 1.0 if v in FLESHY else 0.0 if v in DRY else np.nan).reindex(idx)
M.to_parquet('data/species.parquet')
print(M.notna().sum().to_string())
for c in ('fl_colour', 'fl_woody', 'cw_spiny', 'fl_spiny', 'cu_spiny', 'ph_spiny', 'fl_seed_length', 'cu_seed_length', 'fl_flower_diameter', 'fl_petal_length', 'fl_fleshy', 'ph_colour', 'cu_woody', 'wc_woody'):
    print(c, M[M[c].notna()].island.value_counts().to_dict())
