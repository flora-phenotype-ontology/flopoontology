"""H5: is tropical diversity packed into the same space of forms? Rarefied number of forms and mean distance by climate zone and continent.
-> out/pack_zone.tsv, out/pack_ratio.tsv"""
from lib import *
from scipy.spatial import ConvexHull
rng = np.random.default_rng(6)
meta, lab = load(); meta = meta.set_index('taxon')
src = meta.sources.fillna('')
meta['sclass'] = np.select([src.str.contains('eflora-foc'), src.str.contains('eflora-fna|nybg-naf'), src.str.contains('|'.join(SRC['afr'])), src == 'wfo'], ['foc', 'fna', 'afr', 'wfo'], 'other')
Z = ['wet tropical', 'seasonally dry tropical', 'subtropical', 'temperate', 'desert or dry shrubland', 'subalpine or subarctic']
def rare(code, gen, n, by_genus=False, B=300):
    """bootstrap genera, then draw n species (or n genera, one species each) without replacement; number of distinct forms"""
    ib = pd.Series(np.arange(len(code))).groupby(gen).indices; ug = np.array(list(ib)); out = []
    tries = 0
    while len(out) < B and tries < 20 * B:
        tries += 1; gs = rng.choice(ug, len(ug))
        if by_genus:
            if len(np.unique(gs)) < n: continue
            pick = [rng.choice(ib[g]) for g in rng.choice(np.unique(gs), n, replace=False)]
        else:
            ii = np.concatenate([ib[g] for g in np.unique(gs)])      # unique genera of the bootstrap draw (m-out-of-n: avoids duplicated species)
            if len(ii) < n: continue
            pick = rng.choice(ii, n, replace=False)
        out.append(len(np.unique(code[pick])))
    return np.array(out) if len(out) == B else np.full(B, np.nan)
def mpd(M, gen, B=200):
    ib = pd.Series(np.arange(len(M))).groupby(gen).indices; ug = np.array(list(ib)); out = []
    def one(ii):
        a = rng.choice(ii, min(4000, len(ii))); b = rng.choice(ii, min(4000, len(ii))); return (M[a] != M[b]).mean()
    est = one(np.arange(len(M)))
    for _ in range(B): out.append(one(np.concatenate([ib[g] for g in rng.choice(ug, len(ug))])))
    return est, np.percentile(out, 2.5), np.percentile(out, 97.5), np.array(out)
rows = []; ratios = []
subsets = {'all': meta.index, 'foc': meta.index[meta.sclass == 'foc'], 'wfo': meta.index[meta.sclass == 'wfo'], 'afr+fna+other': meta.index[meta.sclass.isin(['afr', 'fna', 'other'])],
           'woody (WCVP)': meta.index[meta.woody_wcvp == 1], 'herbaceous (WCVP)': meta.index[meta.woody_wcvp == 0], 'single_state': None}
for sname, sel in subsets.items():
    l = lab[lab.nstates == 1] if sel is None else lab[lab.taxon.isin(sel)]
    for kn, tr in (('k4', K[4]), ('k6', K[6]), ('k8', K[8]), ('veg5', ['leaf_shape', 'habit', 'leaf_hair', 'leaf_apex', 'leaf_base']), ('rep3', ['flower_colour', 'fruit_shape', 'inflorescence'])):
        sp, M, ns = complete(l, None, tr); m = meta.reindex(sp); code = combo(M); zone = m.zone.values; gen = m.genus.values
        cnt = {z: int((zone == z).sum()) for z in Z}
        for pair in (('wet tropical', 'temperate'), ('wet tropical', 'subtropical'), ('seasonally dry tropical', 'temperate')):
            n = int(min(cnt[pair[0]], cnt[pair[1]]) * 0.5)
            if n < 150: continue
            res = {}
            for z in pair:
                i = zone == z; res[z] = (rare(code[i], gen[i], n), mpd(M[i], gen[i]))
            ng = int(min(len(np.unique(gen[zone == z])) for z in pair) * 0.5); rg = {z: rare(code[zone == z], gen[zone == z], ng, by_genus=True) for z in pair}
            a, b = res[pair[0]], res[pair[1]]; q = a[0] / b[0]; qd = a[1][3] / b[1][3]; qg = rg[pair[0]] / rg[pair[1]]
            ratios.append(dict(subset=sname, traits=kn, zone_a=pair[0], zone_b=pair[1], n_a=cnt[pair[0]], n_b=cnt[pair[1]], rarefied_to=n, forms_a=a[0].mean(), forms_b=b[0].mean(), ratio_forms=q.mean(), ratio_lo=np.percentile(q, 2.5), ratio_hi=np.percentile(q, 97.5),
                               mean_distance_a=a[1][0], mean_distance_b=b[1][0], ratio_distance=a[1][0] / b[1][0], ratio_distance_lo=np.percentile(qd, 2.5), ratio_distance_hi=np.percentile(qd, 97.5),
                               genera_rarefied_to=ng, ratio_forms_one_per_genus=qg.mean(), ratio_genus_lo=np.percentile(qg, 2.5), ratio_genus_hi=np.percentile(qg, 97.5)))
        nmin = int(min(c for c in cnt.values() if c >= 150) * 0.5) if any(c >= 150 for c in cnt.values()) else 0
        for z in Z:
            if cnt[z] < 150: continue
            i = zone == z; r = rare(code[i], gen[i], nmin); d = mpd(M[i], gen[i])
            rows.append(dict(subset=sname, traits=kn, zone=z, species=cnt[z], genera=len(np.unique(gen[i])), forms=len(np.unique(code[i])), rarefied_to=nmin, forms_rarefied=r.mean(), lo=np.percentile(r, 2.5), hi=np.percentile(r, 97.5),
                             mean_distance=d[0], d_lo=d[1], d_hi=d[2]))
    print(sname, flush=True)
# continents (all sources), single-continent species
c1 = meta.continents.fillna('')
for kn in ('k4', 'k6'):
    sp, M, ns = complete(lab, int(kn[1])); m = meta.reindex(sp); code = combo(M); cont = m.continents.fillna('').values; gen = m.genus.values
    cs = [c for c in pd.unique(cont) if c and '|' not in c and (cont == c).sum() >= 300]; nmin = int(min((cont == c).sum() for c in cs) * 0.5)
    for c in cs:
        i = cont == c; r = rare(code[i], gen[i], nmin); d = mpd(M[i], gen[i])
        rows.append(dict(subset='continent', traits=kn, zone=c, species=int(i.sum()), genera=len(np.unique(gen[i])), forms=len(np.unique(code[i])), rarefied_to=nmin, forms_rarefied=r.mean(), lo=np.percentile(r, 2.5), hi=np.percentile(r, 97.5),
                         mean_distance=d[0], d_lo=d[1], d_hi=d[2]))
# sizes: hull volume of height, leaf area, fruit length (standardised), rarefied
S = meta[['height', 'leaf_area', 'fruit_length', 'zone', 'genus', 'sclass']].dropna(); Xs = ((S[['height', 'leaf_area', 'fruit_length']] - S[['height', 'leaf_area', 'fruit_length']].mean()) / S[['height', 'leaf_area', 'fruit_length']].std()).values
for sname in ('all', 'foc', 'wfo'):
    sel = np.ones(len(S), bool) if sname == 'all' else (S.sclass == sname).values
    cnt = {z: int(((S.zone == z).values & sel).sum()) for z in Z}
    for pair in (('wet tropical', 'temperate'), ('wet tropical', 'subtropical')):
        n = int(min(cnt[pair[0]], cnt[pair[1]]) * 0.5)
        if n < 150: continue
        v = {}
        for z in pair:
            i = np.where((S.zone == z).values & sel)[0]; g = S.genus.values[i]; ib = pd.Series(i).groupby(g).apply(lambda s: s.values); ug = ib.index.values; hv = []; sd = []
            for _ in range(200):
                ii = np.concatenate(ib.reindex(np.unique(rng.choice(ug, len(ug)))).values)
                if len(ii) < n: ii = i
                pk = rng.choice(ii, min(n, len(ii)), replace=False); X = Xs[pk]; dd = X - X.mean(0); mh = np.einsum('ij,jk,ik->i', dd, np.linalg.inv(np.cov(X.T)), dd)
                hv.append(ConvexHull(X[mh <= np.quantile(mh, 0.95)]).volume); sd.append(np.sqrt(np.linalg.det(np.cov(X.T))))
            v[z] = (np.array(hv), np.array(sd))
        q = v[pair[0]][0] / v[pair[1]][0]; qs = v[pair[0]][1] / v[pair[1]][1]
        ratios.append(dict(subset=sname, traits='sizes: height, leaf area, fruit length (95% hull volume)', zone_a=pair[0], zone_b=pair[1], n_a=cnt[pair[0]], n_b=cnt[pair[1]], rarefied_to=n, forms_a=v[pair[0]][0].mean(), forms_b=v[pair[1]][0].mean(),
                           ratio_forms=q.mean(), ratio_lo=np.percentile(q, 2.5), ratio_hi=np.percentile(q, 97.5), ratio_distance=qs.mean(), ratio_distance_lo=np.percentile(qs, 2.5), ratio_distance_hi=np.percentile(qs, 97.5)))
pd.DataFrame(rows).to_csv(D + '/out/pack_zone' + OUTTAG + '.tsv', sep='\t', index=False, float_format='%.4f'); pd.DataFrame(ratios).to_csv(D + '/out/pack_ratio' + OUTTAG + '.tsv', sep='\t', index=False, float_format='%.4f')
