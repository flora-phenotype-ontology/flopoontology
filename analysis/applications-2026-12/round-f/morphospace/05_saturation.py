"""H4: do recently described and narrow-ranged species fall inside the known space of forms?
-> out/sat_new_forms.tsv, out/sat_curve.tsv, out/sat_distinct.tsv"""
from lib import *
rng = np.random.default_rng(5)
meta, lab = load(); meta = meta.set_index('taxon')
src = meta.sources.fillna('')
meta['sclass'] = np.select([src.str.contains('eflora-foc'), src.str.contains('eflora-fna|nybg-naf'), src.str.contains('|'.join(SRC['afr'])), src == 'wfo'], ['foc', 'fna', 'afr', 'wfo'], 'other')
def newflags(code, order):
    """1 if the form of a species was not seen in any species earlier in 'order'"""
    c = code[order]; first = np.zeros(len(c), bool); first[np.unique(c, return_index=True)[1]] = True; out = np.zeros(len(c), bool); out[order] = first; return out
rows = []; curve = []; drows = []
for setname, sel in (('all', meta.index), ('foc', meta.index[meta.sclass == 'foc']), ('wfo', meta.index[meta.sclass == 'wfo']), ('fna', meta.index[meta.sclass == 'fna']), ('afr', meta.index[meta.sclass == 'afr']), ('one_source', meta.index[~src.str.contains('|', regex=False)]), ('one_state', None)):
    l = lab[lab.nstates == 1] if sel is None else lab[lab.taxon.isin(sel)]
    for k in (4, 6, 8):
        sp, M, ns = complete(l, k); m = meta.reindex(sp); ok = m.year0.notna().values
        sp = sp[ok]; M = M[ok]; m = m[ok]; n = len(sp)
        if n < 1500: continue
        code = combo(M); yr = m.year0.values; grp = pd.factorize(m.family.astype(str) + '/' + m.sclass)[0]
        def stat(y):
            o = np.lexsort((rng.random(n), y)); nf = newflags(code, o)
            return {f'after{c}': (nf[y > c].sum(), (y > c).sum()) for c in (1900, 1950, 2000)}, nf
        obs, nf = stat(yr)
        # nulls: years permuted within family x source class; and among all species
        nul = {c: [] for c in obs}; nulg = {c: [] for c in obs}
        o_ = np.argsort(grp, kind='stable')
        for _ in range(500):
            yp = np.empty(n); p = np.lexsort((rng.random(n), grp[o_])); yp[o_] = yr[o_][p]
            s, _x = stat(yp)
            for c in s: nul[c].append(s[c][0])
            s, _x = stat(rng.permutation(yr))
            for c in s: nulg[c].append(s[c][0])
        for c in obs:
            a = np.array(nul[c]); g = np.array(nulg[c])
            rows.append(dict(set=setname, k=k, species=n, forms=len(np.unique(code)), period=c, species_in_period=int(obs[c][1]), new_forms=int(obs[c][0]), rate=obs[c][0] / max(obs[c][1], 1),
                             null_family_source=a.mean(), ratio=obs[c][0] / a.mean(), ratio_lo=obs[c][0] / np.percentile(a, 97.5), ratio_hi=obs[c][0] / max(np.percentile(a, 2.5), 1e-9), p_more=float((a >= obs[c][0]).mean()), p_fewer=float((a <= obs[c][0]).mean()),
                             null_all=g.mean(), ratio_all=obs[c][0] / g.mean(), ratio_all_lo=obs[c][0] / np.percentile(g, 97.5), ratio_all_hi=obs[c][0] / max(np.percentile(g, 2.5), 1e-9)))
        # accumulation curve in description order against random order
        o = np.lexsort((rng.random(n), yr)); acc = np.cumsum(newflags(code, o)[o]); rnd = np.mean([np.cumsum(newflags(code, p)[p]) for p in (rng.permutation(n) for _ in range(200))], 0)
        for q in (0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0):
            i = int(q * n) - 1; curve.append(dict(set=setname, k=k, share_of_species=q, year=yr[o][i], forms_description_order=int(acc[i]), forms_random_order=rnd[i], ratio=acc[i] / rnd[i]))
        # static distinctiveness: mean Hamming distance to the 10 nearest other species; number of species sharing the form
        if n <= 30000:
            dist = np.empty(n)
            for s in range(0, n, 500):
                Dm = (M[s:s + 500, None, :] != M[None, :, :]).sum(2).astype(np.float32); Dm[np.arange(len(Dm)), np.arange(s, s + len(Dm))] = 99
                dist[s:s + 500] = np.sort(Dm, 1)[:, :10].mean(1)
            share = pd.Series(code).map(pd.Series(code).value_counts()).values
            df = pd.DataFrame({'d': dist, 'single': (share == 1).astype(float), 'dec': (yr - 1753) / 100, 'narrow': np.where(m.n_areas.isna(), np.nan, (m.n_areas.values == 1).astype(float)), 'grp': grp, 'gen': m.genus.values})
            def fe(dd, y, x):   # slope of y on x with group fixed effects
                dd = dd.dropna(subset=[x]); yy = dd[y] - dd.groupby('grp')[y].transform('mean'); xx = dd[x] - dd.groupby('grp')[x].transform('mean'); return float((xx * yy).sum() / (xx ** 2).sum()), len(dd)
            ug = df.gen.unique(); ib = df.groupby('gen').indices
            for y in ('d', 'single'):
                for x in ('dec', 'narrow'):
                    est, nn = fe(df, y, x); bs = []
                    for _ in range(300):
                        ii = np.concatenate([ib[g] for g in rng.choice(ug, len(ug))]); bs.append(fe(df.iloc[ii], y, x)[0])
                    drows.append(dict(set=setname, k=k, outcome={'d': 'mean distance to 10 nearest forms (traits differing)', 'single': 'share with a form no other species has'}[y],
                                      predictor={'dec': 'per century of description year', 'narrow': 'one WCVP area against more'}[x], n=nn, mean_outcome=float(df[y].mean()), slope=est, lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5)))
        print(setname, k, n, flush=True)
pd.DataFrame(rows).to_csv(D + '/out/sat_new_forms' + OUTTAG + '.tsv', sep='\t', index=False, float_format='%.4f'); pd.DataFrame(curve).to_csv(D + '/out/sat_curve' + OUTTAG + '.tsv', sep='\t', index=False, float_format='%.4f')
pd.DataFrame(drows).to_csv(D + '/out/sat_distinct' + OUTTAG + '.tsv', sep='\t', index=False, float_format='%.4f')
