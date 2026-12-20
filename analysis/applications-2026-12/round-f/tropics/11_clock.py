"""POST HOC follow-up of H1 and H6 (rate definition of the flowering phase).
(1) Alignment of flowering between two cells of a species, by whether the cells share the sun (hemisphere) and the rain phase.
(2) Within-species concentration of flowering phases on the solar calendar against the rain calendar.
(3) Which cells and species carry the large rain offsets; robustness to islands and imprecise phases.
(4) H6 as a share: units flowering in the wet half of the year (within 3 months of the rain peak), woody against herbaceous.
Writes results/clock_pairs.tsv, results/clock_within.tsv, results/h6_wethalf.tsv, results/clock_top.tsv."""
import numpy as np, pandas as pd
from tlib import *
rng = np.random.default_rng(13)
U = units('rate'); T = U[(U.alat < 23) & (U.pseas >= 0.2) & (U.ex > 0.1)].copy(); T['solar'] = (T.ph + np.where(T.hemi < 0, 6, 0)) % 12; T['rainrel'] = wrap(T.ph - T.pphase)
out = []
for sp, g in T.groupby('sp'):
    k = len(g)
    if k < 2: continue
    i, j = np.triu_indices(k, 1); a = g.iloc[i]; b = g.iloc[j]
    out.append(pd.DataFrame(dict(sp=sp, k=k, same=(a.hemi.values == b.hemi.values), dR=np.abs(wrap(b.pphase.values - a.pphase.values)), dF=np.abs(wrap(b.ph.values - a.ph.values)), woody=g.woody.iloc[0], sd=np.maximum(a.rphase_sd.values, b.rphase_sd.values),
                                 isl=((a.lon.values < -150) | (b.lon.values < -150)), c1=a.cy.values * 1000 + a.cx.values, c2=b.cy.values * 1000 + b.cx.values, reg=g.reg.iloc[0], taxon=g.taxon.iloc[0], dlat=np.abs(a.lat.values - b.lat.values))))
P = pd.concat(out, ignore_index=True); P['w'] = 1 / (P.k - 1); P['al'] = np.cos(P.dF * 2 * np.pi / 12)
def stat(z): return (z.w * z.al).sum() / z.w.sum(), (z.w * z.dF).sum() / z.w.sum()
R = []
types = {'same hemisphere, rain within 1 month': P.same & (P.dR < 1), 'same hemisphere, rain 1-2 months apart': P.same & (P.dR >= 1) & (P.dR < 2), 'same hemisphere, rain 2-6 months apart': P.same & (P.dR >= 2), 'same hemisphere, rain 3-6 months apart': P.same & (P.dR >= 3),
         'across the equator, rain within 2 months': ~P.same & (P.dR < 2), 'across the equator, rain 2-4 months apart': ~P.same & (P.dR >= 2) & (P.dR < 4), 'across the equator, rain 4-6 months apart': ~P.same & (P.dR >= 4)}
for sub, mk0 in [('all', P.sp > 0), ('woody', P.woody == 1), ('herb', P.woody == 0), ('phase SD < 0.75 month', P.sd < .75), ('without Pacific islands', ~P.isl), ('cells >= 4 degrees of latitude apart', P.dlat >= 4), ('cells < 6 degrees of latitude apart', P.dlat < 6)]:
    for nm, mk in types.items():
        z = P[mk & mk0]
        if z.sp.nunique() < 10: continue
        s0 = stat(z); spp = z.sp.unique(); gi = {s: g for s, g in z.groupby('sp')}; bs = np.array([stat(pd.concat([gi[s] for s in rng.choice(spp, len(spp))])) for _ in range(300)])
        R.append(dict(subset=sub, pair_type=nm, pairs=len(z), species=len(spp), alignment=s0[0], al_lo=np.quantile(bs[:, 0], .025), al_hi=np.quantile(bs[:, 0], .975), mean_abs_shift_months=s0[1], sh_lo=np.quantile(bs[:, 1], .025), sh_hi=np.quantile(bs[:, 1], .975), mean_rain_offset=(z.w * z.dR).sum() / z.w.sum()))
R = pd.DataFrame(R); R.to_csv('results/clock_pairs.tsv', sep='\t', index=False); pd.set_option('display.width', 250); pd.set_option('display.max_rows', 300); print(R.round(2).to_string())
# (3) who carries the large offsets
z = P[P.same & (P.dR >= 2)]; top = z.groupby('taxon').agg(pairs=('dF', 'size'), mean_shift=('dF', 'mean'), mean_offset=('dR', 'mean'), woody=('woody', 'first'), reg=('reg', 'first')).sort_values('pairs', ascending=False); top.to_csv('results/clock_top.tsv', sep='\t'); print(top.head(40).to_string())
cc = pd.concat([z.c1, z.c2]).value_counts().head(15); print({(int(np.floor(c / 1000 + .5)) * 2 + 1, int(c - np.floor(c / 1000 + .5) * 1000) * 2 + 1): n for c, n in cc.items()})
# (2) within-species concentration on the two calendars
W = []
for sp, g in T.groupby('sp'):
    if len(g) < 3: continue
    W.append(dict(sp=sp, n=len(g), woody=g.woody.iloc[0], both=g.hemi.nunique() == 2, R_solar=cmean(g.solar.values)[1], R_rain=cmean(g.rainrel.values)[1], R_calendar=cmean(g.ph.values)[1], rain_spread=1 - cmean(g.pphase.values + np.where(g.hemi < 0, 6, 0))[1]))
W = pd.DataFrame(W); W['d'] = W.R_solar - W.R_rain; O = []
for nm, z in [('all species with >= 3 cells', W), ('woody', W[W.woody == 1]), ('herb', W[W.woody == 0]), ('rain phases spread (1 - R > 0.1)', W[W.rain_spread > .1]), ('rain phases spread, woody', W[(W.rain_spread > .1) & (W.woody == 1)]), ('rain phases spread, herb', W[(W.rain_spread > .1) & (W.woody == 0)]), ('species on both sides of the equator', W[W.both])]:
    if len(z) < 10: continue
    bs = [z.d.values[rng.integers(0, len(z), len(z))].mean() for _ in range(2000)]
    O.append(dict(set=nm, species=len(z), R_solar=z.R_solar.mean(), R_rain=z.R_rain.mean(), R_calendar=z.R_calendar.mean(), diff_solar_minus_rain=z.d.mean(), lo=np.quantile(bs, .025), hi=np.quantile(bs, .975), share_solar_tighter=(z.d > 0).mean()))
O = pd.DataFrame(O); O.to_csv('results/clock_within.tsv', sep='\t', index=False); print(O.round(3).to_string())
# (4) H6 as a share of units flowering in the wet half
Z = U[(U.alat < 23) & (U.pseas >= 0.4) & (U.ex > 0.1) & U.woody.notna()].copy(); Z['d'] = wrap(Z.ph - Z.pphase); Z['wet'] = (Z.d.abs() < 3).astype(float); Z['after'] = ((Z.d >= 0) & (Z.d < 3)).astype(float); H = []
for nm, z in [('all', Z), ('Americas', Z[Z.reg == 'Americas']), ('AsiaAus', Z[Z.reg == 'AsiaAus']), ('Africa', Z[Z.reg == 'Africa']), ('rain seasonality >= 0.6', Z[Z.pseas >= .6]), ('trees (WCVP life form) against herbs', Z[(Z.tree == 1) | (Z.woody == 0)])]:
    for col in ['woody', 'ph_woody']:
        z2 = z.dropna(subset=[col, 'family'])
        if (z2[col] == 1).sum() < 15 or (z2[col] == 0).sum() < 15: continue
        r1 = fe_ols(z2, 'wet', [col], None, 'block'); r2 = fe_ols(z2, 'wet', [col], 'family', 'block'); r3 = fe_ols(z2, 'wet', [col], 'genus', 'block')
        H.append(dict(subset=nm, growth_form='flora/curated/WCVP' if col == 'woody' else 'predicted from photographs', wet_half_woody=z2[z2[col] == 1].wet.mean(), wet_half_herb=z2[z2[col] == 0].wet.mean(), diff=r1[col], lo=r1[col + '_lo'], hi=r1[col + '_hi'], within_family=r2[col], wf_lo=r2[col + '_lo'], wf_hi=r2[col + '_hi'],
                      within_genus=r3[col], wg_lo=r3[col + '_lo'], wg_hi=r3[col + '_hi'], n_woody=int((z2[col] == 1).sum()), n_herb=int((z2[col] == 0).sum()), species=z2.sp.nunique(), blocks=z2.block.nunique()))
H = pd.DataFrame(H); H.to_csv('results/h6_wethalf.tsv', sep='\t', index=False); print(H.round(3).to_string())
h = np.histogram(Z[Z.woody == 1].d, bins=np.arange(-6, 6.01, 1))[0]; h2 = np.histogram(Z[Z.woody == 0].d, bins=np.arange(-6, 6.01, 1))[0]; pd.DataFrame(dict(month_from_rain_peak=np.arange(-6, 6) + .5, woody=h / h.sum(), herb=h2 / h2.sum())).to_csv('results/h6_hist.tsv', sep='\t', index=False); print((h / h.sum()).round(3), (h2 / h2.sum()).round(3))
