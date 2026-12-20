"""H3: do different families shift their form in the same direction in the same climate zone?
-> out/conv_index.tsv, out/conv_states.tsv, out/conv_variance.tsv"""
from lib import *
from scipy.sparse import csr_matrix, hstack
from scipy.sparse.linalg import lsqr
rng = np.random.default_rng(7)
meta, lab = load(); meta = meta.set_index('taxon')
src = meta.sources.fillna('')
meta['sclass'] = np.select([src.str.contains('eflora-foc'), src.str.contains('eflora-fna|nybg-naf'), src.str.contains('|'.join(SRC['afr'])), src == 'wfo'], ['foc', 'fna', 'afr', 'wfo'], 'other')
Z = ['wet tropical', 'seasonally dry tropical', 'subtropical', 'temperate', 'desert or dry shrubland', 'subalpine or subarctic']
c = meta.continents.fillna(''); am = c.str.contains('AMERICA'); meta['hemi'] = np.where(c == '', None, np.where(am & ~c.str.contains('AFRICA|ASIA|EUROPE|AUSTRALASIA|PACIFIC'), 'new', np.where(~am, 'old', None)))
MINN = 20
def units(l, unitcol):
    """state frequencies per unit; returns P (units x states, NaN where fewer than MINN species have the trait), unit table"""
    l = l.merge(meta[[unitcol[0], unitcol[1]]].rename(columns={unitcol[0]: 'F', unitcol[1]: 'Zc'}), left_on='taxon', right_index=True).dropna(subset=['F', 'Zc'])
    l = l[l.Zc.isin(Z)]; l['unit'] = l.F.astype(str) + '@' + l.Zc
    n = l.groupby(['unit', 'trait']).size(); cnt = l.groupby(['unit', 'trait', STATECOL]).size().rename('c').reset_index()
    cnt['n'] = n.reindex(pd.MultiIndex.from_frame(cnt[['unit', 'trait']])).values; cnt = cnt[cnt.n >= MINN]; cnt['st'] = cnt.trait + ':' + cnt[STATECOL]
    # all states of a trait get a value (0 where not seen) when the unit has the trait
    tot = l.groupby(['trait', STATECOL]).size(); states = [(t, s) for (t, s), v in tot.items() if v >= 300]
    ut = cnt[['unit', 'trait']].drop_duplicates(); idx = pd.Index(sorted(ut.unit.unique())); cols = pd.Index([t + ':' + s for t, s in states]); A = np.full((len(idx), len(cols)), np.nan)
    ctr = np.array([c_.split(':')[0] for c_ in cols])
    for t, g in ut.groupby('trait'):
        A[np.ix_(idx.get_indexer(g.unit.values), np.where(ctr == t)[0])] = 0.0
    cnt = cnt[cnt.st.isin(cols)]; A[idx.get_indexer(cnt.unit), cols.get_indexer(cnt.st)] = (cnt.c / cnt.n).values
    P = pd.DataFrame(A, index=idx, columns=cols)
    U = pd.DataFrame({'unit': P.index}); U['fam'] = U.unit.str.split('@').str[0]; U['zone'] = U.unit.str.split('@').str[1]
    return P, U
def centre(P, grp):
    Dv = P - P.groupby(grp).transform('mean'); k = P.notna().groupby(grp).transform('sum'); Dv = Dv.where(k >= 2)
    return Dv / Dv.std()
def simmat(Dv, minshared=15):
    X = Dv.values; U = len(X); Rm = np.full((U, U), np.nan)
    for i in range(U):
        for j in range(i + 1, U):
            ok = ~np.isnan(X[i]) & ~np.isnan(X[j])
            if ok.sum() >= minshared:
                a, b = X[i, ok], X[j, ok]
                if a.std() > 0 and b.std() > 0: Rm[i, j] = Rm[j, i] = np.corrcoef(a, b)[0, 1]
    return Rm
def index(Rm, fam, zone, mask=None):
    df = fam[:, None] != fam[None, :]; valid = df & ~np.isnan(Rm)
    if mask is not None: valid &= mask
    same = zone[:, None] == zone[None, :]
    return np.nanmean(Rm[valid & same]), np.nanmean(Rm[valid & ~same]), int((valid & same).sum() // 2), int((valid & ~same).sum() // 2)
def analyse(l, tag, hemi=False, nperm=1000, nboot=500):
    if hemi:
        meta['FH'] = np.where(meta.hemi.isna(), None, meta.family.astype(str) + '#' + meta.hemi.astype(str)); P, U = units(l, ('FH', 'zone')); U['hem'] = U.fam.str.split('#').str[1]; U['family'] = U.fam.str.split('#').str[0]
    else:
        P, U = units(l, ('family', 'zone')); U['family'] = U.fam; U['hem'] = 'x'
    Dv = centre(P, U.fam.values); keep = Dv.notna().sum(1).values >= 15; Dv = Dv[keep]; U = U[keep].reset_index(drop=True)
    if len(U) < 12: return None
    Rm = simmat(Dv); fam = U.family.values; zone = U.zone.values; grp = U.fam.values
    mask = (U.hem.values[:, None] != U.hem.values[None, :]) if hemi else None
    s, d, ns, nd = index(Rm, fam, zone, mask); obs = s - d
    # permutation of zone labels within family (x hemisphere)
    gi = pd.Series(np.arange(len(U))).groupby(grp).indices; pn = []
    for _ in range(nperm):
        zp = zone.copy()
        for g, ii in gi.items(): zp[ii] = zone[rng.permutation(ii)]
        a, b, _, _ = index(Rm, fam, zp, mask); pn.append(a - b)
    pn = np.array(pn)
    # bootstrap of families
    uf = np.unique(fam); fi = pd.Series(np.arange(len(U))).groupby(fam).indices; bs = []; bss = []
    for _ in range(nboot):
        pick = rng.choice(uf, len(uf)); ii = np.concatenate([fi[f] for f in pick]); fb = np.concatenate([[k] * len(fi[f]) for k, f in enumerate(pick)])
        a, b, _, _ = index(Rm[np.ix_(ii, ii)], fb, zone[ii], None if mask is None else mask[np.ix_(ii, ii)]); bs.append(a - b); bss.append(a)
    return dict(set=tag, coding=STATECOL, hemispheres=hemi, units=len(U), families=len(uf), pairs_same_zone=ns, pairs_other_zone=nd, r_same_zone=s, r_same_lo=np.nanpercentile(bss, 2.5), r_same_hi=np.nanpercentile(bss, 97.5), r_other_zone=d,
                index=obs, lo=np.nanpercentile(bs, 2.5), hi=np.nanpercentile(bs, 97.5), perm_mean=pn.mean(), perm_p=float((np.sum(pn >= obs) + 1) / (nperm + 1)))
sub = {'all': meta.index, 'foc': meta.index[meta.sclass == 'foc'], 'wfo': meta.index[meta.sclass == 'wfo'], 'afr+fna+other': meta.index[meta.sclass.isin(['afr', 'fna', 'other'])], 'one_source': meta.index[~src.str.contains('|', regex=False)],
       'woody (WCVP)': meta.index[meta.woody_wcvp == 1], 'herbaceous (WCVP)': meta.index[meta.woody_wcvp == 0]}
L = lab[lab.trait.isin(MAIN)]
rows = []
for tag, sel in sub.items():
    r = analyse(L[L.taxon.isin(sel)], tag)
    if r: rows.append(r); print(r, flush=True)
for tag in ('all', 'woody (WCVP)', 'herbaceous (WCVP)'):
    r = analyse(L[L.taxon.isin(sub[tag])], tag, hemi=True)
    if r: rows.append(r); print(r, flush=True)
# split halves of families
fams = meta.family.dropna().unique(); half = set(rng.choice(fams, len(fams) // 2, replace=False))
for tag, sel in (('family half A', meta.index[meta.family.isin(half)]), ('family half B', meta.index[~meta.family.isin(half)])):
    r = analyse(L[L.taxon.isin(sel)], tag); rows.append(r); print(r, flush=True)
# vegetative and reproductive traits separately
for tag, tr in (('vegetative traits only', VEG), ('reproductive traits only', REP)):
    r = analyse(lab[lab.trait.isin(tr)], tag)
    if r: rows.append(r); print(r, flush=True)
pd.DataFrame(rows).to_csv(D + '/out/conv_index' + OUTTAG + '.tsv', sep='\t', index=False, float_format='%.4f')
# which states shift: within-family difference between zones, mean over families, bootstrap of families
srows = []
for tag, sel in (('all', meta.index), ('foc', sub['foc']), ('wfo', sub['wfo']), ('afr+fna+other', sub['afr+fna+other'])):
    P, U = units(L[L.taxon.isin(sel)], ('family', 'zone')); P.index = pd.MultiIndex.from_frame(U[['fam', 'zone']])
    for za, zb in (('wet tropical', 'temperate'), ('desert or dry shrubland', 'temperate'), ('subalpine or subarctic', 'temperate'), ('wet tropical', 'subtropical'), ('seasonally dry tropical', 'wet tropical')):
        try: A = P.xs(za, level='zone'); Bz = P.xs(zb, level='zone')
        except KeyError: continue
        Df = (A - Bz.reindex(A.index)).dropna(how='all')
        for st in Df.columns:
            v = Df[st].dropna().values
            if len(v) < 8: continue
            bs = [rng.choice(v, len(v)).mean() for _ in range(1000)]
            srows.append(dict(set=tag, zone_a=za, zone_b=zb, state=st, families=len(v), mean_difference=v.mean(), lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5), share_families_positive=float((v > 0).mean())))
pd.DataFrame(srows).to_csv(D + '/out/conv_states' + OUTTAG + '.tsv', sep='\t', index=False, float_format='%.4f')
# variance of each state explained by family, and by zone after family (species level)
vrows = []
for tag, sel in (('all', meta.index), ('foc', sub['foc']), ('wfo', sub['wfo'])):
    l = L[L.taxon.isin(sel)].merge(meta[['family', 'genus', 'zone']].rename(columns={'family': 'F', 'genus': 'G'}), left_on='taxon', right_index=True); l = l[l.zone.isin(Z) & l.F.notna()]
    for t, g in l.groupby('trait'):
        f = pd.factorize(g.F)[0]; z = pd.factorize(g.zone)[0]; ge = pd.factorize(g.G)[0]; n = len(g)
        Xf = csr_matrix((np.ones(n), (np.arange(n), f))); Xz = csr_matrix((np.ones(n), (np.arange(n), z))); Xg = csr_matrix((np.ones(n), (np.arange(n), ge)))
        for s, c_ in g[STATECOL].value_counts().items():
            if c_ < 300: continue
            y = (g[STATECOL].values == s).astype(float); y0 = y - y.mean(); sst = (y0 ** 2).sum()
            def r2(X): return 1 - ((y0 - X @ lsqr(X, y0, atol=1e-8, btol=1e-8)[0]) ** 2).sum() / sst
            rf = r2(Xf); rz = r2(Xz); rfz = r2(hstack([Xf, Xz]).tocsr()); rg = r2(Xg); rgz = r2(hstack([Xg, Xz]).tocsr())
            vrows.append(dict(set=tag, state=t + ':' + s, n=n, frequency=y.mean(), R2_family=rf, R2_zone=rz, R2_family_zone=rfz, zone_after_family=rfz - rf, family_after_zone=rfz - rz, R2_genus=rg, zone_after_genus=rgz - rg))
V = pd.DataFrame(vrows); V.to_csv(D + '/out/conv_variance' + OUTTAG + '.tsv', sep='\t', index=False, float_format='%.4f')
print(V.groupby('set')[['R2_family', 'R2_zone', 'zone_after_family', 'family_after_zone', 'R2_genus', 'zone_after_genus']].median().round(4))
