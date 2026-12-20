"""H3 (rain effect on the flowering share along the moisture gradient), H4 (ENSO), H5 (temperature: timing shift from shares).
Weighted linear probability models with species x cell x calendar-month effects; errors clustered by 6-degree block x year.
Writes results/h3.tsv, results/h4.tsv, results/h5.tsv."""
import numpy as np, pandas as pd, statsmodels.api as sm, sys
rng = np.random.default_rng(11)
G = pd.read_parquet('data/ym.parquet'); S = pd.read_parquet('data/species.parquet')[['sp', 'family', 'woody', 'ph_woody']]; G = G.merge(S, on='sp', how='left')
se = pd.read_parquet('data/season.parquet')[['sp', 'cy', 'cx', 'excess']]; G = G.merge(se, on=['sp', 'cy', 'cx'], how='left')
G['alat'] = G.lat.abs(); G['yr'] = G.year - 2020.0
G['TxS'] = G.aT * G.slope; G['PxS'] = G.lP * G.slope; G['TmnxS'] = G.aTmn * G.slope
def demean(z, cols, fes, w, iters=30):
    x = z[cols].astype('float64').copy(); ww = z[w].values.astype('float64')
    for it in range(iters if len(fes) > 1 else 1):
        for fe in fes:
            k = z[fe].values; sw = np.bincount(k, ww)
            for c in cols: v = x[c].values; x[c] = v - (np.bincount(k, ww * v) / sw)[k]
    return x
def fit(z, y, xs, fes=('gid', 'ry'), cl='by', w='A'):
    z = z.dropna(subset=[y] + xs).copy()
    for fe in fes: z[fe] = pd.factorize(z[fe])[0]
    z = z[z.groupby('gid')[y].transform('size') >= 2]
    for fe in fes: z[fe] = pd.factorize(z[fe])[0]
    if z.sp.nunique() < 20 or len(z) < 300: return None
    x = demean(z, [y] + xs, list(fes), w); keep = [c for c in xs if x[c].std() > 1e-10]; grp = pd.factorize(z[cl])[0]
    if grp.max() < 8: return None
    m = sm.WLS(x[y], x[keep], weights=z[w]).fit(cov_type='cluster', cov_kwds={'groups': grp}); ci = m.conf_int()
    r = dict(n=len(z), species=z.sp.nunique(), clusters=int(grp.max() + 1), blocks=z.block.nunique(), obs=int(z.A.sum()))
    for t in keep: r[t] = m.params[t]; r[t + '_lo'] = ci.loc[t, 0]; r[t + '_hi'] = ci.loc[t, 1]; r[t + '_p'] = m.pvalues[t]
    return r
def rows(out, tag, r, terms, scale=None, **kw):
    if r is None: out.append(dict(test=tag, term='(too few)', **kw)); return
    for t in terms:
        if t not in r: continue
        s = (scale or {}).get(t, 1.0); a, b, c = r[t] * s, r[t + '_lo'] * s, r[t + '_hi'] * s
        out.append(dict(test=tag, term=t, est=a, lo=min(b, c), hi=max(b, c), p=r[t + '_p'], units=r['n'], species=r['species'], clusters=r['clusters'], blocks=r['blocks'], obs=r['obs'], **kw))
def shuffle(z, cols):
    z = z.copy(); o = np.lexsort((rng.random(len(z)), z.gid.values)); s = np.argsort(z.gid.values, kind='stable'); z.iloc[s, [z.columns.get_loc(c) for c in cols]] = z.iloc[o][cols].values; return z
bands = {'N 30-65': (G.lat > 30) & (G.lat < 66), 'N 23-30': (G.lat > 22) & (G.lat < 30), 'N 0-23': (G.lat > 0) & (G.lat < 22), 'S 0-23': (G.lat < 0) & (G.lat > -22), 'S 23-30': (G.lat < -22) & (G.lat > -30), 'S 30-60': (G.lat < -30),
         'tropics': G.alat < 22, 'subtropics 23-30 N+S': (G.alat > 22) & (G.alat < 30)}
which = sys.argv[1:] or ['h5', 'h3', 'h4']
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 500); pd.set_option('display.max_colwidth', 80)
# ------------------------------------------------------------------ H5
if 'h5' in which:
    out = []; sc = {'TxS': -1.0, 'PxS': -np.log(2), 'TmnxS': -1.0}                 # days per C (negative = earlier); days per doubling of rain
    for nm, mk in bands.items():
        Z = G[mk & G.slope.notna()]
        for sub, z in [('seasonal (excess > 0.1)', Z[Z.excess > 0.1]), ('all species-cells', Z), ('slope from >= 20 observations', Z[Z.n_slope >= 20])]:
            xs = ['TxS', 'aT', 'PxS', 'lP']; r = fit(z, 'share', xs); rows(out, 'shift', r, xs, sc, band=nm, subset=sub)
            if sub.startswith('all'):
                r = fit(z, 'share', ['TxS', 'aT']); rows(out, 'shift, temperature only', r, ['TxS', 'aT'], sc, band=nm, subset=sub)
                r = fit(z, 'share', xs, fes=('gid',)); rows(out, 'shift, no region-year effects', r, ['TxS', 'aT'], sc, band=nm, subset=sub)
                r = fit(z, 'share', ['TmnxS', 'aTmn', 'PxS', 'lP']); rows(out, 'shift, minimum temperature', r, ['TmnxS', 'aTmn'], sc, band=nm, subset=sub)
                for wn, zz in [('woody', z[z.woody == 1]), ('herb', z[z.woody == 0])]: rows(out, 'shift', fit(zz, 'share', xs), ['TxS', 'aT'], sc, band=nm, subset=wn)
                pl = [fit(shuffle(z, ['aT', 'lP']).assign(TxS=lambda d: d.aT * d.slope, PxS=lambda d: d.lP * d.slope), 'share', xs) for _ in range(10 if len(z) < 400000 else 3)]; pl = [p for p in pl if p]
                if pl: out.append(dict(test='placebo: climate shuffled among years', term='TxS', est=-np.mean([p['TxS'] for p in pl]), lo=-max(p['TxS'] for p in pl), hi=-min(p['TxS'] for p in pl), band=nm, subset=sub, units=pl[0]['n']))
        print(nm, flush=True)
    R = pd.DataFrame(out); R.to_csv('results/h5.tsv', sep='\t', index=False); print(R[R.term.isin(['TxS', 'TmnxS', 'aT', 'PxS'])][['band', 'subset', 'test', 'term', 'est', 'lo', 'hi', 'units', 'species', 'clusters']].round(3).to_string())
# ------------------------------------------------------------------ H3
if 'h3' in which:
    out = []; T = G[G.alat < 22].copy(); T['lPxwet'] = T.lP * np.log2(T.annP / 1500); T['lPpostxwet'] = T.lP_post * np.log2(T.annP / 1500)
    sets = {'tropics all': T, 'dry < 1000 mm': T[T.annP < 1000], '1000-2000 mm': T[(T.annP >= 1000) & (T.annP < 2000)], 'wet > 2000 mm': T[T.annP >= 2000], 'wet > 2500 mm': T[T.annP >= 2500],
            'subtropics dry < 1000': G[(G.alat > 22) & (G.alat < 30) & (G.annP < 1000)], 'subtropics wet >= 1000': G[(G.alat > 22) & (G.alat < 30) & (G.annP >= 1000)]}
    for nm, z in sets.items():
        for tag, xs in [('rain + temperature', ['lP', 'aT']), ('rain + temperature + cloud', ['lP', 'aT', 'aC']), ('rain 1 month', ['lP1', 'aT']), ('rain 6 months', ['lP6', 'aT']), ('rain of months 4-6 before', ['lP_46', 'aT']), ('placebo: rain of the 3 following months', ['lP_post', 'aT_post']), ('rain + minimum temperature', ['lP', 'aTmn'])]:
            rows(out, tag, fit(z, 'share', xs), xs, None, subset=nm)
        rows(out, 'rain + temperature, no region-year effects', fit(z, 'share', ['lP', 'aT'], fes=('gid',)), ['lP', 'aT'], None, subset=nm)
        for wn, zz in [('woody', z[z.woody == 1]), ('herb', z[z.woody == 0])]: rows(out, 'rain + temperature, ' + wn, fit(zz, 'share', ['lP', 'aT']), ['lP', 'aT'], None, subset=nm)
        rows(out, 'rain + temperature, mean share 0.1-0.9', fit(z[(z.s_loo > .1) & (z.s_loo < .9)], 'share', ['lP', 'aT']), ['lP', 'aT'], None, subset=nm)
        pl = [fit(shuffle(z, ['lP', 'aT']), 'share', ['lP', 'aT']) for _ in range(20)]; pl = [p for p in pl if p]
        if pl: out.append(dict(test='placebo: climate shuffled among years (20)', term='lP', est=np.mean([p['lP'] for p in pl]), lo=min(p['lP'] for p in pl), hi=max(p['lP'] for p in pl), subset=nm))
    for nm, z in [('tropics all', T), ('tropics Americas', T[T.reg == 'Americas']), ('tropics AsiaAus', T[T.reg == 'AsiaAus'])]:
        rows(out, 'interaction with log2(annual rain / 1500 mm)', fit(z, 'share', ['lP', 'lPxwet', 'aT']), ['lP', 'lPxwet'], None, subset=nm)
        rows(out, 'placebo interaction (following months)', fit(z, 'share', ['lP_post', 'lPpostxwet', 'aT_post']), ['lP_post', 'lPpostxwet'], None, subset=nm)
    R = pd.DataFrame(out); R.to_csv('results/h3.tsv', sep='\t', index=False); print(R[['subset', 'test', 'term', 'est', 'lo', 'hi', 'p', 'units', 'species', 'clusters', 'blocks']].round(4).to_string())
# ------------------------------------------------------------------ H4
if 'h4' in which:
    out = []; T = G[G.alat < 22].copy()
    for r_ in T.reg.unique(): T['yr_' + r_] = np.where(T.reg == r_, T.yr, 0.0)
    tr = [c for c in T.columns if c.startswith('yr_')]
    sets = {'wet Malesia (95-155 E, |lat| < 11, > 2000 mm)': T[(T.lon > 95) & (T.lon < 155) & (T.alat < 11) & (T.annP >= 2000)], 'tropical Asia-Australia, all': T[T.reg == 'AsiaAus'], 'wet Neotropics (> 2000 mm)': T[(T.reg == 'Americas') & (T.annP >= 2000)],
            'Neotropics 1000-2000 mm': T[(T.reg == 'Americas') & (T.annP >= 1000) & (T.annP < 2000)], 'Neotropics < 1000 mm': T[(T.reg == 'Americas') & (T.annP < 1000)], 'Neotropics, all': T[T.reg == 'Americas'], 'tropics, all': T,
            'Mexico and Central America (north of 8 N)': T[(T.reg == 'Americas') & (T.lat > 8)], 'South America (south of 8 N)': T[(T.reg == 'Americas') & (T.lat < 8)]}
    oni_ = np.load('data/oni_monthly.npy'); years = np.arange(2008, 2026)
    ym = pd.Series({(y, m): np.nanmean(oni_[(y - 1990) * 12 + m - 1 - 6:(y - 1990) * 12 + m - 1]) for y in years for m in range(1, 13)}); ym.index = pd.MultiIndex.from_tuples(ym.index)
    for nm, z in sets.items():
        r0 = fit(z, 'share', ['oni6'] + tr, fes=('gid',)); rows(out, 'ONI of the 6 preceding months, linear trend per continent', r0, ['oni6'], None, subset=nm)
        rows(out, 'ONI + local rain, temperature, cloud', fit(z, 'share', ['oni6', 'lP', 'aT', 'aC'] + tr, fes=('gid',)), ['oni6', 'lP', 'aT', 'aC'], None, subset=nm)
        rows(out, 'ONI of the 12 preceding months', fit(z, 'share', ['oni12'] + tr, fes=('gid',)), ['oni12'], None, subset=nm)
        rows(out, 'ONI of the same month', fit(z, 'share', ['oni0'] + tr, fes=('gid',)), ['oni0'], None, subset=nm)
        for wn, zz in [('woody', z[z.woody == 1]), ('herb', z[z.woody == 0])]: rows(out, 'ONI 6 months, ' + wn, fit(zz, 'share', ['oni6'] + tr, fes=('gid',)), ['oni6'], None, subset=nm)
        if r0 is None: continue
        # permutation of whole years: the ONI history of year y is given to another year
        zz = z.dropna(subset=['oni6']).copy(); zz = zz[zz.groupby('gid').share.transform('size') >= 2].copy(); zz['gid'] = pd.factorize(zz.gid)[0]; keep = [c for c in tr if zz[c].abs().sum() > 0]
        x = demean(zz, ['share'] + keep, ['gid'], 'A'); w = zz.A.values.astype(float)
        def coef(o6):
            zz['_o'] = o6; xo = demean(zz, ['_o'], ['gid'], 'A')['_o'].values; X = np.column_stack([xo] + [x[c].values for c in keep]); b = np.linalg.lstsq(X * np.sqrt(w)[:, None], x['share'].values * np.sqrt(w), rcond=None)[0]; return b[0]
        obs = coef(zz.oni6.values); pm = []
        yv = zz.year.values; mv = zz.month.values
        for k in range(1, 18): pm.append(('shift', coef(ym.reindex(pd.MultiIndex.from_arrays([(yv - 2008 + k) % 18 + 2008, mv])).values)))
        for b in range(500):
            p = dict(zip(years, rng.permutation(years))); pm.append(('perm', coef(ym.reindex(pd.MultiIndex.from_arrays([pd.Series(yv).map(p).values, mv])).values)))
        pv = np.array([v for t, v in pm if t == 'perm']); sv = np.array([v for t, v in pm if t == 'shift'])
        out.append(dict(test='year permutation (500 random; 17 cyclic shifts)', term='oni6', est=obs, lo=np.nanquantile(pv, .025), hi=np.nanquantile(pv, .975), p=(np.sum(np.abs(pv) >= abs(obs)) + 1) / (len(pv) + 1), subset=nm, units=len(zz), species=zz.sp.nunique(),
                        note=f'cyclic shifts with |coef| >= observed: {int(np.sum(np.abs(sv) >= abs(obs)))} of 17; effective years with >= 5% of weight: {int((zz.groupby("year").A.sum() / zz.A.sum() >= .05).sum())}'))
        print(nm, flush=True)
    R = pd.DataFrame(out); R.to_csv('results/h4.tsv', sep='\t', index=False); print(R[['subset', 'test', 'term', 'est', 'lo', 'hi', 'p', 'units', 'species', 'clusters', 'note']].round(4).to_string())
    # Dipterocarpaceae in Malesia
    c = pd.read_parquet('data/counts.parquet').merge(S, on='sp'); d = c[(c.family == 'Dipterocarpaceae') & (c.cx * 2 + 1 > 95) & (c.cx * 2 + 1 < 155) & (c.cy * 2 + 1 > -11) & (c.cy * 2 + 1 < 11)]
    y = d.groupby('year')[['A', 'F']].sum(); y['share'] = y.F / y.A; print(y); y.to_csv('results/h4_dipterocarps_year.tsv', sep='\t')
    oni = np.load('data/oni_monthly.npy'); t = (d.year.values - 1990) * 12 + d.month.values - 1; d = d.assign(oni12=np.nanmean(np.stack([oni[np.clip(t + k, 0, len(oni) - 1)] for k in range(-12, 0)]), 0), oni6=np.nanmean(np.stack([oni[np.clip(t + k, 0, len(oni) - 1)] for k in range(-6, 0)]), 0))
    d['after'] = d.oni12 >= 0.5; a = d.groupby('after')[['A', 'F']].sum(); a['share'] = a.F / a.A; print(a, d.sp.nunique()); a.to_csv('results/h4_dipterocarps.tsv', sep='\t')
