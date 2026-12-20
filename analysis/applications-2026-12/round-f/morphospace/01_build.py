"""Species table and long label table. -> data/meta.parquet, data/labels.parquet, out/build_counts.tsv"""
from lib import *
lab = pd.read_csv(TV + '/labels-v6.tsv', sep='\t', dtype=str, keep_default_na=False)
lab = lab[lab.trait.isin(MAIN + BIASED + ['absent_spines', 'absent_petiole'])].copy()
# spines: merge absent_spines (absent -> spines absent)
# single state = globally most frequent state among the allowed ones (fixed rule, see hypotheses.md)
freq = {}
for t, a in zip(lab.trait, lab.allowed):
    for s in a.split('|'): freq[(t, s)] = freq.get((t, s), 0) + 1
lab['nstates'] = lab.allowed.str.count(r'\|') + 1
lab['state'] = [max(a.split('|'), key=lambda s: (freq[(t, s)], s)) for t, a in zip(lab.trait, lab.allowed)]
lab['reliability'] = lab.reliability.astype(float)
lab = lab[~lab.trait.isin(['absent_spines', 'absent_petiole'])]
lab = lab[['taxon', 'genus', 'family', 'trait', 'allowed', 'state', 'nstates', 'sources', 'reliability']]
# WCVP
W = R + '/local-corpora/wcvp/raw/'
n = pd.read_csv(W + 'wcvp_names.csv', sep='|', dtype=str, keep_default_na=False, quoting=3,
                usecols=['plant_name_id', 'taxon_rank', 'taxon_status', 'family', 'genus', 'first_published', 'lifeform_description', 'climate_description', 'taxon_name', 'basionym_plant_name_id'])
yr = n.first_published.str.extract(r'(\d{4})')[0].astype(float); n['year'] = yr
ymap = dict(zip(n.plant_name_id, n.year))
n['byear'] = [ymap.get(b, np.nan) if b else np.nan for b in n.basionym_plant_name_id]
n['year0'] = np.fmin(n.year, n.byear)          # year of the basionym where there is one
acc = n[(n.taxon_status == 'Accepted') & (n.taxon_rank == 'Species')].drop_duplicates('taxon_name')
d = pd.read_csv(W + 'wcvp_distribution.csv', sep='|', dtype=str, keep_default_na=False, quoting=3)
d = d[(d.introduced == '0') & (d.extinct == '0') & (d.location_doubtful == '0') & d.plant_name_id.isin(acc.plant_name_id)]
g = d.groupby('plant_name_id')
dist = pd.DataFrame({'n_areas': g.area_code_l3.nunique(), 'n_regions': g.region_code_l2.nunique(),
                     'continents': g.continent.agg(lambda s: '|'.join(sorted(set(s)))), 'regions': g.region.agg(lambda s: '|'.join(sorted(set(s))))})
acc = acc.merge(dist, left_on='plant_name_id', right_index=True, how='left')
sp = lab.groupby('taxon').agg(genus=('genus', 'first'), family=('family', 'first'), n_traits=('trait', 'nunique'), sources=('sources', lambda s: '|'.join(sorted(set('|'.join(s).split('|')))))).reset_index()
meta = sp.merge(acc[['taxon_name', 'family', 'year0', 'year', 'lifeform_description', 'climate_description', 'n_areas', 'n_regions', 'continents', 'regions']].rename(
    columns={'taxon_name': 'taxon', 'family': 'wfamily', 'climate_description': 'zone', 'lifeform_description': 'lifeform'}), on='taxon', how='left')
ms = pd.read_csv(TV + '/measure-labels-v4.tsv', sep='\t', usecols=['taxon', 'trait', 'log10_m'])
ms = ms[ms.trait.isin(['height', 'leaf_area', 'leaf_length', 'seed_length', 'fruit_length', 'petal_length', 'flower_diameter', 'n_flowers'])].pivot_table(index='taxon', columns='trait', values='log10_m')
meta = meta.merge(ms, left_on='taxon', right_index=True, how='left')
st = pd.read_csv(TV + '/applications/species-traits.tsv', sep='\t', usecols=['taxon', 'tip', 'mat', 'logmap', 'abslat'])
meta = meta.merge(st, on='taxon', how='left')
lf = meta.lifeform.fillna('').str.lower()
meta['woody_wcvp'] = np.where(lf == '', np.nan, lf.str.contains('tree|shrub|liana|bamboo').astype(float))
meta.to_parquet(D + '/data/meta.parquet'); lab.to_parquet(D + '/data/labels.parquet')
rows = [('species with a categorical flora value', len(meta)), ('matched to an accepted WCVP species', int(meta.wfamily.notna().sum())), ('with climate zone', int((meta.zone.fillna('') != '').sum())),
        ('with description year', int(meta.year0.notna().sum())), ('with native range', int(meta.n_areas.notna().sum())), ('families', meta.family.nunique()), ('genera', meta.genus.nunique()), ('labels', len(lab))]
for t in MAIN + BIASED: rows.append(('species with ' + t, int((lab.trait == t).sum())))
for k in SRC: rows.append(('labels from ' + k, int(srcmask(lab, k).sum())))
for s in ['height', 'leaf_area', 'seed_length', 'fruit_length', 'petal_length']: rows.append(('species with ' + s, int(meta[s].notna().sum())))
pd.DataFrame(rows, columns=['what', 'n']).to_csv(D + '/out/build_counts.tsv', sep='\t', index=False)
print(pd.DataFrame(rows).to_string()); print(meta.zone.value_counts(dropna=False)); print(lab.nstates.value_counts().head()); print(meta.n_traits.describe())
