"""Low-rank adapters for DINOv3, trained on the flora traits of the photographed species (GPU job on ORIX; standalone).

The image model stays as published; small low-rank additions to the attention weights of every block (LoRA) are trained so
that linear heads on its output predict the flora values of the species in the photograph: for a categorical trait the
probability of the set of values the floras allow, for a size or count the log10 value. The species name is never a target.

The genera of the held-out folds (``--holdout 0`` = fold 0 of ``baseline_v2.py``: buckets 0 and 1) are never seen, neither their
photographs nor their labels. Whether the adapters learned traits or the look of the training species is read on those
genera: the script prints hit-in-set accuracy on a sample of their photographs during training, and ``embed_dino.py --lora``
then writes embeddings that go through the usual benchmark, scored on the held-out genera only.

    python dino_adapter.py --out adapters/l256-f0 --holdout 0 [--epochs 2 --rank 16 --size 256]

``--pairs`` aims the training at differences inside a genus. Every batch is made of genera, two species of each genus that
the floras describe differently, and ``--pair-photos`` photographs of each species. Added to the loss above: for every trait
on which the two species have disjoint flora sets S_A and S_B, a photograph a of A and b of B should be ordered
d(a) > d(b), d(x) = log P_x(S_A) - log P_x(S_B) (logistic loss on d(a) - d(b)); for sizes and counts the difference of the two
predictions should equal the difference of the flora values. Anything the model answers the same for the whole genus cancels
in these terms, as in ``bench_contrast.py``. The log gets the share of rightly ordered pairs in the held-out genera.

Resumable: ``OUT/state.pt`` is written every ``--save`` steps and read on start. Final adapter weights: ``OUT/lora.pt``.
"""
import argparse
import collections
import csv
import json
import math
import os
import random
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from torch.nn.utils import parametrize

import embed_dino as E
import embed_grid as G

import hashlib


def bucket(name):
    return int(hashlib.md5(name.encode()).hexdigest()[:8], 16) % 10


def held_out(genus, folds):
    return any((bucket(genus) - 2 * f) % 10 < 2 for f in folds)


class LoRA(torch.nn.Module):
    """weight + B A * (alpha / rank); B starts at zero, so the model starts unchanged."""

    def __init__(self, out_f, in_f, rank, alpha):
        super().__init__()
        self.A = torch.nn.Parameter(torch.randn(rank, in_f) / math.sqrt(in_f))
        self.B = torch.nn.Parameter(torch.zeros(out_f, rank))
        self.scale = alpha / rank

    def forward(self, w):
        return w + (self.B @ self.A).to(w.dtype) * self.scale


def add_lora(model, rank, alpha, targets=('attn.qkv', 'attn.proj')):
    """Freeze the model and add adapters to the named linear layers of every block; returns the adapter parameters."""
    for q in model.parameters():
        q.requires_grad_(False)
    params = []
    for name, m in model.named_modules():
        if isinstance(m, torch.nn.Linear) and any(name.endswith(t) for t in targets) and '.blocks.' in '.' + name:
            parametrize.register_parametrization(m, 'weight', LoRA(m.out_features, m.in_features, rank, alpha))
            params += list(m.parametrizations.weight[0].parameters())
    for q in params:
        q.requires_grad_(True)
    return params


def lora_state(model):
    return {k: v for k, v in model.state_dict().items() if '.parametrizations.weight.0.' in k}


def load(model, path):
    """Add the adapters stored in ``path`` (lora.pt) to a freshly built model."""
    z = torch.load(path, map_location='cpu')
    add_lora(model, z['rank'], z['alpha'], tuple(z['targets']))
    missing = set(z['lora']) - set(model.state_dict())
    assert not missing, missing
    model.load_state_dict(z['lora'], strict=False)
    print('adapters loaded:', len(z['lora']) // 2, 'layers, rank', z['rank'], flush=True)


def features(model, x):
    """CLS token and mean patch token of the last block (after the final norm), concatenated."""
    t = model.forward_features(x)
    n = getattr(model, 'num_prefix_tokens', 1)
    return torch.cat([t[:, 0], t[:, n:].mean(1)], 1).float()


class Photos(torch.utils.data.Dataset):
    """Photograph, random crop (training) or centre crop, with the row of its species."""

    def __init__(self, rows, images, size, train):
        self.rows, self.images, self.size, self.train = rows, images, size, train

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        pid, ext, sp = self.rows[i]
        S = self.size
        try:
            im = Image.open(self.images / f'{pid % 1000:03d}' / f'{pid}.{ext}')
            im.draft('RGB', (S * 2, S * 2))
            im = im.convert('RGB')
            w, h = im.size
            if self.train:
                for _ in range(10):
                    area = random.uniform(0.35, 1.0) * w * h
                    r = math.exp(random.uniform(math.log(3 / 4), math.log(4 / 3)))
                    cw, ch = round(math.sqrt(area * r)), round(math.sqrt(area / r))
                    if cw <= w and ch <= h:
                        break
                else:
                    cw = ch = min(w, h)
                l, t = random.randint(0, w - cw), random.randint(0, h - ch)
                im = im.resize((S, S), Image.BICUBIC, box=(l, t, l + cw, t + ch))
                if random.random() < 0.5:
                    im = im.transpose(Image.FLIP_LEFT_RIGHT)
            else:
                c = min(w, h)
                l, t = (w - c) // 2, (h - c) // 2
                im = im.resize((S, S), Image.BICUBIC, box=(l, t, l + c, t + c))
            return torch.from_numpy(np.asarray(im).copy()).permute(2, 0, 1), sp, True
        except Exception:
            return torch.zeros(3, S, S, dtype=torch.uint8), sp, False


class PairBatches:
    """Batches of ``genera`` x 2 species x ``photos`` row numbers; the two species of a genus differ in a flora value when such
    a pair is found in ten draws. Genera are drawn in proportion to the square root of their photographs."""

    def __init__(self, rows, genus_of, differ, genera, photos, n, seed):
        self.by_sp = collections.defaultdict(list)
        for i, (_, _, sp) in enumerate(rows):
            self.by_sp[sp].append(i)
        by_g = collections.defaultdict(list)
        for sp in sorted(self.by_sp):
            by_g[genus_of[sp]].append(sp)
        rng = random.Random(0)
        self.groups = []
        for g in sorted(by_g):
            spp = by_g[g]
            if len(spp) >= 2 and any(differ(*rng.sample(spp, 2)) for _ in range(20)):
                self.groups.append(spp)
        w = [math.sqrt(sum(len(self.by_sp[s]) for s in spp)) for spp in self.groups]
        self.cum = list(np.cumsum(w))
        self.differ, self.genera, self.photos, self.n, self.seed = differ, genera, photos, n, seed

    def __len__(self):
        return self.n

    def __iter__(self):
        rng = random.Random(self.seed)
        for _ in range(self.n):
            batch = []
            for spp in rng.choices(self.groups, cum_weights=self.cum, k=self.genera):
                for _ in range(10):
                    a, b = rng.sample(spp, 2)
                    if self.differ(a, b):
                        break
                for s in (a, b):
                    batch += rng.choices(self.by_sp[s], k=self.photos)
            yield batch


def targets(data, labels, measures, min_species=30):
    """species list, {trait: classes}, allowed-set matrices and size targets per species."""
    lab, num, genus = collections.defaultdict(dict), collections.defaultdict(dict), {}
    for r in csv.DictReader(open(data / labels), delimiter='\t'):
        genus[r['taxon']] = r['genus']
        if not r['trait'].startswith('absent_'):
            lab[r['trait']][r['taxon']] = r['allowed'].split('|')
    for r in csv.DictReader(open(data / measures), delimiter='\t'):
        num[r['trait']][r['taxon']] = float(r['log10_m'])
    return lab, num, genus


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--arch', default='vit_large_patch16_dinov3')
    p.add_argument('--weights', default='dinov3-vitl16')
    p.add_argument('--size', type=int, default=256)
    p.add_argument('--holdout', default='0', help='folds whose genera are never seen (comma-separated)')
    p.add_argument('--labels', default='labels-v6.tsv')
    p.add_argument('--measures', default='measure-labels-v4.tsv')
    p.add_argument('--rank', type=int, default=16)
    p.add_argument('--alpha', type=float, default=16.0)
    p.add_argument('--targets', default='attn.qkv,attn.proj')
    p.add_argument('--epochs', type=float, default=2.0)
    p.add_argument('--batch', type=int, default=256)
    p.add_argument('--lr', type=float, default=1e-4)
    p.add_argument('--lr-heads', type=float, default=1e-3)
    p.add_argument('--wd', type=float, default=0.01)
    p.add_argument('--workers', type=int, default=30)
    p.add_argument('--save', type=int, default=500)
    p.add_argument('--val-photos', type=int, default=8192)
    p.add_argument('--max-steps', type=int, default=0, help='test runs')
    p.add_argument('--seed', type=int, default=0)
    p.add_argument('--pairs', action='store_true', help='batches of congeneric species pairs and the within-genus loss')
    p.add_argument('--pair-photos', type=int, default=2, help='photographs per species in a pair batch')
    p.add_argument('--pair-weight', type=float, default=1.0)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    random.seed(a.seed); torch.manual_seed(a.seed)
    folds = [int(f) for f in a.holdout.split(',')]
    data = G.DATA
    lab, num, genus = targets(data, a.labels, a.measures)

    rows_tr, rows_va, species, six = [], [], [], {}
    for r in csv.DictReader(open(data / 'inat-photos-v3-all.tsv'), delimiter='\t'):
        t = r['taxon']
        if t not in genus:
            continue
        if t not in six:
            six[t] = len(species); species.append(t)
        (rows_va if held_out(t.split()[0], folds) else rows_tr).append((int(r['photo_id']), r.get('extension') or 'jpg', six[t]))
    rng = random.Random(0)
    rng.shuffle(rows_va)
    rows_va_all, rows_va = rows_va, rows_va[:a.val_photos]
    train_species = {s for _, _, s in rows_tr}
    print('photographs: training', len(rows_tr), 'held-out genera (sample)', len(rows_va), 'species', len(species),
          'of them training', len(train_species), flush=True)

    # targets per species; classes and size statistics from the training species only
    traits, M, sizes = [], {}, []
    for trait in sorted(lab):
        cnt = collections.Counter(v for t, vs in lab[trait].items() if six.get(t) in train_species for v in vs)
        classes = sorted(c for c, n in cnt.items() if n >= 30)
        if len(classes) < 2:
            continue
        cix = {c: i for i, c in enumerate(classes)}
        m = torch.zeros(len(species), len(classes))
        for t, vs in lab[trait].items():
            if t in six:
                for v in vs:
                    if v in cix:
                        m[six[t], cix[v]] = 1
        traits.append((trait, classes)); M[trait] = m.cuda()
    Y = torch.full((len(species), len(num)), float('nan'))
    for k, trait in enumerate(sorted(num)):
        sizes.append(trait)
        for t, v in num[trait].items():
            if t in six:
                Y[six[t], k] = v
    tr_idx = torch.tensor(sorted(train_species))
    mu = torch.nanmean(Y[tr_idx], 0)
    sd = torch.sqrt(torch.nanmean((Y[tr_idx] - mu) ** 2, 0)).clamp(min=1e-3)
    Y = ((Y - mu) / sd).cuda()
    print('traits', len(traits), 'sizes and counts', len(sizes), flush=True)

    if a.pairs:
        assert a.batch % (2 * a.pair_photos) == 0
        sets = [{} for _ in species]
        for trait, classes in traits:
            ok = set(classes)
            for t, vs in lab[trait].items():
                if t in six and ok & set(vs):
                    sets[six[t]][trait] = frozenset(ok & set(vs))
        vals = [{} for _ in species]
        for trait in num:
            for t, v in num[trait].items():
                if t in six:
                    vals[six[t]][trait] = v
        lim = math.log10(1.5)

        def differ(x, y):
            return any(k in sets[y] and not (v & sets[y][k]) for k, v in sets[x].items()) or \
                any(k in vals[y] and abs(v - vals[y][k]) > lim for k, v in vals[x].items())
        genus_of = [t.split()[0] for t in species]
        n_g = a.batch // (2 * a.pair_photos)
        pb_va = PairBatches(rows_va_all, genus_of, differ, n_g, a.pair_photos, max(1, a.val_photos // a.batch), 1)
        va_batches = list(pb_va)
        print('pair batches:', n_g, 'genera x 2 species x', a.pair_photos, 'photographs; held-out genera with a differing pair', len(pb_va.groups), flush=True)

    torch.backends.cuda.matmul.allow_tf32 = True
    model = E.build(a.arch, a.weights)
    lora = add_lora(model, a.rank, a.alpha, tuple(a.targets.split(',')))
    model = model.cuda().train()
    width = model.num_features * 2
    heads = torch.nn.ModuleDict({t: torch.nn.Linear(width, len(c)) for t, c in traits})
    heads['_sizes'] = torch.nn.Linear(width, len(sizes))
    heads = heads.cuda()
    print('adapter parameters', sum(q.numel() for q in lora), 'in', len(lora) // 2, 'layers', flush=True)
    opt = torch.optim.AdamW([{'params': lora, 'lr': a.lr, 'weight_decay': a.wd},
                             {'params': heads.parameters(), 'lr': a.lr_heads, 'weight_decay': a.wd}])
    base_lr = [a.lr, a.lr_heads]
    steps_epoch = len(rows_tr) // a.batch
    total = int(a.epochs * steps_epoch) if not a.max_steps else a.max_steps
    step, order_seed = 0, a.seed
    st = a.out / 'state.pt'
    if st.exists():
        z = torch.load(st, map_location='cuda')
        model.load_state_dict(z['lora'], strict=False); heads.load_state_dict(z['heads']); opt.load_state_dict(z['opt'])
        step = z['step']
        print('resumed at step', step, flush=True)

    def losses(f, sp):
        out, n = 0.0, 0
        hit = {}
        for trait, _ in traits:
            m = M[trait][sp]
            has = m.sum(1) > 0
            if has.any():
                lp = F.log_softmax(heads[trait](f[has]), 1)
                out = out + -(torch.logsumexp(lp.masked_fill(m[has] == 0, -1e9), 1)).mean(); n += 1
                hit[trait] = (m[has].gather(1, lp.argmax(1, keepdim=True)).float().mean().item(), int(has.sum()))
        y = Y[sp]
        ok = ~torch.isnan(y)
        if ok.any():
            pr = heads['_sizes'](f)
            out = out + 4 * F.huber_loss(pr[ok], y[ok], delta=1.0); n += 1
            hit['_sizes_rmse'] = (torch.sqrt(((pr[ok] - y[ok]) ** 2).mean()).item(), int(ok.sum()))
        return out / max(n, 1), hit

    def pair_losses(f, sp, ok):
        """Within-genus terms of a pair batch (rows: genus, species A or B, photograph) and the share of rightly ordered pairs."""
        P = a.pair_photos
        n_g = f.shape[0] // (2 * P)
        okp = ok.view(n_g, 2, P)
        w = (okp[:, 0, :, None] & okp[:, 1, None, :]).float()                      # genus, photograph of A, photograph of B
        out, n, right, pairs = 0.0, 0, 0.0, 0.0
        for trait, _ in traits:
            m = M[trait][sp].view(n_g, 2, P, -1)[:, :, 0]
            mA, mB = m[:, 0], m[:, 1]
            valid = (mA.sum(1) > 0) & (mB.sum(1) > 0) & ((mA * mB).sum(1) == 0)
            ww = w[valid]
            if ww.sum() == 0:
                continue
            z = heads[trait](f).view(n_g, 2, P, -1)[valid]
            d = torch.logsumexp(z.masked_fill(mA[valid][:, None, None, :] == 0, -1e9), -1) - \
                torch.logsumexp(z.masked_fill(mB[valid][:, None, None, :] == 0, -1e9), -1)
            diff = d[:, 0, :, None] - d[:, 1, None, :]
            out = out + (F.softplus(-diff) * ww).sum() / ww.sum(); n += 1
            right += ((diff > 0).float() * ww).sum().item(); pairs += ww.sum().item()
        y = Y[sp].view(n_g, 2, P, -1)[:, :, 0]
        both = ~torch.isnan(y[:, 0]) & ~torch.isnan(y[:, 1])
        wk = w[..., None] * both[:, None, None, :]
        if wk.sum() > 0:
            pr = heads['_sizes'](f).view(n_g, 2, P, -1)
            diff = pr[:, 0, :, None, :] - pr[:, 1, None, :, :]
            tgt = torch.nan_to_num(y[:, 0] - y[:, 1])[:, None, None, :].expand_as(diff)
            out = out + 4 * (F.huber_loss(diff, tgt, reduction='none', delta=1.0) * wk).sum() / wk.sum(); n += 1
        return out / max(n, 1), right, pairs

    def validate_pairs():
        model.eval()
        dl = torch.utils.data.DataLoader(Photos(rows_va_all, data / 'images', a.size, False), batch_sampler=va_batches, num_workers=a.workers)
        right = pairs = 0.0
        with torch.no_grad(), torch.autocast('cuda', dtype=torch.bfloat16):
            for x, sp, ok in dl:
                _, r, n = pair_losses(features(model, E.prep(x.cuda(), a.size)), sp.cuda(), ok.cuda())
                right += r; pairs += n
        model.train()
        return right / max(pairs, 1)

    def validate():
        model.eval()
        agg = collections.defaultdict(lambda: [0.0, 0])
        dl = torch.utils.data.DataLoader(Photos(rows_va, data / 'images', a.size, False), batch_size=a.batch, num_workers=a.workers)
        tot, nb = 0.0, 0
        with torch.no_grad(), torch.autocast('cuda', dtype=torch.bfloat16):
            for x, sp, ok in dl:
                f = features(model, E.prep(x.cuda(), a.size))
                l, hit = losses(f, sp.cuda())
                tot += float(l); nb += 1
                for k, (v, n) in hit.items():
                    agg[k][0] += v * n; agg[k][1] += n
        model.train()
        acc = {k: v[0] / v[1] for k, v in agg.items() if v[1]}
        cat = [v for k, v in acc.items() if not k.startswith('_')]
        return tot / max(nb, 1), sum(cat) / len(cat), acc.get('_sizes_rmse', float('nan'))

    log = open(a.out / 'log.tsv', 'a')
    if step == 0:
        l, h, r = validate()
        print(f'step 0 held-out genera: loss {l:.4f} hit-in-set {h:.4f} size error {r:.4f} (heads untrained)', flush=True)
    t0, seen, run = time.time(), 0, collections.deque(maxlen=200)
    while step < total:
        g = torch.Generator().manual_seed(order_seed + step)     # a new order after every (re)start
        ds = Photos(rows_tr, data / 'images', a.size, True)
        if a.pairs:
            dl = torch.utils.data.DataLoader(ds, batch_sampler=PairBatches(rows_tr, genus_of, differ, n_g, a.pair_photos, total - step, order_seed + step),
                                             num_workers=a.workers, pin_memory=True, prefetch_factor=4)
        else:
            dl = torch.utils.data.DataLoader(ds, batch_size=a.batch, shuffle=True, drop_last=True,
                                             num_workers=a.workers, pin_memory=True, prefetch_factor=4, generator=g)
        for x, sp, ok in dl:
            if step >= total:
                break
            lr = 0.5 * (1 + math.cos(math.pi * step / total)) * min(1.0, (step + 1) / 200)
            for gr, b in zip(opt.param_groups, base_lr):
                gr['lr'] = b * lr
            okc = ok.cuda()
            with torch.autocast('cuda', dtype=torch.bfloat16):
                f = features(model, E.prep(x.cuda(non_blocking=True), a.size))
            l, hit = losses(f[okc], sp.cuda()[okc])
            if a.pairs:
                l = l + a.pair_weight * pair_losses(f, sp.cuda(), okc)[0]
            opt.zero_grad(set_to_none=True)
            l.backward()
            torch.nn.utils.clip_grad_norm_(lora, 1.0)
            opt.step()
            step += 1; seen += len(sp); run.append(float(l.detach()))
            if step % 50 == 0:
                print(f'step {step}/{total} loss {sum(run) / len(run):.4f} {seen / (time.time() - t0):.0f} photos/s', flush=True)
            if step % a.save == 0 or step == total:
                tmp = a.out / 'state.tmp.pt'
                torch.save({'lora': lora_state(model), 'heads': heads.state_dict(), 'opt': opt.state_dict(), 'step': step}, tmp)
                os.replace(tmp, st)
            if step % 1000 == 0 or step == total:
                vl, vh, vr = validate()
                print(f'step {step} held-out genera: loss {vl:.4f} hit-in-set {vh:.4f} size error {vr:.4f}; training loss {sum(run) / len(run):.4f}', flush=True)
                vp = ''
                if a.pairs:
                    vp = f'\t{validate_pairs():.4f}'
                    print(f'step {step} held-out genera: pairs rightly ordered{vp}', flush=True)
                log.write(f'{step}\t{sum(run) / len(run):.4f}\t{vl:.4f}\t{vh:.4f}\t{vr:.4f}{vp}\n'); log.flush()
    torch.save({'lora': {k: v.cpu() for k, v in lora_state(model).items()}, 'rank': a.rank, 'alpha': a.alpha, 'targets': a.targets.split(','),
                'arch': a.arch, 'weights': a.weights, 'size': a.size, 'holdout': folds, 'steps': step}, a.out / 'lora.pt')
    (a.out / 'meta.json').write_text(json.dumps({k: (str(v) if isinstance(v, Path) else v) for k, v in vars(a).items()} |
                                                {'training_photographs': len(rows_tr), 'steps': step}))
    print('done', a.out / 'lora.pt', flush=True)


if __name__ == '__main__':
    main()
