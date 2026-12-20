"""H2: associations between traits within lineages, forbidden state pairs, occupied combinations.
-> out/pairs_V.tsv, out/pairs_cells.tsv, out/pairs_summary.tsv, out/combos.tsv"""
from lib import *
from itertools import combinations
from scipy.stats import norm
rng = np.random.default_rng(2)
meta, lab = load(); meta = meta.set_index('taxon')
def codes(s): return pd.factorize(s)[0]
def stats(a, b, g, na, nb):
    """a, b state codes; g group codes. returns observed table, expected table and variance under permutation within group, chi2-type statistic"""
    ng = g.max() + 1
    O3 = np.zeros((ng, na, nb)); np.add.at(O3, (g, a, b), 1)
    n = O3.sum((1, 2)); ra = O3.sum(2); rb = O3.sum(1)
    keep = n >= 2; O3 = O3[keep]; n = n[keep]; ra = ra[keep]; rb = rb[keep]
    E3 = ra[:, :, None] * rb[:, None, :] / n[:, None, None]
    V3 = E3 * (1 - ra / n[:, None])[:, :, None] * (1 - rb / n[:, None])[:, None, :] * (n / (n - 1))[:, None, None]   # hypergeometric variance
    return O3.sum(0), E3.sum(0), V3.sum(0), int(n.sum())
def assoc(a, b, g, na, nb, nperm=30):
    """bias-corrected association within groups: T = sum_cells (O-E)^2/E on the pooled within-group table; null mean by permutation"""
    O, E, V, N = stats(a, b, g, na, nb)
    ok = E > 0
    T = (((O - E) ** 2)[ok] / E[ok]).sum()
    # permutation within group
    order = np.argsort(g, kind='stable'); gs = g[order]; bs = b[order]; a_s = a[order]
    bounds = np.r_[0, np.cumsum(np.bincount(gs))]
    Tn = []
    for _ in range(nperm):
        key = rng.random(len(gs)); p = np.lexsort((key, gs)); bp = bs[p]
        Op = stats(a_s, bp, gs, na, nb)[0]; Tn.append((((Op - E) ** 2)[ok] / E[ok]).sum())
    Tn = np.array(Tn); k = min((O.sum(1) > 0).sum(), (O.sum(0) > 0).sum()) - 1
    v2 = max(T - Tn.mean(), 0) / (N * max(k, 1))
    return np.sqrt(v2), T, Tn.mean(), Tn.std(), N, O, E, V
def run(lab, tag, traits=MAIN, cells=True):
    W = wide(lab[lab.nstates >= 1], traits)
    fam = meta.family.reindex(W.index).values; gen = meta.genus.reindex(W.index).values
    vr = []; cr = []
    for t1, t2 in combinations([t for t in traits if t in W.columns], 2):
        ok = W[t1].notna().values & W[t2].notna().values
        if ok.sum() < 500: continue
        a = codes(W[t1].values[ok]); b = codes(W[t2].values[ok]); sa = pd.factorize(W[t1].values[ok])[1]; sb = pd.factorize(W[t2].values[ok])[1]
        na, nb = len(sa), len(sb)
        r = dict(set=tag, t1=t1, t2=t2, n=int(ok.sum()), kind=('cross' if SYSTEM[t1] != SYSTEM[t2] else SYSTEM[t1]), same_organ=ORGAN[t1] == ORGAN[t2])
        for lev, g in (('all', np.zeros(ok.sum(), dtype=int)), ('family', codes(fam[ok])), ('genus', codes(gen[ok]))):
            V, T, Tm, Ts, N, O, E, Va = assoc(a, b, g, na, nb)
            r['V_' + lev] = V; r['z_' + lev] = (T - Tm) / max(Ts, 1e-9); r['N_' + lev] = N
            if cells and lev in ('family', 'genus'):
                for i in range(na):
                    for j in range(nb):
                        if E[i, j] >= 5:
                            cr.append(dict(set=tag, null=lev, t1=t1, s1=sa[i], t2=t2, s2=sb[j], kind=r['kind'], obs=int(O[i, j]), exp=E[i, j], sd=np.sqrt(Va[i, j]), ratio=O[i, j] / E[i, j],
                                           z=(O[i, j] - E[i, j]) / np.sqrt(max(Va[i, j], 1e-9))))
        vr.append(r)
    return pd.DataFrame(vr), pd.DataFrame(cr)
sp_src = meta.sources.fillna('')
foc_sp = set(meta.index[sp_src.str.contains('eflora-foc')])
sets = {'all': lab, 'single_state': lab[lab.nstates == 1], 'foc_species': lab[lab.taxon.isin(foc_sp)], 'other_species': lab[~lab.taxon.isin(foc_sp)], 'reliable': lab[lab.reliability >= 0.7]}
Vs = []; Cs = []
for tag, l in sets.items():
    v, c = run(l, tag); Vs.append(v); Cs.append(c); print(tag, len(v), flush=True)
V = pd.concat(Vs); C = pd.concat(Cs)
V.to_csv(D + '/out/pairs_V.tsv', sep='\t', index=False, float_format='%.4f'); C.to_csv(D + '/out/pairs_cells.tsv', sep='\t', index=False, float_format='%.4f')
# summary: median V by kind, with bootstrap over trait pairs
rows = []
for tag, v in V.groupby('set'):
    for lev in ('all', 'family', 'genus'):
        col = 'V_' + lev; r = dict(set=tag, level=lev)
        for k in ('veg', 'rep', 'cross'): r['median_' + k] = v[col][v.kind == k].median(); r['mean_' + k] = v[col][v.kind == k].mean(); r['n_' + k] = int((v.kind == k).sum())
        w = v[col][v.kind != 'cross'].values; x = v[col][v.kind == 'cross'].values; so = v[col][v.same_organ].values; do = v[col][~v.same_organ & (v.kind != 'cross')].values
        r['median_within_system'] = np.median(w); r['ratio_cross_to_within'] = np.median(x) / np.median(w)
        bs = [np.median(rng.choice(x, len(x))) / np.median(rng.choice(w, len(w))) for _ in range(2000)]; r['ratio_lo'], r['ratio_hi'] = np.percentile(bs, [2.5, 97.5])
        r['mean_ratio'] = x.mean() / w.mean(); bs = [rng.choice(x, len(x)).mean() / rng.choice(w, len(w)).mean() for _ in range(2000)]; r['mean_ratio_lo'], r['mean_ratio_hi'] = np.percentile(bs, [2.5, 97.5])
        r['median_same_organ'] = np.median(so); r['median_other_organ_same_system'] = np.median(do) if len(do) else np.nan
        rows.append(r)
pd.DataFrame(rows).to_csv(D + '/out/pairs_summary.tsv', sep='\t', index=False, float_format='%.4f'); print(pd.DataFrame(rows).to_string())
