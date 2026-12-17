"""Baseline 2: every photograph, flora + observers' labels, sizes from the floras, and species identification.

Categorical traits (the eight pilot traits): MLP head with bags, one bag per species (flora label, a set of
allowed values) and one per labelled observation (observer's value; together they weigh 0.3 of the species
bags); photographs with a box of the trait's organ, else all, for the leaf traits and spines. Class weights
are capped at CAP times the mean (uncapped, a value with one or two single-valued species got a weight of
several hundred and pulled every species that allows it).

Sizes (``labels``: plant height, leaf, fruit, seed, petal and flower sizes stated by the floras, log10 m):
one regression MLP, a species counts once.

Everything is fitted five times over held-out genera; each photograph is predicted by the model that saw no
species of its genus. The species name is a training label only, never an input.

Species identification of unseen genera: the candidates are the species of the held-out genera with
photographs and at least MIN_TRAITS described categorical traits. An observation (all its photographs) is
scored against a candidate by the sum over traits of the log likelihood ratio: for a categorical trait
sum_v p(v | photos) p(v | c) / p(v); for a size the normal density of the predicted value around the
candidate's flora value against the mean density over candidates (spread: the model's own error on the other
folds). A trait the floras do not give for a candidate is neutral.

    python3 -m flopo2.traitvision.baseline_v2 labels local-corpora/trait-vision
    python baseline_v2.py fit --data DIR --out DIR/baseline-v2            (needs train.py, regime_tests.py)
"""
import argparse
import collections
import csv
import json
import math
import statistics
import sys
from pathlib import Path

RULES = {('whole plant', 'height'): ('height', 'high'), ('stem', 'height'): ('height', 'high'),
         ('leaf lamina', 'length'): ('leaf_length', 'mid'), ('leaf', 'length'): ('leaf_length', 'mid'),
         ('leaf lamina', 'width'): ('leaf_width', 'mid'), ('leaf', 'width'): ('leaf_width', 'mid'),
         ('fruit', 'length'): ('fruit_length', 'mid'), ('fruit', 'width'): ('fruit_width', 'mid'), ('fruit', 'diameter'): ('fruit_width', 'mid'),
         ('seed', 'length'): ('seed_length', 'mid'), ('seed', 'diameter'): ('seed_length', 'mid'),
         ('petal', 'length'): ('petal_length', 'mid'), ('corolla', 'length'): ('petal_length', 'mid'),
         ('flower', 'diameter'): ('flower_diameter', 'mid'), ('corolla', 'diameter'): ('flower_diameter', 'mid')}
SIZES = ('height', 'leaf_length', 'leaf_width', 'fruit_length', 'fruit_width', 'seed_length', 'petal_length', 'flower_diameter')
PILOT = {'flower_colour', 'fruit_colour', 'habit', 'inflorescence', 'leaf_arrangement', 'leaf_complexity', 'leaf_margin', 'spines'}
# values next to each other on their scale (pattern 17 of docs/odp for shapes and arrangement, the colour space for
# colours, the ordered scales otherwise): used only by the arm ``adjacent``
NEIGHBOURS = {
    'leaf_shape': [('linear', 'lanceolate'), ('linear', 'oblong'), ('lanceolate', 'elliptic'), ('lanceolate', 'ovate'), ('elliptic', 'ovate'),
                   ('elliptic', 'obovate'), ('elliptic', 'oblong'), ('elliptic', 'round'), ('ovate', 'cordate'), ('ovate', 'round')],
    'leaf_arrangement': [('opposite', 'whorled')],
    'flower_colour': [('red', 'pink'), ('red', 'orange'), ('red', 'purple'), ('red', 'brown'), ('orange', 'yellow'), ('orange', 'brown'), ('pink', 'purple'),
                      ('pink', 'white'), ('purple', 'blue')],
    'leaf_apex': [('acute', 'acuminate'), ('acute', 'obtuse'), ('acute', 'mucronate'), ('obtuse', 'emarginate')],
    'leaf_base': [('cuneate', 'rounded'), ('rounded', 'cordate'), ('rounded', 'truncate'), ('truncate', 'cordate')],
    'habit': [('shrub', 'tree'), ('herb', 'shrub')],
    'life_span': [('annual', 'biennial'), ('biennial', 'perennial')],
    'fruit_shape': [('globose', 'ovoid'), ('ovoid', 'elongate')],
    'leaf_texture': [('papery', 'membranous'), ('papery', 'coriaceous')],
    'posture': [('erect', 'ascending'), ('ascending', 'prostrate')],
    'leaf_margin': [('toothed', 'lobed')],
}
NEIGHBOURS['fruit_colour'] = NEIGHBOURS['flower_colour'] + [('purple', 'black'), ('brown', 'black')]
EXTRA_SIZES = ('leaflet_length', 'leaflet_width')
COUNTS = ('n_flowers', 'n_stamens', 'n_petals', 'n_sepals', 'n_leaflets', 'n_seeds', 'n_ray_flowers', 'n_veins', 'n_styles', 'n_carpels')
ORGAN_SET = {'leaf_margin', 'leaf_complexity', 'leaf_arrangement', 'spines'}
ALPHA, CAP, MIN_TRAITS, SAMPLE = 0.3, 10.0, 4, 3000
TRAIN_CANDS = 3000                                         # longest candidate list the learned identification rules are fitted on
# traits read from a region of the photograph instead of the whole: folder with the region embeddings
# (boxes-train.tsv, boxes-field.tsv, emb-train, emb-field), and the PhenoVision stage and score that a photograph
# needs for its boxes to count (None: every box counts). A photograph without a region keeps its whole embedding.
REGION = {'fruit_colour': ('fruit-region', 'fruiting', 0.6)}
# traits that do not vary within a species: --invariance penalises the variance of a species' mean predicted logits across environment strata
FIXED_TRAITS = ('life_span', 'substrate', 'fruit_type', 'leaf_arrangement', 'leaf_complexity', 'spines', 'corolla_shape', 'stem_shape', 'habit')


def labels(folder):
    folder = Path(folder)
    vals, srcs = collections.defaultdict(list), collections.defaultdict(set)
    for r in csv.DictReader(open(folder / 'measures-all.tsv'), delimiter='\t', quoting=csv.QUOTE_NONE):
        rule = RULES.get((r['entity'], r['quality']))
        if not rule or r['rank'] != 'species' or r['ctx']:
            continue
        lo = float(r['low_m']) if r['low_m'] else None
        hi = float(r['high_m']) if r['high_m'] else None
        if rule[1] == 'high':
            v = hi if hi is not None else lo
        else:
            v = math.sqrt(lo * hi) if lo and hi else (hi if hi is not None else lo)
        if v and 1e-4 <= v <= (130 if rule[0] == 'height' else 6):
            vals[r['taxon'], rule[0]].append(math.log10(v))
            srcs[r['taxon'], rule[0]].add(r['source'])
    with open(folder / 'measure-labels-v2.tsv', 'w') as f:
        f.write('taxon\ttrait\tlog10_m\tstatements\tsources\n')
        for (t, k), v in sorted(vals.items()):
            f.write(f'{t}\t{k}\t{statistics.median(v):.4f}\t{len(v)}\t{len(srcs[t, k])}\n')
    print({k: sum(1 for key in vals if key[1] == k) for k in SIZES})


TAU_GRID = [round(0.1 * i, 1) for i in range(13)]            # logit-adjustment strengths 0 ... 1.2


def tset_norm(h):
    return h / h.sum(1, keepdims=True)


def soft_t(p, T):
    """Probabilities p (rows sum to 1) at temperature T: softmax(log p / T)."""
    import torch
    return torch.softmax(torch.log(p.clamp(min=1e-8)) / T, 1)


def _agg(P, sp, n, T, geo, wv=None):
    """Species probabilities from photograph probabilities P (M, C; tensor), sp (M,) species index tensor, wv optional pooling
    weights: the (weighted) mean of the photographs' probabilities at temperature T (geo False) or the softmax of the mean of
    their log-probabilities (geo True)."""
    import torch
    Q = soft_t(P, T) if T != 1.0 else P
    w = torch.ones(len(sp), device=P.device) if wv is None else wv
    cnt = torch.zeros(n, device=P.device).index_add_(0, sp, w).clamp(min=1e-6)[:, None]
    if geo:
        return torch.softmax(torch.zeros(n, Q.shape[1], device=P.device).index_add_(0, sp, torch.log(Q.clamp(min=1e-8)) * w[:, None]) / cnt, 1)
    return torch.zeros(n, Q.shape[1], device=P.device).index_add_(0, sp, Q * w[:, None]) / cnt


def ece(p, sets, bins=15):
    """Expected calibration error of the species' top probability against 'the top value is among the allowed values'."""
    import numpy as np
    if not len(p):
        return None
    conf, arg = p.max(1), p.argmax(1)
    ok = sets[np.arange(len(p)), arg] > 0
    b = np.minimum((conf * bins).astype(int), bins - 1)
    return float(sum(abs(ok[b == i].mean() - conf[b == i].mean()) * (b == i).mean() for i in range(bins) if (b == i).any()))


def calibrate(phs, fold_id, sel, inv, names, tset, C, pis, rng, level='photo', wts=None, max_photos=400000):
    """Per test fold f, from the held-out predictions of the OTHER folds only (phs[g]: probabilities of the photographs of
    fold g, made by the head that never saw those genera; wts[g]: their pooling weights, --pool vis): the temperature T that
    minimises the set-valued negative log-likelihood -log sum_{v in allowed} p_v, and then the strength tau in [0, 1.2] of the
    logit adjustment log p - tau log pi_train (Menon et al. 2021) with the best balanced accuracy of the species-level
    prediction on the species with one allowed value. level 'photo': T on the photographs (weight 1/photographs of the
    species); level 'species': T on the species' pooled predictions, mean of the probabilities or of the log-probabilities
    (whichever gives the lower set NLL; returned as geo). Returns (T, tau, geo, log), one entry per fold."""
    import numpy as np
    import torch
    DEV = 'cuda' if torch.cuda.is_available() else 'cpu'
    sets = np.zeros((len(names), C), np.float32)
    for n, t in enumerate(names):
        if t in tset:
            sets[n] = tset[t]
    single = sets.sum(1) == 1
    nsel = np.bincount(inv[sel], minlength=len(names)).astype(np.float64)
    rows = {g: np.flatnonzero(fold_id == g) for g in range(5)}
    grid = np.exp(np.linspace(np.log(0.4), np.log(4.0), 61))
    Ts, taus, geos, logs = [], [], [], []
    for f in range(5):
        others = [g for g in range(5) if g != f]
        P, SP, FO, WT = [], [], [], []                          # probabilities, species index, fold of the photograph, pooling weight (wts)
        for g in others:
            k = sel[rows[g]]
            P.append(phs[g][torch.from_numpy(k)]); SP.append(inv[rows[g]][k]); FO.append(np.full(int(k.sum()), g))
            if wts is not None:
                WT.append(wts[g][k])
        P, SP, FO = torch.cat(P), np.concatenate(SP), np.concatenate(FO)
        wv = torch.from_numpy(np.concatenate(WT).astype(np.float32)).to(DEV) if wts is not None else None
        sps, sinv = np.unique(SP, return_inverse=True)
        sinv_t = torch.from_numpy(sinv).to(DEV)
        sps_sets = sets[sps]
        S_sp = torch.from_numpy(sps_sets).to(DEV)
        lab = sps_sets.sum(1) > 0
        lab_t = torch.from_numpy(lab).to(DEV)
        Pd = P.to(DEV)
        geo = False
        if level == 'species':
            best = None
            for g_ in (False, True):
                for T in grid:
                    pr = _agg(Pd, sinv_t, len(sps), float(T), g_, wv)
                    v = float((-torch.log((pr * S_sp).sum(1).clamp(min=1e-12)))[lab_t].mean())
                    if best is None or v < best[0]:
                        best = (v, float(T), g_)
                    if g_ is False and abs(T - 1) < 0.07:
                        nll1 = v
            nll_min, T, geo = best
        else:
            pick = rng.choice(len(SP), min(max_photos, len(SP)), replace=False)
            Pp, S_ = Pd[torch.from_numpy(pick).to(DEV)], torch.from_numpy(sets[SP[pick]]).to(DEV)
            w_ = torch.from_numpy((1.0 / nsel[SP[pick]]).astype(np.float32)).to(DEV)
            nll = [float((-torch.log((soft_t(Pp, float(T_)) * S_).sum(1).clamp(min=1e-12)) * w_).sum() / w_.sum()) for T_ in grid]
            nll_min, T, nll1 = min(nll), float(grid[int(np.argmin(nll))]), nll[int(np.argmin(abs(grid - 1)))]
        # species level at the chosen temperature: the logit adjustment
        mean = _agg(Pd, sinv_t, len(sps), T, geo, wv).cpu().numpy()
        keep = single[sps]
        lp = np.log(np.maximum(mean[keep], 1e-9))
        fo = np.zeros(len(sps), int); fo[sinv] = FO
        lpi = np.log(np.stack(pis))[fo[keep]]
        y = sps_sets[keep].argmax(1)
        best, bt = -1, 0.0
        for tau in TAU_GRID:
            hit = (lp - tau * lpi).argmax(1) == y
            rec = [hit[y == c].mean() for c in range(C) if (y == c).sum() >= 5]
            b = float(np.mean(rec)) if rec else 0.0
            if b > best + 1e-9:
                best, bt = b, tau
        # species-level expected calibration error before and after: on the other folds (fitted on) and on the test fold itself
        raw = _agg(Pd, sinv_t, len(sps), 1.0, False, wv).cpu().numpy()
        k = sel[rows[f]]
        Pt = phs[f][torch.from_numpy(k)].to(DEV)
        st_, tinv = np.unique(inv[rows[f]][k], return_inverse=True)
        tinv_t = torch.from_numpy(tinv).to(DEV)
        wt = torch.from_numpy(wts[f][k].astype(np.float32)).to(DEV) if wts is not None else None
        tsets = sets[st_]
        tl = tsets.sum(1) > 0
        lg = {'T': T, 'geo': geo, 'tau': bt, 'balanced_accuracy_at_tau': best, 'nll_other': nll_min, 'nll_other_T1': float(nll1),
              'ece_other_raw': ece(raw[lab], sps_sets[lab]), 'ece_other_cal': ece(mean[lab], sps_sets[lab]),
              'ece_test_raw': ece(_agg(Pt, tinv_t, len(st_), 1.0, False, wt).cpu().numpy()[tl], tsets[tl]),
              'ece_test_cal': ece(_agg(Pt, tinv_t, len(st_), T, geo, wt).cpu().numpy()[tl], tsets[tl])}
        Ts.append(T); taus.append(bt); geos.append(geo); logs.append(lg)
        print('calibration fold %d (%s): T=%.2f%s tau=%.1f set NLL %.4f (T=1: %.4f)  species ECE other folds %.3f -> %.3f, test fold %.3f -> %.3f' % (
            f, level, T, ' geometric' if geo else '', bt, nll_min, nll1, lg['ece_other_raw'], lg['ece_other_cal'], lg['ece_test_raw'], lg['ece_test_cal']), flush=True)
        del Pd, P
    return Ts, taus, geos, logs


def fit(a):
    import numpy as np
    import torch
    import regime_tests as R
    import train as T
    DEV = R.DEV
    D = a.data
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / 'split.txt').write_text(a.split + '\n')
    if a.export:
        assert a.pool == 'vis' and not a.feat and not a.reuse and not a.regions, '--export needs --pool vis, --regions=, no --feat, no --reuse'
        a.export.mkdir(parents=True, exist_ok=True)
    emb, ids = T.load_embeddings(D / a.emb)
    keys, _ = T.text_embeddings(D / 'emb')
    row_of = {}
    for n, i in enumerate(ids):
        row_of.setdefault(int(i), n)
    pid, taxa, obs_of = [], [], []
    for r in csv.DictReader(open(D / 'inat-photos-v3-all.tsv'), delimiter='\t'):
        if int(r['photo_id']) in row_of:
            pid.append(int(r['photo_id'])); taxa.append(r['taxon']); obs_of.append(r['observation_uuid'])
    pid, taxa = np.array(pid), np.array(taxa)
    N = len(pid)
    x = torch.from_numpy(emb[[row_of[i] for i in pid]]).to(DEV)
    del emb
    gb = np.array([T.bucket(t.split()[0]) for t in taxa])
    femb, fids = T.load_embeddings(D / (a.emb + '-field'))
    frow = {}
    for n, i in enumerate(fids):
        frow.setdefault(int(i), n)
    xa = torch.cat([x, torch.from_numpy(femb).to(DEV)])        # observers' photographs follow at offset N
    F = len(femb)
    pidx = {int(i): n for n, i in enumerate(pid)}
    tok = bool(a.feat)                                         # --feat: token-set photo encoder (tokenhead.py)
    TK = ctx = None
    if tok:
        import tokenhead as TK
        assert a.emb == 'emb' and a.arm != 'photo' and a.sizes == 'point' and a.counts == 'regress', '--feat needs --emb emb, bags, --sizes point, --counts regress'
        if a.feat == 'dinov3grid':
            a.regions = ''                                     # the BioCLIP 2 region crops have no DINOv3 tokens
    regions = {}                                               # trait -> (photo -> rows, field photo -> rows, first row, end row)
    for trait, (folder, stage, thr) in REGION.items():
        if trait not in a.regions.split(','):
            continue
        ok = None
        if stage:
            z = np.load(D / 'sota-out' / 'phenovision' / 'phenovision-as-pheno.npz')
            k = list(z['values']).index(stage)
            ok = {int(i) for i_, p_ in ((z['ids'], z['prob']), (z['field_ids'], z['field_prob'])) for i, v in zip(i_, p_[:, k]) if v >= thr}
        lo = base = xa.shape[0]
        tre, fre, parts = {}, {}, []
        for name, dest, known in (('train', tre, pidx), ('field', fre, frow)):
            e, cid = T.load_embeddings(D / folder / f'emb-{name}')
            crow = {int(c): n for n, c in enumerate(cid)}
            keep = []
            for r in csv.DictReader(open(D / folder / f'boxes-{name}.tsv'), delimiter='\t'):
                q, c = int(r['photo_id']), int(r['crop_id'])
                if q in known and c in crow and (ok is None or q in ok):
                    dest.setdefault(q, []).append(base + len(keep)); keep.append(crow[c])
            parts.append(e[keep]); base += len(keep)
        xa = torch.cat([xa, torch.from_numpy(np.concatenate(parts)).to(DEV)])
        regions[trait] = (tre, fre, lo, base)
        print('regions', trait, 'photographs', len(tre), 'observers photographs', len(fre), 'regions', base - lo, flush=True)
    if tok:
        ctx = TK.load(D, a.feat, ids, fids, row_of, pid, xa, DEV)
    vis = a.pool == 'vis'
    newsz = a.sizes != 'point' or a.counts != 'regress'
    V = ucols = uall = ut = None
    if vis or newsz:                                           # organ-visibility features (organ_vis.py), one row per row of xa
        import vis_pool as V
        ucols, u_tr, u_fi = V.load_vis(D, ids, fids)
        ut = torch.from_numpy(u_tr[[row_of[i] for i in pid]].astype(np.float32)).to(DEV)
        uf = torch.from_numpy(u_fi.astype(np.float32)).to(DEV)
        uall = torch.cat([ut, uf, torch.zeros(xa.shape[0] - N - F, ut.shape[1], device=DEV)])
        for trait_, (tre_, fre_, _lo, _hi) in regions.items():          # a region carries the features of its photograph
            for dest, src, known in ((tre_, ut, pidx), (fre_, uf, frow)):
                if dest:
                    rr_ = np.concatenate([np.asarray(r_) for r_ in dest.values()])
                    par_ = np.repeat([known[q] for q in dest], [len(r_) for r_ in dest.values()])
                    uall[torch.from_numpy(rr_).to(DEV)] = src[torch.from_numpy(par_).to(DEV)]
        print('organ-visibility features', ucols, flush=True)
    envt = None
    if a.invariance > 0:                                       # --invariance: environment stratum of every photograph's observation (env_strata.py), -1 unknown
        assert vis and not tok, '--invariance needs --pool vis and no --feat'
        ez = np.load(D / a.env_strata)
        emap = dict(zip(ez['observation'].tolist(), ez['stratum'].tolist()))
        ev = np.full(xa.shape[0], -1, np.int64)
        ev[:N] = [emap.get(o, -1) for o in obs_of]
        envt = torch.from_numpy(ev).to(DEV)
        print('invariance: photographs with a stratum', int((ev >= 0).sum()), 'lambda', a.invariance, 'traits', ','.join(FIXED_TRAITS), flush=True)
    labels_, family = collections.defaultdict(dict), {}
    extra = (D / 'extra-labels.tsv').exists()                  # labels_extra.py: leaf texture, life span, persistence, shape
    v5 = (D / 'labels-v5.tsv').exists() and not a.labels_v3     # labels_extra.py on the re-extracted statements: all traits
    for f in ['labels-v5.tsv'] if v5 else ['pilot-labels-v3.tsv'] + (['extra-labels.tsv'] if extra else []):
        for r in csv.DictReader(open(D / f), delimiter='\t'):
            labels_[r['trait']][r['taxon']] = set(r['allowed'].split('|'))
            family.setdefault(r['taxon'], r['family'])
    pilot = {t: d for t, d in labels_.items() if t in PILOT}  # the candidates of the identification: always by the standard labels
    if a.labels:                                               # a variant of the labels (labels_extra.py): training and the candidates' values
        labels_ = collections.defaultdict(dict)
        for r in csv.DictReader(open(D / a.labels), delimiter='\t'):
            labels_[r['trait']][r['taxon']] = set(r['allowed'].split('|'))
            family.setdefault(r['taxon'], r['family'])
    sname_cache = {}

    def bk_of(t):                                              # bucket of the taxon's genus (or family, --split family)
        if t not in sname_cache:
            sname_cache[t] = T.bucket((family.get(t) if a.split == 'family' else None) or t.split()[0])
        return sname_cache[t]
    if a.split == 'family':
        gb = np.array([bk_of(t) for t in taxa])
        print('split by family; taxa without a family (genus used instead):', sum(1 for t in set(taxa) if not family.get(t)), 'of', len(set(taxa)), flush=True)
    agreed = collections.defaultdict(dict)
    for f in ['agreed-v5.tsv'] if v5 else ['agreed-v3.tsv'] + (['agreed-extra.tsv'] if extra else []):
        for r in csv.DictReader(open(D / f), delimiter='\t'):
            if int(r['floras']) >= 2:
                agreed[r['trait']][r['taxon']] = r['value']
    organ = collections.defaultdict(set)
    for f in sorted((D / 'crops-v3').glob('boxes-*.tsv')) + [D / 'crops-field' / 'boxes-0.tsv', D / 'crops-field' / 'boxes-rest.tsv']:
        for r in csv.DictReader(open(f), delimiter='\t'):
            organ[r['organ']].add(int(r['photo_id']))
    obs_photos = collections.defaultdict(list)
    for r in csv.DictReader(open(D / 'field-obs-photos.tsv'), delimiter='\t'):
        if int(r['photo_id']) in frow:
            obs_photos[r['observation']].append((int(r['position']), int(r['photo_id'])))
    field = collections.defaultdict(list)
    for r in csv.DictReader(open(D / 'field-test-v3.tsv'), delimiter='\t'):
        ph = [q for _, q in sorted(obs_photos.get(r['observation'], []))]
        if ph:
            field[r['trait']].append((r['class'], r['taxon'].split()[0], ph, r['taxon'], r['observation']))
    onames, oinv = np.unique(np.array(obs_of), return_inverse=True)       # observation of every photograph
    report = {'traits': {}, 'sizes': {}}
    cat = {}                                                   # trait -> (classes, prob (N, C) float16, chosen (N,) bool)
    traits = [t for t in sorted(labels_) if not a.traits or t in a.traits.split(',')]
    old = json.loads((a.reuse / 'baseline-v2.json').read_text()) if a.reuse else {}
    for trait in traits:
        if a.reuse and trait not in regions and (a.reuse / f'pred-{trait}.npz').exists():
            z = np.load(a.reuse / f'pred-{trait}.npz')
            assert (z['photo_ids'] == pid).all()
            cat[trait] = ([str(c) for c in z['classes']], z['prob'], z['chosen'])
            report['traits'][trait] = old['traits'][trait]
            if a.reuse != a.out:
                np.savez(a.out / f'pred-{trait}.npz', **{k: z[k] for k in z.files})
            print('reused', trait, flush=True)
            continue
        reg = regions.get(trait)
        lab = labels_[trait]
        classes = sorted(c for c in {c for s in lab.values() for c in s} if a.all_classes or trait not in PILOT or f'zs:{trait}:{c}' in keys)
        cidx = {c: i for i, c in enumerate(classes)}
        C = len(classes)
        lab = {t: s & set(classes) for t, s in lab.items() if s & set(classes)}
        boxes = (R.ORGAN_BOX.get(trait) or set()) if trait in ORGAN_SET and not vis else set()
        has = (lambda i: i in reg[0] or i in reg[1]) if reg else (lambda i: any(i in organ[o] for o in boxes))
        boxes = boxes or bool(reg)
        has_box = np.array([has(int(i)) for i in pid]) if boxes and not vis else np.ones(N, bool)       # --pool vis: every photograph stays in
        tvt = V.target_vis(uall, ucols, trait) if vis else None
        rows_f = lambda q: (reg[1].get(q) if reg else None) or [N + frow[q]]
        if reg:                                                # (photograph, region row) pairs, to pool the regions' answers
            tn = np.array([pidx[q] for q, rr in reg[0].items() for _ in rr]); trr = np.array([j - reg[2] for rr in reg[0].values() for j in rr])
            fn = np.array([frow[q] for q, rr in reg[1].items() for _ in rr]); frr = np.array([j - reg[2] for rr in reg[1].values() for j in rr])

            def swap(p, at, rows, pr):                         # a photograph with regions answers with their mean
                at, rows = torch.from_numpy(at).to(DEV), torch.from_numpy(rows).to(DEV)
                s = torch.zeros_like(p).index_add_(0, at, pr[rows].to(p.dtype))
                c = torch.zeros(len(p), 1, device=DEV, dtype=p.dtype).index_add_(0, at, torch.ones(len(at), 1, device=DEV, dtype=p.dtype))
                return torch.where(c > 0, s / c.clamp(min=1), p)
        names, inv = np.unique(taxa, return_inverse=True)
        any_box = np.zeros(len(names), bool)
        np.logical_or.at(any_box, inv, has_box)
        mask = has_box | ~any_box[inv]                         # training and species pooling: organ, else all
        oany = np.zeros(len(onames), bool)
        np.logical_or.at(oany, oinv, has_box)
        chosen = has_box | ~oany[oinv]                         # observation pooling
        labelled = np.array([t in lab for t in taxa])
        tset = {t: np.array([1.0 if c in lab[t] else 0 for c in classes], np.float32) for t in names if t in lab}
        bset = tset                                            # the allowed values as stated: for the class weights
        if a.arm == 'one-value':                               # ignore that a flora gives alternatives: one of them, at random
            pick = np.random.default_rng(a.seed)
            tset = {t: np.eye(C, dtype=np.float32)[pick.choice(np.flatnonzero(v))] for t, v in sorted(tset.items())}
            bset = tset
        elif a.arm == 'adjacent':                              # a neighbouring value on the scale counts a little
            nb = np.zeros((C, C), np.float32)
            for u, v in NEIGHBOURS.get(trait, ()):
                if u in cidx and v in cidx:
                    nb[cidx[u], cidx[v]] = nb[cidx[v], cidx[u]] = 1
            tset = {t: np.maximum(v, 0.3 * np.minimum(v @ nb, 1)) for t, v in tset.items()}
        obs = [o for o in field[trait] if o[0] in cidx]
        frows = []                                             # observers' observations of held-out genera: what the head says
        choose = (lambda ph: ([q for q in ph if has(q)] or ph) if boxes else ph) if not vis else (lambda ph: ph)
        prob = np.zeros((N, C), np.float16)
        pairs = collections.defaultdict(list)
        phs, pfs, fobss, pis = [], [], [], []
        whs, afs, effs, c_tr, c_fi = [], [], [], [], []              # --pool vis: species weights of the held-out photographs, field attention logits, audit
        exp_heads, pi_full = [], None
        for fold in range(6 if a.export else 5):               # --export: a sixth head fitted on the species of all folds
            bk = (gb - 2 * fold) % 10
            tr, held = bk >= 2, bk < 2
            is_held = lambda o: (bk_of(o[3]) - 2 * fold) % 10 < 2
            if fold == 5:
                tr, held, is_held = np.ones(N, bool), np.zeros(N, bool), (lambda o: False)
            fobs, tobs = [o for o in obs if is_held(o)], [o for o in obs if not is_held(o)]
            use = tr & mask & labelled
            sp, sinv = np.unique(taxa[use], return_inverse=True)
            idx = np.flatnonzero(use)
            order = np.argsort(sinv, kind='stable')
            start = np.r_[0, np.flatnonzero(np.diff(sinv[order])) + 1, len(order)]
            groups = [idx[order[start[k]:start[k + 1]]] for k in range(len(sp))]
            if reg:
                groups = [np.array([j for n in g for j in (reg[0].get(int(pid[n])) or [n])]) for g in groups]
            m = int(min(max(len(g) for g in groups), 64))
            member = np.stack([np.resize(g, m) for g in groups])
            hard = np.stack([tset[t] for t in sp])
            cap = 1e9 if a.arm == 'no-cap' else CAP
            cw = lambda h: np.minimum((lambda f: f.sum() / f / C)(np.maximum(h[h.sum(1) == 1].sum(0), 1)), cap)
            hb = np.stack([bset[t] for t in sp])
            if a.weights == 'none':                            # uniform species weights
                spw = np.ones(len(sp), np.float32)
            elif a.weights == 'setmean':                       # mean class weight over the allowed set
                spw = ((hb * cw(hb)).sum(1) / hb.sum(1)).astype(np.float32)
            else:                                              # cap: the weight of the rarest allowed value
                spw = (hb * cw(hb)).max(1).astype(np.float32)
            if fold < 5:
                pis.append((tset_norm(hard)).mean(0) + 1e-6)   # prior the head was trained towards (species bags)
            else:
                pi_full = (tset_norm(hard)).mean(0) + 1e-6
            mem, tg, w = member, hard, spw
            if len(tobs) >= 100 and a.arm != 'no-observers':
                omember = np.stack([np.resize([j for q in choose(o[2]) for j in rows_f(q)], m) for o in tobs])
                ohard = np.zeros((len(tobs), C), np.float32)
                ohard[np.arange(len(tobs)), [cidx[o[0]] for o in tobs]] = 1
                ow = np.ones(len(tobs), np.float32) if a.weights == 'none' else (ohard * cw(ohard)).max(1).astype(np.float32)
                mem, tg = np.concatenate([member, omember]), np.concatenate([hard, ohard])
                w = np.concatenate([spw, ow * (ALPHA * spw.sum() / ow.sum())])
            tt = torch.from_numpy(tg).to(DEV)
            if vis:                                            # gated attention over the species bag (and observation bags), sampled 24 photographs
                assert a.arm != 'photo', '--pool vis needs bags'
                bags = list(groups)
                if len(tg) > len(groups):
                    bags += [np.array([j for q in o[2] for j in rows_f(q)]) for o in tobs]
                if tok:                                        # token heads read rows: x is the row index itself
                    torch.manual_seed(a.seed)
                    head = V.fit_vis(torch.arange(len(xa), device=DEV), uall, tvt, bags, tt, torch.from_numpy(w).to(DEV), seed=a.seed, head=TK.TokenHead(ctx, C, uall.shape[1]).to(DEV))
                else:
                    head = V.fit_vis(xa, uall, tvt, bags, tt, torch.from_numpy(w).to(DEV), seed=a.seed,
                                     **(dict(env=envt, inv_lambda=a.invariance, n_species=len(groups)) if envt is not None and trait in FIXED_TRAITS else {}))
            elif a.arm == 'photo':                               # no bags: every photograph carries its species' label alone
                items = np.concatenate(groups)
                owner = np.repeat(np.arange(len(groups)), [len(g) for g in groups])
                pw_ = (spw / np.array([len(g) for g in groups]))[owner].astype(np.float32)
                head = R.fit(xa[torch.from_numpy(items).to(DEV)], torch.from_numpy(hard[owner]).to(DEV), torch.from_numpy(pw_).to(DEV), 'mlp', 'set', seed=a.seed)
            elif tok:
                head = TK.fit_bags(ctx, tt, torch.from_numpy(w).to(DEV), torch.from_numpy(mem).to(DEV), seed=a.seed)
            else:
                head = R.fit(xa, tt, None, 'mlp', 'set', seed=a.seed, bags=(tt, torch.from_numpy(w).to(DEV), torch.from_numpy(mem).to(DEV)))
            if a.export:
                exp_heads.append({k: v.detach().cpu() for k, v in head.state_dict().items()})
                if fold == 5:
                    print(trait, 'head on all folds: species bags', len(sp), flush=True)
                    continue
            if tok and len(ctx.sets) == 2:
                print(trait, 'fold', fold, 'weight of the BioCLIP 2 token set (gate):', round(head.gates(), 3), flush=True)
            feat_of = (lambda ix: ix) if tok else (lambda ix: xa[ix])           # what a head reads: the rows themselves, or their embeddings
            prob_of = TK.predict if tok else R.prob
            if vis:
                hix = torch.from_numpy(np.flatnonzero(held)).to(DEV)
                ph, ah = V.predict_vis(head, feat_of(hix), ut[hix])
                pf, af = V.predict_vis(head, feat_of(torch.arange(N, N + F, device=DEV)), uall[N:N + F])
            else:
                ph = prob_of(head, feat_of(torch.from_numpy(np.flatnonzero(held)).to(DEV)))
                pf = prob_of(head, feat_of(torch.arange(N, N + F, device=DEV)))
            if reg:
                if vis:                                        # the attention logit is averaged over the regions like the probabilities
                    pr, ar = V.predict_vis(head, feat_of(torch.arange(reg[2], reg[3], device=DEV)), uall[reg[2]:reg[3]])
                    pr, ph, pf = torch.cat([pr, ar[:, None]], 1), torch.cat([ph, ah[:, None]], 1), torch.cat([pf, af[:, None]], 1)
                else:
                    pr = prob_of(head, feat_of(torch.arange(reg[2], reg[3], device=DEV)))
                at = np.full(N, -1); at[np.flatnonzero(held)] = np.arange(int(held.sum()))
                ph = swap(ph, at[tn[held[tn]]], trr[held[tn]], pr)
                pf = swap(pf, fn, frr, pr)
                if vis:
                    ah, af, ph, pf = ph[:, -1], pf[:, -1], ph[:, :-1], pf[:, :-1]
            if vis:
                wh, eff = V.species_weights(ah.cpu().numpy(), taxa[held])
                whs.append(wh); afs.append(af.cpu()); effs.append(eff)
                for lst, att, tvv in ((c_tr, ah, tvt[:N][hix]), (c_fi, af, tvt[N:N + F])):
                    cc = float(torch.corrcoef(torch.stack([att.float(), tvv.float()]))[0, 1]) if float(tvv.std()) > 0 else float('nan')
                    lst.append(cc)
            phs.append(ph.cpu()); pfs.append(pf.cpu()); fobss.append(fobs)
            print(trait, 'fold', fold, 'species bags', len(sp), 'observation bags', len(tobs) if len(tobs) >= 100 else 0, flush=True)
        # ---- calibration on the other folds' held-out predictions, then the scores
        sel_all = mask & labelled
        if a.calib:
            Ts, taus, geos, clog = calibrate(phs, gb // 2, sel_all, inv, names, tset, C, pis, np.random.default_rng(a.seed), a.calib_level, wts=whs if vis else None)
        else:
            Ts, taus, geos, clog = [1.0] * 5, [0.0] * 5, [False] * 5, []
        if a.export:
            torch.save({'trait': trait, 'classes': classes, 'heads': exp_heads, 'T': Ts, 'tau': taus, 'geo': geos, 'prior': np.stack(pis), 'prior_full': pi_full,
                        'dim': int(x.shape[1]), 'nu': int(uall.shape[1]), 'ucols': ucols}, a.export / f'head-{trait}.pt')
        agreed_tau = []
        obs_tau = []
        chosen_w = np.zeros(N, np.float32)
        for fold in range(5):
            held = (gb - 2 * fold) % 10 < 2
            ph, pf = phs[fold].to(DEV), pfs[fold].to(DEV)
            if vis:
                chosen_w[held] = whs[fold]
                wf_, af_ = torch.from_numpy(whs[fold]).to(DEV)[:, None], afs[fold].to(DEV)
            if Ts[fold] != 1.0:
                ph, pf = soft_t(ph, Ts[fold]), soft_t(pf, Ts[fold])
            prob[held] = ph.cpu().numpy()
            sel = sel_all[held]
            if geos[fold]:                                     # species mean of the log-probabilities
                lg_ = torch.log(ph.clamp(min=1e-8))
                g = {t: np.exp(v - v.max()) / np.exp(v - v.max()).sum() for t, v in R.group_mean((lg_ * wf_ if vis else lg_)[torch.from_numpy(sel).to(DEV)], taxa[held][sel]).items()}
            else:
                g = R.group_mean((ph * wf_ if vis else ph)[torch.from_numpy(sel).to(DEV)], taxa[held][sel])
            lpi = np.log(pis[fold])
            pairs['agreed'] += [(agreed[trait][t], classes[int(np.argmax(v))]) for t, v in g.items() if agreed[trait].get(t) in cidx]
            agreed_tau += [(agreed[trait][t], classes[int(np.argmax(np.log(np.maximum(v, 1e-9)) - taus[fold] * lpi))]) for t, v in g.items() if agreed[trait].get(t) in cidx]
            for v, _, photos, taxon_, obs_ in fobss[fold]:
                rr_ = [frow[q] for q in choose(photos)]
                if vis:
                    wq = torch.exp(af_[rr_] - af_[rr_].max())
                    pm = (pf[rr_] * wq[:, None]).sum(0) / wq.sum()
                else:
                    pm = pf[rr_].mean(0)
                pairs['observers'].append((v, classes[int(pm.argmax())]))
                obs_tau.append((v, classes[int(np.argmax(np.log(np.maximum(pm.cpu().numpy(), 1e-9)) - taus[fold] * lpi))]))
                frows.append((obs_, taxon_, v, pm.cpu().numpy()))
        sc = {t: R.bal(pairs[t]) for t in ('agreed', 'observers')}
        report['traits'][trait] = {'agreed': sc['agreed'], 'n_agreed': len(pairs['agreed']), 'observers': sc['observers'], 'n_observers': len(pairs['observers'])}
        if vis:                                                # audit: attention against the visibility of the trait's organ, and the share of photographs that count
            ok_ = lambda v: [c for c in v if c == c]
            report['traits'][trait].update({'att_corr_organ_vis_train': float(np.mean(ok_(c_tr))) if ok_(c_tr) else None,
                                            'att_corr_organ_vis_field': float(np.mean(ok_(c_fi))) if ok_(c_fi) else None, 'att_effective_fraction': float(np.mean(effs))})
            chosen = chosen_w                                  # float attention weights (mean 1 per species): pooling weights for the identification and species_pred.py
        if a.calib:
            report['traits'][trait].update({'agreed_tau': R.bal(agreed_tau), 'observers_tau': R.bal(obs_tau), 'T': Ts, 'tau': taus, 'geo': geos, 'species_calibration': clog})
        print(f"RESULT {trait:17s} agreed (n={len(pairs['agreed'])}) {(sc['agreed'] if sc['agreed'] is not None else float('nan')):.3f}   observers (n={len(pairs['observers'])}) "
              + ('  -' if sc['observers'] is None else f"{sc['observers']:.3f}"), flush=True)
        cat[trait] = (classes, prob, chosen)
        np.savez(a.out / f'pred-{trait}.npz', photo_ids=pid, prob=prob, classes=np.array(classes), chosen=chosen,
                 train_prior=np.stack(pis).astype(np.float32), calib_T=np.array(Ts), calib_tau=np.array(taus),
                 fold_id=(gb // 2).astype(np.int8), geo=np.array(geos)[gb // 2])
        if frows:
            np.savez(a.out / f'field-pred-{trait}.npz', observation=np.array([r[0] for r in frows]), taxon=np.array([r[1] for r in frows]),
                     value=np.array([r[2] for r in frows]), prob=np.stack([r[3] for r in frows]).astype(np.float32), classes=np.array(classes))
        (a.out / 'baseline-v2.json').write_text(json.dumps(report, indent=1) + '\n')

    # ---- sizes
    size = collections.defaultdict(dict)
    mfile = a.measures or 'measure-labels-v3.tsv'                       # --measures: a rebuilt file of the same format (labels_v6.py: measure-labels-v4.tsv)
    v3 = (D / mfile).exists() and not a.sizes_v2      # labels_extra.py: accepted names, leaflets, counts
    SIZES = globals()['SIZES'] + (EXTRA_SIZES + COUNTS if v3 else ())
    slo, shi = collections.defaultdict(dict), collections.defaultdict(dict)
    for r in csv.DictReader(open(D / (mfile if v3 else 'measure-labels-v2.tsv')), delimiter='\t'):
        size[r['taxon']][r['trait']] = float(r['log10_m'])
        slo[r['taxon']][r['trait']] = float(r.get('low') or r['log10_m'])       # the range the floras state
        shi[r['taxon']][r['trait']] = float(r.get('high') or r['log10_m'])
    names, inv = np.unique(taxa, return_inverse=True)
    y = np.array([[size.get(t, {}).get(k, np.nan) for k in SIZES] for t in names], np.float32)
    mu, sd = np.nanmean(y, 0), np.nanstd(y, 0)
    yz = (y - mu) / sd
    yt = torch.from_numpy(np.nan_to_num(yz)[inv]).to(DEV)
    zr = lambda d: torch.from_numpy(np.nan_to_num((np.array([[d.get(t, {}).get(k, np.nan) for k in SIZES] for t in names], np.float32) - mu) / sd)[inv]).to(DEV)
    ylo, yhi = (zr(slo), zr(shi)) if a.ranges in ('train', 'both') else (None, None)
    mt = torch.from_numpy(~np.isnan(yz)[inv]).to(DEV)
    wt = torch.from_numpy((1.0 / np.minimum(np.bincount(inv), 50))[inv].astype(np.float32)).to(DEV)
    has_any = (~np.isnan(y)).any(1)[inv]
    spred = np.zeros((N, len(SIZES)), np.float32)
    slogw = None                                               # log pooling weight per photograph and column (--sizes hetero); None: plain means
    if newsz:                                                  # per-photograph mean and log-variance on species bags, ordinal counts (vis_pool.py)
        spred, slogw = V.fit_sizes(x, ut, inv, gb, y, mu, sd, list(SIZES), a.sizes == 'hetero', a.counts == 'ordinal', seed=a.seed)
    exp_nets = []
    for fold in (() if newsz else range(6 if a.export else 5)):
        tr = torch.from_numpy(np.flatnonzero((((gb - 2 * fold) % 10 >= 2) | (fold == 5)) & has_any)).to(DEV)
        torch.manual_seed(a.seed)
        net = TK.TokenHead(ctx, len(SIZES)).to(DEV) if tok else torch.nn.Sequential(torch.nn.Linear(x.shape[1], 2048), torch.nn.GELU(), torch.nn.Dropout(0.3),
                                  torch.nn.Linear(2048, 512), torch.nn.GELU(), torch.nn.Linear(512, len(SIZES))).to(DEV)
        netx = (lambda ix: ix) if tok else (lambda ix: x[ix])
        opt = torch.optim.AdamW(net.parameters(), lr=1e-3, weight_decay=1e-2)
        sched = torch.optim.lr_scheduler.OneCycleLR(opt, 1e-3, total_steps=15 * (len(tr) // 4096 + 1))
        net.train()
        for _ in range(15):
            perm = tr[torch.randperm(len(tr), device=DEV)]
            for i in range(0, len(perm), 4096):
                b = perm[i:i + 4096]
                wm = mt[b] * wt[b][:, None]
                out = net(netx(b))
                err = torch.nn.functional.smooth_l1_loss(out, yt[b], reduction='none')
                if ylo is not None:                            # no error inside the stated range; a light pull to its middle
                    gap = torch.relu(ylo[b] - out) + torch.relu(out - yhi[b])
                    err = torch.nn.functional.smooth_l1_loss(gap, torch.zeros_like(gap), reduction='none') + 0.1 * err
                loss = (err * wm).sum() / wm.sum()
                opt.zero_grad(); loss.backward(); opt.step(); sched.step()
        net.eval()
        if a.export:
            exp_nets.append({k: v.detach().cpu() for k, v in net.state_dict().items()})
            if fold == 5:
                continue
        with torch.no_grad():
            te = torch.from_numpy(np.flatnonzero((gb - 2 * fold) % 10 < 2)).to(DEV)
            spred[te.cpu().numpy()] = torch.cat([net(netx(te[i:i + (16384 if tok else 65536)])) for i in range(0, len(te), 16384 if tok else 65536)]).cpu().numpy() * sd + mu
        print('sizes fold', fold, flush=True)
    if slogw is None:
        sp_mean = np.zeros((len(names), len(SIZES))); np.add.at(sp_mean, inv, spred); sp_mean /= np.bincount(inv)[:, None]
    else:                                                      # inverse-variance pooling over the species' photographs
        sp_mean = V.pool(spred, slogw, inv, len(names))
    rank = lambda v: np.argsort(np.argsort(v))
    for n, k in enumerate(SIZES):
        ok = ~np.isnan(y[:, n])
        rho = float(np.corrcoef(rank(sp_mean[ok, n]), rank(y[ok, n]))[0, 1])
        report['sizes'][k] = {'species': int(ok.sum()), 'spearman_held_out': rho, 'rmse_log10': float(np.sqrt(((sp_mean[ok, n] - y[ok, n]) ** 2).mean()))}
        print(f'RESULT size {k:16s} species {int(ok.sum()):6d}  Spearman on unseen genera {rho:.3f}', flush=True)
    np.savez(a.out / 'pred-sizes.npz', photo_ids=pid, pred=spred.astype(np.float16), sizes=np.array(SIZES),
             **({'logw': slogw.astype(np.float16)} if slogw is not None else {}))

    if a.export:                                               # heads for bulk_final.py; no identification
        torch.save({'nets': exp_nets, 'mu': mu, 'sd': sd, 'sizes': list(SIZES), 'dim': int(x.shape[1])}, a.export / 'head-sizes.pt')
        (a.export / 'export.json').write_text(json.dumps({'emb': a.emb, 'data': str(D), 'labels': a.labels, 'measures': mfile, 'seed': a.seed, 'ucols': ucols,
            'u_fill': json.loads((D / 'organ-vis-v1.cols.json').read_text())['filled_mean'], 'traits': traits,
            'training_genera': sorted({t.split()[0] for t in set(taxa.tolist())}), 'training_species': sorted(set(taxa.tolist())),
            'fold': 'bucket = int(md5(genus)[:8], 16) % 10; fold = bucket // 2; heads[f] never saw fold f; heads[5] saw all'}) + '\n')
        (a.out / 'baseline-v2.json').write_text(json.dumps(report, indent=1) + '\n')
        print('exported heads to', a.export, flush=True)
        return
    # ---- species identification of unseen genera
    rng = np.random.default_rng(0)
    alltraits = {t for d in labels_.values() for t in d}
    ntr = collections.Counter(t for d in pilot.values() for t in d)        # candidates: by the eight pilot traits, as before
    # observation-level size prediction and its error per fold (for the spread: the other folds)
    if slogw is None:
        osize = np.zeros((len(onames), len(SIZES))); np.add.at(osize, oinv, spred); osize /= np.bincount(oinv)[:, None]
    else:
        osize = V.pool(spred, slogw, oinv, len(onames))
    otax = np.empty(len(onames), object); otax[oinv] = taxa
    ofold = np.array([next(f for f in range(5) if (bk_of(t) - 2 * f) % 10 < 2) for t in otax])
    oy = np.array([[size.get(t, {}).get(k, np.nan) for k in SIZES] for t in otax])
    VARIANTS = {'categorical': (True, ()), 'categorical + height and leaf size': (True, SIZES[:3]),
                'categorical + all sizes': (True, tuple(k for k in SIZES if k not in COUNTS)), 'sizes only': (False, tuple(k for k in SIZES if k not in COUNTS))}
    if v3:
        VARIANTS['categorical + all sizes + counts'] = (True, SIZES)
    tot = collections.Counter()
    store = {}
    if a.ident:
        assert vis, '--ident vis needs --pool vis (organ-visibility features)'
        import ident_vis as IV
        ovis = IV.obs_visibility(ut, ucols, oinv, len(onames))
    oreg, sreg = {}, {}
    if a.geo:                                                  # botanical country of the observation; countries each species is recorded from
        oreg = {r['observation']: r['region'] for r in csv.DictReader(open(a.geo / 'obs-regions.tsv'), delimiter='\t')}
        sreg = {r['taxon']: set(r['regions'].split('|')) for r in csv.DictReader(open(a.geo / 'species-regions.tsv'), delimiter='\t')}
        VARIANTS['region only'] = (False, ('_region',))
        VARIANTS['categorical + all sizes + counts + region'] = (True, SIZES + ('_region',))
    keep_taxa = set(open(D / a.ident_taxa).read().split('\n')) if a.ident_taxa else None   # --ident-taxa: test observations of these taxa only
    ndesc = collections.Counter()                              # --ident-by all: described traits of every kind (categorical, sizes, counts)
    for tr_ in cat:
        if not tr_.startswith('absent_'):
            ndesc.update(labels_[tr_].keys())
    for t_, d_ in size.items():
        ndesc[t_] += sum(1 for k in SIZES if k in d_)
    nmin = a.ident_min or MIN_TRAITS
    okt = (lambda t: ndesc[t] >= nmin) if a.ident_by == 'all' else (lambda t: ntr[t] >= nmin)
    pool_all = None                                            # --ident-pool: the candidate list of every observation
    if a.ident_pool == 'all':                                  # every described species with photographs, of any fold
        pool_all = sorted(t for t in set(otax) if okt(t))
    elif a.ident_pool == 'flora':                              # every described species, photographed or not
        pool_all = sorted(t for t in (set(ndesc) if a.ident_by == 'all' else set(ntr)) if okt(t))
    vkeys = {v: (set(cat) if uc else set()) | set(sz_) for v, (uc, sz_) in VARIANTS.items()}
    regs = {r: i for i, r in enumerate(sorted({r for s_ in sreg.values() for r in s_} | set(oreg.values())))} if a.geo else None
    rng2 = np.random.default_rng(1)
    estore = {}                                                # long candidate lists: the learned rules are fitted on a short list and scored on the long one
    for fold in range(5):
        sigma = np.sqrt(np.nanmean((osize[ofold != fold] - oy[ofold != fold]) ** 2, 0))
        hobs = np.flatnonzero(ofold == fold)
        if keep_taxa is not None:
            hobs = hobs[[otax[o] in keep_taxa for o in hobs]]
        tsp = {t for t in set(otax[hobs]) if okt(t)}           # the test species: described species of the held-out genera with photographs
        hobs = hobs[[otax[o] in tsp for o in hobs]]
        if a.ident_sample == 'species':                        # one observation per species, species drawn at random
            first = {}
            for i in rng.permutation(len(hobs)):
                first.setdefault(otax[hobs[i]], hobs[i])
            sp_ = sorted(first)
            hobs = np.array([first[sp_[i]] for i in rng.choice(len(sp_), min(SAMPLE, len(sp_)), replace=False)], dtype=np.int64)
        else:
            hobs = hobs[rng.choice(len(hobs), min(SAMPLE, len(hobs)), replace=False)]
        ev_list = sorted(tsp) if pool_all is None else pool_all
        two = len(ev_list) > TRAIN_CANDS
        tr_list = None
        if two:                                                # short list for fitting: the true species and a random draw of the others
            tr_true = {otax[o] for o in hobs}
            rest = [t for t in ev_list if t not in tr_true]
            fill = rng2.choice(len(rest), max(0, min(len(rest), TRAIN_CANDS - len(tr_true))), replace=False)
            tr_list = sorted(tr_true | {rest[i] for i in fill})
        opos = {int(o): n for n, o in enumerate(hobs)}
        prow = np.flatnonzero(np.isin(oinv, hobs))
        ppos = torch.from_numpy(np.array([opos[int(o)] for o in oinv[prow]])).to(DEV)
        pcache = {}

        def obs_prob(trait):                                   # the observation's answer: mean over its photographs
            if trait not in pcache:
                classes, prob, chosen = cat[trait]
                wsel = torch.from_numpy(chosen[prow].astype(np.float32)).to(DEV)[:, None]
                pp = torch.from_numpy(prob[prow].astype(np.float32)).to(DEV) * wsel
                p = torch.zeros(len(hobs), len(classes), device=DEV).index_add_(0, ppos, pp) / torch.zeros(len(hobs), 1, device=DEV).index_add_(0, ppos, wsel).clamp(min=1e-6 if vis else 1)
                if a.temp != 1:                                # sharpen (> 1) or flatten (< 1) the model's answer
                    p = p.clamp(min=1e-6) ** a.temp
                    p = p / p.sum(1, keepdim=True)
                pcache[trait] = p
            return pcache[trait]

        def build(cands, count):
            """Scores of the sampled observations against one candidate list: sums per variant (fixed rule) and the parts for the learned rules."""
            cix = {t: n for n, t in enumerate(cands)}
            fam = np.array([family.get(t) or t.split()[0] for t in cands])
            true = np.array([cix[otax[o]] for o in hobs])
            acc = {'model': {}, 'flora values read exactly': {}}

            def put(key, mod, perf):
                for v, ks in vkeys.items():
                    if key in ks:
                        for kind, x in (('model', mod), ('flora values read exactly', perf)):
                            if v in acc[kind]:
                                acc[kind][v] += x
                            else:
                                acc[kind][v] = x.clone()
            st = {'P': {}, 'M': {}, 'D': {}, 'S': {}, 'X': {}, 'true': None, 'fam': None}
            for trait, (classes, prob, chosen) in cat.items():
                m = np.zeros((len(cands), len(classes)), np.float32)
                described = np.zeros(len(cands), bool)
                cidx, lt = {c: i for i, c in enumerate(classes)}, labels_[trait]
                for t, n in cix.items():
                    s = [cidx[c] for c in lt.get(t, ()) if c in cidx]
                    if s:
                        m[n, s] = 1 / len(s); described[n] = True
                prior = m[described].mean(0) + 1e-6
                if a.rule == 'wmc':                            # weighted model count: P(value in the candidate's set | photographs)
                    ind = (m > 0).astype(np.float32)           # over P(value in the set) among the candidates
                    pc = prior / prior.sum()
                    ratio = torch.from_numpy(np.where(described[:, None], ind / np.maximum(ind @ pc, 1e-6)[:, None], 1.0).astype(np.float32)).to(DEV)
                else:
                    ratio = torch.from_numpy(np.where(described[:, None], m / prior, 1.0).astype(np.float32)).to(DEV)
                p = obs_prob(trait)
                st['P'][trait], st['M'][trait], st['D'][trait] = p, torch.from_numpy(m).to(DEV), torch.from_numpy(described).to(DEV)
                own = torch.from_numpy(np.where(described[true][:, None], m[true], prior / prior.sum()).astype(np.float32)).to(DEV)
                put(trait, torch.log(p @ ratio.T + 1e-6), torch.log(own @ ratio.T + 1e-6))
            cy = np.array([[size.get(t, {}).get(k, np.nan) for k in SIZES] for t in cands])
            clo = np.array([[slo.get(t, {}).get(k, np.nan) for k in SIZES] for t in cands])
            chi = np.array([[shi.get(t, {}).get(k, np.nan) for k in SIZES] for t in cands])
            for n, k in enumerate(SIZES):
                desc = ~np.isnan(cy[:, n])
                if desc.sum() < 2:
                    continue
                c = torch.from_numpy(np.nan_to_num(cy[:, n])).to(DEV)[None, :]
                dm = torch.from_numpy(desc).to(DEV)[None, :]
                lo_ = torch.from_numpy(np.where(desc, np.minimum(clo[:, n], cy[:, n] - 0.02), -1.0)).to(DEV)[None, :]      # at least 0.04 wide
                hi_ = torch.from_numpy(np.where(desc, np.maximum(chi[:, n], cy[:, n] + 0.02), 1.0)).to(DEV)[None, :]

                def ll(pred, s, c=c, dm=dm, desc=desc, lo_=lo_, hi_=hi_):
                    xx = pred if torch.is_tensor(pred) else torch.from_numpy(pred).to(DEV)
                    if a.ranges in ('ident', 'both'):          # the candidate's range as stated, blurred by the model's error
                        cdf = lambda v: 0.5 * (1 + torch.erf((v - xx[:, None]) / (s * 2 ** 0.5)))
                        d = torch.log((cdf(hi_) - cdf(lo_)).clamp(min=1e-12) / (hi_ - lo_))
                    else:
                        d = -0.5 * ((xx[:, None] - c) / s) ** 2
                    marg = torch.logsumexp(d.masked_fill(~dm, -1e9), 1, keepdim=True) - math.log(int(desc.sum()))
                    return torch.where(dm, d - marg, torch.zeros_like(d)).float()
                st['S'][k] = (torch.from_numpy(osize[hobs, n]).to(DEV), float(sigma[n]), ll)
                own = np.where(desc[true], cy[true, n], np.nan)
                pf = ll(np.nan_to_num(own), 0.05)
                put(k, ll(osize[hobs, n], float(sigma[n])), torch.where(torch.from_numpy(~np.isnan(own)).to(DEV)[:, None], pf, torch.zeros_like(pf)))
            truet = torch.from_numpy(true).to(DEV)
            if a.geo:                                          # a candidate not recorded from the observation's country counts 0.02
                RC = np.zeros((len(regs) + 1, len(cands)), bool)   # region x candidate; last row: observation without a country
                for t, n in cix.items():
                    if t in sreg:
                        RC[[regs[r] for r in sreg[t]], n] = True
                    else:
                        RC[:, n] = True
                RC[len(regs)] = True
                oix = torch.from_numpy(np.array([regs.get(oreg.get(str(onames[o])), len(regs)) for o in hobs])).to(DEV)
                inreg = torch.from_numpy(RC).to(DEV)[oix]
                reg = torch.where(inreg, torch.zeros((), device=DEV), torch.full((), math.log(0.02), device=DEV)).float()
                put('_region', reg, reg)
                st['X']['_region'] = reg
                if count:
                    tot['region cands'] += float(inreg.sum()); tot['region true'] += float(inreg[torch.arange(len(hobs), device=DEV), truet].sum())
            st['true'], st['fam'] = truet, torch.from_numpy(np.unique(fam, return_inverse=True)[1]).to(DEV)
            return acc, st

        acc, est = build(ev_list, True)
        truet, famt = est['true'], est['fam']
        for vname in VARIANTS:
            for kind in ('model', 'flora values read exactly'):
                if vname not in acc[kind]:
                    continue
                s = acc[kind][vname]
                st = s[torch.arange(len(hobs)), truet][:, None]
                for scope, mask in (('all', torch.ones_like(s, dtype=torch.bool)), ('family', famt[None, :] == famt[truet][:, None])):
                    rk = 1 + ((s > st) & mask).sum(1) + 0.5 * (((s == st) & mask).sum(1) - 1)
                    for kk in (1, 5, 10):
                        tot[vname, kind, scope, f'top{kk}'] += float((rk <= kk).sum())
                        if vname == 'categorical' and kind == 'model':
                            tot['chance', scope, f'top{kk}'] += float(torch.clamp(kk / mask.sum(1), max=1).sum())
                    if vname == 'categorical' and kind == 'model':
                        tot['cands', scope] += float(mask.sum(1).sum())
        del acc, s, st
        if two:
            store[fold], estore[fold] = build(tr_list, False)[1], est
        else:
            store[fold] = est
        if a.ident:                                            # --ident vis: visibility of the observations, and the joint scoring of the sizes (short list)
            store[fold]['V'] = ovis[torch.from_numpy(hobs).to(DEV)]
            cy_ = np.array([[size.get(t, {}).get(k, np.nan) for k in SIZES] for t in (tr_list if two else ev_list)])
            store[fold]['J'] = IV.joint_stats(osize, oy, ofold, fold, osize[hobs], cy_, DEV)
            print('identification fold', fold, 'residual and population covariance shrinkage', store[fold]['J']['shrinkage'], flush=True)
            if two:
                estore[fold]['V'] = store[fold]['V']
        tot['obs'] += len(hobs)
        print('identification fold', fold, 'candidates', len(ev_list), 'observations', len(hobs), 'test species', len(tsp),
              'species among the observations', len({otax[o] for o in hobs}), 'fitting list', len(tr_list) if two else len(ev_list), flush=True)
    n = tot['obs']
    ident = {}
    for scope in ('all', 'family'):
        ident[scope] = {'candidates_per_observation': tot['cands', scope] / n, 'chance': {f'top{k}': tot['chance', scope, f'top{k}'] / n for k in (1, 5, 10)}}
        print(f"RESULT identification ({scope}): {tot['cands', scope] / n:.0f} candidates per observation; chance first {tot['chance', scope, 'top1'] / n:.4f}")
        for vname in VARIANTS:
            for kind in ('model', 'flora values read exactly'):
                r = {f'top{k}': tot[vname, kind, scope, f'top{k}'] / n for k in (1, 5, 10)}
                ident[scope][f'{vname} | {kind}'] = r
                print(f"RESULT   {vname:36s} {kind:26s} first {r['top1']:.3f}  in first 5 {r['top5']:.3f}  in first 10 {r['top10']:.3f}", flush=True)
    report['identification'] = ident
    if a.geo:
        ident['region'] = {'candidates_in_region_per_observation': tot['region cands'] / n, 'true_species_in_region': tot['region true'] / n}
        print(f"RESULT region: {tot['region cands'] / n:.0f} candidates recorded from the observation's country; the true species among them {tot['region true'] / n:.3f}", flush=True)
    if a.learn:
        report['identification_learned'] = learn_identification(store, cat, labels_, [k for k in SIZES], COUNTS, eval_store=estore or None)
        if a.ident:
            report['identification_learned_vis'] = IV.learn_identification_vis(store, cat, labels_, [k for k in SIZES], modes=a.ident, eval_store=estore or None)
    mean = lambda v: float(np.mean([x for x in v if x is not None])) if any(x is not None for x in v) else None
    report['summary'] = {k: mean([t.get(k) for t in report['traits'].values()]) for k in ('agreed', 'observers', 'agreed_tau', 'observers_tau')}
    report['summary']['spearman_sizes'] = mean([s_['spearman_held_out'] for s_ in report['sizes'].values()])
    report['options'] = {'weights': a.weights, 'calib': a.calib, 'calib_level': a.calib_level, 'split': a.split, 'seed': a.seed, 'learn': a.learn, 'pool': a.pool, 'sizes': a.sizes, 'counts': a.counts, 'feat': a.feat, 'ident': a.ident, 'invariance': a.invariance,
                         'ident_pool': a.ident_pool, 'ident_by': a.ident_by, 'ident_min': a.ident_min or MIN_TRAITS, 'ident_sample': a.ident_sample, 'emb': a.emb, 'geo': bool(a.geo)}
    (a.out / 'baseline-v2.json').write_text(json.dumps(report, indent=1) + '\n')


def learn_identification(store, cat, labels_, sizes, counts, steps=200, eval_store=None):
    """Identification with a model per trait, learned on the observations of the other folds (other genera; their
    predictions come from heads that never saw them): a weight per trait and per size, the width of each size's error,
    and (second variant) per trait a table of how well each flora value goes with each predicted value. Starts at the
    fixed rule; the loss is the cross-entropy of the true species among the candidates."""
    import numpy as np
    import torch
    DEV = next(iter(store[0]['P'].values())).device
    prior = {}
    for trait, (classes, _, _) in cat.items():
        v = np.full(len(classes), 1e-3)
        for s in labels_[trait].values():
            ok = [classes.index(c) for c in s if c in classes]
            for i in ok:
                v[i] += 1 / len(ok)
        prior[trait] = torch.from_numpy((v / v.sum()).astype(np.float32)).to(DEV)

    def score(th, st, feats):
        s = 0
        for trait in cat:
            if trait not in feats:
                continue
            A = torch.exp(th['A'][trait]) if 'A' in th else torch.diag(1 / prior[trait])
            R = torch.where(st['D'][trait][:, None], st['M'][trait] @ A, torch.ones_like(st['M'][trait]))
            s = s + torch.exp(th['w'][trait]) * torch.log(st['P'][trait] @ R.T + 1e-6)
        for k, (pred, sigma, ll) in st['S'].items():
            if k in feats:
                s = s + torch.exp(th['w'][k]) * ll(pred, sigma * torch.exp(th['s'][k]))
        for k, m in st['X'].items():
            if k in feats:
                s = s + torch.exp(th['w'][k]) * m
        return s

    out = {}
    sets = {'categorical': list(cat), 'categorical + all sizes + counts': list(cat) + list(sizes)}
    if store[0]['X']:
        sets['categorical + all sizes + counts + region'] = list(cat) + list(sizes) + list(store[0]['X'])
    for vname, feats in sets.items():
        for mode in ('fixed rule', 'weights', 'weights + value table'):
            tot, wsum = collections.Counter(), collections.Counter()
            for fold in store:
                th = {'w': {k: torch.zeros((), device=DEV, requires_grad=True) for k in feats},
                      's': {k: torch.zeros((), device=DEV, requires_grad=True) for k in sizes}}
                if mode == 'weights + value table':
                    th['A'] = {t: torch.log(torch.diag(1 / prior[t]) + 1e-3).requires_grad_(True) for t in cat}
                params = [v for d in th.values() for v in d.values()]
                if mode != 'fixed rule':
                    opt = torch.optim.Adam(params, lr=0.03)
                    for _ in range(steps):
                        loss = sum(torch.nn.functional.cross_entropy(score(th, st, feats), st['true']) for g, st in store.items() if g != fold)
                        opt.zero_grad(); loss.backward(); opt.step()
                with torch.no_grad():
                    st = (eval_store or store)[fold]           # a long candidate list is only scored, not fitted on
                    s = score(th, st, feats)
                    sv = s[torch.arange(len(s)), st['true']][:, None]
                    for scope, mask in (('all', torch.ones_like(s, dtype=torch.bool)), ('family', st['fam'][None, :] == st['fam'][st['true']][:, None])):
                        rk = 1 + ((s > sv) & mask).sum(1) + 0.5 * (((s == sv) & mask).sum(1) - 1)
                        for kk in (1, 5, 10):
                            tot[scope, kk] += float((rk <= kk).sum())
                    tot['obs'] += len(s)
                    for k in feats:
                        wsum[k] += float(torch.exp(th['w'][k])) / len(store)
            for scope in ('all', 'family'):
                r = {f'top{k}': tot[scope, k] / tot['obs'] for k in (1, 5, 10)}
                out[f'{vname} | {mode} | {scope}'] = r
                print(f"RESULT learned {vname:34s} {mode:22s} {scope:7s} first {r['top1']:.3f}  in first 5 {r['top5']:.3f}  in first 10 {r['top10']:.3f}", flush=True)
            if mode == 'weights':
                out[f'{vname} | weights'] = dict(wsum)
                print('RESULT weights', vname, ' '.join(f'{k}={v:.2f}' for k, v in sorted(wsum.items(), key=lambda kv: -kv[1])), flush=True)
    return out


def main():
    if sys.argv[1] == 'labels':
        return labels(sys.argv[2])
    p = argparse.ArgumentParser()
    p.add_argument('mode')
    p.add_argument('--data', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--traits', default='')
    p.add_argument('--seed', type=int, default=0)
    p.add_argument('--arm', default='full', choices=('full', 'one-value', 'adjacent', 'no-observers', 'no-cap', 'photo'),
                   help='ablations of the training signal for the categorical traits')
    p.add_argument('--all-classes', action='store_true', help='keep classes of the eight original traits that have no text prompt (fine classes)')
    p.add_argument('--geo', type=Path, help='folder with obs-regions.tsv and species-regions.tsv: the species recorded from the country of the observation')
    p.add_argument('--emb', default='emb', help='folder of the image embeddings (emb: BioCLIP 2; emb-dinov2, emb-siglip2: models trained without taxon names)')
    p.add_argument('--labels', default='', help='a variant of labels-v5.tsv (file name under --data) for training and the candidates')
    p.add_argument('--ranges', default='', choices=('', 'train', 'ident', 'both'), help='sizes as the ranges the floras state, not their middle')
    p.add_argument('--learn', action='store_true', help='identification: also with weights per trait learned on the other folds')
    p.add_argument('--rule', default='ratio', choices=('ratio', 'wmc'), help='identification: how a candidate set of values is scored')
    p.add_argument('--temp', type=float, default=1.0, help='identification: exponent on the predicted probabilities')
    p.add_argument('--labels-v3', action='store_true', help='pilot-labels-v3.tsv and extra-labels.tsv instead of labels-v5.tsv')
    p.add_argument('--sizes-v2', action='store_true', help='the eight sizes of measure-labels-v2.tsv only')
    p.add_argument('--ident-taxa', default='', help='file (under --data) of taxa, one per line: identification candidates and test observations limited to these')
    p.add_argument('--ident-pool', default='fold', choices=('fold', 'all', 'flora'),
                   help='identification candidates: the test species of the held-out genera (fold), every described species with photographs (all), or every described species (flora)')
    p.add_argument('--ident-by', default='pilot', choices=('pilot', 'all'), help='a candidate needs --ident-min of the eight first traits (pilot) or of all traits, sizes and counts (all)')
    p.add_argument('--ident-min', type=int, default=0, help='described traits a candidate needs (default 4)')
    p.add_argument('--ident-sample', default='obs', choices=('obs', 'species'), help='test observations drawn at random (obs) or one per species, species at random (species)')
    p.add_argument('--measures', default='', help='sizes and counts file (under --data) instead of measure-labels-v3.tsv, same format (measure-labels-v4.tsv)')
    p.add_argument('--regions', default=','.join(REGION), help='traits read from regions (comma-separated; empty: none)')
    p.add_argument('--weights', default='cap', choices=('cap', 'none', 'setmean'),
                   help='species loss weights: cap (class weight of the rarest allowed value, capped), none (uniform), setmean (mean class weight over the allowed set)')
    p.add_argument('--calib', action='store_true', help='per trait: temperature and logit-adjustment strength fitted on the other folds; calibrated probabilities are written (use with --weights none)')
    p.add_argument('--calib-level', default='photo', choices=('photo', 'species'), help='--calib: fit the temperature on the photographs or on the species\' pooled predictions')
    p.add_argument('--split', default='genus', choices=('genus', 'family'), help='what the five folds hold out (same bucket rule on the name)')
    p.add_argument('--pool', default='mean', choices=('mean', 'vis'),
                   help='categorical traits: mean (8 photographs per species and step, uniform mean, bags cut at 64) or vis (gated attention over the species bag conditioned on '
                        'organ-visibility features organ-vis-v1.npy; up to 24 photographs per species per step, half by organ visibility; every photograph stays in; full bags at inference)')
    p.add_argument('--sizes', default='point', choices=('point', 'hetero'),
                   help='sizes: point (Smooth-L1 per photograph) or hetero (species bags, per-photograph mean and log-variance, beta-NLL beta 0.5, inverse-variance pooling; --ranges is ignored)')
    p.add_argument('--counts', default='regress', choices=('regress', 'ordinal'),
                   help='n_petals, n_sepals, n_styles, n_carpels: regress, or ordered classes 0..6, 7-10, >10 (CORAL), expected log10 value as the output')
    p.add_argument('--feat', default='', choices=('', 'cls', 'bc2grid', 'bc2tiles', 'dinov3grid', 'bc2grid+tiles', 'bc2+dinov3'),
                   help='token-set photo encoder (tokenhead.py) on frozen features: cls (the standard embedding as the only token: the architecture control), bc2grid (emb + '
                        'multi-layer CLS + 4 x 4 patch tokens), bc2tiles (emb + four tiles), dinov3grid (DINOv3 CLS + patches, no BioCLIP 2), bc2grid+tiles, bc2+dinov3 (gated)')
    p.add_argument('--ident', default='', choices=('', 'vis', 'vis-corr'),
                   help='identification (with --learn): vis = trait weights softplus(a + b . v) of the observation\'s organ visibility v, sizes scored jointly with a shrunk residual covariance '
                        '(ident_vis.py; written to identification_learned_vis, the other results unchanged); vis-corr: only the modes that add the correlation of the size errors to the independent scoring')
    p.add_argument('--invariance', type=float, default=0.0,
                   help='--pool vis: weight of a penalty on the variance, across environment strata of one species, of the species\' mean predicted logits, for the traits that '
                        'do not vary within a species (FIXED_TRAITS); strata from --env-strata (env_strata.py); 0: off')
    p.add_argument('--env-strata', default='env-strata-v1.npz', help='--invariance: file (under --data) with observation uuids and their stratum within the species')
    p.add_argument('--export', type=Path, help='folder: writes the five fold heads, a head fitted on all folds, and the calibration, per trait and for the sizes '
                                                '(needs --pool vis, --regions=, no --feat, no --reuse); the identification is skipped')
    p.add_argument('--reuse', type=Path, help='folder of an earlier run: its predictions are taken for traits without regions')
    fit(p.parse_args())


if __name__ == '__main__':
    main()
