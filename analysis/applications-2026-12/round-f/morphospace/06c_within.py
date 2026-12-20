"""Post hoc to H5: distance of form between species of the same genus, and of the same family but different genera, by climate zone (all species, 22 traits,
pairs with at least 3 shared traits). -> out/pack_within_lineage.tsv"""
from lib import *
rng = np.random.default_rng(67)
meta, lab = load(); meta = meta.set_index('taxon'); src = meta.sources.fillna('')
rows = []
for coding in ('state', 'state_r'):
    W = wide(lab, MAIN, col=coding); C = np.column_stack([pd.Categorical(W[t]).codes for t in MAIN]).astype(np.int16); m = meta.reindex(W.index)
    for sub, sel in (('all', np.ones(len(W), bool)), ('foc', src.reindex(W.index).str.contains('eflora-foc').values), ('not foc', ~src.reindex(W.index).str.contains('eflora-foc').values)):
        res = {}
        for z in ('wet tropical', 'temperate', 'subtropical', 'seasonally dry tropical'):
            ii = np.where((m.zone.values == z) & sel)[0]; fam = pd.factorize(m.family.values[ii])[0]; gen = pd.factorize(m.genus.values[ii])[0]
            def sample(group, other=None, npair=200000):
                # pairs within the same group: draw a species, then a partner of its group
                o = np.argsort(group, kind='stable'); gs = group[o]; start = np.searchsorted(gs, gs, 'left'); end = np.searchsorted(gs, gs, 'right'); a = rng.integers(0, len(o), npair)
                b = start[a] + (rng.random(npair) * (end[a] - start[a])).astype(int); A = o[a]; B = o[b]; ok = A != B
                if other is not None: ok &= other[A] != other[B]
                return A[ok], B[ok]
            def d(A, B):
                x = C[ii[A]]; y = C[ii[B]]; sh = (x >= 0) & (y >= 0); k = sh.sum(1); ok = k >= 3; return (((x != y) & sh).sum(1)[ok] / k[ok])
            def boot(group, other=None):
                A, B = sample(group, other); dd = d(A, B); est = dd.mean()
                # bootstrap of families
                fa = fam[A][:len(dd)] if len(dd) == len(A) else None
                return est, len(dd)
            # family-bootstrap: recompute on resampled families
            def stat(famsel):
                keep = np.isin(fam, famsel); out = []
                for group, other in ((gen, None), (fam, gen)):
                    A, B = sample(group, other, 60000); k2 = keep[A]; x = d(A[k2], B[k2]); out.append(x.mean() if len(x) > 30 else np.nan)
                return out
            uf = np.unique(fam); est = stat(uf); bs = np.array([stat(rng.choice(uf, len(uf))) for _ in range(150)]); res[z] = (est, bs)
            rows.append(dict(coding=coding, subset=sub, zone=z, species=len(ii), within_genus=est[0], within_genus_lo=np.nanpercentile(bs[:, 0], 2.5), within_genus_hi=np.nanpercentile(bs[:, 0], 97.5),
                             same_family_other_genus=est[1], sfog_lo=np.nanpercentile(bs[:, 1], 2.5), sfog_hi=np.nanpercentile(bs[:, 1], 97.5)))
        for zb in ('temperate', 'subtropical'):
            q = res['wet tropical'][1] / res[zb][1]
            rows.append(dict(coding=coding, subset=sub, zone=f'RATIO wet tropical / {zb}', within_genus=res['wet tropical'][0][0] / res[zb][0][0], within_genus_lo=np.nanpercentile(q[:, 0], 2.5), within_genus_hi=np.nanpercentile(q[:, 0], 97.5),
                             same_family_other_genus=res['wet tropical'][0][1] / res[zb][0][1], sfog_lo=np.nanpercentile(q[:, 1], 2.5), sfog_hi=np.nanpercentile(q[:, 1], 97.5)))
pd.DataFrame(rows).to_csv(D + '/out/pack_within_lineage.tsv', sep='\t', index=False, float_format='%.4f'); pd.set_option('display.width', 250); print(pd.DataFrame(rows).round(3).to_string())
