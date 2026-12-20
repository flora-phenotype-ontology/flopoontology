"""Controls. (a) Negative control for the rate definition: seasonality of the NON-flowering photographs of the same species and cell,
relative to effort; if it equals that of flowering photographs, 'seasonality' is detection, not flowering. Also phase agreement between
flowering and non-flowering photographs. (b) H2 on units where flowering is clearly more seasonal than non-flowering photographs.
Writes results/control_nonflowering.tsv."""
import numpy as np, pandas as pd
from tlib import *
rng = np.random.default_rng(5)
U = units('rate'); T = U[U.alat < 31].copy()
g = pd.read_parquet('data/counts.parquet'); g = g[(g.cy >= -16) & (g.cy <= 15)]; g['NFL'] = g.A - g.F
m = g.groupby(['sp', 'cy', 'cx', 'month']).NFL.sum().unstack(fill_value=0).reindex(columns=range(1, 13), fill_value=0).reset_index(); m.columns = ['sp', 'cy', 'cx'] + [f'X{k}' for k in range(1, 13)]
T = T.merge(m, on=['sp', 'cy', 'cx'], how='left'); X = T[[f'X{k}' for k in range(1, 13)]].fillna(0).values; N = T[[f'N{k}' for k in range(1, 13)]].values
ang = (np.arange(12) + 0.5) * 2 * np.pi / 12; sn = np.sin(ang); cs = np.cos(ang)
def index(R):
    t = R.sum(-1); s = (R * sn).sum(-1); c = (R * cs).sum(-1); return np.hypot(s, c) / np.where(t > 0, t, np.nan), (np.arctan2(s, c) * 12 / (2 * np.pi)) % 12
r, ph = index(X / N); null = np.full(len(T), np.nan); p = np.full(len(T), np.nan)
for i in np.where(X.sum(1) >= 30)[0]:
    d = rng.multinomial(int(X[i].sum()), N[i] / N[i].sum(), size=200); rn = index(d / N[i])[0]; null[i] = rn.mean(); p[i] = (np.sum(rn >= r[i]) + 1) / 201
T['nNF'] = X.sum(1); T['nf_ex'] = r - null; T['nf_p'] = p; T['nf_ph'] = ph; T['dph'] = wrap(T.ph - T.nf_ph); T['net'] = T.ex - T.nf_ex
T[['sp', 'cy', 'cx', 'nNF', 'nf_ex', 'nf_p', 'nf_ph', 'net']].to_parquet('data/nonflowering.parquet', index=False)
Z = T[T.nNF >= 30]; out = []
for nm, z in [('tropics, all', Z[Z.alat < 23]), ('|lat| <= 5, rain seasonality < 0.2', Z[(Z.alat <= 5) & (Z.pseas < .2)]), ('|lat| <= 5, rain seasonality < 0.3', Z[(Z.alat <= 5) & (Z.pseas < .3)]), ('tropics, rain seasonality >= 0.6', Z[(Z.alat < 23) & (Z.pseas >= .6)]), ('23-30', Z[Z.alat > 23])]:
    bl = z.block.unique(); gi = {b: k for b, k in z.groupby('block')}; bs = np.array([(lambda q: [q.ex.mean(), q.nf_ex.mean(), q.net.mean(), (q.pp < .05).mean() - (q.nf_p < .05).mean()])(pd.concat([gi[b] for b in rng.choice(bl, len(bl))])) for _ in range(500)])
    q = np.quantile(bs, [.025, .975], axis=0)
    out.append(dict(set=nm, units=len(z), species=z.sp.nunique(), blocks=len(bl), flowering_excess=z.ex.mean(), nonflowering_excess=z.nf_ex.mean(), net=z.net.mean(), net_lo=q[0, 2], net_hi=q[1, 2], flowering_sig=(z.pp < .05).mean(), nonflowering_sig=(z.nf_p < .05).mean(), sig_diff_lo=q[0, 3], sig_diff_hi=q[1, 3],
                    net_gt_0_2=(z.net > .2).mean(), phase_diff_abs_median=z[(z.ex > .1) & (z.nf_ex > .1)].dph.abs().median(), both_seasonal=int(((z.ex > .1) & (z.nf_ex > .1)).sum())))
R = pd.DataFrame(out); R.to_csv('results/control_nonflowering.tsv', sep='\t', index=False); pd.set_option('display.width', 250); print(R.round(3).T.to_string())
# H2 with the net index (flowering minus non-flowering excess)
Zt = Z[Z.alat < 23].copy(); Zt['lat10'] = Zt.alat / 10; Zt['trange10'] = Zt.trange / 10; xs = ['lat10', 'pseas', 'trange10', 'logn']; o2 = []
for y in ['net', 'ex', 'nf_ex']:
    o2 += rows(f'family FE, outcome {y}', fe_ols(Zt, y, xs, 'family', 'block'), ['lat10', 'pseas'], kind='rate, units with >= 30 non-flowering photographs')
    k = Zt.groupby('sp').size(); o2 += rows(f'species FE (>= 2 cells), outcome {y}', fe_ols(Zt[Zt.sp.isin(k[k >= 2].index)], y, xs, 'sp', 'block'), ['lat10', 'pseas'], kind='rate, units with >= 30 non-flowering photographs')
o2 = pd.DataFrame(o2); o2.to_csv('results/h2_net.tsv', sep='\t', index=False); print(o2[['test', 'term', 'est', 'lo', 'hi', 'n', 'species', 'clusters']].round(3).to_string())
