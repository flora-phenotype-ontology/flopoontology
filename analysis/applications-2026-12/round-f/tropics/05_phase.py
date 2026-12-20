"""H1 (flowering phase follows the rain phase between cells of a species) and H6 (woody and herbaceous calendars against the rain).
Both definitions of the flowering phase (share: pre-registered; rate: post hoc). Writes results/h1.tsv, results/h6.tsv, data/pairs_<kind>.parquet."""
import numpy as np, pandas as pd, statsmodels.api as sm
from tlib import *
rng = np.random.default_rng(7)
def pairs(T, shuffle=None):
    """All same-hemisphere cell pairs per species, ordered so that the rain phase difference dR is positive."""
    T = T.sort_values(['sp', 'hemi']).reset_index(drop=True)
    if shuffle is not None:                        # permute climate phases among the cells of a species and hemisphere
        o = np.lexsort((shuffle.random(len(T)), T.hemi.values, T.sp.values)); T[['pphase', 'tphase', 'sunphase', 'alat', 'block']] = T.iloc[o][['pphase', 'tphase', 'sunphase', 'alat', 'block']].values
    out = []
    for (sp, h), g in T.groupby(['sp', 'hemi']):
        k = len(g)
        if k < 2: continue
        i, j = np.triu_indices(k, 1); a = g.iloc[i]; b = g.iloc[j]
        dR = wrap(b.pphase.values - a.pphase.values); sgn = np.where(dR >= 0, 1, -1)
        out.append(pd.DataFrame(dict(sp=sp, hemi=h, k=k, dR=dR * sgn, dF=wrap(b.ph.values - a.ph.values) * sgn, dT=wrap(b.tphase.values - a.tphase.values) * sgn, dS=wrap(b.sunphase.values - a.sunphase.values) * sgn,
                                     dlat=(b.alat.values - a.alat.values) * sgn, b1=a.block.values, b2=b.block.values, woody=g.woody.iloc[0], phw=g.ph_woody.iloc[0], family=g.family.iloc[0], reg=g.reg.iloc[0])))
    P = pd.concat(out, ignore_index=True); P['w'] = 1 / (P.k - 1); return P
def slope(P, xs=('dR',), const=False):
    X = P[list(xs)]; X = sm.add_constant(X) if const else X
    return sm.WLS(P.dF, X, weights=P.w).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(P.sp)[0]})
H1 = []; H6 = []
for kind in ['share', 'rate']:
    U = units(kind); T = U[(U.alat < 23) & (U.pseas >= 0.2) & (U.ex > 0.1)].copy(); print(kind, 'seasonal units in cells with seasonal rain', len(T), T.sp.nunique())
    P = pairs(T); P.to_parquet(f'data/pairs_{kind}.parquet'); Q = P[(P.dR >= 1) & (P.dR <= 5)]; print('pairs', len(P), 'with rain offset 1-5 months', len(Q), 'species', Q.sp.nunique())
    H1.append(dict(kind=kind, test='feasibility: seasonal units / all pairs / pairs with rain offset 1-5 months', term='n', est=len(T), lo=len(P), hi=len(Q), pairs=len(Q), species=Q.sp.nunique()))
    FEAS = Q.sp.nunique() >= 15
    def add(tag, Z, xs=('dR',), const=False, **kw):
        if Z.sp.nunique() < 15: return
        m = slope(Z, xs, const); ci = m.conf_int()
        for t in xs: H1.append(dict(kind=kind, test=tag, term=t, est=m.params[t], lo=ci.loc[t, 0], hi=ci.loc[t, 1], pairs=len(Z), species=Z.sp.nunique(), **kw))
        if const: H1.append(dict(kind=kind, test=tag, term='const', est=m.params['const'], lo=ci.loc['const', 0], hi=ci.loc['const', 1], pairs=len(Z), species=Z.sp.nunique()))
    add('rain offset 1-5 months, through origin', Q); add('same, with intercept', Q, const=True); add('with temperature phase and latitude', Q, ('dR', 'dT', 'dlat'))
    add('rain + clear-sky + temperature phase', Q, ('dR', 'dS', 'dT')); add('rain offset 2-5 months', Q[Q.dR >= 2]); add('all offsets 0-6, with intercept', P, const=True)
    for nm, Z in [('woody', Q[Q.woody == 1]), ('herb', Q[Q.woody == 0]), ('woody (predicted)', Q[Q.phw == 1]), ('herb (predicted)', Q[Q.phw == 0]), ('Americas', Q[Q.reg == 'Americas']), ('AsiaAus', Q[Q.reg == 'AsiaAus']), ('Africa', Q[Q.reg == 'Africa']), ('north', Q[Q.hemi == 1]), ('south', Q[Q.hemi == -1])]:
        add('subset ' + nm, Z); add('subset ' + nm + ', with temperature phase and latitude', Z, ('dR', 'dT', 'dlat'))
    if FEAS:
        # one pair per species (largest rain offset) -> independent species
        O = Q.sort_values('dR').groupby('sp').tail(1).assign(w=1.0); add('one pair per species (largest offset)', O)
        # difference woody - herb, bootstrap over species
        sp = Q.sp.unique(); idx = {s: g for s, g in Q.groupby('sp')}; bs = []
        for b in range(500):
            Z = pd.concat([idx[s] for s in rng.choice(sp, len(sp))]); w = Z[Z.woody == 1]; h = Z[Z.woody == 0]
            bs.append([(w.w * w.dR * w.dF).sum() / (w.w * w.dR ** 2).sum(), (h.w * h.dR * h.dF).sum() / (h.w * h.dR ** 2).sum(), (Z.w * Z.dR * Z.dF).sum() / (Z.w * Z.dR ** 2).sum()])
        bs = np.array(bs); d = bs[:, 0] - bs[:, 1]
        H1.append(dict(kind=kind, test='woody minus herb, species bootstrap', term='diff', est=np.median(d), lo=np.quantile(d, .025), hi=np.quantile(d, .975), pairs=len(Q), species=len(sp)))
        H1.append(dict(kind=kind, test='all, species bootstrap interval', term='dR', est=np.median(bs[:, 2]), lo=np.quantile(bs[:, 2], .025), hi=np.quantile(bs[:, 2], .975), pairs=len(Q), species=len(sp)))
        # leave one 6-degree block out
        obs = slope(Q).params['dR']; lo = []
        for b in pd.unique(np.concatenate([Q.b1.values, Q.b2.values])):
            Z = Q[(Q.b1 != b) & (Q.b2 != b)]
            if len(Z) > 50: lo.append((Z.w * Z.dR * Z.dF).sum() / (Z.w * Z.dR ** 2).sum())
        H1.append(dict(kind=kind, test='leave one 6-degree block out: range of slope', term='dR', est=obs, lo=min(lo), hi=max(lo), pairs=len(Q), species=len(sp)))
        # permutation: climate phases shuffled among cells of the species
        pb = []
        for b in range(300):
            Pp = pairs(T, shuffle=rng); Qp = Pp[(Pp.dR >= 1) & (Pp.dR <= 5)]; pb.append((Qp.w * Qp.dR * Qp.dF).sum() / (Qp.w * Qp.dR ** 2).sum())
        pb = np.array(pb); H1.append(dict(kind=kind, test='permutation of rain phase among cells of a species (300)', term='dR', est=pb.mean(), lo=np.quantile(pb, .025), hi=np.quantile(pb, .975), pairs=len(Q), species=len(sp), note=f'observed {obs:.3f}; p = {(np.sum(pb >= obs) + 1) / 301:.4f}'))
        # cross-equator pairs: both clocks flip
        X = []
        for sp_, g in T.groupby('sp'):
            n_ = g[g.hemi == 1]; s_ = g[g.hemi == -1]
            if len(n_) and len(s_): X.append(dict(sp=sp_, dF=wrap(cmean(s_.ph.values)[0] - cmean(n_.ph.values)[0]), dR=wrap(cmean(s_.pphase.values)[0] - cmean(n_.pphase.values)[0]), woody=g.woody.iloc[0]))
        X = pd.DataFrame(X)
        if len(X) >= 10: H1.append(dict(kind=kind, test='species on both sides of the equator: mean absolute flowering shift (months); rain shift in note', term='absdF', est=X.dF.abs().mean(), lo=np.nan, hi=np.nan, pairs=len(X), species=len(X), note=f'mean abs rain shift {X.dR.abs().mean():.2f}; share with flowering shift > 3 months {(X.dF.abs() > 3).mean():.2f}; corr of signed shifts {np.corrcoef(X.dF, X.dR)[0, 1]:.2f}'))
    # ---- H6
    for thr in [0.4, 0.2, 0.6]:
        Z = U[(U.alat < 23) & (U.pseas >= thr) & (U.ex > 0.1) & U.woody.notna()].copy(); Z['d'] = wrap(Z.ph - Z.pphase)
        def stat(Z, col='woody'):
            w = Z[Z[col] == 1]; h = Z[Z[col] == 0]
            if len(w) < 10 or len(h) < 10: return [np.nan] * 5
            mw, rw = cmean(w.d.values); mh, rh = cmean(h.d.values); return [mw, mh, wrap(mw - mh), rw, rh]
        def strat(Z):                                # within family: vector-mean of the family-wise differences, weighted by the smaller group
            dd = []; ww = []
            for f, g in Z.groupby('family'):
                w = g[g.woody == 1]; h = g[g.woody == 0]
                if len(w) >= 5 and len(h) >= 5: dd.append(wrap(cmean(w.d.values)[0] - cmean(h.d.values)[0])); ww.append(min(len(w), len(h)))
            return (cmean(dd, ww)[0], len(dd)) if dd else (np.nan, 0)
        subsets = {'all': Z, 'Americas': Z[Z.reg == 'Americas'], 'AsiaAus': Z[Z.reg == 'AsiaAus'], 'Africa': Z[Z.reg == 'Africa'], 'north': Z[Z.hemi == 1], 'south': Z[Z.hemi == -1]} if thr == 0.4 else {'all': Z}
        for nm, zz in subsets.items():
            for col, lab in [('woody', 'flora/curated'), ('ph_woody', 'predicted')]:
                z2 = zz.dropna(subset=[col]); s0 = stat(z2, col)
                if np.isnan(s0[0]): continue
                bl = z2.block.unique(); gi = {b: g for b, g in z2.groupby('block')}; bs = np.array([stat(pd.concat([gi[b] for b in rng.choice(bl, len(bl))]), col) for _ in range(400)])
                dd = wrap(bs[:, 2] - s0[2]); r = dict(kind=kind, pseas_min=thr, subset=nm, growth_form=lab, woody_lead_or_lag=s0[0], herb=s0[1], diff=s0[2], diff_lo=s0[2] + np.nanquantile(dd, .025), diff_hi=s0[2] + np.nanquantile(dd, .975),
                                                      woody_lo=s0[0] + np.nanquantile(wrap(bs[:, 0] - s0[0]), .025), woody_hi=s0[0] + np.nanquantile(wrap(bs[:, 0] - s0[0]), .975), herb_lo=s0[1] + np.nanquantile(wrap(bs[:, 1] - s0[1]), .025), herb_hi=s0[1] + np.nanquantile(wrap(bs[:, 1] - s0[1]), .975),
                                                      conc_woody=s0[3], conc_herb=s0[4], n_woody=int((z2[col] == 1).sum()), n_herb=int((z2[col] == 0).sum()), species=z2.sp.nunique(), blocks=len(bl))
                if col == 'woody':
                    s1 = strat(z2); bs2 = np.array([strat(pd.concat([gi[b] for b in rng.choice(bl, len(bl))]))[0] for _ in range(300)]); d2 = wrap(bs2 - s1[0]); r.update(within_family=s1[0], wf_lo=s1[0] + np.nanquantile(d2, .025), wf_hi=s1[0] + np.nanquantile(d2, .975), families=s1[1])
                H6.append(r)
        if thr == 0.4: Z[['sp', 'cy', 'cx', 'd', 'woody', 'ph_woody', 'family', 'reg', 'pseas', 'ex', 'tree', 'annual']].to_parquet(f'data/h6_units_{kind}.parquet')
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 500); pd.set_option('display.max_colwidth', 100)
H1 = pd.DataFrame(H1); H1.to_csv('results/h1.tsv', sep='\t', index=False); print(H1.round(3).to_string())
H6 = pd.DataFrame(H6); H6.to_csv('results/h6.tsv', sep='\t', index=False); print(H6.round(2).to_string())
