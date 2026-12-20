"""Main analysis: sensitivity of flowering onset to spring temperature, with controls. Writes results/*.tsv and results/main.json
usage: python 03_main.py [--sample FRACTION_OF_SPECIES]"""
import sys, json, numpy as np, pandas as pd, flowlib as F
cal = json.load(open('results/calibration.json'))
THR_F, THR_R = 0.5, 0.55
df = pd.read_parquet('data/obs.parquet', columns=['sp', 'year', 'doy', 'lat', 'lon', 'flower', 'fruit'])
if '--sample' in sys.argv:
    f = float(sys.argv[sys.argv.index('--sample') + 1]); keep = df.sp.drop_duplicates().sample(frac=f, random_state=1); df = df[df.sp.isin(keep)]
Tm = F.load_cru(); R = {'n_obs_total': int(len(df))}
d8 = df[(df.year >= 2008) & (df.year <= 2025)]; R['n_obs_2008_2025'] = int(len(d8)); R['n_species_obs'] = int(d8.sp.nunique())
R['share_flower_ge_thr'] = float((d8.flower >= THR_F).mean())

def prep(g, onset, minn, band=None, minyears=5, species_window=False):
    g = g[g.n >= minn]
    g = F.add_temperature(g, Tm, onset=onset, species_window=species_window)
    if band is not None:
        lat = F.cell_center(g.cell.values)[0]; g = g[(lat >= band[0]) & (lat < band[1])]
    gc = g.groupby(['sp', 'cell']).year.transform('count'); return g[gc >= minyears].copy()

def pooled(g, onset, covs=('year', 'logn', 'logeff'), anom='anom'):
    cols = [g[anom].values] + [{'year': g.year.values - 2016.5, 'logn': np.log(g.n.values), 'logeff': g.logeff.values}[c] for c in covs]
    b, se = F.fe_fit(g[onset].values, np.column_stack(cols), g.sp.astype(np.int64) * 16200 + g.cell, g.sp)
    return {'slope': float(b[0]), 'se': float(se[0]), 'lo': float(b[0] - 1.96 * se[0]), 'hi': float(b[0] + 1.96 * se[0]), 'n_groups': int(len(g)),
            'n_species': int(g.sp.nunique()), 'n_cells': int(g.cell.nunique()), 'covariates': list(covs)}

def species_meta(g, onset, covs=('year', 'logn', 'logeff')):
    g = g.copy(); g['year_c'] = g.year.astype(float) - 2016.5; g['logn'] = np.log(g.n); xs = ['anom'] + [{'year': 'year_c', 'logn': 'logn', 'logeff': 'logeff'}[c] for c in covs]
    sl = F.species_slopes(g, onset, xs, minn=20)
    m, se, tau, I2 = F.random_effects(sl.slope, sl.se)
    return sl, {'n_species': int(len(sl)), 're_mean': float(m), 're_se': float(se), 're_lo': float(m - 1.96 * se), 're_hi': float(m + 1.96 * se), 'tau': float(tau), 'median_species_slope': float(sl.slope.median()),
                'share_negative': float((sl.slope < 0).mean()), 'share_significantly_negative': float(((sl.slope / sl.se) < -1.96).mean()), 'share_significantly_positive': float(((sl.slope / sl.se) > 1.96).mean())}

NT = (30, 65)
# ---- main specification and estimators ------------------------------------------------------------------
G10 = F.groups(d8, THR_F); G10.to_parquet('data/groups_thr50.parquet')
R['groups_all_flowering_species_cell_year'] = int(len(G10))
runs = {}
for label, G, onset, minn in [('q10_n10', G10, 'q10', 10), ('median_n5', G10, 'med', 5), ('median_n10', G10, 'med', 10), ('effort_weighted_median_n10', G10, 'wmed', 10)]:
    g = prep(G, onset, minn, NT); runs[label] = (g, onset); R['est_' + label] = {'anom_only': pooled(g, onset, covs=()), 'with_controls': pooled(g, onset)}
    print(label, R['est_' + label]['with_controls'], flush=True)
Gk = F.groups(d8, THR_F, k_sub=10); gk = prep(Gk, 'q10', 10, NT); R['est_q10_subsample10'] = {'anom_only': pooled(gk, 'q10', covs=()), 'with_controls': pooled(gk, 'q10', covs=('year', 'logeff'))}
print('q10 sub10', R['est_q10_subsample10'], flush=True)
main, onset = runs['q10_n10']
sl, R['species_meta_main_q10'] = species_meta(main, onset); print(R['species_meta_main_q10'], flush=True)
sl.to_csv('results/species_slopes_q10_n10.tsv', sep='\t', index=False)
slm, R['species_meta_median'] = species_meta(runs['median_n10'][0], 'med'); slm.to_csv('results/species_slopes_median_n10.tsv', sep='\t', index=False)
# ---- sensitivity by earliness of flowering ----------------------------------------------------------------
main['onset_bin'] = pd.cut(main.mean_onset, [0, 100, 140, 180, 400], labels=['<100', '100-140', '140-180', '>180'])
R['by_mean_onset'] = {str(k): pooled(v, onset) for k, v in main.groupby('onset_bin', observed=True) if v.sp.nunique() > 20}
# ---- latitude bands ----------------------------------------------------------------------------------------
R['by_latitude'] = {}
for name, band in [('N30-65', (30, 65)), ('N23-30', (23.4, 30)), ('tropics', (-23.4, 23.4)), ('S23-60', (-60, -23.4)), ('N>65', (65, 90))]:
    try:
        g = prep(G10, 'q10', 10, band); R['by_latitude'][name] = pooled(g, 'q10') if len(g) > 200 else {'n_groups': int(len(g))}
    except Exception as e: R['by_latitude'][name] = {'error': str(e)}
print(R['by_latitude'], flush=True)
# ---- all latitudes (the headline reference is the N temperate band) ----------------------------------------
# ---- threshold robustness ------------------------------------------------------------------------------------
R['threshold'] = {}
for t in [0.35, 0.5, 0.7, 0.85]:
    Gt = G10 if t == 0.5 else F.groups(d8, t); g = prep(Gt, 'q10', 10, NT); R['threshold'][str(t)] = pooled(g, 'q10'); print('thr', t, R['threshold'][str(t)], flush=True)
# ---- placebo: anomalies shuffled among years within species x cell ---------------------------------------
rng = np.random.default_rng(7); null = []
grp = (main.sp.astype(np.int64) * 16200 + main.cell).values; true = R['est_q10_n10']['with_controls']['slope']
for b in range(100):
    perm = np.lexsort((rng.random(len(main)), grp)); a = main.anom.values.copy(); starts = np.flatnonzero(np.r_[True, np.diff(grp[np.argsort(grp, kind='stable')]) != 0])
    srt = np.argsort(grp, kind='stable'); gs = grp[srt]; shuf = np.empty(len(main)); an = main.anom.values[srt]
    st = np.flatnonzero(np.r_[True, gs[1:] != gs[:-1]]); n_ = np.diff(np.r_[st, len(gs)]); k = np.lexsort((rng.random(len(gs)), np.repeat(np.arange(len(st)), n_)))
    shuf[srt] = an[k]; m2 = main.copy(); m2['anom'] = shuf; null.append(pooled(m2, 'q10')['slope'])
R['placebo_shuffled_years'] = {'null_mean': float(np.mean(null)), 'null_sd': float(np.std(null)), 'null_min': float(np.min(null)), 'null_max': float(np.max(null)), 'true': true, 'B': 100}
print(R['placebo_shuffled_years'], flush=True)
# ---- fruit versus flower -------------------------------------------------------------------------------------
Gf = F.groups(d8, THR_R, col='fruit'); gf = prep(Gf, 'med', 10, NT)
Gm = prep(G10, 'med', 10, NT)
j = Gm[['sp', 'cell', 'year', 'med']].merge(gf[['sp', 'cell', 'year', 'med']], on=['sp', 'cell', 'year'], suffixes=('_flower', '_fruit'))
lag = j.med_fruit - j.med_flower
R['fruit_lag'] = {'n_groups': int(len(j)), 'median_lag_days': float(lag.median()), 'share_fruit_after_flower': float((lag > 0).mean()), 'mean_lag_days': float(lag.mean())}
R['fruit_sensitivity'] = pooled(gf, 'med'); R['flower_median_sensitivity'] = pooled(Gm, 'med')
# fruit onset against the temperature of the *flowering* window (same anomaly): fruit should follow flowering
jj = gf.merge(Gm[['sp', 'cell', 'year', 'anom']], on=['sp', 'cell', 'year'], suffixes=('', '_fl')); jj['anom'] = jj['anom_fl']
R['fruit_vs_flowering_window'] = pooled(jj, 'med')
print(R['fruit_lag'], R['fruit_sensitivity'], flush=True)
# ---- space for time ----------------------------------------------------------------------------------------------
gs = prep(G10, 'q10', 10, NT, minyears=1, species_window=True)
a = gs.groupby(['sp', 'cell']).agg(onset=('q10', 'mean'), tclim=('tclim', 'first'), n=('q10', 'size'), mo=('mean_onset', 'first')).reset_index(); a = a[a.n >= 3]
rows = []
for s, x in a.groupby('sp'):
    if len(x) >= 6 and x.tclim.max() - x.tclim.min() >= 2:
        A = np.column_stack([np.ones(len(x)), x.tclim]); b = np.linalg.lstsq(A, x.onset, rcond=None)[0]; e = x.onset - A @ b
        se = np.sqrt((e @ e) / (len(x) - 2) / ((x.tclim - x.tclim.mean()) ** 2).sum()); rows.append((s, b[1], se, len(x)))
sf = pd.DataFrame(rows, columns=['sp', 'slope', 'se', 'n_cells']); sf.to_csv('results/species_slopes_space_for_time.tsv', sep='\t', index=False)
m, se, tau, I2 = F.random_effects(sf.slope, sf.se)
R['space_for_time'] = {'n_species': int(len(sf)), 're_mean': float(m), 're_se': float(se), 'tau': float(tau), 'median': float(sf.slope.median())}
print(R['space_for_time'], flush=True)
json.dump(R, open('results/main.json', 'w'), indent=1)
