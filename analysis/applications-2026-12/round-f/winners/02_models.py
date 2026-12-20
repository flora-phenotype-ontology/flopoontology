"""All pre-registered models (hypotheses.md). Usage: TMPDIR=./tmp python 02_models.py main|rep|placebo|perm
main: M0-M3 and robustness for H1-H6 -> results/main.tsv;  rep: replication subsets -> results/rep.tsv
placebo: climate shuffled among years within species x cell (20 draws) -> results/placebo.tsv
perm: species-level labels permuted among species within family (500 draws) -> results/perm.tsv"""
import sys, os, time, numpy as np, pandas as pd, lib2
from scipy.special import gammaln
stage = sys.argv[1]; os.makedirs('results', exist_ok=True); rng = np.random.default_rng(20261220); T = 'anomT'
g = lib2.load()
tr = pd.read_csv(lib2.R + 'local-corpora/trait-vision/applications/species-traits.tsv', sep='\t', usecols=['taxon', 'growth', 'annual']).drop_duplicates('taxon'); g = g.merge(tr, on='taxon', how='left')
g['form'] = np.where(g.annual == 1, 'annual', np.where(g.growth == 'woody', 'woody', np.where((g.growth == 'herb') & (g.annual == 0), 'perennial herb', None)))
# ---- species-level groups
g['nat_else'] = (g.glonaf_regions > 0).astype(float); g['lglon'] = np.log1p(g.glonaf_regions)
cat = g.category.fillna('none'); g['thr'] = cat.isin(['VU', 'EN', 'CR', 'EW']).astype(float); g['nt'] = cat.isin(['NT', 'LR/nt', 'LR/cd']).astype(float); g['lc'] = cat.isin(['LC', 'LR/lc']).astype(float); g['unass'] = 1 - g.thr - g.nt - g.lc
# ---- occupancy trends (H5), from counts of all photographs; never from flowering dates
A = pd.read_parquet('spcell.parquet'); C = pd.read_parquet('cells.parquet'); A = A.merge(C, on=['cy', 'cx']); A = A[(A.N_early >= 200) & (A.N_late >= 200)].copy()
inunit = g[['sp', 'cy', 'cx']].drop_duplicates().assign(u=1); A = A.merge(inunit, on=['sp', 'cy', 'cx'], how='left'); A['u'] = A.u.fillna(0)
def trends(A, suf):
    n = A.N_early + A.N_late; A = A.assign(ad=A.late * (A.N_early - A.early) / n, bc=(A.N_late - A.late) * A.early / n)
    m = np.minimum(A.N_early, A.N_late).values.astype(float)
    def pdet(k, N): k = k.values.astype(float); N = N.values.astype(float); return 1 - np.exp(gammaln(N - k + 1) + gammaln(N - m + 1) - gammaln(N + 1) - gammaln(np.maximum(N - k - m, 0) + 1)) * (N - k >= m)
    A = A.assign(pe=pdet(A.early, A.N_early), pl=pdet(A.late, A.N_late)); s = A.groupby('sp')[['ad', 'bc', 'early', 'late', 'pe', 'pl']].sum()
    o = pd.DataFrame(index=s.index); ok = (s.early + s.late >= 50) & (s.ad > 0) & (s.bc > 0); o['mh' + suf] = np.where(ok, np.log(s.ad.where(ok, 1) / s.bc.where(ok, 1)), np.nan)
    ok2 = (s.pe + s.pl) >= 5; o['occ' + suf] = np.where(ok2, np.log((s.pl + .5) / (s.pe + .5)), np.nan); return o
TR = trends(A, '').join(trends(A[A.nat >= A.intro], '_nat'), how='left').join(trends(A[A.u == 0], '_out'), how='left'); TR.to_csv('results/species_trends.tsv', sep='\t'); g = g.merge(TR.reset_index(), on='sp', how='left')
# ---- position in the species' thermal range (H6)
clim = np.nanmean(np.load(lib2.SENS + 'cru2_tmp.npy')[12:372].reshape(30, 12, 90, 180), (0, 1)); B = pd.read_parquet('spcell.parquet'); B = B[B.n_all >= 5].copy()
B['matc'] = clim[(B.cy.values + 45).clip(0, 89), (B.cx.values + 90).clip(0, 179)]; B['alat'] = np.abs(B.cy * 2 + 1); B = B.dropna(subset=['matc'])
q = B.groupby('sp').agg(t05=('matc', lambda x: np.quantile(x, .05)), t95=('matc', lambda x: np.quantile(x, .95)), l05=('alat', lambda x: np.quantile(x, .05)), l95=('alat', lambda x: np.quantile(x, .95)), ncell=('matc', 'size')).reset_index()
g = g.merge(q, on='sp', how='left'); g['matc'] = clim[(g.cy.values + 45).clip(0, 89), (g.cx.values + 90).clip(0, 179)]
g['pos'] = np.where((g.t95 - g.t05 >= 4) & (g.ncell >= 8), (g.matc - g.t05) / (g.t95 - g.t05), np.nan); g['plat'] = np.where((g.l95 - g.l05 >= 6) & (g.ncell >= 8), (np.abs(g.cy * 2 + 1) - g.l05) / (g.l95 - g.l05), np.nan)
N = lib2.north(g); S = lib2.south(g)
# ---- model specifications: name -> (subset, builder of interaction columns, target terms)
def add(z, **cols):
    z = z.copy()
    for k, v in cols.items(): z[k] = v(z)
    return z
def zs(x): return (x - x.mean()) / x.std()
def spz(z, col):                                                # standardise a species-level column over species
    s = z.groupby('sp')[col].first(); return z.sp.map((s - s.mean()) / s.std())
SPEC = {
 'H1 same species, introduced vs native cell': dict(sub=lambda z: z[z.intro_cell.notna()], build=lambda z: add(z, T_intro=lambda d: d[T] * d.intro_cell), terms=['T_intro'], models=['M1s', 'M1sd', 'M0s']),
 'H2 introduced vs native species': dict(sub=lambda z: z[z.intro_cell.notna()], build=lambda z: add(z, T_intro=lambda d: d[T] * d.intro_cell), terms=['T_intro'], models=['M0', 'M1', 'M2', 'M3']),
 'H2 dose: naturalised (GloNAF) / introduced not in GloNAF': dict(sub=lambda z: z[z.intro_cell.notna()], build=lambda z: add(z, T_intro_glonaf=lambda d: d[T] * d.intro_cell * d.nat_else, T_intro_other=lambda d: d[T] * d.intro_cell * (1 - d.nat_else)), terms=['T_intro_glonaf', 'T_intro_other'], models=['M1', 'M2']),
 'H3 native units: naturalised elsewhere (binary)': dict(sub=lambda z: z[z.intro_cell == 0], build=lambda z: add(z, T_natelse=lambda d: d[T] * d.nat_else), terms=['T_natelse'], models=['M0', 'M1', 'M2', 'M3'], perm='nat_else'),
 'H3 native units: per unit log(1 + GloNAF regions)': dict(sub=lambda z: z[z.intro_cell == 0], build=lambda z: add(z, T_lglon=lambda d: d[T] * d.lglon), terms=['T_lglon'], models=['M1', 'M2', 'M3'], perm='lglon'),
 'H4 native units: threatened / near threatened vs least concern': dict(sub=lambda z: z[z.intro_cell == 0], build=lambda z: add(z, T_thr=lambda d: d[T] * d.thr, T_nt=lambda d: d[T] * d.nt, T_unass=lambda d: d[T] * d.unass), terms=['T_thr', 'T_nt'], models=['M0', 'M1', 'M2'], perm=['thr', 'nt', 'lc', 'unass']),
 'H6 thermal position (0 cold edge, 1 warm edge), native units': dict(sub=lambda z: z[(z.intro_cell == 0) & z.pos.notna()], build=lambda z: add(z, T_pos=lambda d: d[T] * d.pos, T_posbar=lambda d: d[T] * d.groupby('sp').pos.transform('mean')), terms=['T_pos'], models=['M0m', 'M1m', 'M1s', 'M1sd']),
 'H6 thermal position, all units': dict(sub=lambda z: z[z.pos.notna()], build=lambda z: add(z, T_pos=lambda d: d[T] * d.pos, T_posbar=lambda d: d[T] * d.groupby('sp').pos.transform('mean')), terms=['T_pos'], models=['M1m', 'M1s', 'M1sd']),
 'H6 poleward position (0 equatorward, 1 poleward), native units': dict(sub=lambda z: z[(z.intro_cell == 0) & z.plat.notna()], build=lambda z: add(z, T_plat=lambda d: d[T] * d.plat, T_posbar=lambda d: d[T] * d.groupby('sp').plat.transform('mean')), terms=['T_plat'], models=['M1m', 'M1s', 'M1sd']),
}
for col, lab in [('mh', 'relative reporting (Mantel-Haenszel), all cells'), ('occ', 'rarefied occupancy, all cells'), ('mh_nat', 'relative reporting, native cells'), ('occ_nat', 'rarefied occupancy, native cells'), ('mh_out', 'relative reporting, cells without a timing unit of the species')]:
    SPEC[f'H5 native units: per SD of occupancy trend [{lab}]'] = dict(sub=lambda z, c=col: z[(z.intro_cell == 0) & z[c].notna()], build=lambda z, c=col: add(z, T_trend=lambda d: d[T] * spz(d, c)), terms=['T_trend'], models=['M0', 'M1', 'M2', 'M3'] if col in ('mh', 'occ') else ['M1', 'M2'], perm=col)
def model(z, m, terms, y='q10'):
    extra = [c for c in ['T_posbar', 'T_unass'] if c in z.columns]; xs = list(terms) + extra
    if m == 'M0': return lib2.fit(z, y, [T] + xs + ['anomP', 'yr', 'logn', 'logeff'], fe=('gid',))
    if m == 'M0m': return lib2.fit(add(z, T_Tpre=lambda d: d[T] * (d.Tpre - d.Tpre.mean()), T_sd=lambda d: d[T] * (d.sdT - d.sdT.mean())), y, [T] + xs + ['T_Tpre', 'T_sd', 'anomP', 'yr', 'logn', 'logeff'], fe=('gid',))
    if m == 'M0s': return lib2.fit(add(z, T_Eur=lambda d: d[T] * (d.cont == 'EurWAs'), T_EAs=lambda d: d[T] * (d.cont == 'EAs'), T_Tpre=lambda d: d[T] * (d.Tpre - d.Tpre.mean()), T_sd=lambda d: d[T] * (d.sdT - d.sdT.mean())), y, xs + ['T_Eur', 'T_EAs', 'T_Tpre', 'T_sd', 'anomP', 'yr', 'logn', 'logeff'], fe=('gid',), slopes=('sp',))
    if m in ('M1', 'M1m'): return lib2.fit(z, y, [T] + xs + ['logn'])
    if m == 'M2': return lib2.fit(z, y, xs + ['logn'], slopes=('dcls', 'family'))
    if m == 'M3': return lib2.fit(z, y, xs + ['logn'], slopes=('dcls', 'genus'))
    if m == 'M1s': return lib2.fit(z, y, [c for c in xs if c != 'T_posbar'] + ['logn'], slopes=('sp',))
    if m == 'M1sd': return lib2.fit(z, y, [c for c in xs if c != 'T_posbar'] + ['logn'], slopes=('sp', 'dcls'))
NAME = {'M0': 'M0 species x cell effects, rain, year, n, effort', 'M0m': 'M0 + anomaly x normal preseason temperature and its SD', 'M0s': 'M0 + species-specific slopes, anomaly x continent, x preseason temperature, x SD',
        'M1': 'M1 + cell x year effects', 'M1m': 'M1 + cell x year effects, species-mean position', 'M2': 'M2 = M1 + slopes by flowering-date class and family', 'M3': 'M3 = M1 + slopes by flowering-date class and genus',
        'M1s': 'M1 + species-specific slopes', 'M1sd': 'M1 + species-specific and date-class slopes'}
sp_shuf_sdT = lambda z: z.assign(sdT=z.groupby('gid').anomT.transform('std'))
rows = []
def run(z0, tag, spec, models=None, y='q10', **kw):
    z = spec['build'](spec['sub'](z0))
    for m in models or spec['models']:
        t0 = time.time()
        try: r = model(z, m, spec['terms'], y)
        except Exception as e: print('FAILED', tag, m, repr(e), flush=True); continue
        for t in spec['terms']:
            d = z[z[t] != 0]; rows.append(lib2.row(tag, r, t, model=NAME[m], outcome=y, species_in_group=d.sp.nunique(), units_in_group=len(d), **kw))
        print(f'{time.time() - t0:5.0f}s', tag, '|', m, '|', y, {t: (round(r["b"][t], 2), round(r["se"][t], 2)) for t in spec['terms']}, r['units'], flush=True)
def save(f): pd.DataFrame(rows).to_csv(f, sep='\t', index=False)
PRIMARY = {k: ('M1s' if k.startswith(('H1', 'H6')) else 'M2') for k in SPEC}
if stage == 'main':
    print('units north', len(N), 'species', N.sp.nunique(), '| status: native', int((N.intro_cell == 0).sum()), 'introduced', int((N.intro_cell == 1).sum()), 'unknown', int(N.intro_cell.isna().sum()))
    x = N.dropna(subset=['intro_cell']).groupby('sp').intro_cell.agg(['min', 'max']); print('species native only', int((x['max'] == 0).sum()), 'introduced only', int((x['min'] == 1).sum()), 'both', int((x['min'] != x['max']).sum()))
    s1 = N[N.intro_cell == 0].drop_duplicates('sp'); print('native-unit species:', len(s1), '| in GloNAF', int(s1.nat_else.sum()), '| threatened', int(s1.thr.sum()), 'NT', int(s1.nt.sum()), 'LC', int(s1.lc.sum()), '| trend mh', int(s1.mh.notna().sum()), 'occ', int(s1.occ.notna().sum()), '| position', int(s1.pos.notna().sum()), flush=True)
    for k, s in SPEC.items():
        run(N, k, s); save('results/main.tsv')
    for k, s in SPEC.items():                                   # robustness on the primary model
        m = [PRIMARY[k]]; run(N, k + ' | equal numbers', s, m, y='s10_q10'); run(N[N.n >= 20], k + ' | units with 20+ flowering photographs', s, m); save('results/main.tsv')
    for f in ['annual', 'perennial herb', 'woody']:
        run(N[N.form == f], f'H2 introduced vs native species | flora growth form: {f}', SPEC['H2 introduced vs native species'], ['M1', 'M2']); save('results/main.tsv')
if stage == 'rep':
    half = pd.Series(rng.integers(0, 2, g.sp.max() + 1)); SUB = {'North America': N[N.cont == 'NAm'], 'Europe and western Asia': N[N.cont == 'EurWAs'], 'eastern Asia': N[N.cont == 'EAs'], 'season years to 2021': N[N.py <= 2021], 'season years from 2022': N[N.py >= 2022],
           'southern hemisphere 23-60 S': S, 'random half A of species': N[half[N.sp].values == 0], 'random half B of species': N[half[N.sp].values == 1]}
    for nm, z in SUB.items():
        for k, s in SPEC.items():
            if 'all units' in k or 'poleward' in k or '_nat' in str(s.get('perm')) or '_out' in str(s.get('perm')): continue
            run(z, k, s, [PRIMARY[k]], subset=nm); save('results/rep.tsv')
if stage == 'placebo':
    for d in range(20):
        zp = sp_shuf_sdT(lib2.shuffle_years(N, [T, 'anomP'], rng))
        for k, s in SPEC.items():
            if 'all units' in k or 'poleward' in k or '_nat' in str(s.get('perm')) or '_out' in str(s.get('perm')): continue
            run(zp, k, s, [PRIMARY[k]], draw=d)
        save('results/placebo.tsv')
if stage == 'perm':
    ND = int(sys.argv[2]) if len(sys.argv) > 2 else 500; only = sys.argv[3] if len(sys.argv) > 3 else ''; tagf = sys.argv[4] if len(sys.argv) > 4 else 'all'
    for k, s in SPEC.items():
        if 'perm' not in s or '_nat' in str(s['perm']) or '_out' in str(s['perm']) or only not in k: continue
        pc = s['perm'] if isinstance(s['perm'], list) else [s['perm']]; z0 = s['sub'](N); sv = z0.groupby('sp')[pc + ['family']].first(); fam = sv.family.values; idx = np.arange(len(sv))
        for d in range(ND):
            o = np.lexsort((rng.random(len(sv)), fam)); src = np.empty(len(sv), int); src[np.argsort(fam, kind='stable')] = o      # shuffle species within family
            pv = pd.DataFrame(sv[pc].values[src], index=sv.index, columns=pc); zp = z0.drop(columns=pc).join(pv, on='sp')
            run(zp, k, dict(s, sub=lambda z: z), [PRIMARY[k]], draw=d)
            if d % 25 == 0: save(f'results/perm_{tagf}.tsv')
        save(f'results/perm_{tagf}.tsv')

if stage == 'm0fix':                                            # the two M0 variants that failed in the first run (missing column), nothing else changed
    for k in ['H1 same species, introduced vs native cell', 'H6 thermal position (0 cold edge, 1 warm edge), native units']:
        run(N, k, SPEC[k], ['M0s' if k.startswith('H1') else 'M0m'])
    save('results/main_m0fix.tsv')
if stage == 'posthoc':                                          # everything here was added after the main results were seen
    # (a) species- or status-specific drift over the years: add year x moderator to the primary model
    for k, s in SPEC.items():
        def b2(z, b=s['build'], terms=s['terms']):
            z = b(z)
            for t in terms: z['Y_' + t] = (z[t] / z[T]).replace([np.inf, -np.inf], np.nan).fillna(0) * z.yr
            return z
        z = b2(s['sub'](N)); m = PRIMARY[k]; xs = s['terms'] + ['Y_' + t for t in s['terms']] + [c for c in ['T_unass'] if c in z.columns] + ['logn']
        r = lib2.fit(z, 'q10', xs, slopes=('sp',) if m == 'M1s' else ('dcls', 'family'))
        for t in s['terms']: rows.append(lib2.row(k + ' | post hoc: + year x group', r, t, model=NAME[m], outcome='q10'))
        print(k, {t: (round(r['b'][t], 2), round(r['se'][t], 2)) for t in s['terms']}, flush=True)
    # (b) positive control of the design: woody against herbaceous species (flora value), native units; the earlier round found woody stronger by 0.67
    wl = g.lifeform_description.fillna('').str.lower(); g['woody_w'] = np.where(wl.str.contains('tree|shrub|liana|phanerophyte'), 1., np.where(wl == '', np.nan, 0.)); N = lib2.north(g)
    pc = dict(sub=lambda z: z[(z.intro_cell == 0) & z.growth.isin(['woody', 'herb'])], build=lambda z: add(z, T_woody=lambda d: d[T] * (d.growth == 'woody')), terms=['T_woody'])
    run(N, 'positive control (post hoc): woody vs herb, flora value, native units', pc, ['M0', 'M1'])
    pc2 = dict(sub=lambda z: z[(z.intro_cell == 0) & z.woody_w.notna()], build=lambda z: add(z, T_woody=lambda d: d[T] * d.woody_w), terms=['T_woody'])
    run(N, 'positive control (post hoc): woody vs not, WCVP life form, native units', pc2, ['M0', 'M1'])
    pc3 = dict(sub=lambda z: z[(z.intro_cell == 0)], build=lambda z: add(z, T_eric=lambda d: d[T] * (d.family == 'Ericaceae'), T_aster=lambda d: d[T] * (d.family == 'Asteraceae')), terms=['T_eric', 'T_aster'])
    run(N, 'positive control (post hoc): Ericaceae and Asteraceae against other families, native units', pc3, ['M0', 'M1'])
    # (c) H2 by WCVP life form and in eastern North America (the region of Gallinat et al. 2025)
    H2 = SPEC['H2 introduced vs native species']
    run(N[N.woody_w == 1], 'H2 post hoc: woody species (WCVP life form)', H2, ['M1', 'M2']); run(N[N.woody_w == 0], 'H2 post hoc: non-woody species (WCVP life form)', H2, ['M1', 'M2'])
    E = N[(N.lon > -100) & (N.lon < -30)]; run(E, 'H2 post hoc: eastern North America', H2, ['M1', 'M2']); run(E[E.woody_w == 1], 'H2 post hoc: eastern North America, woody (WCVP)', H2, ['M1', 'M2'])
    # (d) H1 and H2 with both hemispheres outside the tropics
    X = g[g.lat.abs() >= 23]; run(X, 'H1 post hoc: all extratropical units, both hemispheres', SPEC['H1 same species, introduced vs native cell'], ['M1s']); run(X, 'H2 post hoc: all extratropical units, both hemispheres', H2, ['M1', 'M2'])
    # (e) mean responses by group, for the figure (separate fits, M0)
    for nm, z in [('native units', N[N.intro_cell == 0]), ('introduced units', N[N.intro_cell == 1])]:
        r = lib2.fit(z, 'q10', [T, 'anomP', 'yr', 'logn', 'logeff'], fe=('gid',)); rows.append(lib2.row('mean response, M0, ' + nm, r, T, model=NAME['M0'], outcome='q10'))
    save('results/posthoc.tsv')
if stage == 'posthoc2':                                         # post hoc: do season sharpness and commonness explain the small H3 and H5 differences?
    for k in ['H3 native units: naturalised elsewhere (binary)', 'H3 native units: per unit log(1 + GloNAF regions)', 'H5 native units: per SD of occupancy trend [relative reporting (Mantel-Haenszel), all cells]', 'H2 introduced vs native species']:
        s = SPEC[k]; z = s['build'](s['sub'](N)); z['T_conc'] = z[T] * (z.conc - z.conc.mean()); z['T_lnn'] = z[T] * (np.log(z.nn) - np.log(z.nn).mean()); z['T_lall'] = z[T] * (np.log(z.n_all) - np.log(z.n_all).mean())
        for extra in (['T_conc'], ['T_conc', 'T_lnn', 'T_lall']):
            r = lib2.fit(z, 'q10', s['terms'] + extra + ['logn'], slopes=('dcls', 'family'))
            for t in s['terms'] + extra: rows.append(lib2.row(k + ' | post hoc: + anomaly x ' + ', '.join(extra), r, t, model=NAME['M2'], outcome='q10'))
            print(k, extra, {t: (round(r['b'][t], 2), round(r['se'][t], 2)) for t in s['terms'] + extra}, flush=True)
    save('results/posthoc2.tsv')
