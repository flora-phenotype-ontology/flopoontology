"""iNaturalist bulk run: grid-cell maps of a trait's predicted values for the website (photo-trait map).

    python bulk_map.py BASE TAXA OUT [--trait flower_colour] [--cell 1.0] [--min-photos 1]

Reads BASE/pfold/batch-*.npz (bulk_photo_fold.py) and the manifests. A photograph counts for a flower trait when the
flowering score is >= 0.5, for a fruit trait when the fruiting score is; other traits use every photograph. Photographs
are summed per taxon and grid cell (cell degrees, south-west corner): number of photographs and the mean probability of
every value. Writes OUT/TRAIT/:
  world.json          all photographs, per cell
  f/FAMILY.json       the family, per cell, and its genera
  g/GENUS.json        the genus, per cell, and every species of it, per cell
  index.json          values, cell size, batches, and [name, rank, family, photographs, cells] for every taxon (search)
A cell is [south, west, photographs, share of each value in per cent]. Every file is written gzip-compressed (NAME.json.gz;
nginx serves it with gzip_static). TRAIT may also be a number: the trait at that position in the heads' trait list
(for a Slurm array, 0-based).
"""
import argparse, csv, gzip, json, os, re
from pathlib import Path
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument('base', type=Path); ap.add_argument('taxa'); ap.add_argument('out', type=Path)
ap.add_argument('--trait', default='flower_colour'); ap.add_argument('--limit', type=int, default=0, help='first N batches only (test)'); ap.add_argument('--cell', type=float, default=1.0); ap.add_argument('--skip-index', action='store_true', help='no index file (a finer layer of the same maps)')
a = ap.parse_args()
if a.trait.isdigit():
    a.trait = sorted(json.loads((a.base / 'fold-heads' / 'fold-config.json').read_text())['traits'])[int(a.trait)]
print('trait', a.trait, flush=True)
FLOWER = {'flower_colour', 'corolla_shape', 'flower_position', 'inflorescence'}
FRUIT = {'fruit_colour', 'fruit_shape', 'fruit_type'}
NLON = int(round(360 / a.cell)); NLAT = int(round(180 / a.cell))

# family of every iNaturalist taxon via its ancestry
rank, name, anc = {}, {}, {}
with gzip.open(a.taxa, 'rt') as f:
    for r in csv.DictReader(f, delimiter='\t'):
        rank[r['taxon_id']] = r['rank']; name[r['taxon_id']] = r['name']; anc[r['taxon_id']] = r['ancestry']
family_of = {}

def family(tid):
    if tid not in family_of:
        fam = [x for x in anc.get(tid, '').split('/') if rank.get(x) == 'family']
        family_of[tid] = name[fam[0]] if fam else 'unplaced'
    return family_of[tid]

def reduce(k, c, s):
    u, inv = np.unique(k, return_inverse=True)
    cc = np.bincount(inv, weights=c, minlength=len(u)); ss = np.zeros((len(u), s.shape[1])); np.add.at(ss, inv, s)
    return u, cc, ss

species, sp_index, sp_family = [], {}, []
keys, counts, sums, used = [], [], [], []
classes = None
for b in sorted((a.base / 'pfold').glob('batch-[0-9][0-9][0-9][0-9].npz'))[:a.limit or None]:
    meta = {}
    for r in csv.DictReader(open(a.base / 'manifests' / (b.stem + '.tsv')), delimiter='\t'):
        if r['latitude'] and r['longitude']:
            meta[int(r['photo_id'])] = (r['taxon'], r['species_taxon_id'], float(r['latitude']), float(r['longitude']))
    z = np.load(b)
    classes = list(z['c_' + a.trait])
    p = z['p_' + a.trait]; ph = z['pheno']
    sel = ph[:, 0] >= 0.5 if a.trait in FLOWER else ph[:, 1] >= 0.5 if a.trait in FRUIT else np.ones(len(p), bool)
    rows, sidx, cidx = [], [], []
    for n, i in enumerate(z['photo_ids']):
        m = meta.get(int(i))
        if m is None or not sel[n]:
            continue
        t, sid, lat, lon = m
        if t not in sp_index:
            sp_index[t] = len(species); species.append(t); sp_family.append(family(sid))
        la = min(int((lat + 90) // a.cell), NLAT - 1); lo = min(int((lon + 180) // a.cell), NLON - 1)
        rows.append(n); sidx.append(sp_index[t]); cidx.append(la * NLON + lo)
    k = np.array(sidx, np.int64) * (NLAT * NLON) + np.array(cidx, np.int64)
    u, inv = np.unique(k, return_inverse=True)
    s = np.zeros((len(u), len(classes))); np.add.at(s, inv, p[rows].astype(np.float32))
    keys.append(u); counts.append(np.bincount(inv, minlength=len(u))); sums.append(s.astype(np.float32)); used.append(b.stem)
    if len(keys) >= 8:      # keep memory bounded: merge what has been read so far
        k_, c_, s_ = reduce(np.concatenate(keys), np.concatenate(counts), np.concatenate(sums))
        keys, counts, sums = [k_], [c_], [s_.astype(np.float32)]
    print(b.stem, len(rows), 'photographs used', flush=True)

K, C, S = reduce(np.concatenate(keys), np.concatenate(counts), np.concatenate(sums))
NC = NLAT * NLON
sp_of, cell_of = K // NC, K % NC

def encode(cell_ids, c, s):
    order = np.argsort(-c)
    return [[round(int(cell_ids[j]) // NLON * a.cell - 90, 4), round(int(cell_ids[j]) % NLON * a.cell - 180, 4), int(c[j])]
            + [int(round(100 * v / c[j])) for v in s[j]] for j in order]

def group(labels):
    """Sum species-level cells into the groups given by labels[species index] (array of group indices)."""
    g = np.asarray(labels)[sp_of]
    return reduce(g * NC + cell_of, C, S)

def dump(path, obj):
    tmp = path.with_name(path.name + '.json.gz.tmp')
    with gzip.open(tmp, 'wt', compresslevel=9) as f:
        json.dump(obj, f, separators=(',', ':'))
    os.replace(tmp, path.with_name(path.name + '.json.gz'))

safe = lambda n: re.sub(r'[^A-Za-z0-9._-]', '_', n)
T = a.out / a.trait; (T / 'g').mkdir(parents=True, exist_ok=True); (T / 'f').mkdir(parents=True, exist_ok=True)
genera = sorted({s.split()[0] for s in species}); g_index = {g: n for n, g in enumerate(genera)}
families = sorted(set(sp_family)); f_index = {f: n for n, f in enumerate(families)}
sp_genus = np.array([g_index[s.split()[0]] for s in species]); sp_fam = np.array([f_index[f] for f in sp_family])
genus_family = {}
for s, f in zip(species, sp_family):
    genus_family.setdefault(s.split()[0], f)

index = []
wk, wc, ws = reduce(cell_of, C, S)
dump(T / 'world', {'values': classes, 'cell': a.cell, 'cells': encode(wk, wc, ws)})

gk, gc, gs = group(sp_genus); g_of = gk // NC
fk, fc, fs = group(sp_fam); f_of = fk // NC
order = np.argsort(sp_of, kind='stable'); bounds = np.searchsorted(sp_of[order], np.arange(len(species) + 1))
sp_cells = {n: order[bounds[n]:bounds[n + 1]] for n in range(len(species))}
by_genus = {}
for n, s in enumerate(species):
    by_genus.setdefault(s.split()[0], []).append(n)
for gname, gi in g_index.items():
    j = np.flatnonzero(g_of == gi)
    doc = {'name': gname, 'rank': 'genus', 'family': genus_family[gname], 'values': classes, 'cell': a.cell,
           'cells': encode(gk[j] % NC, gc[j], gs[j]), 'species': {}}
    for n in by_genus[gname]:
        jj = sp_cells[n]
        doc['species'][species[n]] = encode(cell_of[jj], C[jj], S[jj])
        index.append([species[n], 'species', sp_family[n], int(C[jj].sum()), len(jj)])
    dump(T / 'g' / safe(gname), doc)
    index.append([gname, 'genus', genus_family[gname], int(gc[j].sum()), len(j)])
for fname, fi in f_index.items():
    j = np.flatnonzero(f_of == fi)
    gen = sorted(g for g, f in genus_family.items() if f == fname)
    dump(T / 'f' / safe(fname), {'name': fname, 'rank': 'family', 'values': classes, 'cell': a.cell,
                                 'cells': encode(fk[j] % NC, fc[j], fs[j]), 'genera': gen})
    index.append([fname, 'family', fname, int(fc[j].sum()), len(j)])
index.sort(key=lambda r: -r[3])
if not a.skip_index:
    dump(T / 'index', {'trait': a.trait, 'values': classes, 'cell': a.cell, 'batches': used, 'photographs': int(C.sum()), 'taxa': index})
print('species', len(species), 'genera', len(genera), 'families', len(families), 'photographs', int(C.sum()))
