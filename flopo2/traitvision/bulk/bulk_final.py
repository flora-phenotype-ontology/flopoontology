"""iNaturalist bulk run: the final trait heads on every photograph, summed per species (standalone; numpy + torch; CPU or GPU).

    python bulk_final.py batch BASE HEADS OUT [--emb emb] [--batch N | --array-index I --array-size K]
    python bulk_final.py table BASE HEADS OUT TABLE.tsv.gz [--map scale-v2/map.tsv]

HEADS is the folder written by ``baseline_v2.py --export``: per trait the five genus-fold heads, a head fitted on all folds,
the calibration (temperature T, logit-adjustment strength tau, arithmetic or geometric pooling) and the training priors;
``head-sizes.pt`` for sizes and counts; ``export.json`` (training genera, columns of the organ-visibility features).

``batch``: for each batch with BASE/<emb>/batch-NNNN/DONE and no OUT/batch-NNNN.npz. Every photograph is scored twice:

* held out: by the fold head that never saw the photograph's genus (bucket = int(md5(genus)[:8], 16) % 10, fold = bucket // 2;
  genus of the accepted name where ``--map`` gives one, else of the iNaturalist name), at that fold's temperature;
* full: by the head fitted on all folds, at the geometric mean of the five temperatures.

Organ-visibility features as for the species added in pilot-v2 (``scale_v2.py``): the bulk phenology head's flowering and fruiting
scores (BASE/pfold) in the columns pv:phenovision:flower / fruit, the pilot column means elsewhere. Per species
(species_taxon_id of the manifest) the batch file holds, per trait and variant, the sums over its photographs of
w, w^2, w q and w log q (w = exp(attention logit), q = photograph probabilities at temperature T), and for sizes the sum of the
predictions; sums of different batches add up.

``table``: adds the batch files and writes one row per species, trait and variant: the attention-pooled species probabilities
(mean of q, or softmax of the mean of log q where the calibration chose the geometric pooling), the decision probabilities
softmax(log p - tau log prior) as in ``species_pred.py``, the top value, photographs and effective photographs ((sum w)^2 / sum w^2).
Column ``use`` = 1 marks the variant to report: held out when the genus is among the training genera (the flora values of the
species or of its congeners were then never seen by the head), full for genera the floras do not describe.
"""
import argparse, csv, gzip, hashlib, json, math, sys
from pathlib import Path
import numpy as np


def bucket(text):
    return int(hashlib.md5(text.encode()).hexdigest()[:8], 16) % 10


def load_heads(folder, dev):
    import torch

    class GatedVisHead(torch.nn.Module):                         # as vis_pool.GatedVisHead
        def __init__(self, dim, nu, n, hid=1024, att=128):
            super().__init__()
            self.trunk = torch.nn.Sequential(torch.nn.Linear(dim, hid), torch.nn.GELU(), torch.nn.Dropout(0.2))
            self.out = torch.nn.Linear(hid, n)
            self.V, self.U = torch.nn.Linear(hid + nu, att), torch.nn.Linear(hid + nu, att)
            self.w = torch.nn.Linear(att, 1, bias=False)
            self.beta = torch.nn.Linear(nu, 1, bias=False)

        def forward(self, x, u):
            h = self.trunk(x)
            hu = torch.cat([h, u], -1)
            a = self.w(torch.tanh(self.V(hu)) * torch.sigmoid(self.U(hu))).squeeze(-1) + self.beta(u).squeeze(-1)
            return self.out(h), a

    cfg = json.loads((folder / 'export.json').read_text())
    traits = {}
    for f in sorted(folder.glob('head-*.pt')):
        z = torch.load(f, map_location='cpu', weights_only=False)
        if f.name == 'head-sizes.pt':
            nets = []
            for sd in z['nets']:
                net = torch.nn.Sequential(torch.nn.Linear(z['dim'], 2048), torch.nn.GELU(), torch.nn.Dropout(0.3),
                                          torch.nn.Linear(2048, 512), torch.nn.GELU(), torch.nn.Linear(512, len(z['sizes'])))
                net.load_state_dict(sd); nets.append(net.to(dev).eval())
            sizes = {'nets': nets, 'mu': np.asarray(z['mu'], np.float32), 'sd': np.asarray(z['sd'], np.float32), 'sizes': list(z['sizes'])}
            continue
        assert len(z['heads']) == 6, f
        heads = []
        for sd in z['heads']:
            h = GatedVisHead(z['dim'], z['nu'], len(z['classes']))
            h.load_state_dict(sd); heads.append(h.to(dev).eval())
        T = [float(t) for t in z['T']]
        traits[z['trait']] = {'classes': list(z['classes']), 'heads': heads, 'T': T + [math.exp(float(np.mean(np.log(T))))],
                              'tau': [float(t) for t in z['tau']] + [float(np.mean(z['tau']))],
                              'geo': [bool(g) for g in z['geo']] + [sum(bool(g) for g in z['geo']) >= 3],
                              'prior': np.concatenate([np.asarray(z['prior']), np.asarray(z['prior_full'])[None]])}
    return cfg, traits, sizes


def name_map(path):
    """species_taxon_id -> accepted name of the flora labels (scale_v2.py names)."""
    return {int(r['species_taxon_id']): r['taxon'] for r in csv.DictReader(open(path), delimiter='\t')} if path and Path(path).exists() else {}


def cmd_batch(a):
    import torch
    torch.set_num_threads(a.threads)
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'
    cfg, traits, sizes = load_heads(a.heads, dev)
    ucols = cfg['ucols']
    ufill = np.array([cfg['u_fill'][c] for c in ucols], np.float32)
    kf, kr = ucols.index('pv:phenovision:flower'), ucols.index('pv:phenovision:fruit')
    amap = name_map(a.map or a.base / 'scale-v2' / 'map.tsv')
    a.out.mkdir(parents=True, exist_ok=True)
    todo = sorted(b for b in (a.base / a.emb).glob('batch-*') if (b / 'DONE').exists() and not (a.out / f'{b.name}.npz').exists())
    if a.batch:
        todo = [b for b in todo if b.name == a.batch]
    if a.array_size:
        todo = [b for b in todo if int(b.name.split('-')[1]) % a.array_size == a.array_index]
    for b in todo:
        if (a.out / f'{b.name}.npz').exists():
            continue
        sp_of, genus_of = {}, {}
        for r in csv.DictReader(open(a.base / 'manifests' / f'{b.name}.tsv'), delimiter='\t'):
            s = int(r['species_taxon_id'])
            sp_of[int(r['photo_id'])] = s
            if s not in genus_of:
                genus_of[s] = amap.get(s, r['taxon']).split()[0]
        shards = sorted(b.glob('shard-*.npy'))
        x = np.concatenate([np.load(s) for s in shards])
        ids = np.concatenate([np.array(s.with_suffix('.ids').read_text().split(), dtype=np.int64) for s in shards])
        keep = np.array([int(i) in sp_of for i in ids])
        x, ids = x[keep], ids[keep]
        z = np.load(a.base / 'pfold' / f'{b.name}.npz')
        pi, ph = z['photo_ids'], z['pheno'].astype(np.float32)
        order = np.argsort(pi, kind='stable')
        pos = np.minimum(np.searchsorted(pi[order], ids), len(pi) - 1)
        hit = pi[order][pos] == ids
        u = np.tile(ufill, (len(ids), 1))
        u[hit, kf] = ph[order[pos[hit]], 0]; u[hit, kr] = ph[order[pos[hit]], 1]
        spid = np.array([sp_of[int(i)] for i in ids], np.int64)
        species, inv = np.unique(spid, return_inverse=True)
        fold = np.array([bucket(genus_of[int(s)]) // 2 for s in species])[inv]
        S = len(species)
        res = {'species': species, 'photographs': np.bincount(inv, minlength=S), 'vis_missing': np.int64((~hit).sum())}
        acc = {}
        for t, h in traits.items():
            C = len(h['classes'])
            for v in ('held', 'full'):
                acc[t, v] = [np.zeros(S), np.zeros(S), np.zeros((S, C)), np.zeros((S, C))]
        K = len(sizes['sizes'])
        sz = {v: np.zeros((S, K)) for v in ('held', 'full')}
        with torch.no_grad():
            for s0 in range(0, len(ids), a.chunk):
                xs = torch.from_numpy(x[s0:s0 + a.chunk]).float().to(dev)
                us = torch.from_numpy(u[s0:s0 + a.chunk]).to(dev)
                fs, iv = fold[s0:s0 + a.chunk], inv[s0:s0 + a.chunk]
                groups = [(f, np.flatnonzero(fs == f)) for f in range(5)]
                for t, h in traits.items():
                    for v in ('held', 'full'):
                        parts = [(5, np.arange(len(fs)))] if v == 'full' else groups
                        for f, j in parts:
                            if not len(j):
                                continue
                            jt = torch.from_numpy(j).to(dev)
                            lg, att = h['heads'][f](xs[jt], us[jt])
                            lq = torch.log_softmax(torch.log_softmax(lg.double(), 1).clamp(min=math.log(1e-8)) / h['T'][f], 1)
                            w = torch.exp(att.double().clamp(-20, 20))
                            A = acc[t, v]
                            np.add.at(A[0], iv[j], w.cpu().numpy()); np.add.at(A[1], iv[j], (w * w).cpu().numpy())
                            np.add.at(A[2], iv[j], (w[:, None] * torch.exp(lq)).cpu().numpy())
                            np.add.at(A[3], iv[j], (w[:, None] * lq.clamp(min=math.log(1e-8))).cpu().numpy())
                for v in ('held', 'full'):
                    for f, j in ([(5, np.arange(len(fs)))] if v == 'full' else groups):
                        if len(j):
                            p = sizes['nets'][f](xs[torch.from_numpy(j).to(dev)]).cpu().numpy() * sizes['sd'] + sizes['mu']
                            np.add.at(sz[v], iv[j], p)
        for (t, v), A in acc.items():
            for k, name in enumerate(('w', 'w2', 'p', 'l')):
                res[f'{name}|{t}|{v}'] = A[k]
        for v in sz:
            res[f'sizes|{v}'] = sz[v]
        tmp = a.out / f'{b.name}.tmp.npz'
        np.savez(tmp, **res); tmp.rename(a.out / f'{b.name}.npz')
        print(b.name, 'photographs', len(ids), 'species', S, 'without a phenology score', int((~hit).sum()), flush=True)


def cmd_table(a):
    import torch
    cfg, traits, sizes = load_heads(a.heads, 'cpu')
    amap = name_map(a.map or a.base / 'scale-v2' / 'map.tsv')
    train_genera, train_species = set(cfg['training_genera']), set(cfg['training_species'])
    files = sorted(a.out.glob('batch-*.npz'))
    names = {}
    for f in sorted((a.base / 'manifests').glob('batch-*.tsv')):
        for r in csv.DictReader(open(f), delimiter='\t'):
            names.setdefault(int(r['species_taxon_id']), r['taxon'])
    ids = np.array(sorted(names), np.int64)
    S = len(ids)
    tot = {}
    for f in files:
        z = np.load(f)
        at = np.searchsorted(ids, z['species'])
        for k in z.files:
            if k in ('species', 'vis_missing'):
                continue
            if k not in tot:
                tot[k] = np.zeros((S,) + z[k].shape[1:])
            tot[k][at] += z[k]
        print(f.name, flush=True)
    accepted = [amap.get(int(s), names[int(s)]) for s in ids]
    genus = [n.split()[0] for n in accepted]
    fold = np.array([bucket(g) // 2 for g in genus])
    known = np.array([g in train_genera for g in genus])
    n = tot['photographs']
    with gzip.open(a.table, 'wt') as out:
        out.write('species_taxon_id\tinat_name\ttaxon\ttraining_species\ttraining_genus\ttrait\thead\tuse\tphotographs\teffective_photographs\tvalue\tconfidence\tvalues\tdecision_values\n')
        for t, h in traits.items():
            for v in ('held', 'full'):
                w, w2, p, l = (tot[f'{k}|{t}|{v}'] for k in ('w', 'w2', 'p', 'l'))
                fo = fold if v == 'held' else np.full(S, 5)
                ws = np.maximum(w, 1e-300)[:, None]
                mean = p / ws
                g = l / ws
                g = np.exp(g - g.max(1, keepdims=True)); g /= g.sum(1, keepdims=True)
                mean = np.where(np.array(h['geo'])[fo][:, None], g, mean)
                mean /= np.maximum(mean.sum(1, keepdims=True), 1e-12)
                sc = np.log(np.maximum(mean, 1e-9)) - np.array(h['tau'])[fo][:, None] * np.log(h['prior'][fo])
                dm = np.exp(sc - sc.max(1, keepdims=True)); dm /= dm.sum(1, keepdims=True)
                eff = w ** 2 / np.maximum(w2, 1e-300)
                top = dm.argmax(1)
                for i in np.flatnonzero(n > 0):
                    use = int((v == 'held') == bool(known[i]))
                    out.write(f"{ids[i]}\t{names[int(ids[i])]}\t{accepted[i]}\t{int(accepted[i] in train_species)}\t{int(known[i])}\t{t}\t{v}\t{use}\t{int(n[i])}\t{eff[i]:.1f}\t"
                              f"{h['classes'][top[i]]}\t{dm[i, top[i]]:.3f}\t" + ';'.join(f'{c}={q:.3f}' for c, q in zip(h['classes'], mean[i])) + '\t' +
                              ';'.join(f'{c}={q:.3f}' for c, q in zip(h['classes'], dm[i])) + '\n')
            print(t, flush=True)
        for v in ('held', 'full'):
            m = tot[f'sizes|{v}'] / np.maximum(n, 1)[:, None]
            for k, t in enumerate(sizes['sizes']):
                for i in np.flatnonzero(n > 0):
                    use = int((v == 'held') == bool(known[i]))
                    out.write(f"{ids[i]}\t{names[int(ids[i])]}\t{accepted[i]}\t{int(accepted[i] in train_species)}\t{int(known[i])}\t{t}\t{v}\t{use}\t{int(n[i])}\t{int(n[i])}\t"
                              f"{m[i, k]:.4f}\t\t\t\n")
    print('species with photographs', int((n > 0).sum()), 'photographs', int(n.sum()), 'in training genera', int((known & (n > 0)).sum()), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('mode', choices=('batch', 'table'))
    p.add_argument('base', type=Path); p.add_argument('heads', type=Path); p.add_argument('out', type=Path)
    p.add_argument('table', nargs='?', type=Path)
    p.add_argument('--emb', default='emb'); p.add_argument('--map', default='')
    p.add_argument('--batch', default=''); p.add_argument('--array-index', type=int, default=0); p.add_argument('--array-size', type=int, default=0)
    p.add_argument('--threads', type=int, default=32); p.add_argument('--chunk', type=int, default=32768)
    a = p.parse_args()
    (cmd_batch if a.mode == 'batch' else cmd_table)(a)


if __name__ == '__main__':
    main()
