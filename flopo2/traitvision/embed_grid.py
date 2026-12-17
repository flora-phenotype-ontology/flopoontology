"""Frozen spatial / multi-scale image features for the plant-trait photo model (GPU job on ORIX; standalone).

    python embed_grid.py --model bioclip2[,dinov3] --mode grid[,tiles] --fit-pca        # once per model, writes pca.npz
    python embed_grid.py --model bioclip2,dinov3 --mode grid,tiles --shard 0 --shards 4  # chunked, resumable
    python embed_grid.py --merge                                                         # chunks -> single arrays (CPU)

Rows are keyed exactly as ``train.load_embeddings(<ref>)``: the ``emb-*.ids`` files of the reference embedding folder
(``emb`` for the training photographs, ``emb-field`` for the observer photographs), sorted by file name and concatenated.
Row i of every array written here is the photograph ``ids.txt[i]`` (a photograph that cannot be decoded gets zeros and
``ok[i] = False``, so the length never changes).

Every photograph is decoded once to a 448 x 448 square (short side resized to 448, centre crop; the same field of view
as the 224 px centre crop of ``embed.py``), uint8 on the CPU; everything else happens on the GPU:

* grid (bioclip2): that square resized to 224. CLS token of the last four blocks (block 21-24), each through ln_post and
  L2-normalised, concatenated (4096) -> PCA 1024; patch tokens of block 23 (ln_post), 16 x 16 grid average-pooled to
  4 x 4 -> PCA 128 per token (one PCA shared by the 16 tokens).  Files: cls.npy (N,1024), grid.npy (N,16,128).
* grid (dinov3, timm vit_large_patch16_dinov3.lvd1689m, 256 px so that the patch grid is 16 x 16): same, with the last
  four blocks for the CLS tokens and the last block (after the final norm) for the patch tokens.
* tiles (bioclip2): the four 224 x 224 quadrants of the 448 square (row-major: top-left, top-right, bottom-left,
  bottom-right), each through the BioCLIP 2 image encoder, L2-normalised (same embedding as ``emb``).
  File: tiles.npy (N,4,768).
"""
import argparse
import csv
import glob
import json
import os
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image

ROOT = Path('/mnt/data/u/hohndor/flopo-vision')
DATA = ROOT / 'pilot-v1'
MODELS = ROOT / 'staged-models-v1'
CHUNK = 4096
SIDE = 448
SPLITS = {
    'train': dict(ref='emb', images='images', manifests=['inat-photos-v3-all.tsv', 'inat-photos-v3.tsv', 'inat-photos.tsv',
                  'inat-photos-v2.tsv', 'inat-photos-new.tsv', 'inat-photos-new3.tsv', 'inat-photos-v3-rest.tsv'],
                  suffix=''),
    'field': dict(ref='emb-field', images='field/images', manifests=['field/field-obs-photos.tsv', 'field/field-photos.tsv',
                  'field/field-photos-rest.tsv'], suffix='-field'),
}
SUFFIX = ''  # test runs write to emb-...-test
FOLDER = {('bioclip2', 'grid'): 'emb-bc2grid', ('bioclip2', 'tiles'): 'emb-bc2tiles', ('dinov3', 'grid'): 'emb-dinov3grid'}


def row_ids(split):
    ids = []
    for f in sorted(glob.glob(str(DATA / SPLITS[split]['ref'] / 'emb-*.npy'))):
        n = np.load(f, mmap_mode='r').shape[0]
        got = [int(x) for x in Path(f).with_suffix('.ids').read_text().split()]
        assert len(got) == n, f
        ids.extend(got)
    return ids


def extensions(split):
    ext = {}
    for m in SPLITS[split]['manifests']:
        if (DATA / m).exists():
            for r in csv.DictReader(open(DATA / m), delimiter='\t'):
                ext.setdefault(int(r['photo_id']), r.get('extension') or 'jpg')
    return ext


class Photos(torch.utils.data.Dataset):
    def __init__(self, ids, ext, images):
        self.ids, self.ext, self.images = ids, ext, images

    def __len__(self):
        return len(self.ids)

    def __getitem__(self, i):
        pid = self.ids[i]
        try:
            e = self.ext.get(pid, 'jpg')
            im = Image.open(self.images / f'{pid % 1000:03d}' / f'{pid}.{e}')
            im.draft('RGB', (SIDE, SIDE))  # JPEG decoder scales by 1/2, 1/4, 1/8 while the size stays >= 448
            im = im.convert('RGB')
            w, h = im.size
            s = SIDE / min(w, h)
            im = im.resize((max(SIDE, round(w * s)), max(SIDE, round(h * s))), Image.BICUBIC)
            w, h = im.size
            l, t = (w - SIDE) // 2, (h - SIDE) // 2
            im = im.crop((l, t, l + SIDE, t + SIDE))
            return torch.from_numpy(np.asarray(im).copy()).permute(2, 0, 1), True
        except Exception:
            return torch.zeros(3, SIDE, SIDE, dtype=torch.uint8), False


class Encoder:
    """Frozen encoder. features(x uint8 on GPU, B x 3 x 448 x 448) -> dict of float32 tensors."""

    def __init__(self, name, modes):
        self.name, self.modes = name, modes
        self.cls_blocks = (20, 21, 22, 23)
        if name == 'bioclip2':
            import open_clip
            d = MODELS / 'bioclip2'
            cfg = json.loads((d / 'open_clip_config.json').read_text())
            self.model, _, _ = open_clip.create_model_and_transforms(
                'ViT-L-14', pretrained=str(d / 'open_clip_model.safetensors'), device='cuda',
                image_mean=cfg['preprocess_cfg']['mean'], image_std=cfg['preprocess_cfg']['std'])
            self.mean, self.std, self.size = cfg['preprocess_cfg']['mean'], cfg['preprocess_cfg']['std'], 224
            self.patch_block = 22
            self.store = {}
            tr = self.model.visual.transformer
            self.batch_first = getattr(tr, 'batch_first', True)
            for b in set(self.cls_blocks) | {self.patch_block}:
                tr.resblocks[b].register_forward_hook(lambda m, i, o, b=b: self.store.__setitem__(b, o))
        elif name == 'dinov3':
            import timm
            d = MODELS / 'dinov3-vitl16'
            self.model = timm.create_model('vit_large_patch16_dinov3', pretrained=True, num_classes=0,
                                           pretrained_cfg_overlay={'file': str(d / 'model.safetensors'), 'num_classes': 0})
            self.mean, self.std, self.size = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225), 256
        else:
            raise SystemExit('unknown model ' + name)
        self.model = self.model.cuda().eval()
        self.pca = None

    def load_pca(self, path):
        z = np.load(path)
        self.pca = {k: torch.from_numpy(z[k]).cuda() for k in ('cls_mean', 'cls_comp', 'patch_mean', 'patch_comp')}

    def prep(self, x, size):
        x = x.float() / 255
        if size != x.shape[-1]:
            x = F.interpolate(x, size=(size, size), mode='bicubic', antialias=True, align_corners=False).clamp_(0, 1)
        m = torch.tensor(self.mean, device=x.device).view(1, 3, 1, 1)
        s = torch.tensor(self.std, device=x.device).view(1, 3, 1, 1)
        return (x - m) / s

    def tokens(self, x):
        """(cls: B x 4 x 1024 L2-normalised, patches: B x 16 x 1024 pooled 4 x 4, final: B x 768 or None)"""
        x = self.prep(x, self.size)
        if self.name == 'bioclip2':
            v = self.model.visual
            final = F.normalize(v(x).float(), dim=-1)
            outs = {}
            for b, o in self.store.items():
                o = o if self.batch_first else o.permute(1, 0, 2)
                outs[b] = v.ln_post(o).float()
            cls = torch.stack([outs[b][:, 0] for b in self.cls_blocks], 1)
            pt = outs[self.patch_block][:, 1:]
        else:
            res = self.model.forward_intermediates(x, indices=list(self.cls_blocks), return_prefix_tokens=True, norm=True,
                                                   output_fmt='NLC', intermediates_only=True)
            cls = torch.stack([pre[:, 0] for _, pre in res], 1).float()
            pt = res[-1][0].float()
            final = None
        B, L, D = pt.shape
        g = int(L ** 0.5)
        pt = F.adaptive_avg_pool2d(pt.transpose(1, 2).reshape(B, D, g, g), 4).flatten(2).transpose(1, 2)
        return F.normalize(cls, dim=-1), pt, final

    @torch.no_grad()
    def features(self, x):
        out = {}
        if 'grid' in self.modes or 'pca' in self.modes:
            cls, pt, final = self.tokens(x)
            out['_cls'], out['_pt'], out['_final'] = cls.flatten(1), pt, final
            if self.pca is not None:
                with torch.autocast('cuda', enabled=False):
                    out['cls'] = ((cls.flatten(1).float() - self.pca['cls_mean']) @ self.pca['cls_comp'].T).half()
                    out['grid'] = ((pt.float() - self.pca['patch_mean']) @ self.pca['patch_comp'].T).half()
        if 'tiles' in self.modes:
            B = x.shape[0]
            h = SIDE // 2
            t = torch.stack([x[:, :, :h, :h], x[:, :, :h, h:], x[:, :, h:, :h], x[:, :, h:, h:]], 1).flatten(0, 1)
            z = F.normalize(self.model.encode_image(self.prep(t, 224)).float(), dim=-1)
            out['tiles'] = z.view(B, 4, -1).half()
        return out


def loader_for(ids, ext, split, batch, workers):
    ds = Photos(ids, ext, DATA / SPLITS[split]['images'])
    return torch.utils.data.DataLoader(ds, batch_size=batch, num_workers=workers, pin_memory=True, prefetch_factor=3,
                                       persistent_workers=False)


def fit_pca(enc, ids, ext, out, a):
    rng = np.random.default_rng(0)
    pick = sorted(rng.choice(len(ids), size=min(a.pca_sample, len(ids)), replace=False).tolist())
    sel = [ids[i] for i in pick]
    d = {'cls': (4096, 1024), 'patch': (1024, 128)}
    S1 = {k: torch.zeros(v[0], dtype=torch.float64, device='cuda') for k, v in d.items()}
    S2 = {k: torch.zeros(v[0], v[0], dtype=torch.float64, device='cuda') for k, v in d.items()}
    n = {'cls': 0, 'patch': 0}
    enc.modes = {'pca'}
    t0 = time.time()
    for k, (x, ok) in enumerate(loader_for(sel, ext, 'train', a.batch, a.workers)):
        with torch.autocast('cuda', dtype=torch.bfloat16):
            o = enc.features(x.cuda(non_blocking=True))
        ok = ok.cuda()
        for key, z in (('cls', o['_cls'][ok]), ('patch', o['_pt'][ok].flatten(0, 1))):
            z = z.double()
            S1[key] += z.sum(0)
            S2[key] += z.T @ z
            n[key] += z.shape[0]
        if k % 50 == 0:
            print('pca', k * a.batch, len(sel), f'{(k + 1) * a.batch / (time.time() - t0):.0f} img/s', flush=True)
    res = {}
    for key, (dim, keep) in d.items():
        mu = S1[key] / n[key]
        cov = S2[key] / n[key] - torch.outer(mu, mu)
        w, v = torch.linalg.eigh(cov)
        w, v = w.flip(0), v.flip(1)
        res[f'{key}_mean'] = mu.float().cpu().numpy()
        res[f'{key}_comp'] = v[:, :keep].T.float().cpu().numpy()
        res[f'{key}_evr'] = (w[:keep] / w.sum()).float().cpu().numpy()
        print(key, 'variance kept', float(w[:keep].sum() / w.sum()), 'on', n[key], 'vectors', flush=True)
    Path(out).mkdir(parents=True, exist_ok=True)
    np.savez(Path(out) / 'pca.tmp.npz', **res)
    os.replace(Path(out) / 'pca.tmp.npz', Path(out) / 'pca.npz')
    (Path(out) / 'pca.json').write_text(json.dumps({'photos': len(sel), 'seed': 0, 'source': 'emb (training photographs)',
                                                    'sample_rows': pick[:5], 'cls_in': 4096, 'cls_out': 1024,
                                                    'patch_in': 1024, 'patch_out': 128}))


def reference_embeddings(split):
    """memmaps of the existing BioCLIP 2 embeddings in row order, to check that the grid pass reproduces them"""
    return [np.load(f, mmap_mode='r') for f in sorted(glob.glob(str(DATA / SPLITS[split]['ref'] / 'emb-*.npy')))]


def run_split(encs, split, a):
    ids = row_ids(split)
    ext = extensions(split)
    N = len(ids)
    todo = {}  # chunk -> list of encoders still to write
    for c in range((N + CHUNK - 1) // CHUNK):
        if c % a.shards != a.shard:
            continue
        for e in encs:
            for mode in e.modes:
                out = DATA / (FOLDER[(e.name, mode)] + SUFFIX + SPLITS[split]['suffix'])
                (out / 'chunks').mkdir(parents=True, exist_ok=True)
                if not (out / 'chunks' / f'c{c:05d}.npz').exists():
                    todo.setdefault(c, []).append((e, mode, out))
    order = sorted(todo)
    print(split, 'rows', N, 'chunks for this shard', len([c for c in range(N // CHUNK + 1) if c % a.shards == a.shard]),
          'to do', len(order), flush=True)
    if not order:
        return
    for e, mode, out in {(e.name, mode): (e, mode, out) for c in todo for e, mode, out in todo[c]}.values():
        (out / 'ids.txt').write_text('\n'.join(map(str, ids)) + '\n')
    if a.limit_chunks:
        order = order[:a.limit_chunks]
    assert CHUNK % a.batch == 0
    idx = [i for c in order for i in range(c * CHUNK, min(N, (c + 1) * CHUNK))]
    ref = reference_embeddings(split) if split == 'train' else None
    loader = loader_for([ids[i] for i in idx], ext, split, a.batch, a.workers)
    buf, pos, filled, ci, t0, checked, wait = {}, 0, 0, 0, time.time(), 0, 0.0
    tl = time.time()
    for x, ok in loader:
        wait += time.time() - tl
        x = x.cuda(non_blocking=True)
        feats = {}
        with torch.autocast('cuda', dtype=torch.bfloat16):
            for e in encs:
                feats[e.name] = e.features(x)
        okc = ok.numpy()
        B = len(okc)
        if checked < 3 and ref is not None and feats.get('bioclip2', {}).get('_final') is not None:
            rows = idx[pos:pos + B]
            if rows[-1] < ref[0].shape[0]:
                r = np.asarray(ref[0][rows[0]:rows[-1] + 1]).astype(np.float32)
                cs = (feats['bioclip2']['_final'].cpu().numpy() * r).sum(1) if rows[-1] - rows[0] + 1 == B else None
                if cs is not None:
                    print('check: cosine of the BioCLIP 2 embedding computed here to the stored emb: mean %.4f min %.4f' %
                          (cs[okc].mean(), cs[okc].min()), flush=True)
                    checked += 1
        for e in encs:
            for mode in e.modes:
                for nme in (('cls', 'grid') if mode == 'grid' else ('tiles',)):
                    z = feats[e.name][nme].cpu().numpy()
                    z[~okc] = 0
                    buf.setdefault((e, mode, nme), []).append(z)
                buf.setdefault((e, mode, 'ok'), []).append(okc)
        pos += B
        filled += B
        c = order[ci]
        if filled == min(N, (c + 1) * CHUNK) - c * CHUNK:
            for e in encs:
                for mode in e.modes:
                    out = DATA / (FOLDER[(e.name, mode)] + SUFFIX + SPLITS[split]['suffix'])
                    arrs = {k[2]: np.concatenate(v) for k, v in buf.items() if k[0] is e and k[1] == mode}
                    tmp = out / 'chunks' / f'c{c:05d}.tmp.npz'
                    np.savez(tmp, **arrs)
                    os.replace(tmp, out / 'chunks' / f'c{c:05d}.npz')
            buf, filled, ci = {}, 0, ci + 1
        if (pos // a.batch) % 20 == 0:
            el = time.time() - t0
            print(f'{split} {pos}/{len(idx)} {pos / el:.0f} photos/s, waiting for data {100 * wait / el:.0f}% of the time', flush=True)
        tl = time.time()
    print(split, 'shard done', pos, 'photos in', int(time.time() - t0), 's', flush=True)


def merge(a):
    for (model, mode), folder in FOLDER.items():
        for split in SPLITS:
            out = DATA / (folder + SUFFIX + SPLITS[split]['suffix'])
            if not (out / 'chunks').exists():
                continue
            N = len(row_ids(split))
            nch = (N + CHUNK - 1) // CHUNK
            have = sorted((out / 'chunks').glob('c*.npz'))
            have = [h for h in have if '.tmp' not in h.name]
            if len(have) != nch:
                print(out, 'incomplete', len(have), 'of', nch, flush=True)
                continue
            first = np.load(have[0])
            mm = {}
            for k in first.files:
                shape = (N,) + first[k].shape[1:]
                mm[k] = np.lib.format.open_memmap(out / f'{k}.tmp.npy', mode='w+', dtype=first[k].dtype, shape=shape)
            for h in have:
                c = int(h.stem[1:])
                z = np.load(h)
                for k in z.files:
                    mm[k][c * CHUNK:c * CHUNK + len(z[k])] = z[k]
            for k, m in mm.items():
                m.flush()
                os.replace(out / f'{k}.tmp.npy', out / f'{k}.npy')
            ok = np.load(out / 'ok.npy')
            (out / 'meta.json').write_text(json.dumps({'rows': N, 'unreadable': int((~ok).sum()),
                                                       'files': {k: list(m.shape) for k, m in mm.items()},
                                                       'row_rule': f'ids.txt = concatenated emb-*.ids of {SPLITS[split]["ref"]}'}))
            print(out, {k: m.shape for k, m in mm.items()}, 'unreadable', int((~ok).sum()), flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--model', default='bioclip2')
    p.add_argument('--mode', default='grid')
    p.add_argument('--splits', default='field,train')
    p.add_argument('--shard', type=int, default=0)
    p.add_argument('--shards', type=int, default=1)
    p.add_argument('--batch', type=int, default=128)
    p.add_argument('--workers', type=int, default=30)
    p.add_argument('--fit-pca', action='store_true')
    p.add_argument('--refit-pca', action='store_true')
    p.add_argument('--pca-sample', type=int, default=100000)
    p.add_argument('--merge', action='store_true')
    p.add_argument('--suffix', default='', help='appended to the output folder names (test runs)')
    p.add_argument('--limit-chunks', type=int, default=0, help='test runs: only the first n chunks of each split')
    a = p.parse_args()
    global SUFFIX
    SUFFIX = a.suffix
    if a.merge:
        return merge(a)
    torch.backends.cuda.matmul.allow_tf32 = True
    models, modes = a.model.split(','), a.mode.split(',')
    combos = [(m, md) for m in models for md in modes if (m, md) in FOLDER]
    encs = []
    for m in models:
        e = Encoder(m, [md for (mm, md) in combos if mm == m])
        encs.append(e)
    if a.fit_pca:
        for e in encs:
            if 'grid' in e.modes and (DATA / (FOLDER[(e.name, 'grid')] + SUFFIX) / 'pca.npz').exists() and not a.refit_pca:
                print('pca.npz of', e.name, 'exists, kept (a refit would make earlier chunks inconsistent)', flush=True)
            elif 'grid' in e.modes:
                fit_pca(e, row_ids('train'), extensions('train'), DATA / (FOLDER[(e.name, 'grid')] + SUFFIX), a)
        return
    for e in encs:
        if 'grid' in e.modes:
            e.load_pca(DATA / (FOLDER[(e.name, 'grid')] + SUFFIX) / 'pca.npz')
    for split in a.splits.split(','):
        run_split(encs, split, a)


if __name__ == '__main__':
    main()
