"""Flower and fruit detector for herbarium sheets, trained on record labels (reproductiveCondition, normalised by rules).

    e2_detector.py EMB_TILES_DIR PILOT.tsv LABELS.tsv OUTDIR

EMB_TILES_DIR has images/ and images-gbif/ with sheets-N.npy (whole sheet, labels painted over), tiles-N.npy (12 tiles).
Hold-out settings: G = genera held out (5 folds); GI = genera AND institutions held out (test: genus fold k and institution
fold k; train: neither).  Models: whole (MLP on the whole-sheet embedding), cat (MLP on whole + mean tile + max tile),
sets (shared layer over the 13 views, max and mean pooled).  Writes oof.tsv, auc.tsv, scores-all.tsv, model-final.pt."""
import sys, glob, hashlib, time, json
from pathlib import Path
import numpy as np, torch
torch.set_num_threads(16); torch.manual_seed(0); np.random.seed(0)
emb, pilot, labels, out = Path(sys.argv[1]), sys.argv[2], sys.argv[3], Path(sys.argv[4]); out.mkdir(parents=True, exist_ok=True)
t0 = time.time()
def log(*a): print(f'[{time.time() - t0:6.0f}s]', *a, flush=True)

lab = {}
for i, l in enumerate(open(labels)):
    if i == 0: continue
    g, fl, fr, c = l.rstrip('\n').split('\t'); fl, fr = int(fl), int(fr)
    if fl >= 0 or fr >= 0: lab[int(g)] = (fl, fr)
meta = {}
with open(pilot, encoding='utf-8', errors='replace') as f:
    h = f.readline().rstrip('\n').split('\t'); ig, ige, iin, ids_ = h.index('gbifID'), h.index('genus'), h.index('institutionCode'), h.index('datasetKey')
    for l in f:
        p = l.rstrip('\n').split('\t')
        try: g = int(p[ig])
        except ValueError: continue
        if g in lab: meta[g] = (p[ige], p[iin] or p[ids_])
log('labelled sheets', len(lab), 'with pilot row', len(meta))

shards = []
for sub in ('images', 'images-gbif'):
    for f in sorted(glob.glob(str(emb / sub / 'sheets-*.npy'))):
        ids = np.array(Path(f).with_suffix('.ids').read_text().split(), dtype=np.int64)
        shards.append((f, f.replace('sheets-', 'tiles-'), ids))
log('shards', len(shards), 'sheets', sum(len(s[2]) for s in shards))

W, T, Y, GID, GEN, INS = [], [], [], [], [], []
for fw, ft, ids in shards:
    k = [j for j, g in enumerate(ids) if int(g) in meta]
    if not k: continue
    w = np.load(fw, mmap_mode='r'); t = np.load(ft, mmap_mode='r')
    if len(w) != len(ids) or len(t) != len(ids): log('length mismatch', fw); continue
    W.append(np.asarray(w[k])); T.append(np.asarray(t[k]))
    for j in k:
        g = int(ids[j]); GID.append(g); Y.append(lab[g]); GEN.append(meta[g][0]); INS.append(meta[g][1])
W = np.concatenate(W); T = np.concatenate(T); Y = np.array(Y, dtype=np.float32); GID = np.array(GID); GEN = np.array(GEN); INS = np.array(INS)
_, first = np.unique(GID, return_index=True); first.sort()
W, T, Y, GID, GEN, INS = W[first], T[first], Y[first], GID[first], GEN[first], INS[first]
log('labelled sheets with embeddings', len(GID), 'tiles', T.shape, 'flower pos/neg', int((Y[:, 0] == 1).sum()), int((Y[:, 0] == 0).sum()), 'fruit pos/neg', int((Y[:, 1] == 1).sum()), int((Y[:, 1] == 0).sum()))
gf = np.array([int(hashlib.md5(g.encode()).hexdigest(), 16) % 5 for g in GEN])
u, cnt = np.unique(INS, return_counts=True); order = u[np.argsort(-cnt)]; imap = {}
for r, i in enumerate(order): imap[i] = [0, 1, 2, 3, 4, 4, 3, 2, 1, 0][r % 10]
inf = np.array([imap[i] for i in INS])
log('institutions', len(u), 'top', [(i, int(c)) for i, c in zip(order[:15], np.sort(cnt)[::-1][:15])])
V = np.concatenate([W[:, None], T], 1)                                            # (n, 13, 768) float16
del W, T

class Sets(torch.nn.Module):
    def __init__(s, h=512):
        super().__init__(); s.enc = torch.nn.Sequential(torch.nn.Linear(768, h), torch.nn.GELU()); s.drop = torch.nn.Dropout(0.2); s.out = torch.nn.Linear(3 * h, 2)
    def forward(s, x):
        z = s.enc(x); return s.out(s.drop(torch.cat([z[:, 0], z[:, 1:].amax(1), z[:, 1:].mean(1)], -1)))
class Flat(torch.nn.Module):
    def __init__(s, kind, h=512):
        super().__init__(); s.kind = kind
        s.net = torch.nn.Sequential(torch.nn.Linear(768 if kind == 'whole' else 2304, h), torch.nn.GELU(), torch.nn.Dropout(0.2), torch.nn.Linear(h, 2))
    def forward(s, x):
        return s.net(x[:, 0] if s.kind == 'whole' else torch.cat([x[:, 0], x[:, 1:].mean(1), x[:, 1:].amax(1)], -1))
def make(kind): return Sets() if kind == 'sets' else Flat(kind)
def train(kind, idx, epochs=12):
    m = make(kind); opt = torch.optim.AdamW(m.parameters(), lr=1e-3, weight_decay=1e-4)
    steps = epochs * (len(idx) // 512 + 1); sched = torch.optim.lr_scheduler.OneCycleLR(opt, 2e-3, total_steps=steps)
    y = torch.from_numpy(Y[idx]); pw = [((y[:, j] == 0).sum() / (y[:, j] == 1).sum()).item() for j in range(2)]      # balance the classes
    for e in range(epochs):
        m.train(); perm = np.random.permutation(len(idx))
        for b in range(0, len(perm), 512):
            k = perm[b:b + 512]; x = torch.from_numpy(V[np.sort(idx[k])].astype(np.float32)); yy = torch.from_numpy(Y[np.sort(idx[k])])
            lo = m(x); mask = (yy >= 0).float(); w = torch.where(yy == 1, torch.tensor(pw), torch.ones(2)) * mask
            loss = (torch.nn.functional.binary_cross_entropy_with_logits(lo, yy.clamp(min=0), reduction='none') * w).sum() / w.sum()
            opt.zero_grad(); loss.backward(); opt.step(); sched.step()
    return m
def predict(m, x16):
    m.eval(); o = []
    with torch.no_grad():
        for b in range(0, len(x16), 4096): o.append(torch.sigmoid(m(torch.from_numpy(np.asarray(x16[b:b + 4096]).astype(np.float32)))).numpy())
    return np.concatenate(o) if o else np.zeros((0, 2), np.float32)
def auc(y, p):
    k = y >= 0; y, p = y[k], p[k]; n1, n0 = (y == 1).sum(), (y == 0).sum()
    if n1 == 0 or n0 == 0: return float('nan')
    o = np.argsort(p, kind='mergesort'); r = np.empty(len(p)); r[o] = np.arange(1, len(p) + 1)
    ps = p[o]; i = 0                                                               # average ranks for ties
    while i < len(ps):
        j = i
        while j + 1 < len(ps) and ps[j + 1] == ps[i]: j += 1
        if j > i: r[o[i:j + 1]] = (i + j + 2) / 2
        i = j + 1
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))

rows = []; oof = {}
for setting in ('GI', 'G'):
    for kind in ('whole', 'cat', 'sets'):
        P = np.full((len(GID), 2), np.nan, np.float32); F = np.full(len(GID), -1)
        for k in range(5):
            te = np.where((gf == k) & ((inf == k) if setting == 'GI' else True))[0]; tr = np.where((gf != k) & ((inf != k) if setting == 'GI' else True))[0]
            m = train(kind, tr); P[te] = predict(m, V[te]); F[te] = k
            log(setting, kind, 'fold', k, 'train', len(tr), 'test', len(te), 'AUC flower %.3f fruit %.3f' % (auc(Y[te, 0], P[te, 0]), auc(Y[te, 1], P[te, 1])))
        d = F >= 0
        for j, name in enumerate(('flower', 'fruit')):
            a = auc(Y[d, j], P[d, j]); per = []
            for i in np.unique(INS[d]):
                q = d & (INS == i) & (Y[:, j] >= 0)
                if (Y[q, j] == 1).sum() >= 30 and (Y[q, j] == 0).sum() >= 30: per.append((auc(Y[q, j], P[q, j]), int(q.sum())))
            wi = float(np.average([x[0] for x in per], weights=[x[1] for x in per])) if per else float('nan')
            rows.append((setting, kind, name, int((d & (Y[:, j] >= 0)).sum()), int((Y[d, j] == 1).sum()), int((Y[d, j] == 0).sum()), a, wi, len(per)))
            log('==', rows[-1])
        oof[(setting, kind)] = (P, F)
with open(out / 'auc.tsv', 'w') as f:
    f.write('setting\tmodel\ttarget\tsheets\tpositives\tnegatives\tauc_pooled\tauc_within_institution\tinstitutions\n')
    for r in rows: f.write('\t'.join(str(round(x, 4)) if isinstance(x, float) else str(x) for x in r) + '\n')
with open(out / 'oof.tsv', 'w') as f:
    f.write('gbifID\tgenus\tinstitution\ty_flower\ty_fruit\tgenus_fold\tinst_fold' + ''.join(f'\t{s}_{k}_fl\t{s}_{k}_fr' for (s, k) in oof) + '\n')
    for i in range(len(GID)):
        f.write(f'{GID[i]}\t{GEN[i]}\t{INS[i]}\t{int(Y[i, 0])}\t{int(Y[i, 1])}\t{gf[i]}\t{inf[i]}' + ''.join(('\t\t' if oof[k][1][i] < 0 else f'\t{oof[k][0][i, 0]:.4f}\t{oof[k][0][i, 1]:.4f}') for k in oof) + '\n')
best = max(('whole', 'cat', 'sets'), key=lambda k: np.mean([r[6] for r in rows if r[0] == 'GI' and r[1] == k]))
log('final model:', best)
m = train(best, np.arange(len(GID))); torch.save({'kind': best, 'state': m.state_dict()}, out / 'model-final.pt')
n = 0
with open(out / 'scores-all.tsv', 'w') as f:
    f.write('gbifID\tflower\tfruit\n'); seen = set()
    for fw, ft, ids in shards:
        w = np.load(fw, mmap_mode='r'); t = np.load(ft, mmap_mode='r')
        if len(w) != len(ids) or len(t) != len(ids): continue
        p = predict(m, np.concatenate([np.asarray(w)[:, None], np.asarray(t)], 1))
        for g, a in zip(ids, p):
            if g in seen: continue
            seen.add(int(g)); f.write(f'{g}\t{a[0]:.4f}\t{a[1]:.4f}\n'); n += 1
log('scored sheets', n)
