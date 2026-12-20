"""Question 2, per species: how many species delay onset after a warm cold season (Cook et al. 2012 found such species)? -> results/species_winter.tsv, results/species_winter_summary.tsv"""
import numpy as np, pandas as pd, statsmodels.api as sm, lib
g = lib.load(); g = g[(g.conc >= .5) & (g.lat.abs() >= 23) & (g.lat < 65) & (g.wgap >= 0) & (g.wgap <= 5)].dropna(subset=['aTwin']).copy(); rng = np.random.default_rng(7)
def per_species(z, y='q10'):
    cols = [y, 'anomT', 'aTwin'] + lib.BASE; z = z.dropna(subset=cols); x = z[cols] - z[cols].groupby(z.gid).transform('mean'); out = []
    for sp, d in x.groupby(z.sp):
        ng = z.loc[d.index, 'gid'].nunique(); dof = len(d) - ng - 6
        if len(d) < 30 or dof < 15 or d.aTwin.std() < .3 or d.anomT.std() < .2: continue
        m = sm.OLS(d[y], d[cols[1:]]).fit(); k = np.sqrt(m.df_resid / dof)
        out.append(dict(sp=sp, units=len(d), win=m.params['aTwin'], win_se=m.bse['aTwin'] * k, spr=m.params['anomT'], spr_se=m.bse['anomT'] * k, Twin=z.loc[d.index, 'Twin'].mean(), south=(z.loc[d.index, 'lat'] < 0).mean()))
    return pd.DataFrame(out)
def dl(b, s):
    w = 1 / s ** 2; mu = (w * b).sum() / w.sum(); Q = (w * (b - mu) ** 2).sum(); tau2 = max(0, (Q - (len(b) - 1)) / (w.sum() - (w ** 2).sum() / w.sum())); w2 = 1 / (s ** 2 + tau2); return (w2 * b).sum() / w2.sum(), w2.sum() ** -.5, tau2 ** .5
o = per_species(g); o.to_csv('results/species_winter.tsv', sep='\t', index=False); S = []
def summ(o, tag):
    mu, se, tau = dl(o.win.values, o.win_se.values); t = o.win / o.win_se; ts = o.spr / o.spr_se
    S.append(dict(set=tag, species=len(o), winter_mean=mu, lo=mu - 1.96 * se, hi=mu + 1.96 * se, sd_between=tau, share_winter_delay_sig=(t > 1.96).mean(), share_winter_advance_sig=(t < -1.96).mean(), share_preseason_advance_sig=(ts < -1.96).mean(), share_opposite_sig=((t > 1.96) & (ts < -1.96)).mean(),
                  share_true_delay_given_sd=float(1 - __import__('scipy.stats').stats.norm.cdf(0, mu, tau)) if tau > 0 else 0.0))
summ(o, 'all')
for lo, hi in [(-40, -5), (-5, 0), (0, 5), (5, 40)]: summ(o[(o.Twin >= lo) & (o.Twin < hi)], f'species with mean cold-season temperature {lo} to {hi} C')
pl = per_species(lib.shuffle_years(g, ['anomT', 'aTwin', 'anomP'], rng)); summ(pl, 'placebo: climate shuffled among years')
o2 = per_species(g, 's10_q10'); summ(o2, 'equal numbers')
s = pd.DataFrame(S); s.to_csv('results/species_winter_summary.tsv', sep='\t', index=False); pd.set_option('display.width', 250); print(s.round(3).to_string(index=False))
