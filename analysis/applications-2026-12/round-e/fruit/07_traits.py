"""Species table for the 'who' analysis: iNaturalist taxon id -> accepted name, family, fruit type (flora value; prediction where no flora value),
fleshy fruit, growth form, life cycle, seed length. Writes sp_traits.tsv."""
import numpy as np, pandas as pd, os
TV = '/mnt/data2/leechuck/flopoontology/local-corpora/trait-vision/'; tx = pd.read_csv(os.path.expanduser('~/tmp/paper-d/flowering/data/obs-taxa.tsv'), sep='\t').rename(columns={'species_taxon_id': 'sp'})
st = pd.read_csv(TV + 'applications/species-traits.tsv', sep='\t', usecols=['taxon', 'family', 'growth', 'annual', 'fleshy_fruit', 'seed_length', 'fruit_length', 'height'])
lab = pd.read_csv(TV + 'labels-v6.tsv', sep='\t', usecols=['taxon', 'family', 'trait', 'allowed']); ft = lab[lab.trait == 'fruit_type']; ft = ft[~ft.allowed.str.contains('|', regex=False)].rename(columns={'allowed': 'ftype_flora'})[['taxon', 'ftype_flora']]
fam = lab.drop_duplicates('taxon')[['taxon', 'family']].rename(columns={'family': 'family_lab'})
pr = pd.read_csv(TV + 'predicted-layer/predicted-traits.tsv.gz', sep='\t', usecols=['taxon', 'family', 'trait', 'value', 'expected_accuracy']); pf = pr[pr.trait == 'fruit_type'].rename(columns={'value': 'ftype_pred', 'expected_accuracy': 'ftype_acc', 'family': 'family_pred'})[['taxon', 'ftype_pred', 'ftype_acc', 'family_pred']]
pl = pr[pr.trait == 'life_span'].rename(columns={'value': 'life_pred'})[['taxon', 'life_pred']]; ph = pr[pr.trait == 'habit'].rename(columns={'value': 'habit_pred'})[['taxon', 'habit_pred']]
t = tx.merge(st, on='taxon', how='left').merge(ft, on='taxon', how='left').merge(pf, on='taxon', how='left').merge(pl, on='taxon', how='left').merge(ph, on='taxon', how='left').merge(fam, on='taxon', how='left')
t['family'] = t.family.fillna(t.family_lab).fillna(t.family_pred); t['ftype'] = t.ftype_flora.fillna(t.ftype_pred); t['ftype_src'] = np.where(t.ftype_flora.notna(), 'flora', np.where(t.ftype_pred.notna(), 'pred', ''))
FL = ['berry', 'drupe', 'pome']; t['fleshy_flora'] = t.fleshy_fruit.where(t.fleshy_fruit.isin([0, 1])); t['fleshy'] = t.fleshy_flora.fillna(t.ftype_pred.map(lambda v: np.nan if pd.isna(v) else float(v in FL)))
t.drop(columns=['family_lab', 'family_pred', 'fleshy_fruit']).to_csv('sp_traits.tsv', sep='\t', index=False); print(len(t), t.notna().sum().to_dict()); print(t.ftype_flora.value_counts().to_dict()); print(t.growth.value_counts().to_dict(), t.annual.value_counts().to_dict(), t.life_pred.value_counts().to_dict(), t.habit_pred.value_counts().to_dict())
