"""Step 7. Calendar definition: flowering share of photographs in autumn (Sep-Nov) and winter (Dec-Feb; southern hemisphere shifted by six
months) for species x cells whose main season (90% window) does not touch these months and for which the months lie in the late half of the
off-season (so flowers there are not an early start of the next season). Temperature = anomaly of the same three months (CRU TS 4.10).
Detector scores (all photographs) and human annotations (annotated observations only) through the same code. Writes results/calendar.tsv, data/cal_units.parquet."""
import numpy as np, pandas as pd, lib
rng = np.random.default_rng(11); rows = []
W = pd.read_parquet('data/windows_v50q90.parquet'); W = W[W.L <= 180].copy(); M = pd.read_parquet('data/pairmeta.parquet')[['pair', 'family', 'growth', 'annual', 'status', 'taxon']]
W['south'] = W.cy < 0; W['latc'] = W.cy * 2 + 1; W['zone'] = np.where(W.latc >= 30, 'N 30-65', np.where(W.latc > 0, 'N 23-30', 'S 23-60'))
# phase and distance of each calendar month (mid-day) for each pair
mid = np.array([15, 46, 74, 105, 135, 166, 196, 227, 258, 288, 319, 349]); ph = np.zeros((len(W), 12), np.int8); aft = np.zeros((len(W), 12), np.int16)
for m in range(12):
    _, p, a, _ = lib.position(np.full(len(W), mid[m] + 1), np.full(len(W), 2015), W.s.values, W.L.values); ph[:, m] = p; aft[:, m] = a
T, ct = lib.grid('tmp')
PER = {'autumn': [8, 9, 10], 'winter': [11, 0, 1]}                                  # northern months; southern cells use months + 6
def build(o, flags):
    """o: observations with pair, year, doy and boolean flag columns -> units pair x period x period-year with n and k per flag."""
    o = o.merge(W[['pair', 'south']], on='pair'); mo = np.minimum((o.doy.values - 1) // 30.4375, 11).astype(int); t = o.year.values.astype(int) * 12 + mo
    nt = t + np.where(o.south.values, 6, 0); o['nm'] = nt % 12; o['ny'] = nt // 12; o['cm'] = mo
    out = []
    for per, months in PER.items():
        x = o[o.nm.isin(months)].copy(); x['py'] = x.ny - ((x.nm < 6) & (per == 'winter'))             # winter: Jan and Feb belong to the year of the December before
        g = x.groupby(['pair', 'py']).agg(n=('nm', 'size'), **{f: (f, 'sum') for f in flags}).reset_index(); g['period'] = per; out.append(g)
    return pd.concat(out, ignore_index=True)
def finish(g):
    g = g.merge(W[['pair', 'sp', 'cy', 'cx', 's', 'L', 'south', 'zone']], on='pair').merge(M, on='pair', how='left'); pi = pd.Series(np.arange(len(W)), index=W.pair.values)[g.pair.values].values
    ok = np.ones(len(g), bool); gap = np.zeros(len(g)); Ta = np.zeros(len(g)); Tc = np.zeros(len(g)); good = np.ones(len(g), bool)
    i = (g.cy.values + 45).clip(0, 89); j = (g.cx.values + 90).clip(0, 179)
    for per, months in PER.items():
        r = (g.period == per).values
        for q, nm in enumerate(months):
            cm = np.where(g.south.values, (nm + 6) % 12, nm)                                           # real calendar month
            ok &= ~r | (ph[pi, cm] == 1)
            if q == 0: gap = np.where(r, aft[pi, cm] - 15, gap)                                        # days from the season end to the start of the period
            ny = g.py.values + (1 if (per == 'winter' and q > 0) else 0); yy = np.where(g.south.values, (ny * 12 + nm - 6) // 12, ny)   # real calendar year (southern cells: six months earlier)
            tt = (yy - 1990) * 12 + cm; gd = (tt >= 0) & (tt < T.shape[0]); good &= ~r | gd; tt = tt.clip(0, T.shape[0] - 1)
            Ta += np.where(r, (T[tt, i, j] - ct[cm, i, j]) / 3, 0); Tc += np.where(r, ct[cm, i, j] / 3, 0)
    g['T'] = Ta; g['Tclim'] = Tc; g['gap'] = gap; g['yr'] = g.py - 2016.5
    last = np.where(g.south.values, np.where(g.period == 'autumn', 2025, 2025), np.where(g.period == 'winter', 2024, 2025))    # last complete period-year: N winter 2024/25; S autumn (Mar-May 2025 -> py 2025), S winter (Jun-Aug 2025 -> py 2025)
    first = np.where(g.south.values, 2009, 2008)
    return g[ok & good & (g.py >= first) & (g.py <= last) & np.isfinite(g['T'])].copy()
def fit(z, tag, kcol, source, xs=('T', 'yr'), yearfe=False, minn=5, minyears=5, store=True):
    z = z[z.n >= minn]; z = z[z.groupby(['pair', 'period']).py.transform('count') >= minyears]
    if z.sp.nunique() < 20 or len(z) < 200: return None
    X = z[list(xs)].values.astype(float); grp = z.pair.values.astype(np.int64) * 2 + (z.period == 'winter').values
    if yearfe:
        D = pd.get_dummies(z.zone + '_' + z.period + '_' + z.py.astype(str), drop_first=True).values.astype(float); D = D[:, D.sum(0) >= 20]; X = np.column_stack([X[:, [0]], D]); xs = (xs[0], 'zone x period x year effects')
    out = dict(source=source, test=tag, covariates='+'.join(xs), units=len(z), pairs=z.pair.nunique(), species=z.sp.nunique(), photos=int(z.n.sum()), share=z[kcol].sum() / z.n.sum())
    try:
        b, se, nu, ng = lib.cpois(z[kcol].values, z.n.values, X, grp, lib.clus(z)); out.update(ratio_per_C=np.exp(b[0]), ratio_lo=np.exp(b[0] - 1.96 * se[0]), ratio_hi=np.exp(b[0] + 1.96 * se[0]), units_informative=nu)
        if not yearfe and 'yr' in xs: out['trend_per_year'] = b[list(xs).index('yr')]; out['trend_se'] = se[list(xs).index('yr')]
    except Exception as ex: out['err'] = str(ex)[:50]
    b2, se2 = lib.lpm(z[kcol].values, z.n.values, X, grp, lib.clus(z)); out.update(points_per_C=100 * b2[0], points_lo=100 * (b2[0] - 1.96 * se2[0]), points_hi=100 * (b2[0] + 1.96 * se2[0]))
    if store: rows.append(out)
    return out
def battery(g, kcol, source, full=True):
    for per in ['autumn', 'winter']:
        x = g[g.period == per]
        fit(x, f'{per}, all zones', kcol, source); fit(x, f'{per}, all zones', kcol, source, yearfe=True)
        for zn in ['N 30-65', 'S 23-60']: fit(x[x.zone == zn], f'{per}, {zn}', kcol, source); fit(x[x.zone == zn], f'{per}, {zn}', kcol, source, yearfe=True)
        if not full: continue
        N = x[x.zone == 'N 30-65']
        fit(N[N.gap >= 60], f'{per}, N 30-65, season ended 60 days or more before the period (second flowering)', kcol, source); fit(N[N.gap < 60], f'{per}, N 30-65, season ended less than 60 days before (extension)', kcol, source)
        fit(N[N.gap >= 60], f'{per}, N 30-65, season ended 60 days or more before', kcol, source, yearfe=True); fit(N[N.gap < 60], f'{per}, N 30-65, season ended less than 60 days before', kcol, source, yearfe=True)
        for lo, hi in [(-40, 0), (0, 5), (5, 10), (10, 15), (15, 40)]: fit(N[(N.Tclim >= lo) & (N.Tclim < hi)], f'{per}, N 30-65, normal temperature of the period {lo} to {hi} C', kcol, source)
        for col in ['growth', 'status']:
            for val, gg in N.groupby(col): fit(gg, f'{per}, N 30-65, {col}: {val}', kcol, source)
        for val, lab in [(1.0, 'annual'), (0.0, 'perennial')]: fit(N[N.annual == val], f'{per}, N 30-65, life cycle: {lab}', kcol, source)
        for mn in [10, 20]: fit(x, f'{per}, all zones, at least {mn} photographs per unit', kcol, source, minn=mn)
        fit(x, f'{per}, trend only, all zones', kcol, source, xs=('yr',))
        # shuffled years
        z = x[x.n >= 5]; z = z[z.groupby('pair').py.transform('count') >= 5].sort_values('pair').reset_index(drop=True); gi = pd.factorize(z.pair)[0]; null = []
        for _ in range(200):
            zz = z.copy(); zz['T'] = z['T'].values[np.lexsort((rng.random(len(z)), gi))]; r = fit(zz, '', kcol, source, store=False); null.append(r['ratio_per_C'])
        rows.append(dict(source=source, test=f'{per}, all zones, shuffled years (200 draws): mean and 2.5-97.5 percentiles', covariates='T+yr', units=len(z), species=z.sp.nunique(), ratio_per_C=np.mean(null), ratio_lo=np.quantile(null, .025), ratio_hi=np.quantile(null, .975)))
        # equal numbers
        eq = []
        for _ in range(20):
            zz = z.copy(); zz['k5'] = rng.hypergeometric(zz[kcol].values, zz.n.values - zz[kcol].values, 5); zz['n'] = 5; r = fit(zz, '', 'k5', source, store=False); eq.append((r['ratio_per_C'], r['ratio_lo'], r['ratio_hi']))
        eq = np.mean(eq, 0); rows.append(dict(source=source, test=f'{per}, all zones, equal numbers (5 photographs per unit, mean of 20 draws)', covariates='T+yr', units=len(z), species=z.sp.nunique(), ratio_per_C=eq[0], ratio_lo=eq[1], ratio_hi=eq[2]))
o = pd.read_parquet('data/obs_pairs.parquet', columns=['pair', 'year', 'doy', 'flower']); o = o[o.pair.isin(W.pair)]
o['k50'] = o.flower >= 50; o['k70'] = o.flower >= 70; o['k90'] = o.flower >= 90; o['k30'] = o.flower >= 30
g = finish(build(o, ['k30', 'k50', 'k70', 'k90'])); del o; g.to_parquet('data/cal_units.parquet', index=False)
print('detector units', len(g), g.groupby(['period', 'zone']).agg(units=('n', 'size'), pairs=('pair', 'nunique'), species=('sp', 'nunique'), photos=('n', 'sum'), flowering=('k50', 'sum')).to_string(), flush=True)
battery(g, 'k50', 'detector, score >= 0.5'); battery(g, 'k90', 'detector, score >= 0.9', full=False); battery(g, 'k30', 'detector, score >= 0.3', full=False)
try:
    a = pd.read_parquet('data/annot_pos.parquet', columns=['pair', 'year', 'doy', 'h_flower', 'h_none', 'det']); ga = finish(build(a, ['h_flower', 'det', 'h_none'])); ga.to_parquet('data/cal_units_annot.parquet', index=False)
    battery(ga, 'h_flower', 'human annotations', full=False); battery(ga, 'det', 'detector on the annotated observations', full=False)
    for per in ['autumn', 'winter']:
        x = ga[ga.period == per]; fit(x, f'{per}, all zones, at least 3 annotated and 4 years', 'h_flower', 'human annotations', minn=3, minyears=4); fit(x, f'{per}, all zones, at least 3 annotated and 4 years', 'h_flower', 'human annotations', minn=3, minyears=4, yearfe=True)
    # photographs without annotation
    gu = g.merge(ga[['pair', 'py', 'period', 'n', 'det']].rename(columns={'n': 'na', 'det': 'ka'}), on=['pair', 'py', 'period'], how='left').fillna({'na': 0, 'ka': 0}); gu['n'] = (gu.n - gu.na).astype(int); gu['k50'] = (gu.k50 - gu.ka).clip(lower=0).astype(int)
    battery(gu, 'k50', 'detector, photographs without human annotation', full=False)
except FileNotFoundError: print('no annotations yet')
R = pd.DataFrame(rows); R.to_csv(lib.OUT + 'calendar.tsv', sep='\t', index=False, float_format='%.4f')
for _, r in R.iterrows(): print(f"{r.source}|{r.test[:95]}|{r.covariates[:12]}|{r.units}|{r.species}|{r.get('share', np.nan):.3f}|{r.ratio_per_C:.3f} ({r.ratio_lo:.3f},{r.ratio_hi:.3f})|{r.get('points_per_C', np.nan):.2f}|trend {r.get('trend_per_year', np.nan):.3f}")
