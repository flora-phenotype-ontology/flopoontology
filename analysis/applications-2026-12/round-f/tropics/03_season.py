"""Seasonality and phase of flowering per species x 2-degree cell from monthly shares (flowering / all observations), all years pooled.
Units: >= 60 observations, >= 20 flowering, >= 10 calendar months with >= 3 observations. Index = mean-vector length of the monthly
shares; null = same index after permuting the flowering flag among the unit's observations (200 draws, multivariate hypergeometric).
Also the plain concentration of flowering dates (by month) and of all observations. Writes data/season.parquet."""
import numpy as np, pandas as pd
rng = np.random.default_rng(20261220)
g = pd.read_parquet('data/counts.parquet')
m = g.groupby(['sp', 'cy', 'cx', 'month'], sort=True)[['A', 'F']].sum().reset_index()
uid, inv = np.unique(m.sp.values.astype('int64') * 65536 + (m.cy.values + 64) * 256 + (m.cx.values + 128), return_inverse=True)
A = np.zeros((len(uid), 12), 'int64'); F = np.zeros((len(uid), 12), 'int64'); A[inv, m.month.values - 1] = m.A.values; F[inv, m.month.values - 1] = m.F.values
ok = (A.sum(1) >= 60) & (F.sum(1) >= 20) & ((A >= 3).sum(1) >= 10); A = A[ok]; F = F[ok]; uid = uid[ok]; print('units', len(uid), flush=True)
ang = (np.arange(12) + 0.5) * 2 * np.pi / 12; sn = np.sin(ang); cs = np.cos(ang)
def index(A, F):
    v = A >= 3; sh = np.where(v, F / np.maximum(A, 1), 0.0); t = sh.sum(-1)
    s = (sh * sn).sum(-1); c = (sh * cs).sum(-1); return np.hypot(s, c) / np.where(t > 0, t, np.nan), (np.arctan2(s, c) * 12 / (2 * np.pi)) % 12, t / v.sum(-1)
r, ph, meanshare = index(A, F)
null = np.empty(len(uid)); nsd = np.empty(len(uid)); p = np.empty(len(uid))
for i in range(len(uid)):
    d = rng.multivariate_hypergeometric(A[i], int(F[i].sum()), size=200); rn = index(np.broadcast_to(A[i], d.shape), d)[0]
    null[i] = np.nanmean(rn); nsd[i] = np.nanstd(rn); p[i] = (np.sum(rn >= r[i]) + 1) / 201
    if i % 50000 == 0: print(i, flush=True)
def conc(C):
    t = C.sum(1); s = (C * sn).sum(1); c = (C * cs).sum(1); return np.hypot(s, c) / np.maximum(t, 1), (np.arctan2(s, c) * 12 / (2 * np.pi)) % 12
cF, pF = conc(F); cA, pA = conc(A)
U = pd.DataFrame(dict(sp=uid // 65536, cy=(uid % 65536) // 256 - 64, cx=uid % 256 - 128, nA=A.sum(1), nF=F.sum(1), months=(A >= 3).sum(1), r=r, phase=ph, meanshare=meanshare,
                      rnull=null, rnull_sd=nsd, pperm=p, excess=r - null, conc_dates=cF, phase_dates=pF, conc_all=cA, phase_all=pA))
for k in range(12): U[f'A{k+1}'] = A[:, k]; U[f'F{k+1}'] = F[:, k]
U.to_parquet('data/season.parquet', index=False)
t = U[(U.cy >= -11) & (U.cy <= 10)]; print('tropical units', len(t), 'species', t.sp.nunique(), 'cells', t.groupby(['cy', 'cx']).ngroups)
print(U.groupby(pd.cut(U.cy * 2 + 1, [-60, -30, -22, 0, 22, 30, 66]), observed=True).agg(n=('r', 'size'), sp=('sp', 'nunique'), r=('r', 'median'), null=('rnull', 'median'), excess=('excess', 'median'), cd=('conc_dates', 'median'), ca=('conc_all', 'median')))
