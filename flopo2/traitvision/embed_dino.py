"""Frozen (or adapter-tuned) DINOv3 embeddings of the trait photographs, any model size and resolution (GPU job on ORIX).

    python embed_dino.py --arch vit_huge_plus_patch16_dinov3 --weights dinov3-vithp16 --size 448 --tag hp448 --fit-pca
    python embed_dino.py --arch ... --weights ... --size 448 --tag hp448 [--shard 0 --shards 2]    # chunked, resumable
    python embed_dino.py --tag hp448 --merge                                                       # chunks -> emb-0.npy

Writes ``pilot-v1/emb-d3-TAG`` (training photographs) and ``pilot-v1/emb-d3-TAG-field`` (observer photographs) in the layout
that ``baseline_v2.py --emb emb-d3-TAG`` reads: ``emb-0.npy`` (N, 1024) float16 and ``emb-0.ids``. Rows follow the
reference folders ``emb`` / ``emb-field`` exactly as in ``embed_grid.py``, whose photograph loader is used (448 px square).

Embedding of a photograph: the CLS token of the last four blocks and the mean patch token of the last block (all after the
final norm, each L2-normalised), concatenated (5 x width) and reduced to 1024 dimensions by a PCA fitted on 100,000
training photographs. ``--no-mean`` leaves the mean patch token out (the layout of ``emb-dinov3grid/cls.npy``).

``--lora FILE`` loads adapter weights written by ``dino_adapter.py`` into the model first.
"""
import argparse
import json
import os
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

import embed_grid as G

MEAN, STD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)


def build(arch, weights):
    import timm
    return timm.create_model(arch, pretrained=True, num_classes=0,
                             pretrained_cfg_overlay={'file': str(G.MODELS / weights / 'model.safetensors'), 'num_classes': 0})


def prep(x, size):
    x = x.float() / 255
    if size != x.shape[-1]:
        x = F.interpolate(x, size=(size, size), mode='bicubic', antialias=True, align_corners=False).clamp_(0, 1)
    m = torch.tensor(MEAN, device=x.device).view(1, 3, 1, 1)
    s = torch.tensor(STD, device=x.device).view(1, 3, 1, 1)
    return (x - m) / s


def tokens(model, x, mean=True):
    """B x (4 or 5) * width: CLS of the last four blocks [+ mean patch token of the last], each L2-normalised."""
    res = model.forward_intermediates(x, indices=4, return_prefix_tokens=True, norm=True, output_fmt='NLC', intermediates_only=True)
    parts = [F.normalize(pre[:, 0].float(), dim=-1) for _, pre in res]
    if mean:
        parts.append(F.normalize(res[-1][0].float().mean(1), dim=-1))
    return torch.cat(parts, 1)


def folder(tag, split):
    return G.DATA / f'emb-d3-{tag}{G.SPLITS[split]["suffix"]}'


def fit_pca(model, a):
    ids, ext = G.row_ids('train'), G.extensions('train')
    rng = np.random.default_rng(0)
    pick = sorted(rng.choice(len(ids), size=min(a.pca_sample, len(ids)), replace=False).tolist())
    S1 = S2 = None
    n, t0 = 0, time.time()
    for k, (x, ok) in enumerate(G.loader_for([ids[i] for i in pick], ext, 'train', a.batch, a.workers)):
        with torch.no_grad(), torch.autocast('cuda', dtype=torch.bfloat16):
            z = tokens(model, prep(x.cuda(non_blocking=True), a.size), not a.no_mean)
        z = z[ok.cuda()].double()
        if S1 is None:
            S1 = torch.zeros(z.shape[1], dtype=torch.float64, device='cuda')
            S2 = torch.zeros(z.shape[1], z.shape[1], dtype=torch.float64, device='cuda')
        S1 += z.sum(0); S2 += z.T @ z; n += z.shape[0]
        if k % 50 == 0:
            print('pca', k * a.batch, len(pick), f'{(k + 1) * a.batch / (time.time() - t0):.0f} photos/s', flush=True)
    mu = S1 / n
    cov = S2 / n - torch.outer(mu, mu)
    del S2
    w, v = torch.linalg.eigh(cov)
    w, v = w.flip(0), v.flip(1)
    out = folder(a.tag, 'train')
    out.mkdir(parents=True, exist_ok=True)
    np.savez(out / 'pca.tmp.npz', mean=mu.float().cpu().numpy(), comp=v[:, :1024].T.float().cpu().numpy())
    os.replace(out / 'pca.tmp.npz', out / 'pca.npz')
    (out / 'pca.json').write_text(json.dumps({'photos': n, 'in': int(mu.shape[0]), 'out': 1024, 'variance_kept': float(w[:1024].sum() / w.sum()),
                                              'arch': a.arch, 'weights': a.weights, 'size': a.size, 'mean_patch': not a.no_mean, 'lora': a.lora}))
    print('pca variance kept', float(w[:1024].sum() / w.sum()), 'on', n, 'photographs', flush=True)


def run_split(model, pca, split, a):
    ids, ext = G.row_ids(split), G.extensions(split)
    N, C = len(ids), G.CHUNK
    out = folder(a.tag, split)
    (out / 'chunks').mkdir(parents=True, exist_ok=True)
    order = [c for c in range((N + C - 1) // C) if c % a.shards == a.shard and not (out / 'chunks' / f'c{c:05d}.npy').exists()]
    print(split, 'rows', N, 'chunks to do', len(order), flush=True)
    if a.limit_chunks:
        order = order[:a.limit_chunks]
    if not order:
        return
    (out / 'emb-0.ids').write_text('\n'.join(map(str, ids)) + '\n')
    assert C % a.batch == 0
    idx = [i for c in order for i in range(c * C, min(N, (c + 1) * C))]
    buf, filled, ci, pos, t0 = [], 0, 0, 0, time.time()
    for x, ok in G.loader_for([ids[i] for i in idx], ext, split, a.batch, a.workers):
        with torch.no_grad(), torch.autocast('cuda', dtype=torch.bfloat16):
            z = tokens(model, prep(x.cuda(non_blocking=True), a.size), not a.no_mean)
        z = ((z.float() - pca['mean']) @ pca['comp'].T).half().cpu().numpy()
        z[~ok.numpy()] = 0
        buf.append(z); filled += len(z); pos += len(z)
        c = order[ci]
        if filled == min(N, (c + 1) * C) - c * C:
            tmp = out / 'chunks' / f'c{c:05d}.tmp.npy'
            np.save(tmp, np.concatenate(buf))
            os.replace(tmp, out / 'chunks' / f'c{c:05d}.npy')
            buf, filled, ci = [], 0, ci + 1
        if (pos // a.batch) % 20 == 0:
            print(f'{split} {pos}/{len(idx)} {pos / (time.time() - t0):.0f} photos/s', flush=True)
    print(split, 'shard done', pos, 'photographs in', int(time.time() - t0), 's', flush=True)


def merge(a):
    for split in a.splits.split(','):
        out = folder(a.tag, split)
        if (out / 'emb-0.npy').exists() and not (out / 'chunks').exists():
            continue                                     # already merged (two jobs sharing the shards both merge)
        N, C = len(G.row_ids(split)), G.CHUNK
        have = sorted(h for h in (out / 'chunks').glob('c*.npy') if '.tmp' not in h.name)
        if len(have) != (N + C - 1) // C:
            raise SystemExit(f'{out} incomplete: {len(have)} of {(N + C - 1) // C} chunks')
        mm = np.lib.format.open_memmap(out / 'emb-0.tmp.npy', mode='w+', dtype=np.float16, shape=(N, 1024))
        for h in have:
            c = int(h.stem[1:])
            z = np.load(h)
            mm[c * C:c * C + len(z)] = z
        mm.flush()
        os.replace(out / 'emb-0.tmp.npy', out / 'emb-0.npy')
        for h in have:
            h.unlink()
        (out / 'chunks').rmdir()
        print(out, mm.shape, flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--arch', default='vit_large_patch16_dinov3')
    p.add_argument('--weights', default='dinov3-vitl16', help='folder under staged-models-v1 with model.safetensors')
    p.add_argument('--size', type=int, default=256, help='input side in pixels (a multiple of 16)')
    p.add_argument('--tag', required=True, help='output folders emb-d3-TAG and emb-d3-TAG-field')
    p.add_argument('--lora', default='', help='adapter weights of dino_adapter.py')
    p.add_argument('--no-mean', action='store_true', help='CLS tokens only')
    p.add_argument('--splits', default='field,train')
    p.add_argument('--shard', type=int, default=0)
    p.add_argument('--shards', type=int, default=1)
    p.add_argument('--batch', type=int, default=128)
    p.add_argument('--workers', type=int, default=30)
    p.add_argument('--fit-pca', action='store_true')
    p.add_argument('--pca-sample', type=int, default=100000)
    p.add_argument('--merge', action='store_true')
    p.add_argument('--limit-chunks', type=int, default=0, help='test runs: only the first n chunks of each split')
    a = p.parse_args()
    if a.merge:
        return merge(a)
    torch.backends.cuda.matmul.allow_tf32 = True
    model = build(a.arch, a.weights)
    if a.lora:
        import dino_adapter
        dino_adapter.load(model, a.lora)
    model = model.cuda().eval()
    pf = folder(a.tag, 'train') / 'pca.npz'
    if a.fit_pca:
        if pf.exists():
            print('pca.npz exists, kept', flush=True)
        else:
            fit_pca(model, a)
        return
    z = np.load(pf)
    pca = {k: torch.from_numpy(z[k]).cuda() for k in ('mean', 'comp')}
    for split in a.splits.split(','):
        run_split(model, pca, split, a)


if __name__ == '__main__':
    main()
