"""Flora-value combinations on the trait sets used for AusTraits, and AusTraits with growth form coarsened to the four flora classes. -> out/calib_combos_matched.tsv"""
from lib import *
rng = np.random.default_rng(88)
meta, lab = load(); meta = meta.set_index('taxon')
def combos(M, fam, gen, tag):
    n = len(M); obs = len(np.unique(combo(M))); r = dict(set=tag, species=n, families=int(fam.max() + 1), genera=int(gen.max() + 1), possible=int(np.prod(M.max(0) + 1)), occupied=obs)
    def H(c):
        p = np.unique(c, return_counts=True)[1] / len(c); return -(p * np.log2(p)).sum()
    h = H(combo(M))
    for name, g in (('all', np.zeros(n, dtype=int)), ('family', fam), ('genus', gen)):
        P = [combo(perm_within(M, g, rng)) for _ in range(100)]; d = np.array([len(np.unique(p)) for p in P]); hn = np.mean([H(p) for p in P])
        r['ratio_' + name] = obs / d.mean(); r[f'ratio_{name}_lo'] = obs / np.percentile(d, 97.5); r[f'ratio_{name}_hi'] = obs / np.percentile(d, 2.5); r['effective_forms_ratio_' + name] = 2 ** (h - hn)
    return r
rows = []
for tr in (['habit', 'life_span', 'leaf_shape', 'fruit_type'], ['habit', 'leaf_shape', 'leaf_margin', 'flower_colour', 'fruit_type'], ['habit', 'leaf_shape', 'fruit_type'], ['habit', 'fruit_type', 'leaf_texture', 'inflorescence'],
           ['leaf_shape', 'leaf_apex', 'leaf_base', 'leaf_margin'], ['flower_colour', 'fruit_colour', 'fruit_shape']):
    for coding in ('state', 'state_r'):
        W = wide(lab, tr, col=coding).dropna(); M = np.column_stack([pd.factorize(W[t])[0] for t in tr])
        rows.append(combos(M, codes(meta.family.reindex(W.index).values), codes(meta.genus.reindex(W.index).values), f'flora ({coding}): ' + '+'.join(tr)))
A = pd.read_parquet(D + '/data/austraits_cat.parquet'); A = A.assign(value=A.value.str.split(' ')).explode('value')
gf = {'herb': 'herb', 'graminoid': 'herb', 'shrub': 'shrub', 'subshrub': 'shrub', 'tree': 'tree', 'mallee': 'tree', 'climber': 'climber', 'climber_herbaceous': 'climber', 'climber_woody': 'climber', 'fern': 'herb', 'palmoid': 'tree'}
A.loc[A.trait_name == 'plant_growth_form', 'value'] = A.value[A.trait_name == 'plant_growth_form'].map(gf)
A = A.dropna(subset=['value']); cnt = A.groupby(['trait_name', 'taxon_name', 'value']).size().reset_index(name='c').sort_values('c', ascending=False).drop_duplicates(['trait_name', 'taxon_name'])
keep = cnt.groupby(['trait_name', 'value']).size(); keep = keep[keep >= 100].reset_index()[['trait_name', 'value']]; cnt = cnt.merge(keep); WA = cnt.pivot(index='taxon_name', columns='trait_name', values='value')
tx = pd.read_csv(TV + '/external/austraits/data/austraits-7.0.0/taxa.csv', dtype=str).drop_duplicates('taxon_name').set_index('taxon_name'); WA = WA[WA.index.isin(tx.index[tx.taxon_rank.str.lower() == 'species'])]
for tr in (['plant_growth_form', 'life_history', 'leaf_shape', 'fruit_type'], ['plant_growth_form', 'leaf_shape', 'leaf_margin', 'flower_colour', 'fruit_type'], ['plant_growth_form', 'leaf_shape', 'fruit_type'],
           ['leaf_shape', 'leaf_margin', 'leaf_phyllotaxis', 'leaf_compoundness'], ['flower_colour', 'fruit_colour', 'fruit_type']):
    X = WA[tr].dropna()
    if len(X) < 500: continue
    M = np.column_stack([pd.factorize(X[t])[0] for t in tr]); rows.append(combos(M, codes(tx.family.reindex(X.index).fillna('?').values), codes(tx.genus.reindex(X.index).fillna('?').values), 'AusTraits (growth form in 4 classes): ' + '+'.join(tr)))
pd.DataFrame(rows).to_csv(D + '/out/calib_combos_matched.tsv', sep='\t', index=False, float_format='%.4f'); pd.set_option('display.width', 280, 'display.max_colwidth', 90); print(pd.DataFrame(rows).drop(columns=['ratio_all_lo', 'ratio_all_hi', 'ratio_genus_lo', 'ratio_genus_hi']).round(3).to_string())
