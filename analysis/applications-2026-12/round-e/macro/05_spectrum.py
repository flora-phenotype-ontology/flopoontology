#!/usr/bin/env python
"""Spectrum of plant form on the size-related traits (Diaz et al. 2016 used six traits; only size traits exist here):
height, leaf area, seed length, fruit length. PCA and occupied trait space for curated, flora, curated+flora and all layers.
-> out/spectrum_pca.tsv, out/spectrum_space.tsv"""
import sys
from lib import *
from scipy.spatial import ConvexHull, Delaunay
M = load(); rng = np.random.default_rng(3)
def complete(tr, which):
    X = pd.DataFrame({t: layers(M, t, which) for t in tr}).dropna(); return X
prow = []; srow = []
for tr in (['height', 'leaf_area', 'seed_length'], ['height', 'leaf_area', 'seed_length', 'fruit_length']):
    tag = '+'.join(tr); sets = {n: complete(tr, k) for k, n in (('A', 'curated'), ('F', 'flora only'), ('B', 'curated+flora'), ('C', 'all layers'), ('P', 'predicted only'))}
    ref = sets['all layers']; mu, sd = ref.mean(), ref.std()
    pcs = {}
    for n, X in sets.items():
        if len(X) < 100: continue
        Z = (X - X.mean()) / X.std(); gen = M.genus.reindex(Z.index).values
        def pca(Zm):
            w, v = np.linalg.eigh(np.cov(Zm.T)); o = np.argsort(-w); w = w[o]; v = v[:, o]
            v = v * np.sign(v[0])   # height loading positive
            return w / w.sum(), v
        w, v = pca(Z.values); pcs[n] = v
        ug = pd.unique(gen); gi = pd.Series(np.arange(len(gen))).groupby(gen).apply(lambda s: s.values)
        bw = []; bv = []
        for _ in range(200):
            idx = np.concatenate(gi.reindex(rng.choice(ug, len(ug))).values); ww, vv = pca(Z.values[idx]); bw.append(ww); bv.append(vv[:, 0])
        bw = np.array(bw); bv = np.array(bv)
        r = dict(traits=tag, set=n, n=len(X), pc1_var=w[0], pc1_lo=np.percentile(bw[:, 0], 2.5), pc1_hi=np.percentile(bw[:, 0], 97.5), pc2_var=w[1], pc12_var=w[0] + w[1],
                 pc12_lo=np.percentile(bw[:, 0] + bw[:, 1], 2.5), pc12_hi=np.percentile(bw[:, 0] + bw[:, 1], 97.5))
        for j, t in enumerate(tr):
            r['pc1_' + t] = v[j, 0]; r['pc1_' + t + '_lo'] = np.percentile(bv[:, j], 2.5); r['pc1_' + t + '_hi'] = np.percentile(bv[:, j], 97.5); r['pc2_' + t] = v[j, 1]
        c = np.corrcoef(X.values.T)
        for a in range(len(tr)):
            for b in range(a + 1, len(tr)): r[f'r_{tr[a]}~{tr[b]}'] = c[a, b]
        prow.append(r)
    for n in pcs:
        if n != 'curated' and 'curated' in pcs:
            ang = np.degrees(np.arccos(min(1, abs(pcs[n][:, 0] @ pcs['curated'][:, 0]))))
            for r in prow:
                if r['traits'] == tag and r['set'] == n: r['pc1_angle_to_curated_deg'] = ang
    # occupied trait space in common units (standardised by the all-layer set)
    Zs = {n: ((X - mu) / sd).values for n, X in sets.items() if len(X) >= 100}
    Zall = Zs['all layers']; edges = [np.linspace(np.percentile(Zall[:, j], 0.05), np.percentile(Zall[:, j], 99.95), 13) for j in range(len(tr))]
    def cells(Z):
        idx = [np.digitize(Z[:, j], edges[j]) for j in range(Z.shape[1])]; ok = np.all([(i > 0) & (i < 13) for i in idx], axis=0)
        return set(zip(*[i[ok] for i in idx]))
    call = cells(Zall); ncur = len(Zs['curated'])
    hullc = ConvexHull(Zs['curated']) if len(tr) <= 4 else None; delc = Delaunay(Zs['curated'][hullc.vertices])
    def q95vol(Z):   # volume of the hull after dropping the 5% of species farthest (Mahalanobis) from the centre
        d = Z - Z.mean(0); m = np.einsum('ij,jk,ik->i', d, np.linalg.inv(np.cov(Z.T)), d); return ConvexHull(Z[m <= np.quantile(m, 0.95)]).volume
    for n, Z in Zs.items():
        r = dict(traits=tag, set=n, n=len(Z), hull_volume=ConvexHull(Z).volume, hull95_volume=q95vol(Z), cells_occupied=len(cells(Z)), cells_share_of_all_layer_cells=len(cells(Z) & call) / len(call),
                 share_outside_curated_hull=float((delc.find_simplex(Z) < 0).mean()), sd_height=Z[:, 0].std(), sd_leaf=Z[:, 1].std(), sd_seed=Z[:, 2].std())
        if len(Z) > ncur:   # rarefy to the curated sample size
            hv = []; h95 = []; cc = []
            for _ in range(100):
                s = Z[rng.choice(len(Z), ncur, replace=False)]; hv.append(ConvexHull(s).volume); h95.append(q95vol(s)); cc.append(len(cells(s)))
            r.update(rarefied_n=ncur, rar_hull=np.mean(hv), rar_hull_lo=np.percentile(hv, 2.5), rar_hull_hi=np.percentile(hv, 97.5), rar_hull95=np.mean(h95), rar_hull95_lo=np.percentile(h95, 2.5),
                     rar_hull95_hi=np.percentile(h95, 97.5), rar_cells=np.mean(cc), rar_cells_lo=np.percentile(cc, 2.5), rar_cells_hi=np.percentile(cc, 97.5))
        srow.append(r)
    print(tag, 'done', flush=True)
P = pd.DataFrame(prow); S = pd.DataFrame(srow)
P.to_csv('out/spectrum_pca.tsv', sep='\t', index=False, float_format='%.4f'); S.to_csv('out/spectrum_space.tsv', sep='\t', index=False, float_format='%.4f')
print(P.round(3).T.to_string()); print(S.round(3).T.to_string())
