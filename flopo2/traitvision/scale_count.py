"""How many species and photographs a full iNaturalist run would cover (one pass over the observation table).

    python -m flopo2.traitvision.scale_count local-corpora/trait-vision   # -> scaleup/species-counts.tsv, scaleup/summary.json

Vascular plants (Tracheophyta), research-grade observations with coordinates; subspecies, varieties and forms are counted with
their species. For each species: observations, observers, whether the floras give it trait labels (labels-v5.tsv, by name),
and whether photographs of it are already embedded (inat-photos-v3-all.tsv).
"""
import collections, csv, gzip, json, sys
from pathlib import Path
from .inat_select import stream

H = Path(sys.argv[1]); out = H / 'scaleup'; out.mkdir(exist_ok=True)
species = {}       # taxon id -> (species taxon id)
name = {}
rows = []
with gzip.open(H / 'inat-taxa.csv.gz', 'rt') as f:
    for r in csv.DictReader(f, delimiter='\t'):
        rows.append(r)
        if r['rank'] == 'species':
            name[r['taxon_id']] = r['name']
for r in rows:
    anc = r['ancestry'].split('/')
    if '211194' not in anc or r['active'] != 'true':
        continue
    if r['rank'] == 'species':
        species[r['taxon_id']] = r['taxon_id']
    elif r['rank'] in ('subspecies', 'variety', 'form'):
        sp = next((a for a in reversed(anc) if a in name), None)
        if sp:
            species[r['taxon_id']] = sp
del rows
n = collections.Counter(); observers = collections.defaultdict(set)
for k, r in enumerate(stream('observations')):
    sp = species.get(r['taxon_id'])
    if sp is None or r['quality_grade'] != 'research' or not r['latitude'] or not r['longitude']:
        continue
    n[sp] += 1
    if len(observers[sp]) < 200:
        observers[sp].add(r['observer_id'])
labelled = {r['taxon'] for r in csv.DictReader(open(H / 'labels-v5.tsv'), delimiter='\t')}
have = {r['taxon'] for r in csv.DictReader(open(H / 'inat-photos-v3-all.tsv'), delimiter='\t')}
with open(out / 'species-counts.tsv', 'w') as f:
    f.write('inat_taxon_id\tname\tobservations\tobservers (capped at 200)\tflora labels\tphotographs embedded\n')
    for sp, c in n.most_common():
        f.write(f"{sp}\t{name[sp]}\t{c}\t{len(observers[sp])}\t{int(name[sp] in labelled)}\t{int(name[sp] in have)}\n")
c = list(n.values()); names = [name[s] for s in n]
S = {'species with a research-grade observation': len(n), 'observations': sum(c),
     'species by observations': {f'at least {t}': sum(x >= t for x in c) for t in (1, 5, 20, 64, 200, 500, 1000, 5000)},
     'with flora labels': sum(x in labelled for x in names), 'already embedded': sum(x in have for x in names),
     'not embedded': sum(x not in have for x in names),
     'not embedded, with flora labels': sum(x not in have and x in labelled for x in names),
     'not embedded, without flora labels': sum(x not in have and x not in labelled for x in names),
     'photographs, breadth (up to 64 per species not yet embedded)': sum(min(n[s], 64) for s in n if name[s] not in have),
     'photographs, breadth (up to 64 per species, all)': sum(min(x, 64) for x in c),
     'photographs, depth (up to 1000 per species with 500 or more)': sum(min(x, 1000) for x in c if x >= 500),
     'photographs, depth (up to 1000 per species with 200 or more)': sum(min(x, 1000) for x in c if x >= 200)}
(out / 'summary.json').write_text(json.dumps(S, indent=1) + '\n'); print(json.dumps(S, indent=1))
