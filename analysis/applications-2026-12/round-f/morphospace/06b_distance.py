"""H5 with all species: mean distance of form between random pairs of species of a zone, on the traits both have (at least 3 shared of 22).
-> out/pack_distance_all.tsv"""
from lib import *
rng = np.random.default_rng(66)
meta, lab = load(); meta = meta.set_index('taxon')
src = meta.sources.fillna(''); meta['sclass'] = np.select([src.str.contains('eflora-foc'), src == 'wfo'], ['foc', 'wfo'], 'other')
rows = []
for coding in ('state', 'state_r'):
    W = wide(lab, MAIN, col=coding); C = np.column_stack([pd.Categorical(W[t]).codes for t in MAIN]).astype(np.int16)   # -1 = missing
    m = meta.reindex(W.index); zone = m.zone.values; gen = m.genus.values; fam = m.family.values
    def dist(ii, npair=150000):
        a = rng.choice(ii, npair); b = rng.choice(ii, npair); A = C[a]; Bm = C[b]; sh = (A >= 0) & (Bm >= 0); k = sh.sum(1); ok = (k >= 3) & (a != b)
        d = ((A != Bm) & sh).sum(1)[ok] / k[ok]; sf = fam[a][ok] == fam[b][ok]
        return d.mean(), d[~sf].mean(), d[sf].mean() if sf.sum() > 50 else np.nan, sf.mean()
    for sub in ('all', 'foc', 'wfo', 'woody', 'herbaceous'):
        sel = np.ones(len(W), bool) if sub == 'all' else (m.sclass.values == sub) if sub in ('foc', 'wfo') else (m.woody_wcvp.values == (1 if sub == 'woody' else 0))
        res = {}
        for z in ZONES[:6]:
            ii = np.where((zone == z) & sel)[0]
            if len(ii) < 300: continue
            est = dist(ii); gi = pd.Series(ii).groupby(gen[ii]).apply(lambda s: s.values); ug = gi.index.values
            bs = np.array([dist(np.concatenate(gi.reindex(rng.choice(ug, len(ug))).values), 30000) for _ in range(200)]); res[z] = (est, bs)
            rows.append(dict(coding=coding, subset=sub, zone=z, species=len(ii), genera=len(ug), mean_distance=est[0], lo=np.percentile(bs[:, 0], 2.5), hi=np.percentile(bs[:, 0], 97.5), between_families=est[1], within_family=est[2], share_pairs_same_family=est[3]))
        if 'wet tropical' in res and 'temperate' in res:
            for j, nm in ((0, 'all pairs'), (1, 'pairs from different families'), (2, 'pairs within a family')):
                q = res['wet tropical'][1][:, j] / res['temperate'][1][:, j]
                rows.append(dict(coding=coding, subset=sub, zone='RATIO wet tropical / temperate, ' + nm, mean_distance=res['wet tropical'][0][j] / res['temperate'][0][j], lo=np.nanpercentile(q, 2.5), hi=np.nanpercentile(q, 97.5)))
pd.DataFrame(rows).to_csv(D + '/out/pack_distance_all.tsv', sep='\t', index=False, float_format='%.4f'); pd.set_option('display.width', 250); print(pd.DataFrame(rows).round(3).to_string())
