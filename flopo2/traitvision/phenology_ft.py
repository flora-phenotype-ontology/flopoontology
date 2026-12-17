"""Flowering / fruiting per observation with the image model trained too, against PhenoVision (GPU job on ORIX).

Same test as ``phenology_fair.py``: annotated observations observed from ``--test-from`` on (after PhenoVision's training
snapshot), the same photographs for both models, bag maximum. PhenoVision is a ViT-L trained end to end on 1.5 million annotated
photographs; here the last ``--blocks`` blocks of BioCLIP 2 are trained on the annotated observations observed up to
``--train-to`` whose photographs are on disk.

Arms
  (default)   head on the image embedding;
  --flora DIR head on the embedding and on what the flora-trained network says about the photograph (``pred-*.npz`` of a
              baseline_v2 run without organ-visibility inputs; computed once from the untouched model; no phenology label and no
              PhenoVision output in it).

The head is first fitted on the stored embeddings of the untouched model ("epoch 0" = the frozen-model result on the same
rows). No stopping on the test: the checkpoint is chosen on training observations kept out of the training (``--val-frac``).
Against overfitting: a running mean of the weights (``--ema``), stochastic depth (``--drop-path``), RandAugment (``--randaug``),
and weights interpolated towards the untouched model (``--wise``).
The species name is never an input.

    python phenology_ft.py --data DIR/pilot-v2 --model DIR/bioclip2 --pv DIR/pilot-v1/sota-out/phenovision/scores.npz \
        --out DIR/pilot-v2/pheno-ft/NAME [--flora DIR/pilot-v2/bench-v1/runs/scale6-s0]
"""
import argparse
import csv
import json
import math
import os
import signal
import sys
import time
from pathlib import Path

import numpy as np
import open_clip
import torch
import torchvision.transforms as TV
from PIL import Image

import train as T
from phenology_fair import VALUES, CAP, auc

F = torch.nn.functional
DEV = 'cuda'


class Bags(torch.utils.data.Dataset):
    """One observation: k of its photographs (all of them, padded, when it has fewer)."""

    def __init__(self, bags, files, transform, k, train):
        self.bags, self.files, self.transform, self.k, self.train = bags, files, transform, k, train

    def __len__(self):
        return len(self.bags)

    def __getitem__(self, i):
        n, rows = self.bags[i]
        rows = list(rows)
        if self.train and len(rows) > self.k:
            rows = [rows[j] for j in np.random.permutation(len(rows))[:self.k]]
        rows = rows[:self.k]
        x = torch.zeros(self.k, 3, 224, 224)
        r = torch.zeros(self.k, dtype=torch.long)
        m = torch.zeros(self.k, dtype=torch.bool)
        for j, q in enumerate(rows):
            try:
                x[j] = self.transform(Image.open(self.files[q]).convert('RGB'))
                r[j], m[j] = q, True
            except Exception:
                pass
        return x, r, m, n


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--data', type=Path, required=True)
    p.add_argument('--model', type=Path, required=True)
    p.add_argument('--photos', default='inat-photos-v4-all.tsv')
    p.add_argument('--pheno', default='phenology-v4-all.tsv')
    p.add_argument('--pv', type=Path, required=True)
    p.add_argument('--flora', type=Path)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--train-to', default='2025-10-26')
    p.add_argument('--test-from', default='2025-11-01')
    p.add_argument('--epochs', type=int, default=4)
    p.add_argument('--batch', type=int, default=128, help='observations per step')
    p.add_argument('--k', type=int, default=3, help='photographs per observation in training')
    p.add_argument('--blocks', type=int, default=6)
    p.add_argument('--lr', type=float, default=2e-5)
    p.add_argument('--decay', type=float, default=0.8)
    p.add_argument('--head-lr', type=float, default=2e-4)
    p.add_argument('--width', type=int, default=2048)
    p.add_argument('--workers', type=int, default=44)
    p.add_argument('--limit', type=int, default=0, help='training observations (0: all); for a speed test')
    p.add_argument('--seed', type=int, default=0)
    p.add_argument('--more', type=Path, help='folder of inat_pheno_more.py + download.py: further annotated observations for training only')
    p.add_argument('--val-max', type=int, default=5000)
    p.add_argument('--val-frac', type=float, default=0.05, help='training observations kept out, to choose the checkpoint (never the test)')
    p.add_argument('--evals', type=int, default=2, help='checkpoints scored per epoch')
    p.add_argument('--ema', type=float, default=0.0, help='decay of a running mean of the trained weights (0: off), e.g. 0.999')
    p.add_argument('--drop-path', type=float, default=0.0, help='stochastic depth in the trained blocks')
    p.add_argument('--randaug', action='store_true')
    p.add_argument('--wise', type=float, default=0.0, help='also score weights interpolated towards the untouched model (share of the trained weights)')
    a = p.parse_args()
    D = a.data
    a.out.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(a.seed); np.random.seed(a.seed)
    emb, ids = T.load_embeddings(D / 'emb')
    row = {}
    for n, i in enumerate(ids):
        row.setdefault(int(i), n)
    z = np.load(a.pv)
    labels = [str(v).lower() for v in z['phenovision_labels']]
    cols = [next(k for k, v in enumerate(labels) if 'flower' in v), next(k for k, v in enumerate(labels) if 'fruit' in v)]
    pv = np.full((len(ids), 2), np.nan, np.float32)
    for i, q in zip(z['ids'], z['phenovision_prob']):
        if int(i) in row:
            pv[row[int(i)]] = q[cols]
    disk = np.isfinite(pv[:, 0])                       # PhenoVision was run on every photograph that is on disk (pilot-v1/images)
    pheno = {}
    for r in csv.DictReader(open(D / a.pheno), delimiter='\t'):
        if r['values'] and r['values'] != 'gone':
            pheno[r['observation_uuid']] = set(r['values'].split('|'))
    bags, day, files = {}, {}, {}
    for r in csv.DictReader(open(D / a.photos), delimiter='\t'):
        i = int(r['photo_id'])
        if i in row and disk[row[i]] and r['observation_uuid'] in pheno:
            bags.setdefault(r['observation_uuid'], []).append((int(r['position']), row[i]))
            day[r['observation_uuid']] = r['observed_on']
            files[row[i]] = str(D / 'images' / f'{i % 1000:03d}' / f"{i}.{r['extension'] or 'jpg'}")
    obs = sorted(u for u in bags if day[u] and (day[u] <= a.train_to or day[u] >= a.test_from))
    part = np.array([0 if day[u] <= a.train_to else 1 for u in obs])
    rows_of = [[q for _, q in sorted(bags[u])][:CAP] for u in obs]
    y = np.array([[v in pheno[u] for v in VALUES] for u in obs], np.float32)
    n_old, n_rows = len(obs), len(ids)
    if a.more:                                   # photographs without a stored embedding: rows after the stored ones
        assert not a.flora, 'no flora inputs for the further photographs'
        mp = {}
        for r in csv.DictReader(open(a.more / 'inat-photos-pheno-more.tsv'), delimiter='\t'):
            mp.setdefault(r['observation_uuid'], []).append((int(r['position']), int(r['photo_id']), r['extension'] or 'jpg'))
        ours = set(pheno)
        extra_y = []
        for r in csv.DictReader(open(a.more / 'pheno-more.tsv'), delimiter='\t'):
            u = r['observation_uuid']
            if u in ours or u not in mp or not r['observed_on'] or r['observed_on'] > a.train_to:
                continue
            rows = []
            for _, i, ext in sorted(mp[u]):
                files[n_rows] = str(a.more / 'images' / f'{i % 1000:03d}' / f'{i}.{ext}')
                rows.append(n_rows); n_rows += 1
            obs.append(u); rows_of.append(rows)
            extra_y.append([v in r['values'].split('|') for v in VALUES])
        y = np.concatenate([y, np.array(extra_y, np.float32)])
        part = np.concatenate([part, np.zeros(len(extra_y), int)])
        print('further training observations', len(extra_y), 'photographs', n_rows - len(ids), flush=True)
    tr, te = np.flatnonzero(part == 0), np.flatnonzero(part == 1)
    if a.limit:
        tr = np.random.permutation(tr)[:a.limit]
    perm0 = np.random.default_rng(1).permutation(tr)
    nv = min(a.val_max, int(a.val_frac * len(tr)))
    va, tr = np.sort(perm0[:nv]), np.sort(perm0[nv:])
    print('observations with photographs on disk: train', len(tr), 'kept out for checkpoint choice', len(va), 'test', len(te), dict(zip(VALUES, y[te].sum(0).astype(int).tolist())), flush=True)
    yt = torch.from_numpy(y).to(DEV)

    X0 = torch.from_numpy(emb).half().to(DEV)
    print('stored embedding, mean norm', float(X0[:1000].float().norm(dim=1).mean()), flush=True)
    del emb
    FL = None
    if a.flora:
        blocks = []
        for f in sorted(a.flora.glob('pred-*.npz')):
            q = np.load(f)
            v = q['pred' if 'pred' in q.files else 'prob'].astype(np.float32)
            v = v[:, None] if v.ndim == 1 else v
            m = np.zeros((len(ids), v.shape[1] + 1), np.float16)
            r_ = np.array([row.get(int(i), -1) for i in q['photo_ids']])
            ok = r_ >= 0
            m[r_[ok], :-1] = np.nan_to_num(v[ok], nan=0.0, posinf=0.0, neginf=0.0)
            m[r_[ok], -1] = 1
            blocks.append(m)
        fl = np.concatenate(blocks, 1).astype(np.float32)
        FL = torch.from_numpy(((fl - fl.mean(0)) / (fl.std(0) + 1e-3)).astype(np.float16)).to(DEV)
        print('flora inputs', FL.shape[1], flush=True)
        del fl, blocks
    dim = 768 + (FL.shape[1] if FL is not None else 0)
    head = torch.nn.Sequential(torch.nn.Linear(dim, a.width), torch.nn.GELU(), torch.nn.Dropout(0.2), torch.nn.Linear(a.width, len(VALUES))).to(DEV)

    def logits(zz, r, m):
        """zz [B, K, 768] embeddings, r [B, K] photograph rows, m [B, K] -> bag logits [B, 3]"""
        x = zz if FL is None else torch.cat([zz, FL[r].float()], -1)
        return head(x).masked_fill(~m[:, :, None], -1e4).max(1).values

    pos = yt[torch.from_numpy(tr).to(DEV)].mean(0)
    pw = ((1 - pos) / pos).clamp(max=20)
    pad = lambda rs: (torch.tensor([r + [0] * (CAP - len(r)) for r in rs], device=DEV), torch.tensor([[True] * len(r) + [False] * (CAP - len(r)) for r in rs], device=DEV))
    R_all, M_all = pad(rows_of)

    # head on the untouched model's stored embeddings
    opt = torch.optim.AdamW(head.parameters(), lr=5e-4, weight_decay=1e-4)
    trt = torch.from_numpy(tr[tr < n_old]).to(DEV)             # the head's first fit: observations with a stored embedding
    n0 = 20 * (len(trt) // 1024 + 1)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, 5e-4, total_steps=n0)
    head.train()
    for _ in range(20):
        perm = trt[torch.randperm(len(trt), device=DEV)]
        for i in range(0, len(perm), 1024):
            b = perm[i:i + 1024]
            loss = F.binary_cross_entropy_with_logits(logits(X0[R_all[b]].float(), R_all[b], M_all[b]), yt[b], pos_weight=pw)
            opt.zero_grad(); loss.backward(); opt.step(); sched.step()

    yte = y[te]
    tet = torch.from_numpy(te).to(DEV)
    pv_t = torch.from_numpy(np.nan_to_num(pv, nan=-1.0)).to(DEV)
    pv_obs = pv_t[R_all[tet]].masked_fill(~M_all[tet][:, :, None], -1).max(1).values.cpu().numpy()
    fl_only = (yte[:, 0] == 1) & (yte[:, 1] == 0)
    fr_only = (yte[:, 1] == 1) & (yte[:, 0] == 0)
    ff = fl_only | fr_only
    sc = lambda s: {'flowering': round(auc(s[:, 0], yte[:, 0]), 4), 'fruiting': round(auc(s[:, 1], yte[:, 1]), 4),
                    'fruit_vs_flower_only': round(auc(s[ff, 1], fr_only[ff].astype(np.float32)), 4)}
    results = {'n_train': len(tr), 'n_test': len(te), 'phenovision': sc(pv_obs), 'epochs': {}}
    print('RESULT PhenoVision', results['phenovision'], flush=True)

    vat = torch.from_numpy(va).to(DEV)

    def test_scores(Z, which=None):
        which = tet if which is None else which
        head.eval()
        with torch.no_grad():
            s = torch.cat([torch.sigmoid(logits(Z[R_all[which[i:i + 2048]]].float(), R_all[which[i:i + 2048]], M_all[which[i:i + 2048]])) for i in range(0, len(which), 2048)])
        head.train()
        return s.cpu().numpy()

    def val_score(Z):
        if not len(va):
            return float('nan')
        s = test_scores(Z, vat)
        return float(np.mean([auc(s[:, c], y[va, c]) for c in range(2)]))
    s0 = test_scores(X0)
    results['epochs']['0'] = sc(s0)
    print('RESULT epoch 0 (untouched image model)', results['epochs']['0'], flush=True)

    # ---- the image model
    cfg = json.loads((a.model / 'open_clip_config.json').read_text())['preprocess_cfg']
    model, _, plain = open_clip.create_model_and_transforms(
        'ViT-L-14', pretrained=str(a.model / 'open_clip_model.safetensors'), device='cuda', image_mean=cfg['mean'], image_std=cfg['std'])
    visual = model.visual.float()
    del model
    augment = TV.Compose([TV.RandomResizedCrop(224, scale=(0.4, 1), interpolation=TV.InterpolationMode.BICUBIC),
                          TV.RandomHorizontalFlip(), *([TV.RandAugment()] if a.randaug else []), TV.ToTensor(), TV.Normalize(cfg['mean'], cfg['std'])])
    blocks = list(visual.transformer.resblocks)
    for q in visual.parameters():
        q.requires_grad_(False)
    groups = []
    for depth in range(len(blocks) - a.blocks, len(blocks)):
        ps = list(blocks[depth].parameters())
        for q in ps:
            q.requires_grad_(True)
        groups.append({'params': ps, 'lr': a.lr * a.decay ** (len(blocks) - 1 - depth)})
    late = [q for n, q in visual.named_parameters() if n.startswith('ln_post') or n == 'proj']
    for q in late:
        q.requires_grad_(True)
    groups += [{'params': late, 'lr': a.lr}, {'params': list(head.parameters()), 'lr': a.head_lr}]
    opt = torch.optim.AdamW(groups, weight_decay=0.05)
    peak = [g['lr'] for g in groups]
    test_rows = sorted({q for n in list(te) + list(va) for q in rows_of[n]})
    if a.drop_path:
        def wrap(block, fwd):
            def forward(x, *args, **kw):
                out = fwd(x, *args, **kw)
                if not block.training:
                    return out
                keep = (torch.rand(x.shape[0], *([1] * (x.dim() - 1)), device=x.device) > a.drop_path).to(x.dtype) / (1 - a.drop_path)
                return x + keep * (out - x)                    # the block's contribution is dropped for a share of the photographs
            return forward
        for b_ in blocks[len(blocks) - a.blocks:]:
            b_.forward = wrap(b_, b_.forward)
    trained = [q for q in visual.parameters() if q.requires_grad] + list(head.parameters())
    start_w = [q.detach().clone() for q in trained]
    ema = [q.detach().clone() for q in trained] if a.ema else None

    class swapped:                                             # score with other values of the trained weights, then put them back
        def __init__(self, values):
            self.values = values

        def __enter__(self):
            self.keep = [q.detach().clone() for q in trained]
            with torch.no_grad():
                for q, v in zip(trained, self.values):
                    q.copy_(v)

        def __exit__(self, *e):
            with torch.no_grad():
                for q, v in zip(trained, self.keep):
                    q.copy_(v)
    log, chosen = [], None

    def embed_test():
        visual.eval()
        Z = torch.zeros(n_rows, 768, dtype=torch.float16, device=DEV)
        ds = Bags([(0, [q]) for q in test_rows], files, plain, 1, False)
        with torch.no_grad(), torch.autocast('cuda', dtype=torch.bfloat16):
            for x, r, m, _ in torch.utils.data.DataLoader(ds, batch_size=768, num_workers=a.workers,
                                                           worker_init_fn=lambda _: signal.signal(signal.SIGTERM, signal.SIG_IGN)):
                Z[r[:, 0].to(DEV)] = F.normalize(visual(x[:, 0].cuda(non_blocking=True)).float(), dim=-1).half()
        visual.train()
        return Z
    steps = a.epochs * (len(tr) // a.batch)
    warm = max(1, int(0.05 * steps))
    step, start = 0, time.time()
    # preemptible: a checkpoint at every scored point and on SIGTERM; the same command resumes from it (``done.marker`` at the end)
    ckpt = a.out / 'ckpt.pt'
    stop = {'now': False}
    signal.signal(signal.SIGTERM, lambda *_: stop.update(now=True))

    def save_ckpt():
        tmp = a.out / 'ckpt.pt.tmp'
        torch.save({'step': step, 'trained': [q.detach() for q in trained], 'opt': opt.state_dict(), 'ema': ema, 'log': log, 'chosen': chosen,
                    'torch_rng': torch.get_rng_state(), 'numpy_rng': np.random.get_state()}, tmp)
        os.replace(tmp, ckpt)
    if ckpt.exists():
        c = torch.load(ckpt, map_location=DEV, weights_only=False)
        with torch.no_grad():
            for q, v in zip(trained, c['trained']):
                q.copy_(v)
        opt.load_state_dict(c['opt'])
        step, log, chosen = c['step'], c['log'], c['chosen']
        if ema is not None:
            ema = c['ema']
        torch.set_rng_state(c['torch_rng'].cpu()); np.random.set_state(c['numpy_rng'])
        print('resumed at step', step, flush=True)
    first = step
    s = chosen[2] if chosen else s0
    visual.train()
    per_epoch = len(tr) // a.batch
    while step < steps:
        ds = Bags([(int(n), rows_of[n]) for n in tr], files, augment, a.k, True)
        loader = torch.utils.data.DataLoader(ds, batch_size=a.batch, shuffle=True, drop_last=True, num_workers=a.workers,
                                             pin_memory=True, prefetch_factor=4,
                                             worker_init_fn=lambda _: signal.signal(signal.SIGTERM, signal.SIG_IGN))
        for x, r, m, n in loader:
            if stop['now']:
                save_ckpt()
                print('stopped by signal at step', step, '(checkpoint written)', flush=True)
                sys.exit(0)
            for g, lr in zip(opt.param_groups, peak):
                g['lr'] = lr * (step / warm if step < warm else 0.5 * (1 + math.cos(math.pi * (step - warm) / max(1, steps - warm))))
            r, m, n = r.to(DEV), m.to(DEV), n.to(DEV)
            with torch.autocast('cuda', dtype=torch.bfloat16):
                zz = F.normalize(visual(x.flatten(0, 1).cuda(non_blocking=True)).float(), dim=-1).view(len(n), a.k, -1)
            keep = m.any(1)
            loss = F.binary_cross_entropy_with_logits(logits(zz, r, m)[keep], yt[n][keep], pos_weight=pw)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_([q for q in visual.parameters() if q.requires_grad], 1.0)
            opt.step()
            step += 1
            if ema is not None:
                with torch.no_grad():
                    d = min(a.ema, (1 + step) / (10 + step))
                    for e_, q in zip(ema, trained):
                        e_.mul_(d).add_(q.detach(), alpha=1 - d)
            if step % 100 == 0:
                print(f'step {step}/{steps} loss {loss.item():.3f} {(step - first) * a.batch * a.k / (time.time() - start):.0f} photos/s', flush=True)
            if step % max(1, (len(tr) // a.batch) // a.evals) == 0 or step == steps:
                Z = embed_test()
                s = test_scores(Z)
                entry = {'step': step, 'epoch': round(step / (len(tr) // a.batch), 2), 'kept_out': round(val_score(Z), 4), 'test': sc(s)}
                if ema is not None:
                    with swapped(ema):
                        Z = embed_test()
                        se = test_scores(Z)
                        entry.update({'kept_out_mean_weights': round(val_score(Z), 4), 'test_mean_weights': sc(se)})
                pick = entry.get('kept_out_mean_weights', entry['kept_out'])
                if chosen is None or pick > chosen[0]:
                    chosen = (pick, step, se if ema is not None else s)
                log.append(entry)
                print('RESULT', entry, flush=True)
                results['checkpoints'] = log
                (a.out / 'results.json').write_text(json.dumps(results, indent=1) + '\n')
                save_ckpt()
            if step >= steps or step % per_epoch == 0:
                break
    results['last'] = sc(s)
    results['chosen_on_kept_out'] = {'step': chosen[1], 'kept_out': chosen[0], 'test': sc(chosen[2])}
    print('RESULT chosen on the kept-out training observations: step', chosen[1], sc(chosen[2]), flush=True)
    if a.wise:
        final = ema if ema is not None else [q.detach().clone() for q in trained]
        with swapped([a.wise * f_ + (1 - a.wise) * w0 for f_, w0 in zip(final, start_w)]):
            sw = test_scores(embed_test())
        results['interpolated'] = {'share_trained': a.wise, 'test': sc(sw)}
        print('RESULT weights interpolated towards the untouched model', a.wise, sc(sw), flush=True)
    s_last, s = s, chosen[2]
    rng = np.random.default_rng(0)
    diff = {k: [] for k in ('flowering', 'fruiting')}
    for _ in range(1000):
        dr = rng.integers(0, len(te), len(te))
        for c, k in enumerate(diff):
            diff[k].append(auc(s[dr, c], yte[dr, c]) - auc(pv_obs[dr, c], yte[dr, c]))
    results['chosen_minus_phenovision_95'] = {k: [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)] for k, v in diff.items()}
    print('RESULT chosen checkpoint minus PhenoVision', results['chosen_minus_phenovision_95'], flush=True)
    (a.out / 'results.json').write_text(json.dumps(results, indent=1) + '\n')
    np.savez(a.out / 'scores.npz', observation=np.array(obs)[te], truth=yte, phenovision=pv_obs, ours=s, ours_last=s_last, ours_untouched=s0)
    torch.save({'visual': {k: v.half() for k, v in visual.state_dict().items()}, 'head': head.state_dict()}, a.out / 'model.pt')
    (a.out / 'done.marker').write_text('done\n')
    print('done', flush=True)


if __name__ == '__main__':
    main()
