"""Heads for the iNaturalist bulk run (standalone; runs on ORIX next to pilot-v1, needs train.py for the flowering head).

    python fold_heads.py DIR OUT [--traits t1,t2]     # DIR = pilot-v1

Writes to OUT:
  fold-heads.safetensors + fold-config.json   every categorical trait, five heads, each trained without the genera of
                                              one fold (fold = md5(genus) mod 5, Anagallis with Lysimachia), as in
                                              trait_atlas_fit.py; key "f<fold>.<trait>.<param>".
  flowering.safetensors                        "does this photograph show flowers" (and fruits, buds), trained on all
                                              iNaturalist phenology annotations as in phenology_head.py (held-out AUC
                                              0.956 for flowering there); key "<param>", three outputs.
"""
import argparse, collections, csv, hashlib, json
from pathlib import Path
import numpy as np
import torch
from safetensors.torch import save_file

ap = argparse.ArgumentParser()
ap.add_argument('data', type=Path); ap.add_argument('out', type=Path); ap.add_argument('--traits', default='')
ap.add_argument('--epochs', type=int, default=40)
a = ap.parse_args()
D, OUT = a.data, a.out; OUT.mkdir(parents=True, exist_ok=True)
dev = 'cuda'
FOLDS, MIN_CLASS, CAP = 5, 50, 12


def fold(genus):
    genus = 'Lysimachia' if genus == 'Anagallis' else genus
    return int(hashlib.md5(genus.encode()).hexdigest(), 16) % FOLDS


def head(n_in, n_out):
    return torch.nn.Sequential(torch.nn.Linear(n_in, 1024), torch.nn.GELU(), torch.nn.Dropout(0.2), torch.nn.Linear(1024, n_out)).to(dev)


embs, ids = [], []
for f in sorted((D / 'emb').glob('emb-*.npy')):
    embs.append(np.load(f)); ids += [int(x) for x in f.with_suffix('.ids').read_text().split()]
emb = np.concatenate(embs); ids = np.array(ids); del embs
row = {}
for n, i in enumerate(ids):
    row.setdefault(int(i), n)

# ---- flowering head: one bag per annotated observation, maximum over its photographs, all genera
pheno = {r['observation_uuid']: set(r['values'].split('|')) for r in csv.DictReader(open(D / 'phenology-v3.tsv'), delimiter='\t')
         if r['values'] and r['values'] != 'gone'}
VALUES = ('flowering', 'fruiting', 'budding')
bags, photos = collections.defaultdict(list), collections.defaultdict(list)
for r in csv.DictReader(open(D / 'inat-photos-v3-all.tsv'), delimiter='\t'):
    i = int(r['photo_id'])
    if i in row:
        photos[r['taxon']].append(row[i])
        if r['observation_uuid'] in pheno:
            bags[r['observation_uuid']].append((int(r['position']), row[i]))
xall = torch.from_numpy(emb).to(dev)
obs = sorted(bags)
idx = torch.zeros((len(obs), CAP), dtype=torch.long); mask = torch.zeros((len(obs), CAP), dtype=torch.bool)
for n, o in enumerate(obs):
    rr = [q for _, q in sorted(bags[o])][:CAP]
    idx[n, :len(rr)] = torch.tensor(rr); mask[n, :len(rr)] = True
y = torch.tensor([[v in pheno[o] for v in VALUES] for o in obs], dtype=torch.float32, device=dev)
idx, mask = idx.to(dev), mask.to(dev)
torch.manual_seed(0)
net = head(xall.shape[1], 3)
opt = torch.optim.AdamW(net.parameters(), lr=5e-4, weight_decay=1e-4)
pw = ((1 - y.mean(0)) / y.mean(0)).clamp(max=20)
steps = 20 * (len(obs) // 1024 + 1); sched = torch.optim.lr_scheduler.OneCycleLR(opt, 5e-4, total_steps=steps)
net.train()
for _ in range(20):
    perm = torch.randperm(len(obs), device=dev)
    for i in range(0, len(perm), 1024):
        b = perm[i:i + 1024]
        z = net(xall[idx[b]].float()).masked_fill(~mask[b][:, :, None], -1e4).max(1).values
        loss = torch.nn.functional.binary_cross_entropy_with_logits(z, y[b], pos_weight=pw)
        opt.zero_grad(); loss.backward(); opt.step(); sched.step()
save_file({k: v.detach().cpu().contiguous() for k, v in net.state_dict().items()}, str(OUT / 'flowering.safetensors'))
print('flowering head', len(obs), 'observations, last loss', round(float(loss), 3), flush=True)
del xall, idx, mask

# ---- fold heads for every categorical trait (species = one bag of up to 64 photographs)
labels = collections.defaultdict(dict)
for r in csv.DictReader(open(D / 'labels-v5.tsv'), delimiter='\t'):
    labels[r['trait']][r['taxon']] = set(r['allowed'].split('|'))
taxa = sorted(photos); index = {t: n for n, t in enumerate(taxa)}
X = torch.zeros((len(taxa), 64, emb.shape[1]), dtype=torch.float16); M = torch.zeros((len(taxa), 64), dtype=torch.bool)
for n, t in enumerate(taxa):
    p = photos[t][:64]; X[n, :len(p)] = torch.from_numpy(emb[p]); M[n, :len(p)] = True
X, M = X.to(dev), M.to(dev); del emb
tfold = torch.tensor([fold(t.split()[0]) for t in taxa], device=dev)
want = set(a.traits.split(',')) if a.traits else None
state, config = {}, {'folds': FOLDS, 'fold': 'md5(genus) mod 5; Anagallis counted as Lysimachia', 'embedding_dim': X.shape[2], 'hidden': 1024, 'traits': {}}
for trait in sorted(labels):
    if want and trait not in want:
        continue
    lab = labels[trait]
    count = collections.Counter(c for t, v in lab.items() if t in index for c in v)
    classes = sorted(c for c, k in count.items() if k >= MIN_CLASS)
    if len(classes) < 2:
        continue
    have = [t for t in lab if t in index and lab[t] & set(classes)]
    rows = torch.tensor([index[t] for t in have], device=dev)
    Y = torch.zeros((len(have), len(classes)), device=dev)
    for n, t in enumerate(have):
        for c in lab[t] & set(classes):
            Y[n, classes.index(c)] = 1
    for f in range(FOLDS):
        torch.manual_seed(f)
        keep = (tfold[rows] != f).nonzero().squeeze(1)
        net = head(X.shape[2], len(classes))
        opt = torch.optim.AdamW(net.parameters(), lr=1e-3, weight_decay=0.05)
        steps = a.epochs * (len(keep) // 512 + 1); sched = torch.optim.lr_scheduler.OneCycleLR(opt, 1e-3, total_steps=steps)
        net.train()
        for step in range(steps):
            i = keep[torch.randint(0, len(keep), (512,), device=dev)]; r = rows[i]
            p = torch.softmax(net(X[r].float()), -1) * M[r][..., None]
            p = p.sum(1) / M[r].sum(1, keepdim=True)
            loss = -torch.log((p * Y[i]).sum(1).clamp_min(1e-6)).mean()
            opt.zero_grad(); loss.backward(); opt.step(); sched.step()
        for k, v in net.state_dict().items():
            state[f'f{f}.{trait}.{k}'] = v.detach().cpu().contiguous()
    config['traits'][trait] = {'classes': classes, 'training_species': len(have)}
    print(trait, len(classes), 'classes', len(have), 'species, last loss', round(float(loss), 3), flush=True)
    save_file(state, str(OUT / 'fold-heads.safetensors')); (OUT / 'fold-config.json').write_text(json.dumps(config, indent=1))
print('done', flush=True)
