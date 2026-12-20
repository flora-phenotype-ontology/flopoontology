"""Species covariates: WCVP family, life form, climate, native range (continent, botanical countries), flora coverage of the
native range, photographs, sheets, training status."""
import csv, gzip, collections, re, subprocess, io
import pandas as pd, numpy as np
L = '/mnt/data2/leechuck/flopoontology/local-corpora/'
csv.field_size_limit(10**9)
names = pd.read_csv(L + 'wcvp/raw/wcvp_names.csv', sep='|', quoting=3, dtype=str,
                    usecols=['plant_name_id', 'taxon_rank', 'taxon_status', 'family', 'genus', 'lifeform_description', 'climate_description', 'taxon_name'])
names = names[(names.taxon_status == 'Accepted') & (names.taxon_rank == 'Species')].drop_duplicates('taxon_name')
dist = pd.read_csv(L + 'wcvp/raw/wcvp_distribution.csv', sep='|', quoting=3, dtype=str)
dist = dist[(dist.introduced == '0') & (dist.extinct == '0') & (dist.location_doubtful == '0') & dist.area_code_l3.notna()]
dist = dist[dist.plant_name_id.isin(set(names.plant_name_id))].merge(names[['plant_name_id', 'taxon_name']], on='plant_name_id')
dist = dist.drop_duplicates(['taxon_name', 'area_code_l3'])
# flora coverage of each botanical country: share of its native species with a label from a regional flora (not WFO / POWO)
reg = set(); anylab = set()
for r in csv.DictReader(open(L + 'trait-vision/labels-v6.tsv'), delimiter='\t', quoting=csv.QUOTE_NONE):
    anylab.add(r['taxon'])
    if any(not (s == 'wfo' or s.startswith('powo')) for s in r['sources'].split('|') if s): reg.add(r['taxon'])
print('species with labels', len(anylab), 'from a regional flora', len(reg))
dist['reg'] = dist.taxon_name.isin(reg); dist['lab'] = dist.taxon_name.isin(anylab)
area = dist.groupby('area_code_l3').agg(native=('taxon_name', 'size'), cov_regional=('reg', 'mean'), cov_any=('lab', 'mean'),
                                         continent=('continent', 'first'), region=('region', 'first'), area=('area', 'first')).reset_index()
area.to_csv('data/area-coverage.tsv', sep='\t', index=False)
dist = dist.merge(area[['area_code_l3', 'cov_regional', 'cov_any']], on='area_code_l3')
g = dist.groupby('taxon_name')
sp = g.agg(n_areas=('area_code_l3', 'size'), cov_regional=('cov_regional_y' if 'cov_regional_y' in dist else 'cov_regional', 'mean'),
           cov_regional_max=('cov_regional', 'max'), cov_any=('cov_any', 'mean')).reset_index()
cont = dist.groupby(['taxon_name', 'continent']).size().reset_index(name='k').sort_values('k', ascending=False)
ncont = cont.groupby('taxon_name').size().rename('n_continents')
cont = cont.drop_duplicates('taxon_name')[['taxon_name', 'continent']]
sp = sp.merge(cont, on='taxon_name').merge(ncont, on='taxon_name')
sp = names[['taxon_name', 'family', 'genus', 'lifeform_description', 'climate_description']].merge(sp, on='taxon_name', how='left')
def gf(s):
    if not isinstance(s, str): return 'unknown'
    s = s.lower()
    for key, v in [('epiphyt', 'epiphyte'), ('climb', 'climber'), ('liana', 'climber'), ('succulent', 'succulent'), ('tree', 'tree'),
                   ('shrub', 'shrub'), ('annual', 'annual herb'), ('geophyte', 'geophyte'), ('hydro', 'aquatic'), ('helophyt', 'aquatic'),
                   ('bamboo', 'other'), ('perennial', 'perennial herb'), ('biennial', 'annual herb'), ('herb', 'perennial herb')]:
        if key in s: return v
    return 'other'
sp['growth'] = sp.lifeform_description.map(gf)
def cl(s):
    if not isinstance(s, str): return 'unknown'
    s = s.lower()
    if 'wet tropical' in s: return 'wet tropical'
    if 'seasonally dry tropical' in s: return 'seasonally dry tropical'
    if 'montane tropical' in s: return 'montane tropical'
    if 'subtropical' in s: return 'subtropical'
    if 'desert' in s: return 'desert or dry shrubland'
    if 'temperate' in s: return 'temperate'
    if 'subalpine' in s or 'subarctic' in s: return 'subalpine or subarctic'
    return 'unknown'
sp['climate'] = sp.climate_description.map(cl)
sp['tropical'] = sp.climate.isin(['wet tropical', 'seasonally dry tropical', 'montane tropical'])
# training status and photographs from the trait table (one trait is enough)
p = subprocess.Popen("zcat ~/tmp/trait-table/trait-table-final1-bc2.tsv.gz | awk -F'\\t' 'NR==1 || $6==\"habit\"' | cut -f1-9", shell=True, stdout=subprocess.PIPE, text=True)
tt = pd.read_csv(p.stdout, sep='\t')
tt = tt.sort_values('photographs', ascending=False).drop_duplicates('taxon')[['taxon', 'training_species', 'training_genus', 'head', 'photographs']]
sp = sp.merge(tt, left_on='taxon_name', right_on='taxon', how='outer')
sp['taxon'] = sp.taxon.fillna(sp.taxon_name)
sp['has_flora'] = sp.taxon.isin(anylab); sp['has_regional_flora'] = sp.taxon.isin(reg)
st = pd.read_csv(L + 'trait-vision/applications/species-traits.tsv', sep='\t', usecols=['taxon', 'abslat', 'mat', 'logmap'])
sp = sp.merge(st, on='taxon', how='left')
sp.drop(columns=['taxon_name']).to_parquet('data/species.parquet')
print(len(sp), sp.growth.value_counts().to_dict(), sp.climate.value_counts().to_dict(), sp.continent.value_counts().to_dict())
print(area.sort_values('native', ascending=False).head(30).to_string())
