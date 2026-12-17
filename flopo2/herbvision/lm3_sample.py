"""Sample of stored sheets for the LeafMachine3 comparison: species with a flora leaf length, a few sheets each.

    lm3_sample.py PILOT.tsv DONE.tsv MEASURES.tsv SHARD_DIR OUT_DIR [--species 3000] [--per 5] [--seed 0]

Writes OUT_DIR/images/GBIFID.jpg (copied out of the tar files) and OUT_DIR/sample.tsv (gbifID, taxon).
"""
import argparse, collections, csv, os, random, tarfile

ap = argparse.ArgumentParser()
ap.add_argument('pilot'); ap.add_argument('done'); ap.add_argument('measures'); ap.add_argument('shards'); ap.add_argument('out')
ap.add_argument('--species', type=int, default=3000); ap.add_argument('--per', type=int, default=5); ap.add_argument('--seed', type=int, default=0)
a = ap.parse_args()
has = {r['taxon'] for r in csv.DictReader(open(a.measures), delimiter='\t', quoting=csv.QUOTE_NONE) if r['trait'] == 'leaf_length'}
shard = {}
for line in open(a.done):
    p = line.rstrip('\n').split('\t')
    if len(p) > 2 and p[1] == 'ok':
        shard[p[0]] = p[2]
by = collections.defaultdict(list)
for r in csv.DictReader(open(a.pilot), delimiter='\t', quoting=csv.QUOTE_NONE):
    if r['taxon'] in has and r['gbifID'] in shard:
        by[r['taxon']].append(r['gbifID'])
rng = random.Random(a.seed)
taxa = sorted(by); rng.shuffle(taxa)
want = collections.defaultdict(dict)
for t in taxa[:a.species]:
    for g in rng.sample(by[t], min(a.per, len(by[t]))):
        want[shard[g]][g + '.jpg'] = t
os.makedirs(os.path.join(a.out, 'images'), exist_ok=True)
n = 0
with open(os.path.join(a.out, 'sample.tsv'), 'w') as o:
    for s in sorted(want):
        name = s if s.endswith('.tar') else s + '.tar'
        path = os.path.join(a.shards, os.path.basename(name))
        if not os.path.exists(path):
            continue
        try:
            with tarfile.open(path) as tar:
                for m in tar:
                    if m.name in want[s]:
                        open(os.path.join(a.out, 'images', m.name), 'wb').write(tar.extractfile(m).read())
                        o.write(m.name[:-4] + '\t' + want[s][m.name] + '\n'); n += 1
        except tarfile.ReadError:                              # a tar that is still being written, or was cut by a restart
            pass
        print(s, n, flush=True)
print('sheets', n, 'species', min(a.species, len(taxa)))
