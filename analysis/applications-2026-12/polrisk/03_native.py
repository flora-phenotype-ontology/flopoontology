"""Rerun of the naturalisation test with visitor records restricted to the native range of each plant (records with coordinates)."""
import sys, gzip, csv, io, json, re, collections, numpy as np, pandas as pd, shapely, statsmodels.api as sm
from statsmodels.discrete.conditional_models import ConditionalLogit
src = open('../pollinators/01_globi.py').read().split('# ---- stream GloBI')[0].replace('SRC = sys.argv[1]', '')
exec(src)
R = 'REPO/'
gj = json.load(open(R + 'config/wgsrpd-level3.geojson')); geoms = [shapely.geometry.shape(f['geometry']) for f in gj['features']]; codes = [f['properties']['code'] for f in gj['features']]; tree = shapely.STRtree(geoms)
nm = pd.read_csv(WCVP, sep='|', usecols=['plant_name_id', 'taxon_rank', 'taxon_status', 'taxon_name'], dtype=str); nm = nm[(nm.taxon_rank == 'Species') & (nm.taxon_status == 'Accepted')]
ds = pd.read_csv(R + 'local-corpora/wcvp/raw/wcvp_distribution.csv', sep='|', dtype=str); ds = ds[(ds.introduced == '0') & (ds.location_doubtful == '0')].merge(nm[['plant_name_id', 'taxon_name']], on='plant_name_id')
native = ds.groupby('taxon_name').area_code_l3.agg(set).to_dict()
G = {'bee': 'bee', 'other_hymenoptera': 'ohym', 'syrphid': 'fly', 'fly': 'fly', 'butterfly': 'lep', 'moth': 'lep', 'lepidoptera_unspecified': 'lep', 'beetle': 'beetle', 'bird': 'bird', 'hummingbird': 'bird', 'bat': 'bat'}
f = io.TextIOWrapper(gzip.open('../pollin/data/globi-pollination.tsv.gz', 'rb'), encoding='utf-8', errors='replace', newline=''); rd = csv.reader(f, delimiter='\t', quoting=csv.QUOTE_NONE); h = next(rd); ix = {c: h.index(c) for c in h}
FWD = {'pollinates', 'visitsFlowersOf'}; REV = {'pollinatedBy', 'flowersVisitedBy'}; cache = {}; reg = {}; st = collections.Counter(); rec = []
for r in rd:
    if len(r) < len(h): continue
    it = r[ix['interactionTypeName']]
    if it in FWD: p, a = 'source', 'target'
    elif it in REV: p, a = 'target', 'source'
    else: continue
    if r[ix[p + 'TaxonKingdomName']] not in ('Metazoa', 'Animalia', ''): continue
    pn = r[ix[a + 'TaxonSpeciesName']] or r[ix[a + 'TaxonName']]
    if pn not in cache: cache[pn] = match(pn)
    m = cache[pn]
    if m is None: continue
    st['matched'] += 1
    try: la = float(r[ix['decimalLatitude']]); lo = float(r[ix['decimalLongitude']])
    except ValueError: st['no coordinates'] += 1; continue
    k = (round(la, 2), round(lo, 2))
    if k not in reg:
        pt = shapely.Point(lo, la); c = [i for i in tree.query(pt) if geoms[i].contains(pt)]
        if not c: i = tree.nearest(pt); c = [i] if geoms[i].distance(pt) < 0.2 else []
        reg[k] = codes[c[0]] if c else None
    if reg[k] is None: st['no region'] += 1; continue
    nat = native.get(m[0])
    if nat is None: st['no range'] += 1; continue
    where = 'native' if reg[k] in nat else 'elsewhere'; st[where] += 1
    g = G.get(group(r[ix[p + 'TaxonClassName']], r[ix[p + 'TaxonOrderName']], r[ix[p + 'TaxonFamilyName']]))
    doi = r[ix['referenceDoi']].strip(); cit = r[ix['referenceCitation']].strip(); study = doi.lower() or re.sub(r'\W+', ' ', cit.lower())[:120] or r[ix['sourceNamespace']]
    rec.append((m[0], where, g, study, r[ix[p + 'TaxonSpeciesName']] or r[ix[p + 'TaxonName']]))
print(dict(st)); d = pd.DataFrame(rec, columns=['taxon', 'where', 'g', 'study', 'pol'])
t = pd.read_csv('table.tsv', sep='\t', usecols=['taxon', 'family', 'genus', 'naturalised', 'glonaf', 'log_native', 'abslat'])
def feats(z):
    a = z.groupby('taxon').agg(n_records=('pol', 'size'), n_studies=('study', 'nunique'), n_taxa=('pol', 'nunique')); a['ngroups'] = z.dropna(subset=['g']).groupby('taxon').g.nunique(); a['ngroups'] = a.ngroups.fillna(0)
    a['log_records'] = np.log10(a.n_records); a['log_studies'] = np.log10(a.n_studies); return a.reset_index().merge(t, on='taxon')
def models(a, tag):
    for y in ('naturalised', 'glonaf'):
        z = a.dropna(subset=[y, 'log_native', 'abslat']).copy(); X0 = sm.add_constant(z[['log_records', 'log_studies']]); z['gen'] = sm.OLS(z.ngroups, X0).fit().resid; z['gen'] /= z.gen.std()
        X = z[['gen', 'log_studies', 'log_records', 'log_native', 'abslat']]; m = sm.Logit(z[y], sm.add_constant(X)).fit(disp=0); ci = np.exp(m.conf_int().loc['gen'])
        k = z[z.groupby('genus')[y].transform('nunique') == 2]; c = ConditionalLogit(k[y], k[X.columns], groups=k.genus).fit(disp=0); cc = np.exp(c.conf_int().loc['gen'])
        print(f'{tag:28s} {y:11s} n {len(z)} events {int(z[y].sum())}: OR {np.exp(m.params["gen"]):.2f} ({ci[0]:.2f}-{ci[1]:.2f}); within genus n {len(k)}: {np.exp(c.params["gen"]):.2f} ({cc[0]:.2f}-{cc[1]:.2f})')
models(feats(d), 'all records with coordinates'); n = feats(d[d['where'] == 'native']); n.to_csv('native_table.tsv', sep='\t', index=False); models(n, 'native-range records only'); models(n[n.n_studies >= 3], 'native only, 3+ studies')
