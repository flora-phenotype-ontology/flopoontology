"""Calibration of H1/H2: (a) the same statistics on binned size traits, (b) reliability of the flora values (two floras, same species) and corrected associations,
(c) replication on AusTraits (curated, Australia). -> out/calib_sizes.tsv, out/calib_reliability.tsv, out/aus_pairs.tsv, out/aus_summary.tsv, out/calib_combos.tsv"""
from lib import *
import json
rng = np.random.default_rng(8)
meta, lab = load(); meta = meta.set_index('taxon')
def pairs(W, fam, gen, kinds=None, minn=500):
    rows = []
    for t1, t2 in combinations(list(W.columns), 2):
        ok = W[t1].notna().values & W[t2].notna().values
        if ok.sum() < minn: continue
        a, sa = pd.factorize(W[t1].values[ok]); b, sb = pd.factorize(W[t2].values[ok]); r = dict(t1=t1, t2=t2, n=int(ok.sum()))
        for lev, g in (('all', np.zeros(ok.sum(), dtype=int)), ('family', codes(fam[ok])), ('genus', codes(gen[ok]))):
            r['V_' + lev] = assoc(a, b, g, len(sa), len(sb))[0]
        rows.append(r)
    return pd.DataFrame(rows)
def combos(M, fam, gen, tag):
    n = len(M); obs = len(np.unique(combo(M))); r = dict(set=tag, species=n, possible=int(np.prod(M.max(0) + 1)), occupied=obs)
    for name, g in (('all', np.zeros(n, dtype=int)), ('family', fam), ('genus', gen)):
        d = np.array([len(np.unique(combo(perm_within(M, g, rng)))) for _ in range(200)]); r['ratio_' + name] = obs / d.mean(); r[f'ratio_{name}_lo'] = obs / np.percentile(d, 97.5); r[f'ratio_{name}_hi'] = obs / np.percentile(d, 2.5)
    # multi-information: entropy of the joint against the permuted joint (bits), plug-in at the same n
    def H(c):
        p = np.unique(c, return_counts=True)[1] / len(c); return -(p * np.log2(p)).sum()
    h = H(combo(M)); r['entropy_bits'] = h
    for name, g in (('all', np.zeros(n, dtype=int)), ('family', fam), ('genus', gen)):
        hn = np.mean([H(combo(perm_within(M, g, rng))) for _ in range(50)]); r['entropy_null_' + name] = hn; r['effective_forms_ratio_' + name] = 2 ** (h - hn)
    return r
# (a) sizes binned into quartiles
SZ = ['height', 'leaf_area', 'seed_length', 'fruit_length', 'petal_length']
B = meta[SZ].apply(lambda s: pd.qcut(s, 4, labels=False)); 
for nb in (4,):
    vs = pairs(B, meta.family.values, meta.genus.values); vs['bins'] = nb
B2 = meta[SZ].apply(lambda s: pd.qcut(s, 2, labels=False)); v2 = pairs(B2, meta.family.values, meta.genus.values); v2['bins'] = 2
pd.concat([vs, v2]).to_csv(D + '/out/calib_sizes.tsv', sep='\t', index=False, float_format='%.4f')
print(pd.concat([vs, v2]).round(3).to_string())
crow = []
for tr in (['height', 'leaf_area', 'fruit_length'], ['height', 'leaf_area', 'fruit_length', 'seed_length'], ['height', 'leaf_area', 'fruit_length', 'petal_length']):
    X = B[tr].dropna().astype(int); crow.append(combos(X.values, codes(meta.family.reindex(X.index).values), codes(meta.genus.reindex(X.index).values), 'sizes in quartiles: ' + '+'.join(tr)))
for k in K:
    sp, M, ns = complete(lab, k); crow.append(combos(M, codes(meta.family.reindex(sp).values), codes(meta.genus.reindex(sp).values), f'categorical k{k}'))
# mixed: categorical k4 plus height and leaf area quartiles
sp, M, ns = complete(lab, 4); X = B.reindex(sp)[['height', 'leaf_area']]; ok = X.notna().all(axis=1).values
crow.append(combos(np.c_[M[ok], X.values[ok].astype(int)], codes(meta.family.reindex(sp[ok]).values), codes(meta.genus.reindex(sp[ok]).values), 'categorical k4 + height + leaf area quartiles'))
# (b) reliability
ag = json.load(open(TV + '/extraction-agreement.json')); rel = pd.DataFrame(ag).T
rel.to_csv(D + '/out/calib_reliability.tsv', sep='\t'); kap = rel.kappa.astype(float)
V = pd.read_csv(D + '/out/pairs_V.tsv', sep='\t'); V = V[V.set == 'all'].copy()
V['kappa_product'] = [np.sqrt(kap.get(a, np.nan) * kap.get(b, np.nan)) for a, b in zip(V.t1, V.t2)]
for lev in ('all', 'family', 'genus'): V['Vcorr_' + lev] = V['V_' + lev] / V.kappa_product
V.to_csv(D + '/out/pairs_V_corrected.tsv', sep='\t', index=False, float_format='%.4f')
print('kappa', kap.describe().round(3).to_dict()); print(V[['V_all', 'V_family', 'V_genus', 'Vcorr_all', 'Vcorr_family', 'Vcorr_genus']].describe().round(3))
# (c) AusTraits
A = pd.read_parquet(D + '/data/austraits_cat.parquet')
TR = {'plant_growth_form': 'veg', 'life_history': 'veg', 'leaf_shape': 'veg', 'leaf_margin': 'veg', 'leaf_phyllotaxis': 'veg', 'leaf_compoundness': 'veg', 'stem_growth_habit': 'veg', 'leaf_base_shape': 'veg', 'leaf_phenology': 'veg',
      'flower_colour': 'rep', 'fruit_type': 'rep', 'fruit_colour': 'rep', 'fruit_fleshiness': 'rep', 'fruit_dehiscence': 'rep', 'sex_type': 'rep', 'dispersal_syndrome': 'rep'}
A = A[A.trait_name.isin(TR)]; A = A.assign(value=A.value.str.split(' ')).explode('value')
cnt = A.groupby(['trait_name', 'taxon_name', 'value']).size().reset_index(name='c'); gf = A.groupby(['trait_name', 'value']).size().rename('g').reset_index(); cnt = cnt.merge(gf)
cnt = cnt.sort_values(['c', 'g'], ascending=False).drop_duplicates(['trait_name', 'taxon_name'])
# keep states with at least 100 species
keep = cnt.groupby(['trait_name', 'value']).size(); keep = keep[keep >= 100].reset_index()[['trait_name', 'value']]; cnt = cnt.merge(keep)
WA = cnt.pivot(index='taxon_name', columns='trait_name', values='value')
tx = pd.read_csv(TV + '/external/austraits/data/austraits-7.0.0/taxa.csv', dtype=str).drop_duplicates('taxon_name').set_index('taxon_name')
WA = WA[WA.index.isin(tx.index[tx.taxon_rank.str.lower() == 'species'])]; fam = tx.family.reindex(WA.index).fillna('?').values; gen = tx.genus.reindex(WA.index).fillna('?').values
print('AusTraits species', len(WA), WA.notna().sum().to_dict())
va = pairs(WA, fam, gen); va['kind'] = ['cross' if TR[a] != TR[b] else TR[a] for a, b in zip(va.t1, va.t2)]
# overlap with flora table excluded?  share of AusTraits species that also have flora values
va.to_csv(D + '/out/aus_pairs.tsv', sep='\t', index=False, float_format='%.4f')
# drop definitional pairs (fruit type/fleshiness/dehiscence/dispersal; growth form/life history handled as is)
defin = {'fruit_type', 'fruit_fleshiness', 'fruit_dehiscence', 'dispersal_syndrome'}
vb = va[~(va.t1.isin(defin) & va.t2.isin(defin))]
srow = []
for name, d in (('all pairs', va), ('without pairs among fruit type, fleshiness, dehiscence, dispersal', vb)):
    for lev in ('all', 'family', 'genus'):
        c = 'V_' + lev; srow.append(dict(pairs=name, level=lev, n_pairs=len(d), median=d[c].median(), median_veg=d[c][d.kind == 'veg'].median(), median_rep=d[c][d.kind == 'rep'].median(), median_cross=d[c][d.kind == 'cross'].median(), share_above_0_2=(d[c] > 0.2).mean()))
pd.DataFrame(srow).to_csv(D + '/out/aus_summary.tsv', sep='\t', index=False, float_format='%.4f'); print(pd.DataFrame(srow).round(3).to_string())
print(va.sort_values('V_family', ascending=False).head(12).round(3).to_string())
for tr in (['plant_growth_form', 'life_history', 'leaf_shape', 'fruit_type'], ['plant_growth_form', 'life_history', 'leaf_shape', 'fruit_type', 'leaf_compoundness', 'stem_growth_habit'], ['plant_growth_form', 'leaf_shape', 'leaf_margin', 'leaf_phyllotaxis', 'flower_colour', 'fruit_type']):
    X = WA[tr].dropna()
    if len(X) < 500: continue
    Mx = np.column_stack([pd.factorize(X[t])[0] for t in tr]); crow.append(combos(Mx, codes(tx.family.reindex(X.index).fillna('?').values), codes(tx.genus.reindex(X.index).fillna('?').values), 'AusTraits: ' + '+'.join(tr)))
pd.DataFrame(crow).to_csv(D + '/out/calib_combos.tsv', sep='\t', index=False, float_format='%.4f'); print(pd.DataFrame(crow).round(3).T.to_string())
# AusTraits species overlap with the flora table
print('AusTraits species also in flora table', int(WA.index.isin(meta.index).sum()))
