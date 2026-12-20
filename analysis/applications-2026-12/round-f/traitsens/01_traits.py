"""Species trait table for the timing species: flora values (species table, labels-v6, atlas statements) and, separately, the predicted layer. -> data/traits.tsv
No outcome data are read here."""
import numpy as np, pandas as pd, sys
OUTF = sys.argv[2] if len(sys.argv) > 2 else 'data/traits.tsv'   # optional: argv[1] = TSV with columns sp, taxon (other species lists, e.g. herbarium sheets); argv[2] = output
TV = '/mnt/data2/leechuck/flopoontology/local-corpora/trait-vision/'
tax = pd.read_csv(sys.argv[1], sep='\t') if len(sys.argv) > 1 else pd.read_csv('/home/leechuck/tmp/paper-d/flowering/data/obs-taxa.tsv', sep='\t').drop_duplicates('species_taxon_id').rename(columns={'species_taxon_id': 'sp'})
st = pd.read_csv(TV + 'applications/species-traits.tsv', sep='\t', quotechar='\x07', usecols=['taxon', 'genus', 'family', 'growth', 'annual', 'height', 'seed_length', 'petal_length', 'flower_diameter', 'pale_flower'])
t = tax.merge(st, on='taxon', how='left'); t['genus'] = t.genus.fillna(t.taxon.str.split().str[0])
# family for species without a row in the species table: WCVP
miss = t.family.isna()
if miss.any():
    w = pd.read_csv('/mnt/data2/leechuck/flopoontology/local-corpora/wcvp/raw/wcvp_names.csv', sep='|', usecols=['family', 'genus', 'taxon_rank', 'taxon_status'], dtype=str, quoting=3)
    gf = w[w.taxon_status == 'Accepted'].drop_duplicates('genus').set_index('genus').family; t.loc[miss, 'family'] = t.loc[miss, 'genus'].map(gf)
print('species', len(t), 'with family', t.family.notna().sum(), 'growth', t.growth.value_counts(dropna=False).to_dict())
# ---- categorical flora values
L = pd.read_csv(TV + 'labels-v6.tsv', sep='\t', usecols=['taxon', 'trait', 'allowed'])
def lab(trait): return L[L.trait == trait].drop_duplicates('taxon').set_index('taxon').allowed
def cls(s, pos, neg):
    """1 if every allowed class is in pos, 0 if every one is in neg, else missing (mixed or other)."""
    def f(a):
        v = set(a.split('|'))
        return 1.0 if v <= pos else (0.0 if v <= neg else np.nan)
    return s.map(f)
cs = lab('corolla_shape'); t['f_corolla_shape'] = t.taxon.map(cs)
t['f_tubular'] = t.taxon.map(cls(cs, {'tubular', 'funnel', 'salverform', 'two-lipped', 'urn'}, {'rotate', 'bell'}))
t['f_tubular_strict'] = t.taxon.map(cls(cs, {'tubular', 'salverform', 'two-lipped'}, {'rotate'}))
fc = lab('flower_colour'); t['f_colour'] = t.taxon.map(fc)
t['f_beecolour'] = t.taxon.map(cls(fc, {'red', 'blue', 'purple', 'pink'}, {'white', 'yellow', 'green'}))        # pink grouped with the anthocyanin colours
t['f_redbluepurple'] = t.taxon.map(cls(fc, {'red', 'blue', 'purple'}, {'white', 'yellow'}))
t['f_green'] = t.taxon.map(cls(fc, {'green', 'brown'}, {'white', 'yellow', 'red', 'blue', 'purple', 'pink', 'orange'}))
lp = lab('leaf_persistence'); t['f_deciduous'] = t.taxon.map(cls(lp, {'deciduous'}, {'evergreen'}))
ls = lab('life_span'); t['f_annual_lab'] = t.taxon.map(cls(ls, {'annual'}, {'perennial'}))
hb = lab('habit'); t['f_habit'] = t.taxon.map(hb)
ap = lab('absent_petals'); t['f_petals_absent'] = t.taxon.map(cls(ap, {'absent'}, {'present'}))
# ---- atlas statements on entities and symmetry
A = pd.read_parquet('/mnt/data1/leechuck/paper-e/atlas/slim/all.parquet', columns=['taxon_name', 'status', 'entity_label', 'quality_label', 'negated', 'presence', 'high_m'])
A = A[(A.status != 'blocked') & A.taxon_name.isin(set(t.taxon))]; print('atlas statements on timing species', len(A), A.taxon_name.nunique())
A['e'] = A.entity_label.astype(str).str.lower(); A['q'] = A.quality_label.astype(str).str.lower(); print('presence values', A.presence.value_counts().head(6).to_dict())
neg = A.negated.astype(bool) | A.q.str.fullmatch('absent') | A.q.str.contains(r'\babsent\b') | A.presence.astype(str).str.lower().str.contains('absent')
P = A[~neg]; N = A[neg]
def has(ents): return set(P[P.e.isin(ents)].taxon_name)
def hasno(ents): return set(N[N.e.isin(ents)].taxon_name)
nst = A.groupby('taxon_name').size(); t['n_statements'] = t.taxon.map(nst).fillna(0).astype(int)
for nm, ents in [('bulb', ['bulb']), ('corm', ['corm']), ('tuber', ['tuber', 'subterranean shoot axis tuber', 'tuberous root tuber']), ('rhizome', ['rhizome']), ('stolon', ['stolon']), ('corolla_tube', ['corolla tube', 'perianth tube']), ('corolla', ['corolla', 'corolla tube', 'corolla lobe', 'petal', 'corolla limb']), ('spikelet', ['spikelet']), ('catkin', ['catkin inflorescence']), ('underground', ['root', 'rhizome', 'primary root', 'bulb', 'corm', 'tuber', 'stolon', 'shoot-borne root', 'rootstock'])]:
    s = has(ents); t['a_' + nm] = t.taxon.isin(s) * 1; print(nm, 'species', t['a_' + nm].sum())
fl = P[P.e.isin(['flower', 'corolla', 'perianth'])]
zy = set(fl[fl.q.str.contains('zygomorph|bilateral')].taxon_name); ac = set(fl[fl.q.str.contains('actinomorph|radial')].taxon_name)
t['a_zygo'] = np.where(t.taxon.isin(zy) & ~t.taxon.isin(ac), 1.0, np.where(t.taxon.isin(ac) & ~t.taxon.isin(zy), 0.0, np.nan)); print('symmetry statements', t.a_zygo.value_counts().to_dict())
tube = P[P.e.isin(['corolla tube', 'perianth tube']) & P.high_m.notna()].groupby('taxon_name').high_m.median(); t['a_tube_len'] = t.taxon.map(np.log10(tube.clip(lower=1e-4)))
# ---- derived classes (all fixed in hypotheses.md)
WINDFAM = {'Poaceae', 'Cyperaceae', 'Juncaceae', 'Typhaceae', 'Betulaceae', 'Fagaceae', 'Juglandaceae', 'Myricaceae', 'Ulmaceae', 'Cannabaceae', 'Urticaceae', 'Pinaceae', 'Cupressaceae', 'Taxaceae', 'Ephedraceae', 'Ginkgoaceae', 'Platanaceae', 'Casuarinaceae', 'Potamogetonaceae'}
WINDGEN = {'Plantago', 'Rumex', 'Artemisia', 'Ambrosia', 'Thalictrum', 'Populus', 'Fraxinus', 'Quercus', 'Carex', 'Chenopodium', 'Atriplex', 'Amaranthus', 'Salsola'}
t['wind_family'] = (t.family.isin(WINDFAM) | t.genus.isin(WINDGEN)) * 1.0; t.loc[t.family.isna(), 'wind_family'] = np.nan
t['wind_group'] = np.where(t.family.isin(['Poaceae', 'Cyperaceae', 'Juncaceae', 'Typhaceae']), 'graminoid', np.where((t.wind_family == 1) & t.family.isin(['Betulaceae', 'Fagaceae', 'Juglandaceae', 'Myricaceae', 'Ulmaceae', 'Platanaceae', 'Pinaceae', 'Cupressaceae', 'Taxaceae', 'Casuarinaceae']) | t.genus.isin(['Populus', 'Fraxinus']), 'wind tree', np.where(t.wind_family == 1, 'wind forb', 'animal')))
t['wind_form'] = ((t.a_spikelet == 1) | (t.a_catkin == 1) | (t.f_petals_absent == 1)) * 1.0; t.loc[t.n_statements < 10, 'wind_form'] = np.nan
t['woody'] = np.where(t.growth.isin(['tree', 'shrub', 'woody']), 1.0, np.where(t.growth == 'herb', 0.0, np.nan))
t['geophyte'] = ((t.a_bulb == 1) | (t.a_corm == 1) | (t.a_tuber == 1)) * 1.0
ZYFAM = {'Orchidaceae', 'Lamiaceae', 'Orobanchaceae', 'Scrophulariaceae', 'Plantaginaceae', 'Violaceae', 'Balsaminaceae', 'Lentibulariaceae', 'Phrymaceae', 'Acanthaceae', 'Gesneriaceae', 'Polygalaceae', 'Bignoniaceae', 'Fumariaceae'}
ACFAM = {'Rosaceae', 'Ranunculaceae', 'Brassicaceae', 'Caryophyllaceae', 'Apiaceae', 'Malvaceae', 'Onagraceae', 'Liliaceae', 'Boraginaceae', 'Primulaceae', 'Ericaceae', 'Saxifragaceae', 'Geraniaceae', 'Polemoniaceae', 'Solanaceae', 'Convolvulaceae', 'Rubiaceae', 'Gentianaceae', 'Hypericaceae', 'Crassulaceae', 'Cistaceae', 'Papaveraceae', 'Campanulaceae', 'Apocynaceae', 'Amaryllidaceae', 'Asparagaceae', 'Montiaceae', 'Polygonaceae', 'Cornaceae', 'Adoxaceae'}
t['zygo_family'] = np.where(t.family.isin(ZYFAM), 1.0, np.where(t.family.isin(ACFAM), 0.0, np.nan))               # coarse lineage-level version; exceptions inside families ignored
# ---- predicted layer (second layer, kept apart)
Pd = pd.read_csv(TV + 'predicted-layer/predicted-traits.tsv.gz', sep='\t', usecols=['taxon', 'trait', 'value', 'expected_accuracy', 'confidence']); Pd = Pd[Pd.taxon.isin(set(t.taxon)) & Pd.trait.isin(['corolla_shape', 'flower_colour', 'leaf_persistence', 'life_span', 'habit'])]
for tr in ['corolla_shape', 'flower_colour', 'leaf_persistence', 'life_span', 'habit']:
    z = Pd[Pd.trait == tr].drop_duplicates('taxon').set_index('taxon'); t['p_' + tr] = t.taxon.map(z.value); t['p_' + tr + '_conf'] = t.taxon.map(z.confidence)
t.to_csv(OUTF, sep='\t', index=False); print(t.notna().sum().to_string())
