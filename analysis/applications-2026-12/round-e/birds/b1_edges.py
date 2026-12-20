"""Bird x plant flower-visit records from the GloBI snapshot (2026-12-10), with coordinates and study, plants matched to WCVP accepted species.
Writes edges_records.tsv.gz (one row per record) and edges_pairs.tsv (one row per bird x plant)."""
import gzip, csv, io, re, collections, pandas as pd
csv.field_size_limit(10**9)
SRC = '/home/leechuck/tmp/paper-d/pollin/data/globi-pollination.tsv.gz'
WCVP = '/mnt/data2/leechuck/flopoontology/local-corpora/wcvp/raw/wcvp_names.csv'
w = pd.read_csv(WCVP, sep='|', usecols=['plant_name_id', 'taxon_rank', 'taxon_status', 'family', 'taxon_name', 'accepted_plant_name_id'], dtype=str)
byid = w.set_index('plant_name_id')
def binom(n):
    p = str(n).split(); return ' '.join(p[:2]) if len(p) >= 2 else None
w = w[w.taxon_rank.isin(['Species', 'Subspecies', 'Variety', 'Form'])]; acc = byid.reindex(w.accepted_plant_name_id.values)
accname = [binom(n) for n in acc.taxon_name.values]; tmp = collections.defaultdict(set)
for nm, st, an in zip(w.taxon_name.values, w.taxon_status.values, accname):
    b = binom(nm)
    if b and an and st in ('Accepted', 'Synonym'): tmp[b].add(an)
accsp = {binom(n) for n, s, r in zip(w.taxon_name.values, w.taxon_status.values, w.taxon_rank.values) if s == 'Accepted' and r == 'Species'}
accepted = {}
for b, s in tmp.items():
    if b in accsp: s = {x for x in s if x == b} or s
    if len(s) == 1: accepted[b] = next(iter(s))
def match(name):
    if not name: return None
    n = re.sub(r'[×]', ' ', name).strip(); n = re.sub(r'\b(cf|aff)\.?\s', '', n); b = binom(n)
    return accepted.get(b[0].upper() + b[1:]) if b else None
f = io.TextIOWrapper(gzip.open(SRC, 'rb'), encoding='utf-8', errors='replace', newline=''); rd = csv.reader(f, delimiter='\t', quoting=csv.QUOTE_NONE); h = next(rd); ix = {c: i for i, c in enumerate(h)}
FWD = {'pollinates', 'visitsFlowersOf'}; REV = {'pollinatedBy', 'flowersVisitedBy'}; out = gzip.open('edges_records.tsv.gz', 'wt'); out.write('bird\tbfam\tbord\tplant\ttype\tlat\tlon\tdate\tstudy\tns\n'); st = collections.Counter(); cache = {}
for r in rd:
    if len(r) < len(h): continue
    it = r[ix['interactionTypeName']]
    if it in FWD: a, p = 'source', 'target'
    elif it in REV: a, p = 'target', 'source'
    else: continue
    if r[ix[a + 'TaxonClassName']] != 'Aves': continue
    st['bird records'] += 1; b = r[ix[a + 'TaxonSpeciesName']]
    if not b or len(b.split()) != 2: st['bird not species'] += 1; continue
    pn = r[ix[p + 'TaxonSpeciesName']] or r[ix[p + 'TaxonName']]
    if pn not in cache: cache[pn] = match(pn)
    if cache[pn] is None: st['plant unmatched'] += 1; continue
    doi = r[ix['referenceDoi']].strip(); cit = r[ix['referenceCitation']].strip()
    study = ('doi:' + doi.lower().replace('https://doi.org/', '')) if doi else ('cit:' + re.sub(r'\W+', ' ', cit.lower())[:120]) if cit else 'ns:' + r[ix['sourceNamespace']]
    out.write('\t'.join([b, r[ix[a + 'TaxonFamilyName']], r[ix[a + 'TaxonOrderName']], cache[pn], 'pollinates' if it in ('pollinates', 'pollinatedBy') else 'visits', r[ix['decimalLatitude']], r[ix['decimalLongitude']], r[ix['eventDate']][:10], study, r[ix['sourceNamespace']]]) + '\n'); st['kept'] += 1
out.close(); print(dict(st))
d = pd.read_csv('edges_records.tsv.gz', sep='\t')
p = d.groupby(['bird', 'plant']).agg(bfam=('bfam', 'first'), records=('study', 'size'), studies=('study', 'nunique'), datasets=('ns', 'nunique'), with_coord=('lat', 'count'), pollinates=('type', lambda x: (x == 'pollinates').sum())).reset_index()
p.to_csv('edges_pairs.tsv', sep='\t', index=False); print(len(d), 'records', len(p), 'pairs', p.bird.nunique(), 'birds', p.plant.nunique(), 'plants'); print(d.ns.value_counts().head(15)); print((p.records >= 2).sum(), 'pairs with 2+ records', (p.studies >= 2).sum(), 'with 2+ studies', (p.with_coord > 0).sum(), 'with coordinates')
old = pd.read_csv('/home/leechuck/tmp/paper-d/foodchain/vert_flower_edges.tsv', sep='\t', names=['bird', 'plant']).drop_duplicates(); m = old.merge(p, on=['bird', 'plant'], how='left'); print('old edges', len(old), 'found here', m.records.notna().sum())
