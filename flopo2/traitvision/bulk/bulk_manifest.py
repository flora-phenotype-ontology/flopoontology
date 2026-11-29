"""All photographs of research-grade vascular plant observations in iNaturalist Open Data, as batches (standalone; IBEX).

    python bulk_manifest.py BASE [BATCH=1000000]

Reads BASE/meta/{taxa,observations,photos,observers}.csv.gz (the metadata tables as published; kept as they are).
Writes BASE/manifests/batch-NNNN.tsv and BASE/manifests/species.tsv. Subspecies, varieties and forms are filed under their
species; the taxon of the identification is kept. Batches come in two tiers: first every photograph of the species with
200 or fewer observations (the rare species), then the rest; inside a tier the photographs of one observation stay together
and observations are spread over the batches by a hash, so that each batch is a sample of the tier.
"""
import collections, csv, gzip, hashlib, sys
from pathlib import Path

BASE = Path(sys.argv[1]); BATCH = int(sys.argv[2]) if len(sys.argv) > 2 else 1_000_000
META, OUT = BASE / 'meta', BASE / 'manifests'; OUT.mkdir(exist_ok=True)
RARE = 200
csv.field_size_limit(1 << 30)


def table(name):
    with gzip.open(META / f'{name}.csv.gz', 'rt', newline='') as f:
        header = f.readline().rstrip('\n').split('\t')
        for line in f:
            yield dict(zip(header, line.rstrip('\n').split('\t')))


rows = list(table('taxa'))
name = {r['taxon_id']: r['name'] for r in rows if r['rank'] == 'species'}
species = {}
for r in rows:
    anc = r['ancestry'].split('/')
    if '211194' not in anc:           # Tracheophyta
        continue
    if r['rank'] == 'species':
        species[r['taxon_id']] = r['taxon_id']
    elif r['rank'] in ('subspecies', 'variety', 'form', 'hybrid'):
        sp = next((a for a in reversed(anc) if a in name), None)
        if sp:
            species[r['taxon_id']] = sp
del rows
print(len(set(species.values())), 'species of vascular plants in the taxon table', flush=True)

obs, count = {}, collections.Counter()
for k, r in enumerate(table('observations')):
    if k % 20_000_000 == 0:
        print(f'observations read: {k:,}; kept {len(obs):,}', flush=True)
    sp = species.get(r['taxon_id'])
    if sp is None or r['quality_grade'] != 'research':
        continue
    obs[r['observation_uuid']] = '\t'.join((r['observer_id'], r['observed_on'], r['latitude'], r['longitude'], r['taxon_id'], sp))
    count[sp] += 1
print(len(obs), 'observations of', len(count), 'species', flush=True)
with open(OUT / 'species.tsv', 'w') as f:
    f.write('inat_taxon_id\tname\tobservations\n')
    for sp, c in count.most_common():
        f.write(f'{sp}\t{name[sp]}\t{c}\n')

NB = 64
tmp = {(t, b): open(OUT / f'tmp-{t}-{b:02d}.tsv', 'w') for t in ('rare', 'rest') for b in range(NB)}
kept = 0
for k, r in enumerate(table('photos')):
    if k % 50_000_000 == 0:
        print(f'photos read: {k:,}; kept {kept:,}', flush=True)
    o = obs.get(r['observation_uuid'])
    if o is None:
        continue
    sp = o.rsplit('\t', 1)[1]
    b = int(hashlib.md5(r['observation_uuid'].encode()).hexdigest()[:8], 16) % NB
    tmp[('rare' if count[sp] <= RARE else 'rest', b)].write(
        '\t'.join((r['photo_id'], r['extension'], r['license'], r['width'], r['height'], r['position'], r['observation_uuid'], o, name[sp], str(count[sp]))) + '\n')
    kept += 1
for f in tmp.values():
    f.close()
print(kept, 'photographs', flush=True)
HEADER = 'photo_id\textension\tlicense\twidth\theight\tposition\tobservation_uuid\tobserver_id\tobserved_on\tlatitude\tlongitude\tinat_taxon_id\tspecies_taxon_id\ttaxon\tspecies_observations\n'
n, lines, out = 0, 0, None
with open(OUT / 'batches.tsv', 'w') as index:
    index.write('batch\ttier\tphotographs\n')
    for tier in ('rare', 'rest'):
        tier_start = n
        for b in range(NB):
            p = OUT / f'tmp-{tier}-{b:02d}.tsv'
            last = None
            with open(p) as f:
                for line in f:
                    uuid = line.split('\t', 7)[6]
                    if out is None or (lines >= BATCH and uuid != last):
                        if out:
                            out.close(); index.write(f'{n - 1:04d}\t{cur_tier}\t{lines}\n')
                        out = open(OUT / f'batch-{n:04d}.tsv', 'w'); out.write(HEADER); n += 1; lines = 0; cur_tier = tier
                    out.write(line); lines += 1; last = uuid
            p.unlink()
        if out:
            out.close(); index.write(f'{n - 1:04d}\t{cur_tier}\t{lines}\n'); out = None
print(n, 'batches', flush=True)
