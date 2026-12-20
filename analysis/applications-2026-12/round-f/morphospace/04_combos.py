"""H2b: share of possible combinations occupied, against nulls permuting traits among all species, within family, within genus.
-> out/combos.tsv"""
from lib import *
rng = np.random.default_rng(4)
meta, lab = load(); meta = meta.set_index('taxon')
foc_sp = set(meta.index[meta.sources.fillna('').str.contains('eflora-foc')])
sets = {'all': lab, 'single_state': lab[lab.nstates == 1], 'foc_species': lab[lab.taxon.isin(foc_sp)], 'other_species': lab[~lab.taxon.isin(foc_sp)]}
tsets = {**{f'k{k}': K[k] for k in K}, 'veg5': ['leaf_shape', 'habit', 'leaf_hair', 'leaf_apex', 'leaf_base'], 'rep3': ['flower_colour', 'fruit_shape', 'inflorescence']}
rows = []
for tag, l in sets.items():
    for kn, tr in tsets.items():
        sp, M, ns = complete(l, None, tr); n = len(sp)
        if n < 500: continue
        fam = pd.factorize(meta.family.reindex(sp))[0]; gen = pd.factorize(meta.genus.reindex(sp))[0]
        obs = len(np.unique(combo(M))); cnt = np.unique(combo(M), return_counts=True)[1]
        r = dict(set=tag, traits=kn, species=n, families=int(fam.max() + 1), genera=int(gen.max() + 1), possible=int(np.prod(ns)), occupied=obs, share_of_possible=obs / np.prod(ns),
                 singletons=int((cnt == 1).sum()), species_in_top1pct_forms=float(np.sort(cnt)[::-1][:max(1, len(cnt) // 100)].sum() / n), species_per_form=n / obs)
        for name, g in (('all', np.zeros(n, dtype=int)), ('family', fam), ('genus', gen)):
            d = np.array([len(np.unique(combo(perm_within(M, g, rng)))) for _ in range(200)])
            r[f'null_{name}'] = d.mean(); r[f'ratio_{name}'] = obs / d.mean(); r[f'ratio_{name}_lo'] = obs / np.percentile(d, 97.5); r[f'ratio_{name}_hi'] = obs / np.percentile(d, 2.5)
        # bootstrap of genera for the family-null ratio
        ug = np.unique(gen); idx_by = pd.Series(np.arange(n)).groupby(gen).apply(lambda s: s.values)
        bs = []
        for _ in range(200):
            ii = np.concatenate(idx_by.reindex(rng.choice(ug, len(ug))).values); Mb = M[ii]; fb = fam[ii]
            bs.append(len(np.unique(combo(Mb))) / np.mean([len(np.unique(combo(perm_within(Mb, fb, rng)))) for _ in range(5)]))
        r['ratio_family_boot_lo'], r['ratio_family_boot_hi'] = np.percentile(bs, [2.5, 97.5])
        rows.append(r); print(r, flush=True)
pd.DataFrame(rows).to_csv(D + '/out/combos' + OUTTAG + '.tsv', sep='\t', index=False, float_format='%.4f')
