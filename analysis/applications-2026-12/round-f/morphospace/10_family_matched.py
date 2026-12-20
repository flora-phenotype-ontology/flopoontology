"""Forms of wet tropical against temperate species with the family composition of the two samples made equal: for every family
present in both zones the same number of species is drawn from each zone (the smaller of the two counts, halved); number of
distinct forms in the two matched samples and their ratio. Bootstrap over genera. -> out/pack_family_matched.tsv"""
from lib import *
rng = np.random.default_rng(10)
meta, lab = load(); meta = meta.set_index('taxon'); rows = []
for k in (4, 6, 8):
    sp, M, ns = complete(lab, k); m = meta.reindex(sp); code = combo(M); zone = m.zone.values; fam = m.family.astype(str).values; gen = m.genus.astype(str).values
    A = np.flatnonzero(zone == 'wet tropical'); T = np.flatnonzero(zone == 'temperate')
    def draw(A, T):
        fa = pd.Series(A).groupby(fam[A]).apply(np.array); ft = pd.Series(T).groupby(fam[T]).apply(np.array); pa = []; pt = []
        for f in fa.index.intersection(ft.index):
            n = min(len(fa[f]), len(ft[f])) // 2
            if n < 1: continue
            pa.append(rng.choice(fa[f], n, replace=False)); pt.append(rng.choice(ft[f], n, replace=False))
        pa = np.concatenate(pa); pt = np.concatenate(pt); return len(np.unique(code[pa])), len(np.unique(code[pt])), len(pa)
    est = np.array([draw(A, T) for _ in range(200)]); r0 = (est[:, 0] / est[:, 1]).mean(); n0 = int(est[:, 2].mean())
    ug = np.unique(gen); ib = pd.Series(np.arange(len(gen))).groupby(gen).indices; bs = []
    for _ in range(400):
        gs = np.unique(rng.choice(ug, len(ug))); ii = np.concatenate([ib[g] for g in gs]); a, t, n = draw(ii[zone[ii] == 'wet tropical'], ii[zone[ii] == 'temperate']); bs.append(a / t)
    # bootstrap draws use about 63% of the genera; centre the interval on the full-sample estimate
    bs = np.array(bs); lo, hi = r0 * np.percentile(bs, 2.5) / np.median(bs), r0 * np.percentile(bs, 97.5) / np.median(bs)
    fams = len(set(fam[A]) & set(fam[T]))
    rows.append(dict(k=k, families_in_both=fams, species_per_zone=n0, forms_tropical=est[:, 0].mean(), forms_temperate=est[:, 1].mean(), ratio=r0, lo=lo, hi=hi)); print(rows[-1], flush=True)
pd.DataFrame(rows).to_csv(D + '/out/pack_family_matched.tsv', sep='\t', index=False, float_format='%.4f')
