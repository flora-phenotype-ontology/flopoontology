"""Status-based estimate (see e9_status.py) by period, and with temperatures shuffled within units (placebo), N 30-65 and S 23-60."""
import numpy as np, pandas as pd, statsmodels.api as sm
from phenlib import *
K = ['spk', 'cy', 'cx']; rng = np.random.default_rng(1)
D = pd.read_parquet('sheets.parquet'); D = D[D.lat.notna() & (D.year >= 1902) & (D.year <= 2024)].copy()
D['cy'] = np.floor(D.lat / 2).astype('int16'); D['cx'] = np.floor(D.lon / 2).astype('int16'); D['yr'] = (D.year - 1970) / 10.0
F = D[D.fl == 1]; cen = centre(F, K, 5); cen = cen[cen.conc >= 0.5]
z = anomalies(D[(D.fl == 1) | D['class'].isin(['sterile', 'bud only', 'no flower'])].merge(cen, on=K)); z['isfl'] = (z.fl == 1) * 1.0; z['lat2'] = z.cy * 2 + 1
def est(q, tag):
    q = q[q.groupby(K).isfl.transform(lambda s: s.min() != s.max())]
    if q.spk.nunique() < 30 or (q.isfl == 0).sum() < 300: return None
    gid = q.groupby(K).ngroup().values; cols = ['isfl', 'rel', 'anomT', 'yr']; x = q[cols] - q[cols].groupby(gid).transform('mean')
    m = sm.OLS(x.isfl, x[cols[1:]]).fit(cov_type='cluster', cov_kwds={'groups': block_year(q)}); b = m.params; V = m.cov_params()
    s = -b.anomT / b.rel; g = np.array([b.anomT / b.rel**2, -1 / b.rel]); se = float(np.sqrt(g @ V.loc[['rel', 'anomT'], ['rel', 'anomT']].values @ g))
    return dict(test=tag, sheets=len(q), non_flowering=int((q.isfl == 0).sum()), species=int(q.spk.nunique()), days_per_C=s, days_lo=s - 1.96 * se, days_hi=s + 1.96 * se)
rows = []
for band, fb in (BANDS[0], BANDS[3]):
    q = z[fb(z.lat2) & (z.rel >= -120) & (z.rel < 0)]
    for p, fp in PERIODS: rows.append(est(q[fp(q.year)], f'{band} | {p}'))
    ps = []
    for i in range(30):
        w = q.copy(); w['anomT'] = w.groupby(K).anomT.transform(lambda s: rng.permutation(s.values)).values; r = est(w, 'x'); ps.append(r['days_per_C'])
    rows.append(dict(test=f'{band} | placebo: temperatures shuffled within species x cell (30 draws): mean, min, max', days_per_C=float(np.mean(ps)), days_lo=float(np.min(ps)), days_hi=float(np.max(ps))))
o = pd.DataFrame([r for r in rows if r]); o.to_csv('pheno_status_periods.tsv', sep='\t', index=False); print(o.round(3).to_string(index=False))
