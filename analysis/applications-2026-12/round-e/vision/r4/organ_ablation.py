"""Held-out trait accuracy with the organ-visibility features as computed, against the 19 detector and
Pl@ntNet features set to their means (as in the run over all photographs). CPU.

    python organ_ablation.py DATA HEADS OUT.tsv
"""
import csv, collections, json, math, sys
from pathlib import Path
import numpy as np, torch
sys.path.insert(0, str(Path(__file__).parent))
from bulk_final import load_heads, bucket

D, H, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
torch.set_num_threads(16)
cfg, traits, _ = load_heads(H, 'cpu')
ucols = cfg['ucols']; fill = np.array([cfg['u_fill'][c] for c in ucols], np.float32)
keep_cols = [ucols.index('pv:phenovision:flower'), ucols.index('pv:phenovision:fruit')]
embs, ids = [], []
for f in sorted((D / 'emb').glob('emb-*.npy')):
    embs.append(np.load(f, mmap_mode='r')); ids.extend(int(v) for v in f.with_suffix('.ids').read_text().split())
ids = np.array(ids)
vid = np.load(D / 'organ-vis-v1.ids.npy'); assert (vid == ids).all()
u = np.load(D / 'organ-vis-v1.npy').astype(np.float32)
mask = np.load(D / 'organ-vis-v1.mask.npy')
real = mask.all(1) if mask.ndim == 2 else mask.astype(bool)
print('photographs', len(ids), 'with all features computed', int(real.sum()), 'mask shape', mask.shape, flush=True)
taxon = {}
for r in csv.DictReader(open(D / 'inat-photos-v3-all.tsv'), delimiter='\t'):
    taxon[int(r['photo_id'])] = r['taxon']
rows = np.flatnonzero(real & np.array([int(i) in taxon for i in ids]))
tx = np.array([taxon[int(i)] for i in ids[rows]])
species, inv = np.unique(tx, return_inverse=True)
fold_s = np.array([bucket(s.split()[0]) // 2 for s in species]); fold = fold_s[inv]
offs = np.cumsum([0] + [len(e) for e in embs])
x = np.empty((len(rows), embs[0].shape[1]), np.float32)
for k, e in enumerate(embs):
    m = (rows >= offs[k]) & (rows < offs[k + 1])
    x[m] = np.asarray(e[rows[m] - offs[k]], np.float32)
ur = u[rows]
variants = {'computed': ur, 'means19': ur.copy(), 'means21': np.tile(fill, (len(rows), 1))}
other = [i for i in range(len(ucols)) if i not in keep_cols]
variants['means19'][:, other] = fill[other]
labels = collections.defaultdict(dict)
for r in csv.DictReader(open(D / cfg['labels']), delimiter='\t'):
    labels[r['trait']][r['taxon']] = set(r['allowed'].split('|'))
print('species', len(species), 'photographs', len(rows), flush=True)
xt = torch.from_numpy(x)
out = open(OUT, 'w'); print('trait', 'species', 'species_one_value', *[f'{m}_{v}' for v in variants for m in ('in_set', 'balanced')],
                           'same_top_computed_means19', 'same_top_computed_means21', sep='\t', file=out)
S = len(species)
for t, h in sorted(traits.items()):
    cl = h['classes']; C = len(cl); lab = labels.get(t, {})
    has = np.array([s in lab for s in species])
    if has.sum() < 50:
        continue
    top = {}
    for v, uv in variants.items():
        P = np.zeros((S, C)); W = np.zeros(S); L = np.zeros((S, C))
        with torch.no_grad():
            for f in range(5):
                j = np.flatnonzero(fold == f)
                for s0 in range(0, len(j), 200000):
                    jj = j[s0:s0 + 200000]; jt = torch.from_numpy(jj)
                    lg, att = h['heads'][f](xt[jt], torch.from_numpy(uv[jj]))
                    lq = torch.log_softmax(torch.log_softmax(lg.double(), 1).clamp(min=math.log(1e-8)) / h['T'][f], 1)
                    w = torch.exp(att.double().clamp(-20, 20)).numpy()
                    np.add.at(W, inv[jj], w); np.add.at(P, inv[jj], w[:, None] * torch.exp(lq).numpy())
                    np.add.at(L, inv[jj], w[:, None] * lq.clamp(min=math.log(1e-8)).numpy())
        geo = np.array(h['geo'])[fold_s]
        logp = np.where(geo[:, None], L / W[:, None], np.log(np.maximum(P / W[:, None], 1e-12)))
        logp = logp - np.array(h['tau'])[fold_s][:, None] * np.log(np.maximum(h['prior'][fold_s], 1e-12))
        top[v] = logp.argmax(1)
    res = []
    one = np.array([s in lab and len(lab[s]) == 1 and next(iter(lab[s])) in cl for s in species])
    y = np.array([cl.index(next(iter(lab[s]))) if o else -1 for s, o in zip(species, one)])
    for v in variants:
        inset = np.mean([cl[top[v][i]] in lab[species[i]] for i in np.flatnonzero(has)])
        rec = [np.mean(top[v][one & (y == c)] == c) for c in range(C) if (one & (y == c)).sum() >= 5]
        res += [f'{inset:.4f}', f'{np.mean(rec):.4f}']
    print(t, int(has.sum()), int(one.sum()), *res, f'{np.mean(top["computed"][has] == top["means19"][has]):.4f}',
          f'{np.mean(top["computed"][has] == top["means21"][has]):.4f}', sep='\t', file=out, flush=True)
    print(t, res, flush=True)
out.close()
