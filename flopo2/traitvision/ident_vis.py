"""Identification with weights that depend on what the observation shows, and sizes scored jointly (``baseline_v2.py --ident vis``; step 3 of
docs/flopo-trait-vision-plan-2026-12.md, "Rank 3" of paper/trait-vision/reviews/2026-12-07-agy-model-improvements.md).

* obs_visibility: per observation v_o = (max over its photographs of flower, fruit, leaf and bark visibility, log(1 + number of photographs)).
* joint_stats: per test fold, the residual covariance of the observation-level size predictions against the flora values of the observations of the
  other folds (second moments, pairwise complete, Ledoit-Wolf shrunk to the diagonal), the covariance of the candidates' values, and per candidate
  the precision matrices of the sizes it has (submatrices; a size the flora does not give is left out).
* learn_identification_vis: as ``learn_identification`` (fitted on the other folds' observations, cross-entropy of the true species among the candidates,
  value table per trait), with the weight of a trait or size w_t(v_o) = softplus(a_t + b_t . v_o) and, optionally, the sizes as one Gaussian likelihood
  ratio: log N(pred; c_J, S_JJ) - log N(pred; mu, S_JJ + S_pop,JJ) over the sizes J of the candidate (S the residual covariance, mu and S_pop the
  mean and covariance of the candidates' values), each size scaled by sqrt(w_k(v_o)) before the quadratic form. Every mode is fitted with the same
  optimiser, so the first mode is the control for the others.
"""
import collections
import math

import numpy as np
import torch


def obs_visibility(ut, cols, oinv, n_obs):
    """(n_obs, 5) tensor: max of the four organ scores over the photographs of each observation (ut (N, U), oinv (N,) observation of each photograph), log1p(photographs)."""
    import vis_pool as V
    sc = V.organ_scores(ut, cols)
    oi = torch.from_numpy(np.asarray(oinv)).to(sc.device)
    mx = torch.zeros(n_obs, 4, device=sc.device).scatter_reduce(0, oi[:, None].expand(-1, 4), sc, 'amax', include_self=False)
    n = torch.zeros(n_obs, device=sc.device).index_add_(0, oi, torch.ones(len(oi), device=sc.device))
    return torch.cat([mx, torch.log1p(n)[:, None]], 1)


def lw_cov(x):
    """Second-moment matrix of x (n, K) with NaN as missing (pairwise complete), shrunk to its diagonal by the Ledoit-Wolf intensity
    (sum of the sampling variances of the off-diagonal entries over their sum of squares); eigenvalues clipped to stay positive. Returns (matrix, intensity)."""
    m = ~np.isnan(x)
    x0 = np.where(m, x, 0.0)
    mf = m.astype(np.float64)
    cnt = np.maximum(mf.T @ mf, 1)
    S = (x0.T @ x0) / cnt
    pi = ((x0 ** 2).T @ (x0 ** 2) - cnt * S ** 2) / cnt ** 2
    off = ~np.eye(S.shape[0], dtype=bool)
    d = float(np.clip(pi[off].sum() / max((S[off] ** 2).sum(), 1e-12), 0, 1))
    R = (1 - d) * S + d * np.diag(np.diag(S))
    w, v = np.linalg.eigh(R)
    return (v * np.maximum(w, 1e-3 * np.diag(S).mean())) @ v.T, d


def joint_stats(osize, oy, ofold, fold, pred, cy, DEV):
    """Per test fold: pred (n, K) size predictions of the test observations, cy (cands, K) flora values of the candidates (NaN: not given);
    osize, oy (all observations, K) predictions and flora values of their species, ofold their fold. Returns tensors for the shrunk and the diagonal covariance."""
    K = cy.shape[1]
    tr = ofold != fold
    e = osize[tr] - oy[tr]
    have = (~np.isnan(cy)).sum(0) >= 2                            # sizes scored at all (as the independent scoring)
    cy = np.where(have[None], cy, np.nan)
    Sres, d_res = lw_cov(e)
    mu = np.nanmean(np.where(have[None], cy, np.nan), 0)
    mu = np.where(np.isnan(mu), 0.0, mu)
    cc = cy - mu
    Spop, d_pop = lw_cov(cc)
    out = {'pred': torch.from_numpy(pred.astype(np.float32)).to(DEV), 'mu': torch.from_numpy(mu.astype(np.float32)).to(DEV),
           'c': torch.from_numpy(np.nan_to_num(cy).astype(np.float32)).to(DEV), 'mask': torch.from_numpy((~np.isnan(cy)).astype(np.float32)).to(DEV),
           'shrinkage': (d_res, d_pop)}
    pat = collections.defaultdict(list)
    for c in range(len(cy)):
        pat[tuple(np.flatnonzero(~np.isnan(cy[c])))].append(c)
    for kind in ('full', 'diag'):
        R = Sres if kind == 'full' else np.diag(np.diag(Sres))
        Pp = Spop if kind == 'full' else np.diag(np.diag(Spop))
        P = np.zeros((len(cy), K, K), np.float32)
        P0 = np.zeros((len(cy), K, K), np.float32)
        ld = np.zeros(len(cy), np.float32)
        lda = np.zeros(len(cy), np.float32)
        for J, cs in pat.items():
            if not J:
                continue
            J = list(J)
            a = R[np.ix_(J, J)]
            b = a + Pp[np.ix_(J, J)]
            ix = np.ix_(cs, J, J)
            P[ix] = np.linalg.inv(a)
            P0[ix] = np.linalg.inv(b)
            ld[cs] = np.linalg.slogdet(a)[1] - np.linalg.slogdet(b)[1]
            lda[cs] = np.linalg.slogdet(a)[1]
        out[kind] = {'P': torch.from_numpy(P).to(DEV), 'P0': torch.from_numpy(P0).to(DEV), 'ld': torch.from_numpy(ld).to(DEV), 'lda': torch.from_numpy(lda).to(DEV)}
    return out


def joint_score(J, kind, om):
    """(n, cands) log likelihood ratio of the sizes; om (n, K) weights (None: 1)."""
    d = (J['pred'][:, None, :] - J['c'][None]) * J['mask'][None]
    d0 = (J['pred'] - J['mu'])[:, None, :] * J['mask'][None]
    if om is not None:
        sq = torch.sqrt(om)[:, None, :]
        d, d0 = d * sq, d0 * sq
    G = J[kind]
    q = (torch.einsum('ock,ckj->ocj', d, G['P']) * d).sum(-1)
    q0 = (torch.einsum('ock,ckj->ocj', d0, G['P0']) * d0).sum(-1)
    return -0.5 * (q - q0) - 0.5 * G['ld'][None]


def joint_corr(J, om):
    """(n, cands) what the correlation of the size errors adds to the independent scoring: log N(d; 0, S_JJ) - log N(d; 0, diag S_JJ) over the candidate's sizes J.
    Zero in expectation for the true candidate under the model; om (n, K) scales each size as in ``joint_score``."""
    d = (J['pred'][:, None, :] - J['c'][None]) * J['mask'][None]
    if om is not None:
        d = d * torch.sqrt(om)[:, None, :]
    qf = (torch.einsum('ock,ckj->ocj', d, J['full']['P']) * d).sum(-1)
    qd = (torch.einsum('ock,ckj->ocj', d, J['diag']['P']) * d).sum(-1)
    return 0.5 * (qd - qf) - 0.5 * (J['full']['lda'] - J['diag']['lda'])[None]


MODES = (('static weights + value table', False, None),
         ('visibility weights + value table', True, None),
         ('static weights + value table + joint sizes (shrunk covariance)', False, 'full'),
         ('visibility weights + value table + joint sizes (diagonal covariance)', True, 'diag'),
         ('visibility weights + value table + joint sizes (shrunk covariance)', True, 'full'))
# --ident vis-corr: the independent scoring of the sizes plus the correction for their correlated errors
MODES_CORR = (('visibility weights + value table + correlation correction of the sizes (shrunk covariance)', True, 'corr'),
              ('static weights + value table + correlation correction of the sizes (shrunk covariance)', False, 'corr'))


def learn_identification_vis(store, cat, labels_, sizes, steps=300, l2=1e-3, lr=0.03, modes='vis', eval_store=None):
    """Needs store[fold]['V'] (n, 5) and ['J'] (joint_stats). Returns {mode | scope: top1/5/10} and the mean fitted gates."""
    F = torch.nn.functional
    DEV = next(iter(store[0]['P'].values())).device
    prior = {}
    for trait, (classes, _, _) in cat.items():
        v = np.full(len(classes), 1e-3)
        for s in labels_[trait].values():
            ok = [classes.index(c) for c in s if c in classes]
            for i in ok:
                v[i] += 1 / len(ok)
        prior[trait] = torch.from_numpy((v / v.sum()).astype(np.float32)).to(DEV)
    allv = torch.cat([st['V'] for st in store.values()])
    vm, vs = allv.mean(0), allv.std(0).clamp(min=1e-6)
    for st in list(store.values()) + list((eval_store or {}).values()):
        st['Vz'] = (st['V'] - vm) / vs
    a0 = math.log(math.expm1(1.0))
    nv = allv.shape[1]
    scols = list(sizes)
    xk = list(store[0]['X'])
    out = {}
    mode_list = MODES_CORR if modes == 'vis-corr' else MODES
    if eval_store:                                              # a long candidate list (scored only): the joint size modes are left out
        mode_list = [m_ for m_ in mode_list if m_[2] is None]
    for mode, vis, joint in mode_list:
        tot = collections.Counter()
        gate_b = collections.defaultdict(lambda: np.zeros(nv))
        gate_a = collections.defaultdict(float)
        for fold in store:
            th = {'a': {k: torch.full((), a0, device=DEV, requires_grad=True) for k in list(cat) + scols + xk},
                  's': {k: torch.zeros((), device=DEV, requires_grad=True) for k in scols},
                  'A': {t: torch.log(torch.diag(1 / prior[t]) + 1e-3).requires_grad_(True) for t in cat}}
            if vis:
                th['b'] = {k: torch.zeros(nv, device=DEV, requires_grad=True) for k in list(cat) + scols}

            def gate(k, st):
                g = F.softplus(th['a'][k] + (st['Vz'] @ th['b'][k] if vis and k in th.get('b', {}) else 0))
                return g.reshape(-1, 1) if g.dim() else g

            def score(st):
                s = 0
                for t in cat:
                    A = torch.exp(th['A'][t])
                    R = torch.where(st['D'][t][:, None], st['M'][t] @ A, torch.ones_like(st['M'][t]))
                    s = s + gate(t, st) * torch.log(st['P'][t] @ R.T + 1e-6)
                if joint in ('full', 'diag'):
                    om = torch.stack([gate(k, st).expand(len(st['Vz']), 1)[:, 0] for k in scols], 1)
                    s = s + joint_score(st['J'], joint, om)
                else:
                    for k, (pred, sigma, ll) in st['S'].items():
                        s = s + gate(k, st) * ll(pred, sigma * torch.exp(th['s'][k]))
                    if joint == 'corr':
                        om = torch.stack([gate(k, st).expand(len(st['Vz']), 1)[:, 0] for k in scols], 1)
                        s = s + joint_corr(st['J'], om)
                for k, m in st['X'].items():
                    s = s + gate(k, st) * m
                return s
            params = [v for d in th.values() for v in d.values()]
            opt = torch.optim.Adam(params, lr=lr)
            for _ in range(steps):
                opt.zero_grad()
                for g, st in store.items():
                    if g != fold:
                        loss = F.cross_entropy(score(st), st['true']) / (len(store) - 1)
                        if vis:
                            loss = loss + l2 * sum((b ** 2).sum() for b in th['b'].values()) / (len(store) - 1)
                        loss.backward()                              # one fold's graph at a time
                opt.step()
            with torch.no_grad():
                st = (eval_store or store)[fold]
                s = score(st)
                sv = s[torch.arange(len(s)), st['true']][:, None]
                for scope, mask in (('all', torch.ones_like(s, dtype=torch.bool)), ('family', st['fam'][None, :] == st['fam'][st['true']][:, None])):
                    rk = 1 + ((s > sv) & mask).sum(1) + 0.5 * (((s == sv) & mask).sum(1) - 1)
                    for kk in (1, 5, 10):
                        tot[scope, kk] += float((rk <= kk).sum())
                tot['obs'] += len(s)
                for k in th['a']:
                    gate_a[k] += float(F.softplus(th['a'][k])) / len(store)
                for k, b in th.get('b', {}).items():
                    gate_b[k] += b.detach().cpu().numpy() / len(store)
        for scope in ('all', 'family'):
            r = {f'top{k}': tot[scope, k] / tot['obs'] for k in (1, 5, 10)}
            out[f'categorical + all sizes + counts | {mode} | {scope}'] = r
            print(f"RESULT learned-vis {mode:75s} {scope:7s} first {r['top1']:.3f}  in first 5 {r['top5']:.3f}  in first 10 {r['top10']:.3f}", flush=True)
        if vis:
            out[f'gates | {mode}'] = {'static weight softplus(a) (at mean visibility)': dict(gate_a), 'b on (flower, fruit, leaf, bark, log photos), standardised': {k: v.tolist() for k, v in gate_b.items()}}
            print('RESULT gates', mode, ' '.join(f'{k}:' + ','.join(f'{x:+.2f}' for x in v) for k, v in sorted(gate_b.items())), flush=True)
    return out
