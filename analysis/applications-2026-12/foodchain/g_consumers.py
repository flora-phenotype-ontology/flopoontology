"""Consumers per plant species from GloBI feeding records (eats, hasHost, parasiteOf, preysOn, dispersal), animals only."""
import pandas as pd, numpy as np, csv
d = pd.read_csv('globi-feeding.tsv.gz', sep='\t', quoting=csv.QUOTE_NONE, dtype=str, on_bad_lines='skip').fillna('')
d.columns = ['sN', 'sSp', 'sFam', 'sOrd', 'sCls', 'sK', 'sStage', 'sPart', 'type', 'tN', 'tSp', 'tFam', 'tOrd', 'tCls', 'tK', 'tStage', 'tPart', 'lat', 'lon', 'date', 'ref', 'srcCit', 'ns']
a = d[(d.tK == 'Plantae') & (d.sK == 'Animalia') & d.type.isin(['eats', 'hasHost', 'parasiteOf', 'preysOn'])]
p = pd.DataFrame({'plant': a.tSp.where(a.tSp != '', a.tN), 'cons': a.sSp.where(a.sSp != '', a.sN), 'cfam': a.sFam, 'cord': a.sOrd, 'ccls': a.sCls, 'type': a.type, 'part': a.tPart, 'stage': a.sStage, 'ns': a.ns, 'ref': a.ref})
b = d[(d.sK == 'Plantae') & (d.tK == 'Animalia') & (d.type == 'hasDispersalVector')]
p = pd.concat([p, pd.DataFrame({'plant': b.sSp.where(b.sSp != '', b.sN), 'cons': b.tSp.where(b.tSp != '', b.tN), 'cfam': b.tFam, 'cord': b.tOrd, 'ccls': b.tCls, 'type': 'disperses', 'part': '', 'stage': '', 'ns': b.ns, 'ref': b.ref})])
w = pd.read_csv('REPO/local-corpora/wcvp/raw/wcvp_names.csv', sep='|', usecols=['plant_name_id', 'taxon_rank', 'taxon_status', 'taxon_name', 'accepted_plant_name_id', 'family'], dtype=str)
sp = w[w.taxon_rank == 'Species']; acc = sp[sp.taxon_status == 'Accepted']; m = dict(zip(acc.taxon_name, acc.taxon_name)); byid = dict(zip(acc.plant_name_id, acc.taxon_name))
syn = sp[sp.taxon_status == 'Synonym'].assign(a=lambda x: x.accepted_plant_name_id.map(byid)).dropna(subset=['a']); u = syn.groupby('taxon_name').a.nunique()
for n, t in zip(syn.taxon_name, syn.a):
    if n not in m and u[n] == 1: m[n] = t
p['plant2'] = p.plant.str.split().str[:2].str.join(' '); p['taxon'] = p.plant2.map(m); n0 = len(p); p = p.dropna(subset=['taxon']); p = p[p.cons.str.contains(' ')]
def grp(r):
    if r.ccls == 'Aves': return 'bird'
    if r.ccls == 'Mammalia': return 'mammal'
    if r.cord == 'Lepidoptera': return 'lepidoptera'
    if r.ccls == 'Insecta': return 'other insect'
    return 'other animal'
k = p[['ccls', 'cord']].drop_duplicates(); k['group'] = k.apply(grp, axis=1); p = p.merge(k, on=['ccls', 'cord'])
print(n0, 'records with an animal consumer;', len(p), 'with a WCVP plant species and a consumer species;', p.taxon.nunique(), 'plant species;', p.cons.nunique(), 'consumer species')
print(p.groupby('group').agg(records=('cons', 'size'), consumers=('cons', 'nunique'), plants=('taxon', 'nunique')).to_string())
e = p.drop_duplicates(['taxon', 'cons', 'group']); e.to_csv('edges.tsv.gz', sep='\t', index=False)
c = e.groupby(['cons', 'group']).agg(n_plants=('taxon', 'nunique'), n_genera=('taxon', lambda x: x.str.split().str[0].nunique())).reset_index(); c.to_csv('consumers.tsv.gz', sep='\t', index=False)
print(c.groupby('group').agg(species=('cons', 'size'), one_plant=('n_plants', lambda x: (x == 1).mean()), one_genus=('n_genera', lambda x: (x == 1).mean()), median_plants=('n_plants', 'median')).round(2).to_string())
pl = e.pivot_table(index='taxon', columns='group', values='cons', aggfunc='nunique', fill_value=0).reset_index(); pl['records'] = pl.taxon.map(p.groupby('taxon').size()); pl['studies'] = pl.taxon.map(p.groupby('taxon').ref.nunique())
pl.to_csv('plants.tsv', sep='\t', index=False); print(pl.describe().round(1).loc[['mean', '50%', 'max']].to_string())
