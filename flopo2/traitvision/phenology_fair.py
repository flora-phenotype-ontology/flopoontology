"""Flowering / fruiting per observation: our head against PhenoVision on photographs neither model has seen.

PhenoVision v1.1.0 was trained on an iNaturalist snapshot of 2025-10-27. The test is therefore every annotated observation
*observed* from ``--test-from`` (2025-11-01) on; our head is trained on annotated observations observed up to ``--train-to``
(2025-10-26). Both models are scored on the same observations and the same photographs (bag of up to 12, maximum over the
photographs), with iNaturalist's phenology annotations as truth (made by observers and identifiers, not by us).

Regimes
  time    our head sees every earlier observation (as PhenoVision does: its split has every genus in training);
  genus   as ``time``, and the genera of the test observations are kept out of our training as well (five folds). Stricter for
          ours only: PhenoVision has seen these genera.

Arms (``+`` joins inputs of the head; the frozen BioCLIP 2 embedding is always ``emb``)
  flora   what the flora-trained network says about the photograph: probabilities of every categorical value and the sizes
          (``pred-*.npz`` of a baseline_v2 run without organ-visibility inputs; every prediction from the fold that held out
          the photograph's genus). No phenology label and no PhenoVision output is in it.
  when    month (sin, cos) and latitude of the observation. PhenoVision has no such input; reported apart.

The species name is a fold key only, never an input.

    python phenology_fair.py --data DIR/pilot-v2 --pv DIR/pilot-v1/sota-out/phenovision/scores.npz \
        --flora DIR/pilot-v2/bench-v1/runs/scale6-s0 --out DIR/pilot-v2/pheno-fair [--arms emb,emb+flora] [--seeds 3]
"""
import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np
import torch

import train as T

VALUES = ['flowering', 'fruiting', 'budding']
CAP = 12
DEV = 'cuda' if torch.cuda.is_available() else 'cpu'


def auc(score, truth):
    order = np.argsort(score, kind='stable')
    s = score[order]
    rank = np.empty(len(s))
    rank[order] = np.arange(1, len(s) + 1)
    # ties share the mean rank
    start = np.r_[0, np.flatnonzero(s[1:] != s[:-1]) + 1]
    end = np.r_[start[1:], len(s)]
    mean = (start + end + 1) / 2
    rank[order] = np.repeat(mean, end - start)
    pos = truth > 0.5
    n1, n0 = pos.sum(), (~pos).sum()
    if n1 == 0 or n0 == 0:
        return float('nan')
    return float((rank[pos].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--data', type=Path, required=True)
    p.add_argument('--photos', default='inat-photos-v4-all.tsv')
    p.add_argument('--pheno', default='phenology-v4-all.tsv')
    p.add_argument('--pv', type=Path, required=True)
    p.add_argument('--flora', type=Path)
    p.add_argument('--d3', type=Path, help='folder of a second frozen encoder (emb-*.npy / .ids), arm name d3')
    p.add_argument('--tiles', type=Path, help='folder of embed_grid.py tiles (ids.txt, tiles.npy [n, 4, d], ok.npy)')
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--arms', default='emb,emb+flora,emb+when,emb+flora+when')
    p.add_argument('--regimes', default='time,genus')
    p.add_argument('--train-to', default='2025-10-26')
    p.add_argument('--test-from', default='2025-11-01')
    p.add_argument('--epochs', type=int, default=20)
    p.add_argument('--width', type=int, default=2048)
    p.add_argument('--seeds', type=int, default=3)
    p.add_argument('--boot', type=int, default=1000)
    a = p.parse_args()
    D = a.data
    a.out.mkdir(parents=True, exist_ok=True)
    emb, ids = T.load_embeddings(D / 'emb')
    row = {}
    for n, i in enumerate(ids):
        row.setdefault(int(i), n)
    print('photographs with an embedding', len(ids), flush=True)

    z = np.load(a.pv)
    labels = [str(v).lower() for v in z['phenovision_labels']]
    pv = np.full((len(ids), 2), np.nan, np.float32)              # [flower, fruit] per photograph
    cols = [next(k for k, v in enumerate(labels) if 'flower' in v), next(k for k, v in enumerate(labels) if 'fruit' in v)]
    for i, q in zip(z['ids'], z['phenovision_prob']):
        if int(i) in row:
            pv[row[int(i)]] = q[cols]
    print('photographs with a PhenoVision score', int(np.isfinite(pv[:, 0]).sum()), labels, flush=True)

    pheno = {}
    for r in csv.DictReader(open(D / a.pheno), delimiter='\t'):
        if r['values'] and r['values'] != 'gone':
            pheno[r['observation_uuid']] = set(r['values'].split('|'))
    bags, meta = {}, {}
    for r in csv.DictReader(open(D / a.photos), delimiter='\t'):
        i = int(r['photo_id'])
        u = r['observation_uuid']
        if i in row and u in pheno:
            bags.setdefault(u, []).append((int(r['position']), row[i]))
            meta[u] = (r['observed_on'], r['taxon'].split()[0], r['latitude'], r['observed_on'][5:7])
    obs, part = [], []
    for u in sorted(bags):
        day = meta[u][0]
        if day and day <= a.train_to:
            obs.append(u); part.append(0)
        elif day >= a.test_from:
            rows = [q for _, q in sorted(bags[u]) if np.isfinite(pv[q, 0])]     # the photographs both models can score
            if rows:
                bags[u] = [(k, q) for k, q in enumerate(rows)]
                obs.append(u); part.append(1)
    part = np.array(part)
    idx = torch.zeros((len(obs), CAP), dtype=torch.long)
    mask = torch.zeros((len(obs), CAP), dtype=torch.bool)
    for n, u in enumerate(obs):
        rows = [q for _, q in sorted(bags[u])][:CAP]
        idx[n, :len(rows)] = torch.tensor(rows)
        mask[n, :len(rows)] = True
    y = np.array([[v in pheno[u] for v in VALUES] for u in obs], np.float32)
    bucket = np.array([T.bucket(meta[u][1]) for u in obs])
    te_all = np.flatnonzero(part == 1)
    print('annotated observations: train', int((part == 0).sum()), dict(zip(VALUES, y[part == 0].sum(0).astype(int).tolist())),
          'test', len(te_all), dict(zip(VALUES, y[te_all].sum(0).astype(int).tolist())), flush=True)

    # inputs per photograph
    feats = {'emb': torch.from_numpy(emb).half().to(DEV)}
    del emb
    if a.flora and 'flora' in a.arms:
        blocks = []
        for f in sorted(a.flora.glob('pred-*.npz')):
            q = np.load(f)
            key = 'pred' if 'pred' in q.files else 'prob'
            v = q[key].astype(np.float32)
            if v.ndim == 1:
                v = v[:, None]
            m = np.zeros((len(ids), v.shape[1] + 1), np.float16)                 # last column: the photograph has a prediction
            r_ = np.array([row.get(int(i), -1) for i in q['photo_ids']])
            ok = r_ >= 0
            good = np.nan_to_num(v[ok], nan=0.0, posinf=0.0, neginf=0.0)
            m[r_[ok], :-1] = good
            m[r_[ok], -1] = 1
            blocks.append(m)
        fl = np.concatenate(blocks, 1)
        mu, sd = fl.astype(np.float32).mean(0), fl.astype(np.float32).std(0) + 1e-3
        feats['flora'] = torch.from_numpy(((fl - mu) / sd).astype(np.float16)).to(DEV)
        print('flora inputs', fl.shape[1], 'from', len(blocks), 'files', flush=True)
        del fl, blocks
    if a.d3 and 'd3' in a.arms:
        e2, i2 = T.load_embeddings(a.d3)
        m = np.zeros((len(ids), e2.shape[1]), np.float16)
        r_ = np.array([row.get(int(i), -1) for i in i2])
        m[r_[r_ >= 0]] = e2[r_ >= 0]
        feats['d3'] = torch.from_numpy(m).to(DEV)
        print('second encoder', e2.shape, 'matched', int((r_ >= 0).sum()), flush=True)
        del e2, m
    when = np.zeros((len(ids), 4), np.float16)
    for n, u in enumerate(obs):
        _, _, lat, month = meta[u]
        if month and lat:
            ang = 2 * math.pi * (int(month) - 1) / 12
            for _, q in bags[u][:CAP]:
                when[q] = (math.sin(ang), math.cos(ang), float(lat) / 90, 1)
    feats['when'] = torch.from_numpy(when).to(DEV)
    tile_row = None
    if a.tiles and 'tiles' in a.arms:
        tids = [int(x) for x in (a.tiles / 'ids.txt').read_text().split()]
        okt = np.load(a.tiles / 'ok.npy').astype(bool)
        tl = np.load(a.tiles / 'tiles.npy', mmap_mode='r')
        tr_ = np.full(len(ids), -1, np.int64)
        for k, i in enumerate(tids):
            if okt[k] and i in row:
                tr_[row[i]] = k
        tiles = torch.from_numpy(np.ascontiguousarray(tl)).to(DEV)          # [photographs, 4, d], float16
        tile_row = torch.from_numpy(tr_).to(DEV)
        print('photographs with tiles', int((tr_ >= 0).sum()), tuple(tiles.shape), flush=True)
    idx, mask, yt = idx.to(DEV), mask.to(DEV), torch.from_numpy(y).to(DEV)

    def fit(arm, tr, te, seed):
        use_tiles = 'tiles' in arm.split('+')
        names = [n for n in arm.split('+') if n != 'tiles']
        dim = sum(feats[n].shape[1] for n in names) + (tiles.shape[2] if use_tiles else 0)
        torch.manual_seed(seed)
        net = torch.nn.Sequential(torch.nn.Linear(dim, a.width), torch.nn.GELU(), torch.nn.Dropout(0.2),
                                  torch.nn.Linear(a.width, len(VALUES))).to(DEV)
        opt = torch.optim.AdamW(net.parameters(), lr=5e-4, weight_decay=1e-4)
        trt = torch.from_numpy(tr).to(DEV)
        pos = yt[trt].mean(0)
        pw = ((1 - pos) / pos).clamp(max=20)
        steps = a.epochs * (len(tr) // 1024 + 1)
        sched = torch.optim.lr_scheduler.OneCycleLR(opt, 5e-4, total_steps=steps)

        def bag_logit(b):
            x = torch.cat([feats[n][idx[b]].float() for n in names], -1)
            if not use_tiles:
                return net(x).masked_fill(~mask[b][:, :, None], -1e4).max(1).values
            # instances per photograph: the whole photograph, and each of its four tiles next to the whole; maximum over all
            tr = tile_row[idx[b]]                                             # [B, CAP]
            tok = torch.cat([feats['emb'][idx[b]].float()[:, :, None], tiles[tr.clamp(min=0)].float()], 2)   # [B, CAP, 5, d]
            x = torch.cat([x[:, :, None].expand(-1, -1, tok.shape[2], -1), tok], -1)
            m = mask[b][:, :, None] & torch.cat([torch.ones_like(tr[:, :, None], dtype=torch.bool), (tr >= 0)[:, :, None].expand(-1, -1, 4)], 2)
            return net(x).masked_fill(~m[..., None], -1e4).flatten(1, 2).max(1).values
        net.train()
        for _ in range(a.epochs):
            perm = trt[torch.randperm(len(trt), device=DEV)]
            for i in range(0, len(perm), 1024):
                b = perm[i:i + 1024]
                loss = torch.nn.functional.binary_cross_entropy_with_logits(bag_logit(b), yt[b], pos_weight=pw)
                opt.zero_grad(); loss.backward(); opt.step(); sched.step()
        net.eval()
        with torch.no_grad():
            tet = torch.from_numpy(te).to(DEV)
            return torch.cat([torch.sigmoid(bag_logit(tet[i:i + 1024])) for i in range(0, len(tet), 1024)]).cpu().numpy()

    # PhenoVision on the test observations: maximum over the same photographs
    pvt = torch.from_numpy(np.nan_to_num(pv, nan=-1.0)).to(DEV)
    tet = torch.from_numpy(te_all).to(DEV)
    pv_obs = pvt[idx[tet]].masked_fill(~mask[tet][:, :, None], -1).max(1).values.cpu().numpy()
    yte = y[te_all]
    fl_only = (yte[:, 0] == 1) & (yte[:, 1] == 0)
    fr_only = (yte[:, 1] == 1) & (yte[:, 0] == 0)
    ff = fl_only | fr_only

    def scores(s):
        return {'flowering': auc(s[:, 0], yte[:, 0]), 'fruiting': auc(s[:, 1], yte[:, 1]),
                'fruit_vs_flower_only': auc(s[ff, 1], fr_only[ff].astype(np.float32))}
    result = {'n_test': len(te_all), 'n_train': int((part == 0).sum()), 'phenovision': scores(pv_obs), 'arms': {}}
    print('RESULT PhenoVision', {k: round(v, 4) for k, v in result['phenovision'].items()}, flush=True)
    rng = np.random.default_rng(0)
    draws = [rng.integers(0, len(te_all), len(te_all)) for _ in range(a.boot)]
    keep = {'observation': np.array(obs)[te_all], 'truth': yte, 'phenovision': pv_obs}
    for regime in a.regimes.split(','):
        for arm in a.arms.split(','):
            if any(n not in feats and not (n == 'tiles' and tile_row is not None) for n in arm.split('+')):
                continue
            per_seed, mean = [], np.zeros((len(te_all), len(VALUES)), np.float32)
            for seed in range(a.seeds):
                s = np.zeros((len(te_all), len(VALUES)), np.float32)
                if regime == 'time':
                    s[:] = fit(arm, np.flatnonzero(part == 0), te_all, seed)
                else:
                    for fold in range(5):
                        held = (bucket - 2 * fold) % 10 < 2
                        sel = np.flatnonzero(held[te_all])
                        s[sel] = fit(arm, np.flatnonzero((part == 0) & ~held), te_all[sel], seed * 10 + fold)
                per_seed.append(scores(s))
                mean += s / a.seeds
            sc = scores(mean)                                            # the seeds' mean score per observation
            diff = {}
            for k, (c, t, sub) in {'flowering': (0, yte[:, 0], None), 'fruiting': (1, yte[:, 1], None),
                                   'fruit_vs_flower_only': (1, fr_only.astype(np.float32), ff)}.items():
                d = []
                for dr in draws:
                    if sub is not None:
                        dr = dr[sub[dr]]
                    d.append(auc(mean[dr, c], t[dr]) - auc(pv_obs[dr, c], t[dr]))
                diff[k] = [float(np.nanpercentile(d, 2.5)), float(np.nanpercentile(d, 97.5))]
            name = f'{arm}@{regime}'
            result['arms'][name] = {'ensemble': sc, 'seeds': per_seed, 'minus_phenovision_95': diff}
            keep[name] = mean
            print('RESULT', name, {k: round(v, 4) for k, v in sc.items()},
                  'minus PhenoVision', {k: [round(x, 4) for x in v] for k, v in diff.items()}, flush=True)
            json.dump(result, open(a.out / 'pheno-fair.json', 'w'), indent=1)
    np.savez(a.out / 'pheno-fair-scores.npz', **keep)


if __name__ == '__main__':
    main()
