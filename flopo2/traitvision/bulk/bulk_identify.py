"""iNaturalist bulk run: species identification from the predicted traits, by the number of observations of the species.

    python bulk_identify.py BASE LABELS REGIONS LEVEL3 OUT.json [--per-bin 2000] [--seed 0]
      BASE    = flopo-inat (manifests/, pfold/ from bulk_photo_fold.py, fold-heads/fold-config.json)
      LABELS  = labels-v5.tsv (flora values per species and trait)
      REGIONS = taxon<TAB>regions (TDWG level-3 codes, WCVP distribution, native and introduced, '|'-separated)
      LEVEL3  = TDWG level-3 polygons (geojson)

The rule is the fixed rule of baseline_v2.py, categorical traits only: an observation (its photographs; flower traits
from the photographs with flowering >= 0.5, fruit traits fruiting >= 0.5, the rest from all) is scored against a
candidate by the sum over traits of log(sum_v p(v | photos) P(v | candidate) / P(v)), P(v | candidate) uniform over
the candidate's flora values; a trait the floras do not give for a candidate, or without a used photograph, is neutral.
Every photograph is predicted by the head trained without its genus (bulk_photo_fold.py), so the candidates are the
species of the observation's genus fold (fold = md5(genus) mod 5) that iNaturalist has photographs of and the floras
describe for at least MIN_TRAITS of the eight pilot traits (as in baseline_v2.py).

Species are binned by their number of research-grade observations (manifests, column species_observations); per bin up
to --per-bin candidate species are drawn, and one observation of each (smallest md5 of its uuid). Scopes: all candidates
of the fold; 1,553 candidates (the true species and a random draw of the others: the size of the earlier test); the
candidates of the true species' family. "+ place": a candidate WCVP does not record from the observation's botanical
country counts 0.02 (as in baseline_v2.py --geo). "flora values read exactly": the true species' own values in place
of the photographs (ceiling of the traits).
"""
import argparse, collections, csv, hashlib, json, math
from pathlib import Path
import numpy as np

ap = argparse.ArgumentParser()
for k in ('base', 'labels', 'regions', 'level3', 'out'):
    ap.add_argument(k)
ap.add_argument('--per-bin', type=int, default=2000); ap.add_argument('--seed', type=int, default=0)
ap.add_argument('--limit', type=int, default=0, help='first N batches only (test)')
a = ap.parse_args()
base = Path(a.base)
PILOT = {'flower_colour', 'fruit_colour', 'habit', 'inflorescence', 'leaf_arrangement', 'leaf_complexity', 'leaf_margin', 'spines'}
MIN_TRAITS, SUB = 4, 1553
FLOWER = {'flower_colour', 'corolla_shape', 'flower_position', 'inflorescence'}
FRUIT = {'fruit_colour', 'fruit_shape', 'fruit_type'}
BINS = [(1, 5), (6, 20), (21, 50), (51, 200), (201, 1000), (1001, 10000), (10001, 10 ** 9)]
binname = lambda b: f'{b[0]}-{b[1]}' if b[1] < 10 ** 9 else f'>{b[0] - 1}'
rng = np.random.default_rng(a.seed)


def fold(genus):
    genus = 'Lysimachia' if genus == 'Anagallis' else genus
    return int(hashlib.md5(genus.encode()).hexdigest(), 16) % 5


h = lambda s: hashlib.md5(s.encode()).hexdigest()
cfg = json.loads((base / 'fold-heads' / 'fold-config.json').read_text())
classes = {t: list(i['classes']) for t, i in cfg['traits'].items()}
traits = sorted(classes)
flora, family = collections.defaultdict(dict), {}
for r in csv.DictReader(open(a.labels), delimiter='\t'):
    if r['trait'] in classes:
        s = [classes[r['trait']].index(v) for v in r['allowed'].split('|') if v in classes[r['trait']]]
        if s:
            flora[r['taxon']][r['trait']] = s
    family[r['taxon']] = r['family']

# species with photographs and their number of observations (the manifests)
nobs = {}
for r in csv.DictReader(open(base / 'manifests' / 'species.tsv'), delimiter='\t'):
    nobs[r['name']] = int(r['observations'])
cands = sorted(t for t in nobs if t in flora and sum(k in PILOT for k in flora[t]) >= MIN_TRAITS)
print('species with photographs', len(nobs), 'candidates', len(cands), flush=True)
pool = {f: [t for t in cands if fold(t.split()[0]) == f] for f in range(5)}
pix = {f: {t: n for n, t in enumerate(pool[f])} for f in range(5)}

chosen_species = {}
for b in BINS:
    sp = [t for t in cands if b[0] <= nobs[t] <= b[1]]
    pick = rng.choice(len(sp), min(a.per_bin, len(sp)), replace=False) if sp else []
    for i in pick:
        chosen_species[sp[i]] = binname(b)
    print('bin', binname(b), 'candidate species', len(sp), 'drawn', len(pick), flush=True)

batches = sorted((base / 'pfold').glob('batch-[0-9][0-9][0-9][0-9].npz'))[:a.limit or None]
# pass 1: one observation per drawn species (smallest md5 of its uuid)
best = {}
for b in batches:
    for r in csv.DictReader(open(base / 'manifests' / (b.stem + '.tsv')), delimiter='\t'):
        t = r['taxon']
        if t in chosen_species:
            k = h(r['observation_uuid'])
            if t not in best or k < best[t][0]:
                best[t] = (k, r['observation_uuid'])
obs_of = {u: t for t, (_, u) in best.items()}
print('observations chosen', len(obs_of), flush=True)

# pass 2: their photographs' predictions; place of the observation
P = {u: {} for u in obs_of}            # observation -> trait -> (sum of p, number of photographs used)
loc, nph = {}, collections.Counter()
for b in batches:
    rows = {}
    for r in csv.DictReader(open(base / 'manifests' / (b.stem + '.tsv')), delimiter='\t'):
        u = r['observation_uuid']
        if u in obs_of:
            rows[int(r['photo_id'])] = u
            if r['latitude'] and r['longitude']:
                loc[u] = (float(r['latitude']), float(r['longitude']))
    if not rows:
        continue
    z = np.load(b)
    ids = z['photo_ids']; sel = np.flatnonzero(np.isin(ids, np.fromiter(rows, np.int64)))
    ph = z['pheno'][sel].astype(np.float32)
    for t in traits:
        assert list(z['c_' + t]) == classes[t], t
        p = z['p_' + t][sel].astype(np.float32)
        use = ph[:, 0] >= 0.5 if t in FLOWER else ph[:, 1] >= 0.5 if t in FRUIT else np.ones(len(sel), bool)
        for j in np.flatnonzero(use):
            u = rows[int(ids[sel[j]])]
            s, n = P[u].get(t, (0, 0)); P[u][t] = (s + p[j], n + 1)
    for j in sel:
        nph[rows[int(ids[j])]] += 1
    print(b.stem, len(sel), 'photographs', flush=True)

# botanical country of each observation (TDWG level 3)
us = sorted(loc); lat = np.array([loc[u][0] for u in us]); lon = np.array([loc[u][1] for u in us])
code = np.full(len(us), '', dtype='U3')


def inside(px, py, ring):
    x, y = ring[:, 0], ring[:, 1]; res = np.zeros(len(px), bool)
    for i in range(len(x) - 1):
        x1, y1, x2, y2 = x[i], y[i], x[i + 1], y[i + 1]
        if y1 != y2:
            res ^= ((y1 > py) != (y2 > py)) & (px < (x2 - x1) * (py - y1) / (y2 - y1) + x1)
    return res


for f in json.load(open(a.level3))['features']:
    g = f['geometry']
    for poly in (g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]):
        outer = np.array(poly[0], float)
        idx = np.flatnonzero((lon >= outer[:, 0].min()) & (lon <= outer[:, 0].max()) & (lat >= outer[:, 1].min()) & (lat <= outer[:, 1].max()) & (code == ''))
        if len(idx):
            hit = inside(lon[idx], lat[idx], outer)
            for hole in poly[1:]:
                hit &= ~inside(lon[idx], lat[idx], np.array(hole, float))
            code[idx[hit]] = f['properties']['LEVEL3_COD']
region = {u: c for u, c in zip(us, code) if c}
sreg = {r['taxon']: set(r['regions'].split('|')) for r in csv.DictReader(open(a.regions), delimiter='\t')}

# scoring, per fold
tot = collections.defaultdict(collections.Counter)
for f in range(5):
    cl = pool[f]; ci = pix[f]
    fam = np.array([family.get(t, '') for t in cl])
    obs = [u for u, t in obs_of.items() if t in ci]
    if not obs:
        continue
    true = np.array([ci[obs_of[u]] for u in obs])
    S = np.zeros((len(obs), len(cl)), np.float32); E = np.zeros_like(S)
    for t in traits:
        m = np.zeros((len(cl), len(classes[t])), np.float32); d = np.zeros(len(cl), bool)
        for n, c in enumerate(cl):
            s = flora[c].get(t)
            if s:
                m[n, s] = 1 / len(s); d[n] = True
        if d.sum() < 2:
            continue
        prior = m[d].mean(0) + 1e-6
        ratio = np.where(d[:, None], m / prior, 1.0).astype(np.float32)
        p = np.zeros((len(obs), len(classes[t])), np.float32); have = np.zeros(len(obs), bool)
        for k, u in enumerate(obs):
            if t in P[u]:
                s, n = P[u][t]; p[k] = s / n; have[k] = True
        S += np.where(have[:, None], np.log(p @ ratio.T + 1e-6), 0)
        own = np.where(d[true][:, None], m[true], prior / prior.sum())
        E += np.log(own @ ratio.T + 1e-6)
    inreg = np.array([[(u not in region) or (c not in sreg) or (region[u] in sreg[c]) for c in cl] for u in obs])
    G = np.where(inreg, 0.0, math.log(0.02)).astype(np.float32)
    sub = np.zeros_like(S, bool)
    for k in range(len(obs)):
        sub[k, rng.choice(len(cl), min(SUB, len(cl)), replace=False)] = True
        sub[k, true[k]] = True
    for k, u in enumerate(obs):
        bn = chosen_species[obs_of[u]]; T = tot[bn]; T['n'] += 1; T['candidates'] += len(cl)
        T['photographs'] += nph[u]; T['in region'] += bool(inreg[k, true[k]]); T['with region'] += u in region
        fm = fam == fam[true[k]]; T['family size'] += fm.sum()
        for vname, score in (('traits', S[k]), ('traits + place', S[k] + G[k]), ('place only', G[k] + 1e-4 * rng.random(len(cl))),
                             ('flora values read exactly', E[k]), ('flora values read exactly + place', E[k] + G[k])):
            st = score[true[k]]
            for scope, mask in (('all', np.ones(len(cl), bool)), (str(SUB), sub[k]), ('family', fm)):
                rk = 1 + ((score > st) & mask).sum() + 0.5 * (((score == st) & mask).sum() - 1)
                for kk in (1, 10):
                    T[f'{scope} | {vname} | top{kk}'] += rk <= kk
                if vname == 'traits':
                    T[f'{scope} | chance | top1'] += 1 / mask.sum()
    print('fold', f, 'candidates', len(cl), 'observations', len(obs), flush=True)

res = {'candidates_per_fold': {f: len(pool[f]) for f in range(5)}, 'bins': {}}
for b in BINS:
    bn = binname(b); T = tot[bn]; n = T['n']
    if not n:
        continue
    r = {'observations': n, 'photographs_per_observation': T['photographs'] / n, 'candidates': T['candidates'] / n,
         'family_candidates': T['family size'] / n, 'observation_in_listed_country': T['in region'] / n, 'observation_with_country': T['with region'] / n}
    for k, v in T.items():
        if '|' in k:
            r[k] = v / n
    res['bins'][bn] = r
    print(f"RESULT {bn:>12s} n {n:5d}  photos/obs {r['photographs_per_observation']:.1f}  "
          f"all: first {r['all | traits | top1']:.3f} top10 {r['all | traits | top10']:.3f}  "
          f"{SUB}: first {r[f'{SUB} | traits | top1']:.3f} top10 {r[f'{SUB} | traits | top10']:.3f} +place {r[f'{SUB} | traits + place | top1']:.3f}  "
          f"family: first {r['family | traits | top1']:.3f} (chance {r['family | chance | top1']:.3f})  "
          f"exact {SUB}: {r[f'{SUB} | flora values read exactly | top1']:.3f}", flush=True)
Path(a.out).write_text(json.dumps(res, indent=1) + '\n')
