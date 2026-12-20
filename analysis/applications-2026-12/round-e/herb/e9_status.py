"""Status-based control for collectors' seasons: among labelled sheets collected BEFORE the unit's mean flowering day, is a sheet
more often in flower (against sterile or in bud) in a warm year?  Linear probability model with species x cell fixed effects:
in_flower ~ day + anomT + year.  Shift of the flowering transition in days per C = -b_T / b_day (delta-method interval).
The collection date is conditioned on, so a shift of collecting trips with temperature does not produce the effect."""
import numpy as np, pandas as pd, json, statsmodels.api as sm
from phenlib import *
K = ['spk', 'cy', 'cx']
D = pd.read_parquet('sheets.parquet'); D = D[D.lat.notna() & (D.year >= 1902) & (D.year <= 2024)].copy()
D['cy'] = np.floor(D.lat / 2).astype('int16'); D['cx'] = np.floor(D.lon / 2).astype('int16'); D['yr'] = (D.year - 1970) / 10.0
F = D[D.fl == 1]; cen = centre(F, K, 5); cen = cen[cen.conc >= 0.5]
rows = []
for name, neg in (('sterile or bud', D['class'].isin(['sterile', 'bud only', 'no flower'])), ('sterile only', D['class'].isin(['sterile', 'no flower'])), ('bud only', D['class'] == 'bud only')):
    z = anomalies(D[(D.fl == 1) | neg].merge(cen, on=K)); z['isfl'] = (z.fl == 1) * 1.0; z['lat2'] = z.cy * 2 + 1
    for band, fb in BANDS:
        for lo, hi, side in ((-120, 0, 'before the mean day'), (-60, 0, '60 days before'), (0, 120, 'after the mean day (end of flowering: the share should fall with warmth)')):
            q = z[fb(z.lat2) & (z.rel >= lo) & (z.rel < hi)]
            q = q[q.groupby(K).isfl.transform(lambda s: s.min() != s.max())]                       # units with both kinds of sheet
            if q.spk.nunique() < 30 or (q.isfl == 0).sum() < 300: continue
            gid = q.groupby(K).ngroup().values; cols = ['isfl', 'rel', 'anomT', 'yr']; x = q[cols] - q[cols].groupby(gid).transform('mean')
            m = sm.OLS(x.isfl, x[cols[1:]]).fit(cov_type='cluster', cov_kwds={'groups': block_year(q)}); b = m.params; V = m.cov_params()
            s = -b.anomT / b.rel; g = np.array([b.anomT / b.rel**2, -1 / b.rel]); se = float(np.sqrt(g @ V.loc[['rel', 'anomT'], ['rel', 'anomT']].values @ g)); ci = m.conf_int()
            rows.append(dict(negatives=name, band=band, side=side, sheets=len(q), non_flowering=int((q.isfl == 0).sum()), species=int(q.spk.nunique()), share_per_day=b.rel, share_per_C=b.anomT, share_per_C_lo=ci.loc['anomT', 0], share_per_C_hi=ci.loc['anomT', 1],
                             days_per_C=s, days_lo=s - 1.96 * se, days_hi=s + 1.96 * se))
o = pd.DataFrame(rows); o.to_csv('pheno_status.tsv', sep='\t', index=False); pd.set_option('display.width', 250); print(o.round(4).to_string(index=False))
