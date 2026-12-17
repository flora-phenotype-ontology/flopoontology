"""Calibrated presence / absence of organs from photographs (docs/flopo-trait-vision-plan-2026-12.md, Phase 2; design: section 3 of
paper/trait-vision/reviews/2026-12-07-agy-model-improvements.md, simplified where the data are thin).

Inputs (all on ORIX, in pilot-v1): the out-of-fold photograph-level presence probabilities of the absence heads
(``bench-v1/runs/lab6-s*/pred-absent_<organ>.npz``: heads that never saw the genus of the photograph; ``fold_id`` = genus fold), the organ-visibility
features (``organ-vis-v1.npy`` ...), the photograph metadata (``inat-photos-v3-all.tsv``) and, in ``src-absence/refs/``, the explicit flora
absences (``absence.tsv.gz``) and the independent AusTraits / West Africa tables and the fold table.

Method, per organ
1. Visibility v of the photograph (``vis_scores``): does the photograph give the camera a chance to see the organ that must be seen to judge the
   organ (flower close-up for petals, pappus and bracts; stem, shoot or thorn close-up for spines; leafy shoot for petiole; whole plant in the
   growing season for leaves; shoot, bud or leaf close-up for stipules).
2. Photographs are grouped by observation: q = mean presence probability weighted by v, v = max v.
3. On held-out genera only: with the fold f the test fold, per visibility tier a monotone (isotonic on equal-count bins, shrunk towards the
   prevalence) calibration of q against the explicit flora label (species label broadcast to its observations, each species weight 1) fitted on the
   other four folds; its log-likelihood ratio l(q) = logit(iso(q)) - logit(prevalence of the tier). Tier 0 (v < 0.25) has l = 0. Species log-odds
   = logit(prior) + gamma * sum over observations of l / sqrt(number of observations of the same observer of the species). gamma in (0, 1] is
   fitted by the negative log-likelihood of the species of the four fitting folds, whose l come from calibrations that saw neither them nor the test
   fold (inner cross-fitting).
4. Prevalence: the flora labels over-represent mentioned organs. The prevalence among all photographed species is estimated by the Saerens
   EM (``sld``) on the species with no flora label for the organ and at least V_MIN effective visible observations (bootstrap interval over genera);
   P(present) in the output uses it as the prior. The evaluation against the flora labels uses the prior of the labels (the base rate of that set).
5. Three-way call: present if P >= tau_pres (the lowest threshold with 90% precision among held-out labelled species reweighted to the estimated
   prevalence), absent if P <= tau_abs (90% precision for absence, same reweighting) and the effective visible observations >= V_MIN, unresolved
   otherwise. Stipules: 'absent_at_maturity' unless at least V_MIN observations show buds or young shoots.
6. Evaluation: flora labels (all folds, out of fold), AusTraits spines, West Africa spines and petiole; against the naive species mean of the
   photograph probabilities (the lab6 species-pred).

    python absence.py PILOT_DIR OUT_DIR [--runs bench-v1/runs/lab6-s0 ...]
"""
import argparse
import csv
import gzip
import json
import math
import re
import sys
import time
from pathlib import Path

import numpy as np

ORGANS = ['bracts', 'leaves', 'pappus', 'petals', 'petiole', 'spines', 'stipules']
V0 = 0.25                  # below: negligible visibility, no evidence
V_MIN = 3.0                # effective visible observations needed for an absence call
TARGET = 0.90              # precision of the calls
EDGES = [0.25, 0.5, 0.75]
MIN_TIER = 25              # species of the rarer class a tier needs
T0 = time.time()


def log(*a):
    print('[%6.0fs]' % (time.time() - T0), *a, flush=True)


# ---------------------------------------------------------------------------------------------------------------- numerics

def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def sigmoid(z):
    return 1 / (1 + np.exp(-np.clip(z, -50, 50)))


def pava(y, w):
    vals, ws, cnt = [], [], []
    for yi, wi in zip(y, w):
        vals.append(yi); ws.append(wi); cnt.append(1)
        while len(vals) > 1 and vals[-2] > vals[-1]:
            v2, w2, c2 = vals.pop(), ws.pop(), cnt.pop()
            vals[-1] = (vals[-1] * ws[-1] + v2 * w2) / (ws[-1] + w2)
            ws[-1] += w2; cnt[-1] += c2
    return np.repeat(vals, cnt)


def rank_auc(s, y):
    """AUC of score s for y in {0,1} with ties (average ranks)."""
    y = np.asarray(y); n1 = int(y.sum()); n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return float('nan')
    order = np.argsort(s, kind='mergesort')
    ss = np.asarray(s)[order]
    r = np.empty(len(s)); r[order] = np.arange(1, len(s) + 1)
    # average ranks over ties
    uniq, inv, cnt = np.unique(ss, return_inverse=True, return_counts=True)
    cs = np.cumsum(cnt); avg = cs - (cnt - 1) / 2.0
    r2 = np.empty(len(s)); r2[order] = avg[inv]
    return float((r2[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def ece_brier(p, y, nb=10):
    p = np.asarray(p, float); y = np.asarray(y, float)
    if len(p) == 0:
        return float('nan'), float('nan')
    order = np.argsort(p); b = np.array_split(order, nb)
    e = sum(len(i) * abs(p[i].mean() - y[i].mean()) for i in b if len(i)) / len(p)
    return float(e), float(np.mean((p - y) ** 2))


def fmt(x, nd=3):
    return 'nan' if x is None or (isinstance(x, float) and not np.isfinite(x)) else ('%.' + str(nd) + 'f') % x


# ---------------------------------------------------------------------------------------------------------------- data

def read_meta(path):
    ids, taxon, obs, observer, date, lat = [], [], [], [], [], []
    with open(path) as f:
        rd = csv.reader(f, delimiter='\t', quoting=csv.QUOTE_NONE)
        h = next(rd); ix = {k: i for i, k in enumerate(h)}
        for r in rd:
            ids.append(int(r[ix['photo_id']])); taxon.append(r[ix['taxon']]); obs.append(r[ix['observation_uuid']])
            observer.append(r[ix['observer_id']]); date.append(r[ix['observed_on']]); lat.append(r[ix['latitude']])
    ids = np.array(ids, np.int64); o = np.argsort(ids)
    def g(a):
        return np.array(a, dtype=object)[o]
    lat = np.array([float(x) if x not in ('', 'NA') else np.nan for x in lat])[o]
    return ids[o], g(taxon), g(obs), g(observer), g(date), lat


def month_of(date):
    out = np.zeros(len(date), np.int8)
    for i, d in enumerate(date):
        if d and len(d) >= 7 and d[4] == '-':
            try:
                out[i] = int(d[5:7])
            except ValueError:
                pass
    return out


def season(lat, month):
    """1 in the growing season (tropics: always; north: April-October; south: October-April), 0 outside, 0.5 unknown."""
    s = np.full(len(lat), 0.5, np.float32)
    ok = np.isfinite(lat) & (month > 0)
    trop = ok & (np.abs(lat) < 23.5)
    north = ok & ~trop & (lat > 0)
    south = ok & ~trop & (lat < 0)
    s[trop] = 1
    s[north] = ((month[north] >= 4) & (month[north] <= 10)).astype(np.float32)
    s[south] = ((month[south] >= 10) | (month[south] <= 4)).astype(np.float32)
    return s


def vis_scores(X, cols, organ, seas):
    """(v, v_young) per photograph, in [0, 1]. X: rows of organ-vis-v1.npy (missing values were filled with the column mean upstream)."""
    ix = {c: i for i, c in enumerate(cols)}
    def c(n):
        return np.nan_to_num(np.asarray(X[:, ix[n]], np.float32))
    def bx(n, a0):                                          # box score times how large the box is (fraction of the image)
        return c('dino:%s:score' % n) * np.clip(c('dino:%s:area' % n) / a0, 0, 1)
    green = c('pv:phenovisionL:green_leaves'); buds = c('pv:phenovisionL:breaking_leaf_buds')
    young = buds
    leafv = np.maximum(c('pn:leaf'), bx('leaf', 0.05))
    if organ in ('petals', 'pappus', 'bracts'):
        fl = np.maximum.reduce([c('pv:phenovision:flower'), c('pn:flower'), c('dino:flower:score')])
        v = fl * (0.3 + 0.7 * np.clip(c('dino:flower:area') / 0.04, 0, 1))
    elif organ == 'spines':
        stem = np.maximum.reduce([c('pn:bark'), c('pn:leaf'), bx('stem', 0.05), bx('leaf', 0.05), c('dino:thorn:score')])
        v = stem - 0.5 * c('pn:habit')
    elif organ == 'petiole':
        v = leafv * (green >= 0.2)
    elif organ == 'leaves':
        plant = np.maximum.reduce([c('pn:habit'), c('pn:bark'), c('pn:flower'), c('pn:leaf'), c('dino:leaf:score')])
        v = seas * plant
    elif organ == 'stipules':
        v = np.maximum(buds, leafv * (green >= 0.2))
    else:
        raise ValueError(organ)
    return np.clip(v, 0, 1).astype(np.float32), np.clip(young, 0, 1).astype(np.float32)


# ---------------------------------------------------------------------------------------------------------------- calibration

class Calib:
    """Tiered isotonic calibration of the observation score q: tier m >= 1 has (bin means, fitted probabilities, prevalence)."""

    def __init__(self, edges):
        self.edges = list(edges); self.tiers = {}

    def tier(self, v):
        return np.digitize(v, self.edges)               # 0 below the first edge

    def fit(self, q, v, y, w):
        t = self.tier(v); self.tiers = {}
        for m in range(1, len(self.edges) + 1):
            k = t == m
            if k.sum() < 10:
                continue
            qq, yy, ww = q[k], y[k], w[k]
            pi = float((yy * ww).sum() / ww.sum())
            o = np.argsort(qq, kind='mergesort'); qq, yy, ww = qq[o], yy[o], ww[o]
            cw = np.cumsum(ww); nb = int(min(40, max(4, len(qq) // 100)))
            b = np.minimum((cw - ww / 2) / cw[-1] * nb, nb - 1).astype(int)
            W = np.bincount(b, weights=ww, minlength=nb); keep = W > 0
            Y = np.bincount(b, weights=ww * yy, minlength=nb)[keep]; Q = np.bincount(b, weights=ww * qq, minlength=nb)[keep]; W = W[keep]
            kp = 1.0                                     # pseudo-weight (in species) towards the prevalence
            p = pava((Y + kp * pi) / (W + kp), W + kp)
            self.tiers[m] = (Q / W, np.clip(p, 0.02, 0.98), pi)
        return self

    def llr(self, q, v):
        out = np.zeros(len(q), np.float32); t = self.tier(v)
        for m, (xs, ps, pi) in self.tiers.items():
            k = t == m
            if k.any():
                out[k] = logit(np.interp(q[k], xs, ps)) - logit(pi)
        return out


def choose_edges(q, v, y, sp):
    """Drop tier edges until every tier has MIN_TIER species of each class."""
    edges = list(EDGES)
    while True:
        t = np.digitize(v, edges); bad = None
        for m in range(1, len(edges) + 1):
            k = t == m
            n1 = len(np.unique(sp[k & (y == 1)])); n0 = len(np.unique(sp[k & (y == 0)]))
            if min(n1, n0) < MIN_TIER:
                bad = m; break
        if bad is None or len(edges) == 1:
            return edges
        edges.pop(1 if bad == 1 else bad - 1)


def fit_gamma(G, nv, off, y):
    """Tempering of the summed log-likelihood ratio: z = off + gamma * G / nv**alpha (alpha = 0 the plain sum of the design, 1 the mean over the
    visible observations); (gamma, alpha) by the species negative log-likelihood. Returns (gamma, alpha)."""
    grid = np.exp(np.linspace(np.log(0.02), np.log(4.0), 70)); best = (1e9, 1.0, 0.0)
    for al in (0.0, 0.25, 0.5, 0.75, 1.0):
        Gn = G / np.maximum(nv, 1) ** al
        for g in grid:
            z = off + g * Gn
            n = float(np.mean(np.logaddexp(0, z) - y * z))
            if n < best[0]:
                best = (n, float(g), al)
    return best[1], best[2]


def sld(G, pi0, iters=300):
    """Saerens-Latinne-Decaestecker EM: prior pi such that mean posterior = pi, posterior logit = logit(pi) + G."""
    pi = pi0
    for _ in range(iters):
        new = float(np.mean(sigmoid(logit(pi) + G)))
        if abs(new - pi) < 1e-7:
            break
        pi = new
    return pi


# ---------------------------------------------------------------------------------------------------------------- thresholds

def choose_tau(P, y, w, ok, kind, min_true=5):
    """kind 'pres': lowest t such that the weighted share of present among P >= t is >= TARGET; 'abs': highest t for absent among P <= t."""
    P, y, w = P[ok], y[ok], w[ok]
    if len(P) == 0:
        return None
    o = np.argsort(-P if kind == 'pres' else P, kind='mergesort')
    P, y, w = P[o], y[o], w[o]
    tgt = (y == 1) if kind == 'pres' else (y == 0)
    cw = np.cumsum(w); ct = np.cumsum(w * tgt); n_true = np.cumsum(tgt)
    last = np.r_[P[1:] != P[:-1], True]                  # cut only between distinct values
    good = last & (ct / cw >= TARGET) & (n_true >= min_true)
    if not good.any():
        return None
    return float(P[np.flatnonzero(good)[-1]])


def calls_from(P, veff, young_n, tp, ta, organ):
    call = np.full(len(P), 'unresolved', dtype=object)
    if tp is not None:
        call[(P >= tp) & (veff >= 1.0)] = 'present'
    if ta is not None:
        a = (P <= ta) & (veff >= V_MIN)
        call[a] = 'absent'
        if organ == 'stipules':
            call[a & (young_n < V_MIN)] = 'absent_at_maturity'
    return call


# ---------------------------------------------------------------------------------------------------------------- references

def norm(s):
    return re.sub(r'[\s\-]+', '_', s.strip().lower())


def read_refs(refs):
    flora = {}                                           # organ -> {taxon: 0/1}
    with gzip.open(refs / 'absence.tsv.gz', 'rt') as f:
        for r in csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE):
            o = r['trait'][len('absent_'):]
            if r['value'] in ('present', 'absent'):
                flora.setdefault(o, {})[r['taxon']] = 1 if r['value'] == 'present' else 0
    ext = {}                                             # (set, organ) -> {taxon: 0/1}
    def add(name, path, gz, trait, organ, pos, neg):
        op = gzip.open if gz else open
        with op(path, 'rt') as f:
            for r in csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE):
                if r['trait'] == trait:
                    if r['value'] == pos:
                        ext.setdefault((name, organ), {})[r['taxon']] = 1
                    elif r['value'] == neg:
                        ext.setdefault((name, organ), {})[r['taxon']] = 0
    add('austraits-spines', refs / 'austraits.tsv.gz', True, 'spines', 'spines', 'present', 'absent')
    add('westafrica-spines', refs / 'west-africa.tsv', False, 'spines', 'spines', 'present', 'absent')
    add('westafrica-petiole', refs / 'west-africa.tsv', False, 'leaf_attachment', 'petiole', 'petiolate', 'sessile')
    return flora, ext


# ---------------------------------------------------------------------------------------------------------------- one organ

def run_organ(organ, a, meta, vis, vcols, vids, flora, ext, folds_g):
    runs = [Path(a.pilot) / r for r in a.runs]
    z0 = np.load(runs[0] / ('pred-absent_%s.npz' % organ))
    pid = z0['photo_ids'].astype(np.int64)
    fold_p = z0['fold_id'].astype(int)
    classes = [str(c) for c in z0['classes']]
    Q, Wt = [], []
    for r in runs:
        z = np.load(r / ('pred-absent_%s.npz' % organ))
        assert np.array_equal(z['photo_ids'].astype(np.int64), pid) and np.array_equal(z['fold_id'].astype(int), fold_p)
        pr = z['prob'].astype(np.float32)
        if pr.ndim == 1:
            q = pr
        elif 'present' in classes:
            q = pr[:, classes.index('present')]
        else:
            q = 1 - pr[:, classes.index('absent')]
        Q.append(q); Wt.append(z['chosen'].astype(np.float32))
    q_ph = np.mean(Q, 0); w_ph = np.mean(Wt, 0)
    # metadata and visibility rows
    mi = np.searchsorted(meta[0], pid); mi = np.minimum(mi, len(meta[0]) - 1)
    okm = meta[0][mi] == pid
    vi = np.searchsorted(vids[0], pid); vi = np.minimum(vi, len(vids[0]) - 1)
    okv = vids[0][vi] == pid
    keep = okm & okv
    log(organ, 'photographs', len(pid), 'with metadata and visibility', int(keep.sum()), 'classes', classes)
    pid, fold_p, q_ph, w_ph, mi, vi = pid[keep], fold_p[keep], q_ph[keep], w_ph[keep], mi[keep], vi[keep]
    taxon = meta[1][mi]; uuid = meta[2][mi]; observer = meta[3][mi]
    seas = season(meta[5][mi], month_of(meta[4][mi]))
    v_ph, y_ph = vis_scores(vis[vids[1][vi]], vcols, organ, seas)
    # species and observations
    sp_names, sinv = np.unique(taxon.astype(str), return_inverse=True); S = len(sp_names)
    fold_s = np.zeros(S, int); fold_s[sinv] = fold_p
    nophoto = np.array([u in ('', None) for u in uuid])
    uu = np.where(nophoto, np.array(['p%d' % i for i in pid], dtype=object), uuid).astype(str)
    _, oinv = np.unique(uu, return_inverse=True); O = int(oinv.max()) + 1
    vmax = np.zeros(O, np.float32); np.maximum.at(vmax, oinv, v_ph)
    ymax = np.zeros(O, np.float32); np.maximum.at(ymax, oinv, y_ph)
    wq = v_ph + 1e-3
    sw = np.bincount(oinv, weights=wq, minlength=O); q_o = np.bincount(oinv, weights=wq * q_ph, minlength=O) / sw
    q_naive_o = np.bincount(oinv, weights=q_ph, minlength=O) / np.bincount(oinv, minlength=O)
    ot = np.zeros(O, int); ot[oinv] = sinv
    obsr = np.zeros(O, object); obsr[oinv] = observer
    _, oi = np.unique(obsr.astype(str), return_inverse=True)
    _, sk, cnt = np.unique(ot * (int(oi.max()) + 1) + oi, return_inverse=True, return_counts=True)
    wobs = (1 / np.sqrt(cnt[sk])).astype(np.float32)
    n_obs = np.bincount(ot, minlength=S); ofold = fold_s[ot]
    # naive species mean of the photograph probabilities, weighted by the head's pooling weights (the lab6 species-pred)
    naive = np.bincount(sinv, weights=q_ph * w_ph, minlength=S) / np.maximum(np.bincount(sinv, weights=w_ph, minlength=S), 1e-9)
    # labels
    lab_d = flora.get(organ, {})
    lab = np.array([lab_d.get(t, -1) for t in sp_names]); L = lab >= 0
    olab = lab[ot]; ol = olab >= 0
    log(organ, 'species', S, 'observations', O, 'labelled', int(L.sum()), 'present', int((lab == 1).sum()), 'absent', int((lab == 0).sum()))
    edges = choose_edges(q_o[ol], vmax[ol], olab[ol], ot[ol])
    log(organ, 'tier edges', edges)
    osw = 1.0 / np.maximum(n_obs[ot], 1)                 # each species weight 1
    def Gsum(llr):
        return np.bincount(ot, weights=llr * wobs, minlength=S)
    def fit(mask):
        return Calib(edges).fit(q_o[mask & ol], vmax[mask & ol], olab[mask & ol].astype(float), osw[mask & ol])
    def prior(folds_in):                                  # species-level prevalence of the labelled species of these folds
        m = L & np.isin(fold_s, folds_in)
        return float(np.clip(lab[m].mean(), 0.01, 0.99))
    gammas, alphas, pris, LLR = [], [], [], np.zeros(O, np.float32)
    nvis = np.bincount(ot, weights=(vmax >= V0).astype(float), minlength=S)
    G_raw = np.zeros(S); off = np.zeros(S)
    for f in range(5):
        others = [g for g in range(5) if g != f]
        Gi, yi, oi_, ni = [], [], [], []
        for g in others:
            cal = fit(~np.isin(ofold, [f, g]))
            mg = ofold == g
            llr = np.zeros(O, np.float32); llr[mg] = cal.llr(q_o[mg], vmax[mg])
            Gg = Gsum(llr); sm = L & (fold_s == g) & (n_obs > 0)
            Gi.append(Gg[sm]); ni.append(nvis[sm]); yi.append(lab[sm]); oi_.append(np.full(int(sm.sum()), logit(prior([h for h in range(5) if h not in (f, g)]))))
        Gi, yi, oi_, ni = np.concatenate(Gi), np.concatenate(yi).astype(float), np.concatenate(oi_), np.concatenate(ni)
        vis_ok = Gi != 0
        gm, al = fit_gamma(Gi[vis_ok], ni[vis_ok], oi_[vis_ok], yi[vis_ok]) if vis_ok.sum() > 50 and 0 < yi[vis_ok].mean() < 1 else (1.0, 0.0)
        cal = fit(ofold != f)
        mf = ofold == f
        LLR[mf] = cal.llr(q_o[mf], vmax[mf])
        gammas.append(gm); alphas.append(al); pris.append(prior(others))
        log(organ, 'fold', f, 'gamma %.2f alpha %.2f' % (gm, al), 'prior %.3f' % pris[-1], 'tiers', {m: (len(t[0]), round(t[2], 3)) for m, t in cal.tiers.items()})
    gam_s = np.array(gammas)[fold_s]; pri_s = np.array(pris)[fold_s]
    al_s = np.array(alphas)[fold_s]
    G = gam_s * Gsum(LLR) / np.maximum(nvis, 1) ** al_s                                 # tempered log-likelihood ratio of the species
    veff = np.bincount(ot, weights=np.where(vmax >= V0, vmax, 0), minlength=S)
    young_n = np.bincount(ot, weights=(ymax >= 0.5).astype(float), minlength=S)
    # prevalence
    unl = ~L & (veff >= V_MIN)
    pi_lab = float(lab[L & (n_obs > 0)].mean()) if (L & (n_obs > 0)).any() else float('nan')
    pi_start = float(np.mean(pris))
    est = {}
    for nm, m in (('unlabelled_veff3', unl), ('unlabelled_veff1', ~L & (veff >= 1)), ('labelled_veff3', L & (veff >= V_MIN))):
        est[nm] = {'n': int(m.sum()), 'pi': sld(G[m], pi_start) if m.sum() > 20 else float('nan')}
    m = unl if unl.sum() >= 100 else (~L & (veff >= 1))
    gen = np.array([s.split(' ')[0] for s in sp_names]); ug, ginv = np.unique(gen[m], return_inverse=True)
    rng = np.random.default_rng(0); bs = []
    Gm = G[m]; idx_by_g = [np.flatnonzero(ginv == i) for i in range(len(ug))]
    for _ in range(100):
        pick = rng.integers(0, len(ug), len(ug))
        ii = np.concatenate([idx_by_g[i] for i in pick]) if len(ug) else np.array([], int)
        bs.append(sld(Gm[ii], pi_start))
    est['used'] = {'n': int(m.sum()), 'pi': sld(Gm, pi_start), 'ci': [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]}
    pi_cal = est['used']['pi']
    lv = L & (veff >= V_MIN)                              # self-consistency: the EM on the labelled species must give back their own prevalence
    est['labelled_veff3']['true'] = float(lab[lv].mean()) if lv.any() else float('nan')
    est['identified'] = bool(0.02 <= pi_cal <= 0.98 and est['used']['ci'][1] - est['used']['ci'][0] < 0.3 and np.isfinite(pi_lab)
                             and lv.any() and abs(est['labelled_veff3']['pi'] - est['labelled_veff3']['true']) < 0.1)
    if not est['identified']:                             # EM collapsed to a boundary: the scores carry too little information about the prevalence
        pi_cal = pi_lab
    est['pi_cal'] = pi_cal
    log(organ, 'prevalence', json.dumps(est), 'labels', pi_lab)
    P_cal = sigmoid(logit(pi_cal) + G)                    # prevalence-corrected
    P_fl = sigmoid(logit(pri_s) + G)                      # prior of the flora labels
    # thresholds: held-out labelled species, reweighted to the estimated prevalence
    ev = L & (n_obs > 0)
    wlab = np.where(lab == 1, pi_cal / pi_lab, (1 - pi_cal) / (1 - pi_lab)) if 0 < pi_lab < 1 else np.ones(S)
    tp = choose_tau(P_cal, lab, wlab, ev & (veff >= 1), 'pres')
    ta = choose_tau(P_cal, lab, wlab, ev & (veff >= V_MIN), 'abs')
    # cross-fitted calls: thresholds from the other folds, applied to the test fold
    cf = np.full(S, 'unresolved', dtype=object)
    for f in range(5):
        o_ = fold_s != f
        tpf = choose_tau(P_cal, lab, wlab, ev & (veff >= 1) & o_, 'pres'); taf = choose_tau(P_cal, lab, wlab, ev & (veff >= V_MIN) & o_, 'abs')
        mf = fold_s == f
        cf[mf] = calls_from(P_cal[mf], veff[mf], young_n[mf], tpf, taf, organ)
    call = calls_from(P_cal, veff, young_n, tp, ta, organ)
    log(organ, 'tau_pres', tp, 'tau_abs', ta)

    # ---- evaluation on the flora labels
    R = {'organ': organ, 'edges': edges, 'gammas': gammas, 'alphas': alphas, 'priors': pris, 'prevalence': est, 'pi_labels': pi_lab, 'tau_pres': tp, 'tau_abs': ta,
         'S': S, 'O': O, 'n_labelled': int(ev.sum())}
    def metrics(m, score_auc, p_cal, p_naive_):
        y = lab[m]
        e1, b1 = ece_brier(p_cal[m], y); e0, b0 = ece_brier(p_naive_[m], y)
        return {'n': int(m.sum()), 'n_absent': int((y == 0).sum()), 'auc': rank_auc(score_auc[m], y), 'auc_naive': rank_auc(p_naive_[m], y),
                'ece': e1, 'brier': b1, 'ece_naive': e0, 'brier_naive': b0}
    R['flora'] = metrics(ev, G + 0 * G, P_fl, naive)
    R['flora_veff3'] = metrics(ev & (veff >= V_MIN), G, P_fl, naive)
    # genus-cluster bootstrap of the AUCs on the labelled species
    gi = np.flatnonzero(ev); gnm, gv = np.unique(gen[gi], return_inverse=True); byg = [gi[gv == i] for i in range(len(gnm))]
    d_auc, a_c, a_n = [], [], []
    for _ in range(100):
        ii = np.concatenate([byg[i] for i in rng.integers(0, len(gnm), len(gnm))])
        c_, n_ = rank_auc(G[ii], lab[ii]), rank_auc(naive[ii], lab[ii])
        a_c.append(c_); a_n.append(n_); d_auc.append(c_ - n_)
    R['auc_ci'] = [float(np.nanpercentile(a_c, 2.5)), float(np.nanpercentile(a_c, 97.5))]
    R['auc_naive_ci'] = [float(np.nanpercentile(a_n, 2.5)), float(np.nanpercentile(a_n, 97.5))]
    R['auc_diff_ci'] = [float(np.nanpercentile(d_auc, 2.5)), float(np.nanpercentile(d_auc, 97.5))]
    # precision against coverage (weighted to the estimated prevalence and unweighted)
    cov = {}
    for nm, sc in (('calibrated', P_cal), ('naive', naive)):
        row = {}
        for kind in ('abs', 'pres'):
            o = np.argsort(sc[ev] if kind == 'abs' else -sc[ev], kind='mergesort')
            yy, ww = lab[ev][o], wlab[ev][o]; tgt = (yy == 0) if kind == 'abs' else (yy == 1)
            out = []
            for c in (0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 0.9, 1.0):
                n = max(1, int(round(c * len(yy))))
                out.append([c, float(tgt[:n].mean()), float((ww[:n] * tgt[:n]).sum() / ww[:n].sum())])
            row[kind] = out
        cov[nm] = row
    R['coverage'] = cov
    # three-way calls, cross-fitted, on the labelled species
    cc = {}
    for nm, cl in (('crossfit', cf), ('final', call)):
        d = {}
        for k in ('present', 'absent', 'absent_at_maturity', 'unresolved'):
            m = ev & (cl == k); d[k] = {'n': int(m.sum()), 'present_labelled': int((lab[m] == 1).sum()), 'absent_labelled': int((lab[m] == 0).sum())}
        pres = ev & (cl == 'present'); ab = ev & np.isin(cl, ('absent', 'absent_at_maturity'))
        d['precision_present_w'] = float((wlab[pres] * (lab[pres] == 1)).sum() / wlab[pres].sum()) if pres.any() else float('nan')
        d['precision_absent_w'] = float((wlab[ab] * (lab[ab] == 0)).sum() / wlab[ab].sum()) if ab.any() else float('nan')
        d['precision_present'] = float((lab[pres] == 1).mean()) if pres.any() else float('nan')
        d['precision_absent'] = float((lab[ab] == 0).mean()) if ab.any() else float('nan')
        cc[nm] = d
    R['calls_labelled'] = cc
    # ---- external sets
    R['external'] = {}
    name_ix = {s: i for i, s in enumerate(sp_names)}
    for (sname, org), d in ext.items():
        if org != organ:
            continue
        ii = np.array([name_ix[t] for t in d if t in name_ix and n_obs[name_ix[t]] > 0], int)
        if len(ii) == 0:
            continue
        y = np.array([d[sp_names[i]] for i in ii]); R['external'][sname] = {}
        for tag, mm in (('all', np.ones(len(ii), bool)), ('veff3', veff[ii] >= V_MIN)):
            if mm.sum() == 0:
                continue
            j, yy = ii[mm], y[mm]
            e1, b1 = ece_brier(P_cal[j], yy); e0, b0 = ece_brier(naive[j], yy)
            ef, bf = ece_brier(P_fl[j], yy)
            r = {'n': int(len(j)), 'n_absent': int((yy == 0).sum()), 'prevalence': float(yy.mean()), 'auc': rank_auc(G[j], yy), 'auc_naive': rank_auc(naive[j], yy),
                 'ece': e1, 'brier': b1, 'ece_flora_prior': ef, 'brier_flora_prior': bf, 'ece_naive': e0, 'brier_naive': b0}
            for nm, sc in (('calls', call),):
                cl = sc[j]
                pres = cl == 'present'; ab = np.isin(cl, ('absent', 'absent_at_maturity'))
                r['n_present_calls'] = int(pres.sum()); r['n_absent_calls'] = int(ab.sum())
                r['precision_present'] = float((yy[pres] == 1).mean()) if pres.any() else float('nan')
                r['precision_absent'] = float((yy[ab] == 0).mean()) if ab.any() else float('nan')
            R['external'][sname][tag] = r
    rows = [(sp_names[i], organ, P_cal[i], call[i], veff[i], int(n_obs[i]), P_fl[i], naive[i], int(nvis[i]), int(lab[i])) for i in range(S)]
    n_calls = {k: int((call == k).sum()) for k in ('present', 'absent', 'absent_at_maturity', 'unresolved')}
    R['calls_all'] = n_calls
    R['calls_all_veff'] = {'veff>=3': int((veff >= V_MIN).sum()), 'veff>=1': int((veff >= 1).sum()), 'veff=0': int((veff == 0).sum())}
    return R, rows


# ---------------------------------------------------------------------------------------------------------------- report

def report(res, args):
    L = ['# Calibrated presence and absence of organs from photographs', '',
         'Built by `flopo2/traitvision/absence.py` (Phase 2 of `docs/flopo-trait-vision-plan-2026-12.md`). Runs: %s. Everything below is out of fold '
         '(the heads and the calibrations of a species never saw its genus fold).' % ', '.join(args.runs), '',
         '## Method as fitted', '',
         '| organ | tier edges | gamma, alpha per fold | prior of the labels (species) | SLD prevalence (95% CI over genera; n unlabelled species used) | prevalence used as prior | tau_pres | tau_abs |', '|---|---|---|---|---|---|---|---|']
    for R in res:
        u = R['prevalence']['used']
        L.append('| %s | %s | %s | %s | %s [%s, %s] (n=%d) | %s%s | %s | %s |' % (R['organ'], '/'.join(map(str, R['edges'])), ', '.join('%.2f/%.2f' % (g, al) for g, al in zip(R['gammas'], R['alphas'])),
                 fmt(R['pi_labels']), fmt(u['pi']), fmt(u['ci'][0]), fmt(u['ci'][1]), u['n'], fmt(R['prevalence']['pi_cal']), '' if R['prevalence']['identified'] else ' (EM not identified: label prior)', fmt(R['tau_pres']), fmt(R['tau_abs'])))
    L += ['', 'Prevalence estimates by population:', '', '| organ | labels | SLD unlabelled, V_eff>=3 | SLD unlabelled, V_eff>=1 | SLD on the labelled species, V_eff>=3 (self-check; their true prevalence in brackets) |', '|---|---|---|---|---|']
    for R in res:
        p = R['prevalence']
        L.append('| %s | %s | %s (n=%d) | %s (n=%d) | %s (n=%d) |' % (R['organ'], fmt(R['pi_labels']), fmt(p['unlabelled_veff3']['pi']), p['unlabelled_veff3']['n'],
                 fmt(p['unlabelled_veff1']['pi']), p['unlabelled_veff1']['n'], fmt(p['labelled_veff3']['pi']) + ' [%s]' % fmt(p['labelled_veff3']['true']), p['labelled_veff3']['n']))
    L += ['', '## Flora labels (explicit presence vs explicit absence), species level', '',
          'Calibrated: P with the prior of the labels (the base rate of this set); AUC is of the summed log-likelihood ratio. Naive: species mean of the '
          'photograph probabilities (lab6 species-pred). AUC intervals: genus bootstrap, 100 resamples.', '',
          '| organ | species (absent) | AUC calibrated | AUC naive | AUC diff | ECE cal / naive | Brier cal / naive | V_eff>=3: n (absent), AUC cal / naive, Brier cal / naive |', '|---|---|---|---|---|---|---|---|']
    for R in res:
        f, g = R['flora'], R['flora_veff3']
        L.append('| %s | %d (%d) | %s [%s, %s] | %s [%s, %s] | [%s, %s] | %s / %s | %s / %s | %d (%d), %s / %s, %s / %s |' % (
            R['organ'], f['n'], f['n_absent'], fmt(f['auc']), fmt(R['auc_ci'][0]), fmt(R['auc_ci'][1]), fmt(f['auc_naive']), fmt(R['auc_naive_ci'][0]), fmt(R['auc_naive_ci'][1]),
            fmt(R['auc_diff_ci'][0]), fmt(R['auc_diff_ci'][1]), fmt(f['ece']), fmt(f['ece_naive']), fmt(f['brier']), fmt(f['brier_naive']),
            g['n'], g['n_absent'], fmt(g['auc']), fmt(g['auc_naive']), fmt(g['brier']), fmt(g['brier_naive'])))
    L += ['', '### Precision against coverage (flora labels, reweighted to the estimated prevalence; unweighted in brackets)', '',
          'Absence precision: of the c% species with the lowest score, the share truly absent. Presence precision: of the c% with the highest score, the share truly present.', '']
    for kind, title in (('abs', 'absence precision'), ('pres', 'presence precision')):
        L += ['**%s**' % title, '', '| organ | score | 5% | 10% | 20% | 30% | 50% | 70% | 90% | 100% |', '|---|---|---|---|---|---|---|---|---|---|']
        for R in res:
            for nm in ('calibrated', 'naive'):
                L.append('| %s | %s | %s |' % (R['organ'], nm, ' | '.join('%s (%s)' % (fmt(w, 2), fmt(u, 2)) for _, u, w in R['coverage'][nm][kind])))
        L.append('')
    L += ['## Three-way calls on the flora-labelled species', '',
          'Thresholds for 90% precision (reweighted to the estimated prevalence). Cross-fitted: thresholds chosen on the other four folds. Absence calls need '
          'V_eff >= 3 (stipules: reported as absent at maturity).', '',
          '| organ | thresholds | present calls (truly present / absent) | absent calls (truly absent / present) | unresolved | precision present, weighted (cross-fitted) | precision absent, weighted (cross-fitted) | unweighted present / absent |', '|---|---|---|---|---|---|---|---|']
    for R in res:
        c = R['calls_labelled']['crossfit']
        ab = {k: c['absent'][k] + c['absent_at_maturity'][k] for k in ('n', 'present_labelled', 'absent_labelled')}
        L.append('| %s | %s / %s | %d (%d / %d) | %d (%d / %d) | %d | %s | %s | %s / %s |' % (R['organ'], fmt(R['tau_pres']), fmt(R['tau_abs']),
                 c['present']['n'], c['present']['present_labelled'], c['present']['absent_labelled'], ab['n'], ab['absent_labelled'], ab['present_labelled'],
                 c['unresolved']['n'], fmt(c['precision_present_w'], 2), fmt(c['precision_absent_w'], 2), fmt(c['precision_present'], 2), fmt(c['precision_absent'], 2)))
    L += ['', '## Independent checks (AusTraits spines, West Africa spines and petiole)', '',
          'P(present) with the estimated prevalence of the organ as prior; the same with the prior of the flora labels ("flora prior"). Calls with the final thresholds.', '',
          '| set | organ | subset | species (absent) | AUC cal / naive | ECE cal / flora prior / naive | Brier cal / flora prior / naive | present calls, precision | absent calls, precision |', '|---|---|---|---|---|---|---|---|---|']
    for R in res:
        for sn, d in R['external'].items():
            for tag, r in d.items():
                L.append('| %s | %s | %s | %d (%d) | %s / %s | %s / %s / %s | %s / %s / %s | %d, %s | %d, %s |' % (sn, R['organ'], tag, r['n'], r['n_absent'], fmt(r['auc']), fmt(r['auc_naive']),
                         fmt(r['ece']), fmt(r['ece_flora_prior']), fmt(r['ece_naive']), fmt(r['brier']), fmt(r['brier_flora_prior']), fmt(r['brier_naive']),
                         r['n_present_calls'], fmt(r['precision_present'], 2), r['n_absent_calls'], fmt(r['precision_absent'], 2)))
    L += ['', '## Calls for all photographed species (`absence-calls.tsv.gz`)', '',
          '| organ | species | present | absent | absent at maturity | unresolved | V_eff>=3 | V_eff>=1 | V_eff=0 |', '|---|---|---|---|---|---|---|---|---|']
    for R in res:
        c, v = R['calls_all'], R['calls_all_veff']
        L.append('| %s | %d | %d | %d | %d | %d | %d | %d | %d |' % (R['organ'], R['S'], c['present'], c['absent'], c['absent_at_maturity'], c['unresolved'], v['veff>=3'], v['veff>=1'], v['veff=0']))
    L += ['', 'Columns of the table: taxon, organ, p_present (prevalence-corrected), call, v_eff (sum of the observation visibilities above 0.25), n_obs, '
          'p_flora_prior (prior of the flora labels), p_naive (species mean of the photograph probabilities), n_visible_obs (observations with visibility >= 0.25), '
          'flora_label (1 present, 0 absent, -1 none).', '']
    return '\n'.join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pilot'); ap.add_argument('out')
    ap.add_argument('--runs', nargs='+', default=['bench-v1/runs/lab6-s0', 'bench-v1/runs/lab6-s1', 'bench-v1/runs/lab6-s2'])
    ap.add_argument('--organs', nargs='+', default=ORGANS)
    ap.add_argument('--refs', default=None)
    a = ap.parse_args()
    D = Path(a.pilot); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    refs = Path(a.refs) if a.refs else D / 'src-absence' / 'refs'
    meta = read_meta(D / 'inat-photos-v3-all.tsv'); log('meta', len(meta[0]))
    vcols = json.load(open(D / 'organ-vis-v1.cols.json'))['columns']
    vis = np.load(D / 'organ-vis-v1.npy', mmap_mode='r'); vid = np.load(D / 'organ-vis-v1.ids.npy')
    vo = np.argsort(vid); vids = (vid[vo], vo)
    vis = np.asarray(vis)
    flora, ext = read_refs(refs)
    log('flora labels', {o: len(d) for o, d in flora.items()}, 'external', {k: len(v) for k, v in ext.items()})
    res, allrows = [], []
    for organ in a.organs:
        R, rows = run_organ(organ, a, meta, vis, vcols, vids, flora, ext, None)
        res.append(R); allrows += rows
        json.dump(res, open(out / 'absence-results.json', 'w'), indent=1, default=float)
    with gzip.open(out / 'absence-calls.tsv.gz', 'wt') as f:
        f.write('taxon\torgan\tp_present\tcall\tv_eff\tn_obs\tp_flora_prior\tp_naive\tn_visible_obs\tflora_label\n')
        for t, o, p, c, v, n, pf, pn, nv, lb in allrows:
            f.write('%s\t%s\t%.4f\t%s\t%.2f\t%d\t%.4f\t%.4f\t%d\t%d\n' % (t, o, p, c, v, n, pf, pn, nv, lb))
    (out / 'absence-report.md').write_text(report(res, a))
    log('done')


if __name__ == '__main__':
    main()
