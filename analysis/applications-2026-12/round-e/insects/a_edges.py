"""GloBI flower-visit records (snapshot 2026-12-10; pollinates / visitsFlowersOf and reverses) of bees and hoverflies:
insect species x plant species (WCVP accepted binomial) with numbers of records and studies -> flower_edges.tsv"""
import gzip, csv, io, re, collections, pandas as pd
csv.field_size_limit(10**9)
SRC = '/home/leechuck/tmp/paper-d/pollin/data/globi-pollination.tsv.gz'
WCVP = '/mnt/data2/leechuck/flopoontology/local-corpora/wcvp/raw/wcvp_names.csv'
FAM = {'Apidae', 'Halictidae', 'Andrenidae', 'Megachilidae', 'Colletidae', 'Melittidae', 'Syrphidae'}
w = pd.read_csv(WCVP, sep='|', usecols=['plant_name_id', 'taxon_rank', 'taxon_status', 'taxon_name', 'accepted_plant_name_id'], dtype=str)
byid = w.set_index('plant_name_id')
def binom(n):
    p = str(n).split(); return ' '.join(p[:2]) if len(p) >= 2 else None
w = w[w.taxon_rank.isin(['Species', 'Subspecies', 'Variety', 'Form'])]; acc = byid.reindex(w.accepted_plant_name_id.values); accname = [binom(n) for n in acc.taxon_name.values]
tmp = collections.defaultdict(set)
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
    n = re.sub(r'\b(cf|aff)\.?\s', '', re.sub('[×]', ' ', name).strip()); b = binom(n)
    return accepted.get(b[0].upper() + b[1:]) if b else None
f = io.TextIOWrapper(gzip.open(SRC, 'rb'), encoding='utf-8', errors='replace', newline=''); rd = csv.reader(f, delimiter='\t', quoting=csv.QUOTE_NONE); h = next(rd); ix = {c: i for i, c in enumerate(h)}
FWD = {'pollinates', 'visitsFlowersOf'}; REV = {'pollinatedBy', 'flowersVisitedBy'}; cache = {}; rows = {}; st = collections.Counter()
try:
    for r in rd:
        if len(r) < len(h): continue
        it = r[ix['interactionTypeName']]
        if it in FWD: p, a = 'source', 'target'
        elif it in REV: p, a = 'target', 'source'
        else: continue
        fam = r[ix[p + 'TaxonFamilyName']]
        if fam not in FAM: continue
        st['rows'] += 1; sp = r[ix[p + 'TaxonSpeciesName']]
        if not sp or len(sp.split()) != 2: st['insect not a species'] += 1; continue
        pn = r[ix[a + 'TaxonSpeciesName']] or r[ix[a + 'TaxonName']]
        if pn not in cache: cache[pn] = match(pn)
        m = cache[pn]
        if m is None: st['plant not a WCVP species'] += 1; continue
        doi = r[ix['referenceDoi']].strip(); cit = r[ix['referenceCitation']].strip(); ns = r[ix['sourceNamespace']]
        study = ns if ('inaturalist' in ns.lower() or not (doi or cit)) else (doi.lower() or re.sub(r'\W+', ' ', cit.lower())[:120])
        d = rows.setdefault((sp, fam, m), [0, set()]); d[0] += 1; d[1].add(study); st['kept'] += 1
except EOFError: st['TRUNCATED'] = 1
o = pd.DataFrame([dict(species=k[0], family=k[1], plant=k[2], records=v[0], studies=len(v[1])) for k, v in rows.items()]); o.to_csv('flower_edges.tsv', sep='\t', index=False)
print(dict(st)); print(len(o), 'edges;', o.species.nunique(), 'insects;', o.plant.nunique(), 'plants'); print(o.groupby('family').agg(edges=('plant', 'size'), insects=('species', 'nunique'), plants=('plant', 'nunique')))
