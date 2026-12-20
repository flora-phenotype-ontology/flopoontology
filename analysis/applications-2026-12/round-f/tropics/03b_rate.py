"""POST HOC second definition (added after seeing that 44% of tropical units have a mean flowering share above 0.8, where the share
cannot vary): flowering observations of the species per plant observation of ALL species in the cell and calendar month ("rate").
Units: >= 30 flowering observations; cell with >= 50 plant observations in every calendar month. Index = mean-vector length of the 12
monthly rates; null = flowering observations distributed over months in proportion to effort (multinomial, 200 draws).
Writes data/rate.parquet and data/effort_cell_month.parquet."""
import numpy as np, pandas as pd
rng = np.random.default_rng(20261221)
g = pd.read_parquet('data/counts.parquet')
e = g.groupby(['cy', 'cx', 'year', 'month'], sort=True)[['A', 'F']].sum().reset_index().rename(columns={'A': 'N', 'F': 'NF'}); e.to_parquet('data/effort_cell_month_year.parquet', index=False)
ec = e.groupby(['cy', 'cx', 'month']).N.sum().unstack(fill_value=0).reindex(columns=range(1, 13), fill_value=0); ec = ec[(ec >= 50).all(1)]; print('cells with effort in all months', len(ec))
m = g.groupby(['sp', 'cy', 'cx', 'month'], sort=True)[['A', 'F']].sum().reset_index()
uid, inv = np.unique(m.sp.values.astype('int64') * 65536 + (m.cy.values + 64) * 256 + (m.cx.values + 128), return_inverse=True)
A = np.zeros((len(uid), 12), 'int64'); F = np.zeros((len(uid), 12), 'int64'); A[inv, m.month.values - 1] = m.A.values; F[inv, m.month.values - 1] = m.F.values
cy = (uid % 65536) // 256 - 64; cx = uid % 256 - 128; idx = pd.MultiIndex.from_arrays([cy, cx]); N = ec.reindex(idx).values
ok = (F.sum(1) >= 30) & ~np.isnan(N).any(1); A = A[ok]; F = F[ok]; N = N[ok]; uid = uid[ok]; cy = cy[ok]; cx = cx[ok]; print('units', len(uid), flush=True)
ang = (np.arange(12) + 0.5) * 2 * np.pi / 12; sn = np.sin(ang); cs = np.cos(ang)
def index(R):
    t = R.sum(-1); s = (R * sn).sum(-1); c = (R * cs).sum(-1); return np.hypot(s, c) / np.where(t > 0, t, np.nan), (np.arctan2(s, c) * 12 / (2 * np.pi)) % 12
r, ph = index(F / N); null = np.empty(len(uid)); p = np.empty(len(uid)); phsd = np.empty(len(uid))
for i in range(len(uid)):
    d = rng.multinomial(int(F[i].sum()), N[i] / N[i].sum(), size=200); rn = index(d / N[i])[0]; null[i] = rn.mean(); p[i] = (np.sum(rn >= r[i]) + 1) / 201
    b = rng.multinomial(int(F[i].sum()), F[i] / F[i].sum(), size=100); pb = index(b / N[i])[1]; dd = ((pb - ph[i] + 6) % 12) - 6; phsd[i] = np.sqrt(np.mean(dd ** 2))   # bootstrap SD of the phase, months
    if i % 50000 == 0: print(i, flush=True)
# rate of ALL observations of the species (not only flowering): seasonality of being photographed at all, relative to effort
ra, pha = index(A / N)
U = pd.DataFrame(dict(sp=uid // 65536, cy=cy, cx=cx, nA=A.sum(1), nF=F.sum(1), rr=r, rphase=ph, rphase_sd=phsd, rnull=null, rp=p, rexcess=r - null, r_allobs=ra, phase_allobs=pha, meanshare=F.sum(1) / A.sum(1)))
for k in range(12): U[f'F{k+1}'] = F[:, k]; U[f'N{k+1}'] = N[:, k]
U.to_parquet('data/rate.parquet', index=False)
print(U.groupby(pd.cut(U.cy * 2 + 1, [-60, -30, -22, 0, 22, 30, 66]), observed=True).agg(n=('rr', 'size'), sp=('sp', 'nunique'), cells=('cx', lambda x: 0), r=('rr', 'median'), null=('rnull', 'median'), excess=('rexcess', 'median'), sig=('rp', lambda x: (x < .05).mean()), phsd=('rphase_sd', 'median')))
