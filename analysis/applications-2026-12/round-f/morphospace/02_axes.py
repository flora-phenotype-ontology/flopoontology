"""H1: axes of categorical morphology. -> out/axes_*.tsv"""
from lib import *
import sys
rng = np.random.default_rng(1)
meta, lab = load(); meta = meta.set_index('taxon')
SIZES = ['height', 'leaf_area', 'seed_length', 'fruit_length', 'petal_length']
def indicators(lab, traits, minn=300):
    l = lab[lab.trait.isin(traits)]
    sp = pd.Index(l.taxon.unique()); si = pd.Series(np.arange(len(sp)), sp)
    cols = []; names = []; tr_of = []
    for t in traits:
        lt = l[l.trait == t]; rows = si[lt.taxon].values
        ex = lt.allowed.str.split('|').explode()
        states = ex.value_counts(); states = states[states >= minn].index.tolist()
        for s in states:
            v = np.full(len(sp), np.nan, dtype=np.float32); v[rows] = 0
            v[si[lt.taxon[lt.allowed.str.split('|').apply(lambda a: s in a)]].values] = 1
            cols.append(v); names.append(t + ':' + s); tr_of.append(t)
    return sp, np.array(cols).T, names, np.array(tr_of)
def pcorr(X):
    return pd.DataFrame(X).corr(min_periods=200).fillna(0).values
def eig(C):
    w, v = np.linalg.eigh(C); o = np.argsort(-w); return w[o], v[:, o]
def cross_only(C, tr_of):
    """zero the within-trait blocks (keep the diagonal): only associations between traits remain"""
    C = C.copy(); same = tr_of[:, None] == tr_of[None, :]; C[same] = 0; np.fill_diagonal(C, 1); return C
def permute(X, tr_of):
    Xp = X.copy()
    for t in np.unique(tr_of):
        j = np.where(tr_of == t)[0]; obs = np.where(~np.isnan(X[:, j[0]]))[0]; Xp[np.ix_(obs, j)] = X[np.ix_(rng.permutation(obs), j)]
    return Xp
def scores(X, V, k):
    Z = (X - np.nanmean(X, 0)) / np.nanstd(X, 0); Z = np.nan_to_num(Z); return Z @ V[:, :k]
def congr(A, B):  # Tucker congruence of matched axes after orthogonal Procrustes rotation of B to A
    u, s, vt = np.linalg.svd(B.T @ A); Rr = u @ vt; Br = B @ Rr
    return np.abs((A * Br).sum(0)) / np.sqrt((A ** 2).sum(0) * (Br ** 2).sum(0)), np.abs((A * B).sum(0)) / np.sqrt((A ** 2).sum(0) * (B ** 2).sum(0))
def run(tag, lab, traits, center_family=False):
    sp, X, names, tr_of = indicators(lab, traits)
    fam = meta.family.reindex(sp).values; gen = meta.genus.reindex(sp).values
    if center_family:   # remove family means: axes within families
        df = pd.DataFrame(X); X = (df - df.groupby(fam).transform('mean')).values.astype(np.float32)
    C = cross_only(pcorr(X), tr_of); w, V = eig(C)
    nulls = np.array([eig(cross_only(pcorr(permute(X, tr_of)), tr_of))[0] for _ in range(20)])
    thr = np.percentile(nulls, 95, axis=0); k = int(np.argmax(w <= thr)) if (w <= thr).any() else len(w)
    pr = w.clip(0).sum() ** 2 / (w.clip(0) ** 2).sum(); prn = np.mean([n.clip(0).sum() ** 2 / (n.clip(0) ** 2).sum() for n in nulls])
    kk = min(max(k, 2), 8)
    # split-half of families, 20 random splits
    uf = pd.unique(fam); cg = []; cgraw = []
    for _ in range(20):
        a = np.isin(fam, rng.choice(uf, len(uf) // 2, replace=False))
        Va = eig(cross_only(pcorr(X[a]), tr_of))[1][:, :kk]; Vb = eig(cross_only(pcorr(X[~a]), tr_of))[1][:, :kk]
        c1, c2 = congr(Va, Vb); cg.append(c1); cgraw.append(c2)
    cg = np.median(cg, 0); cgraw = np.median(cgraw, 0)
    S = scores(X, V, kk); nobs = pd.Series(tr_of).groupby(tr_of).first().size
    ntr = (~np.isnan(X[:, [np.where(tr_of == t)[0][0] for t in np.unique(tr_of)]])).sum(1)
    good = ntr >= 8
    m = meta.reindex(sp)
    rows = []
    for a in range(kk):
        r = dict(set=tag, axis=a + 1, eigenvalue=w[a], null95=thr[a], share=w[a] / w.clip(0).sum(), above_null=bool(w[a] > thr[a]), split_congruence_rotated=cg[a], split_congruence_raw=cgraw[a])
        s = S[:, a]
        # share between families (species with >=8 traits)
        d = pd.DataFrame({'s': s[good], 'f': fam[good]}); gm = d.groupby('f').s.transform('mean'); r['between_family_share'] = float(((gm - d.s.mean()) ** 2).sum() / ((d.s - d.s.mean()) ** 2).sum())
        for z in SIZES:
            ok = good & m[z].notna().values; r['r_' + z] = float(np.corrcoef(s[ok], m[z].values[ok])[0, 1]); r['n_' + z] = int(ok.sum())
        ok = good & m[['height', 'leaf_area', 'seed_length']].notna().all(1).values
        A = np.c_[np.ones(ok.sum()), m[['height', 'leaf_area', 'seed_length']].values[ok]]; b = np.linalg.lstsq(A, s[ok], rcond=None)[0]
        r['R2_height_leaf_seed'] = float(1 - ((s[ok] - A @ b) ** 2).sum() / ((s[ok] - s[ok].mean()) ** 2).sum()); r['n_R2'] = int(ok.sum())
        ok = good & m[['height', 'leaf_area']].notna().all(1).values
        A = np.c_[np.ones(ok.sum()), m[['height', 'leaf_area']].values[ok]]; b = np.linalg.lstsq(A, s[ok], rcond=None)[0]
        r['R2_height_leaf'] = float(1 - ((s[ok] - A @ b) ** 2).sum() / ((s[ok] - s[ok].mean()) ** 2).sum()); r['n_R2hl'] = int(ok.sum())
        ok = good & m.woody_wcvp.notna().values; r['r_woody_wcvp'] = float(np.corrcoef(s[ok], m.woody_wcvp.values[ok])[0, 1])
        ok = good & m.mat.notna().values; r['r_mat'] = float(np.corrcoef(s[ok], m.mat.values[ok])[0, 1]); r['r_logmap'] = float(np.corrcoef(s[ok], m.logmap.values[ok])[0, 1])
        # loading mass by system and organ
        l2 = V[:, a] ** 2; r['loading_share_reproductive'] = float(l2[[SYSTEM[t] == 'rep' for t in tr_of]].sum())
        for o in ['plant', 'stem', 'leaf', 'flower', 'fruit']: r['loading_' + o] = float(l2[[ORGAN.get(t, 'leaf') == o for t in tr_of]].sum())
        top = np.argsort(-np.abs(V[:, a]))[:8]; r['top_loadings'] = '; '.join(f"{names[j]} {V[j, a]:+.2f}" for j in top)
        rows.append(r)
    summ = dict(set=tag, species=len(sp), species_8plus=int(good.sum()), states=len(names), traits=len(np.unique(tr_of)), axes_above_null=k, participation_ratio=pr, participation_ratio_null=prn,
                share_first2=float(w[:2].sum() / w.clip(0).sum()), share_first5=float(w[:5].sum() / w.clip(0).sum()), share_reproductive_states=float(np.mean([SYSTEM[t] == 'rep' for t in tr_of])))
    pd.DataFrame({'state': names, **{f'ax{a + 1}': V[:, a] for a in range(kk)}}).to_csv(f'{D}/out/axes_loadings_{tag}.tsv', sep='\t', index=False, float_format='%.4f')
    if tag == 'main':
        out = pd.DataFrame(S[:, :kk], index=sp, columns=[f'ax{a + 1}' for a in range(kk)]); out['ntr'] = ntr; out.to_parquet(D + '/data/scores_main.parquet')
    return rows, summ
R_, S_ = [], []
sets = {'main': (lab, MAIN, False), 'within_family': (lab, MAIN, True), 'with_biased': (lab, MAIN + BIASED, False), 'single_state': (lab[lab.nstates == 1], MAIN, False),
        'foc': (lab[srcmask(lab, 'foc')], MAIN, False), 'fna': (lab[srcmask(lab, 'fna')], MAIN, False), 'wfo_only': (lab[lab.sources == 'wfo'], MAIN, False), 'afr': (lab[srcmask(lab, 'afr')], MAIN, False),
        'veg_only': (lab, VEG, False), 'rep_only': (lab, REP, False)}
for tag, (l, tr, cf) in sets.items():
    r, s = run(tag, l, tr, cf); R_ += r; S_.append(s); print(s, flush=True)
pd.DataFrame(R_).to_csv(D + '/out/axes_table.tsv', sep='\t', index=False, float_format='%.4f'); pd.DataFrame(S_).to_csv(D + '/out/axes_summary.tsv', sep='\t', index=False, float_format='%.4f')
# sizes for comparison: pairwise-complete PCA
m = meta[SIZES]; C = m.corr(min_periods=200).values; w, v = eig(C)
pd.DataFrame({'trait': SIZES, 'pc1': v[:, 0], 'pc2': v[:, 1]}).assign(share1=w[0] / w.sum(), share2=w[1] / w.sum(), participation_ratio=w.sum() ** 2 / (w ** 2).sum()).to_csv(D + '/out/axes_sizes.tsv', sep='\t', index=False, float_format='%.4f')
print(pd.DataFrame(C, SIZES, SIZES).round(2)); print(w / w.sum())
