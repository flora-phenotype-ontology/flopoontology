"""Artefact checks for the fruiting slope, N 30-65. The temperature and rain anomalies, effort and season frame of each species x cell x season
are taken from the reference units (flower score >= 0.5, fruit score >= 0.55), so that only the response changes between variants.
(a) detector threshold sweep, flower and fruit; (b) flowering onset from a degraded flowering detector (recall lowered and off-phase photographs
mixed in to the precision of the fruit detector; noise on the score), and from as few observations as fruiting units have;
(c) share-based onset for both phases; (d) effort onset as covariate; (e) anomalies shuffled among years. Writes r06_atten.tsv."""
import numpy as np, pandas as pd, flib as F
rng = np.random.default_rng(11); K = F.K; d = F.load(['sp', 'year', 'doy', 'cy', 'cx', 'flower', 'fruit'], F.W(['cy'], lambda x: (x.cy >= 15) & (x.cy < 32))); print('observations 30-64 N', len(d), flush=True)
ref = {'flower': pd.read_parquet('units_flower.parquet'), 'fruit': pd.read_parquet('units_fruit.parquet')}; eo = pd.read_parquet('effort_onset.parquet').rename(columns={'year': 'py'})
cen = {k: v[K + ['cen', 'conc']].drop_duplicates(K) for k, v in ref.items()}; X = ['aT', 'aP', 'yr', 'logn', 'logeff']; rows = []
def run(pos, phase, tag, y='q10', minn=10, extra_x=[], sub=None):
    g = F.units(pos, cen=cen[phase], minn=minn); g = g.merge(ref[phase][K + ['py', 'aT', 'aP', 'yr', 'logeff', 'conc']].rename(columns={'conc': 'c0'}), on=K + ['py']).merge(eo, on=['cy', 'cx', 'py'], how='left'); g['logn'] = np.log(g.n)
    g = g[g.groupby(K).py.transform('count') >= 5]
    if sub is not None: g = sub(g)
    for yy in ([y] if isinstance(y, str) else y):
        r = F.fit(g, yy, X + extra_x, f'{phase}: {tag}' + ('' if yy == 'q10' else f' [{yy}]'))
        if r:
            z = g.dropna(subset=X); r['within_sd'] = (z[yy] - z.groupby(K)[yy].transform('mean')).std(); r['median_n'] = z.n.median(); rows.append(r); print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items() if k in ('test', 'units', 'species', 'aT', 'aT_lo', 'aT_hi', 'within_sd')}, flush=True)
    return g
P = {'flower': d[d.flower >= 50], 'fruit': d[d.fruit >= 55]}
# reference and quantiles
gfl = run(P['flower'], 'flower', 'reference, score >= 0.50', y=['q10', 'med', 'q90']); gfr = run(P['fruit'], 'fruit', 'reference, score >= 0.55', y=['q10', 'med', 'q90'])
# (a) thresholds
for t in (35, 65, 80, 90): run(d[d.flower >= t], 'flower', f'score >= {t / 100:.2f}')
for t in (35, 45, 65, 75, 85, 90, 95): run(d[d.fruit >= t], 'fruit', f'score >= {t / 100:.2f}')
run(d[(d.fruit >= 55) & (d.flower < 50)], 'fruit', 'score >= 0.55 and no open flower (flower score < 0.5)'); run(d[(d.fruit >= 55) & (d.flower >= 50)], 'fruit', 'score >= 0.55 and open flowers in the same observation')
run(d[(d.fruit >= 85) & (d.flower < 20)], 'fruit', 'score >= 0.85 and flower score < 0.2')
for mn in (20, 40): run(P['flower'], 'flower', f'at least {mn} observations per unit', minn=mn); run(P['fruit'], 'fruit', f'at least {mn} observations per unit', minn=mn)
for c in (.5, .7): run(P['fruit'], 'fruit', f'fruiting days concentrated (>= {c})', sub=lambda g: g[g.c0 >= c]); run(P['flower'], 'flower', f'flowering days concentrated (>= {c})', sub=lambda g: g[g.c0 >= c])
# (b) degraded flowering detector. Fruit detector at 0.55 against observer annotations: recall 0.73, precision 0.615 (flower at 0.5: 0.90, 0.957).
pos = P['flower']; pairs = cen['flower'][K]; neg = d[d.flower < 50].merge(pairs, on=K); print('flowering obs', len(pos), 'non-flowering obs of the same species x cells', len(neg), flush=True)
def degrade(keep, fp_share):
    a = pos[rng.random(len(pos)) < keep]; nfp = int(len(a) * fp_share / (1 - fp_share)); b = neg.iloc[rng.choice(len(neg), min(nfp, len(neg)), replace=False)]; return pd.concat([a, b], ignore_index=True)
run(degrade(.81, 0), 'flower', 'degraded: 19% of flowering photographs dropped (recall 0.73)')
run(degrade(.81, .385), 'flower', 'degraded: recall 0.73 and 38.5% off-phase photographs of the same species (precision 0.615)', y=['q10', 'med'])
run(degrade(.81, .6), 'flower', 'degraded: recall 0.73 and 60% off-phase photographs', y=['q10', 'med'])
run(degrade(.5, .385), 'flower', 'degraded: recall 0.45 and 38.5% off-phase photographs')
lg = np.log(np.clip(d.flower.values, 1, 99) / (100 - np.clip(d.flower.values, 1, 99)))
for s in (2.0, 4.0):
    nz = lg + rng.normal(0, s, len(d)); run(d[nz >= 0], 'flower', f'degraded: Gaussian noise (SD {s:.0f}) on the logit of the score')
# as few observations as fruiting: subsample flowering observations of each unit to the number of fruiting observations of the same unit
nfr = gfr[K + ['py', 'n']].rename(columns={'n': 'nfr'}); c = cen['flower']; q = pos.merge(c[K + ['cen']], on=K); df_ = q.doy.values - q.cen.values; q['py'] = (q.year.values + (df_ > 182) * 1 - (df_ < -182) * 1).astype('int16')
q = q.merge(nfr, on=K + ['py']); q['r'] = rng.random(len(q)); q['rk'] = q.groupby(K + ['py']).r.rank(method='first'); run(q[q.rk <= q.nfr], 'flower', 'subsampled to the number of fruiting observations of the same unit')
run(q[q.rk <= 10], 'flower', 'subsampled to 10 observations per unit (units that also have fruiting)'); run(q, 'flower', 'units that also have a fruiting unit, all observations')
# (d) effort onset as covariate; (e) shuffled years
for ph in ('flower', 'fruit'):
    run(P[ph], ph, 'with onset of all plant observations in the cell and year (10th pct) as covariate', extra_x=['eff_q10']); run(P[ph], ph, 'with median day of all plant observations as covariate', extra_x=['eff_med'])
    g = gfl if ph == 'flower' else gfr; g = g.dropna(subset=X).copy(); null = []
    for _ in range(50):
        g2 = g.copy(); g2['aT'] = g.groupby(K).aT.transform(lambda x: rng.permutation(x.values)); null.append(F.fit(g2, 'q10', X)['aT'])
    rows.append(dict(test=f'{ph}: temperature anomalies shuffled among years within species x cell (50 runs): mean slope', y='q10', units=len(g), species=g.sp.nunique(), aT=np.mean(null), aT_lo=np.min(null), aT_hi=np.max(null)))
pd.DataFrame(rows).to_csv('r06_atten.tsv', sep='\t', index=False)
# (c) share-based onset in calendar years (as 08_share.py of the flowering pipeline): share of positive observations among all observations of the species in the cell and year,
# two-week bins with >= 3 observations, first upward crossing, interpolated; units with >= 30 observations and >= 5 positive, species x cells with >= 5 years
C = F.Clim(); eff = pd.read_parquet('effort.parquet'); key = (d.sp.values.astype(np.int64) << 22) | ((d.cy.values.astype(np.int64) + 64) << 15) | ((d.cx.values.astype(np.int64) + 128) << 6) | (d.year.values.astype(np.int64) - 2000)
ug, gi = np.unique(key, return_inverse=True); NG = len(ug); NB = 27; b = np.minimum((d.doy.values - 1) // 14, NB - 1); tot = np.bincount(gi * NB + b, minlength=NG * NB).reshape(NG, NB); big = tot.sum(1) >= 30; print('species x cell x year with >= 30 observations', big.sum(), flush=True)
def share(col, thr, cross, tag, ph):
    fln = np.bincount(gi * NB + b, weights=(d[col].values >= thr), minlength=NG * NB).reshape(NG, NB); ok0 = big & (fln.sum(1) >= 5); t = tot[ok0]; f = fln[ok0]; n = len(t)
    sh = np.where(t >= 3, f / np.maximum(t, 1), np.nan); out = np.full(n, np.nan); pc = np.full(n, np.nan); ps = np.full(n, np.nan); done = np.zeros(n, bool); seen = np.zeros(n, bool)
    for j in range(NB):
        s = sh[:, j]; v = ~np.isnan(s); c_ = 14 * j + 7.5; hit = v & ~done & seen & (s >= cross) & (ps < cross); out[hit] = pc[hit] + (cross - ps[hit]) / (s[hit] - ps[hit]) * (c_ - pc[hit]); done |= hit
        done |= v & ~seen & (s >= cross); pc[v] = c_; ps[v] = s[v]; seen |= v
    u = ug[ok0]; g = pd.DataFrame({'sp': (u >> 22).astype('int32'), 'cy': (((u >> 15) & 127) - 64).astype('int16'), 'cx': (((u >> 6) & 511) - 128).astype('int16'), 'py': ((u & 63) + 2000).astype('int16'), 'n': t.sum(1), 'onset': out}).dropna(subset=['onset'])
    g = g[g.groupby(K).py.transform('count') >= 5].copy(); g['aT'], g['aP'] = C.win(g, g.groupby(K).onset.transform('mean')); g = g.merge(eff.rename(columns={'year': 'py'}), on=['cy', 'cx', 'py']); g['logeff'] = np.log(g.eff); g['logn'] = np.log(g.n); g['yr'] = g.py - 2016.5
    r = F.fit(g, 'onset', X, f'{ph}: share-based onset, {tag}'); 
    if r: rows.append(r); print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items() if k in ('test', 'units', 'species', 'aT', 'aT_lo', 'aT_hi')}, flush=True)
    return g
sf = share('flower', 50, .5, 'share of flowering photographs crosses 0.5', 'flower'); share('flower', 50, .25, 'share crosses 0.25', 'flower')
s1 = share('fruit', 55, .5, 'share of fruiting photographs crosses 0.5', 'fruit'); s2 = share('fruit', 55, .25, 'share crosses 0.25', 'fruit'); share('fruit', 55, .15, 'share crosses 0.15', 'fruit'); share('fruit', 85, .25, 'score >= 0.85, share crosses 0.25', 'fruit')
# paired share-based onsets (same species x cell x year)
for lab, sx in [('fruit share 0.5', s1), ('fruit share 0.25', s2)]:
    m = sf[K + ['py', 'onset', 'aT', 'aP', 'yr', 'logn', 'logeff']].merge(sx[K + ['py', 'onset']], on=K + ['py'], suffixes=('', '_fr')); m = m[m.groupby(K).py.transform('count') >= 5]; m['gap'] = m.onset_fr - m.onset
    for y in ('onset', 'onset_fr', 'gap'):
        r = F.fit(m, y, X, f'paired share-based onsets ({lab}), T before flowering: {y}'); 
        if r: rows.append(r); print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items() if k in ('test', 'units', 'species', 'aT', 'aT_lo', 'aT_hi')}, flush=True)
o = pd.DataFrame(rows); o.to_csv('r06_atten.tsv', sep='\t', index=False)
