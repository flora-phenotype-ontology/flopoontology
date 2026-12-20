"""Question 4, step 1: one slope per species (within species x cell), with standard error; family means. -> results/species_slopes.tsv, results/families.tsv"""
import numpy as np, pandas as pd, statsmodels.api as sm, lib
g = lib.load(); g = g[(g.conc >= .5) & (g.lat.abs() >= 23) & (g.lat.abs() < 65)].copy()
tax = pd.read_csv('/home/leechuck/tmp/paper-d/flowering/data/obs-taxa.tsv', sep='\t'); st = pd.read_csv('/mnt/data2/leechuck/flopoontology/local-corpora/trait-vision/applications/species-traits.tsv', sep='\t', usecols=['taxon', 'tip', 'family', 'growth', 'annual'], quotechar='\x07')
tax = tax.merge(st, on='taxon', how='left').drop_duplicates('species_taxon_id').rename(columns={'species_taxon_id': 'sp'})
out = []
for y, lab in [('q10', 'main'), ('s10_q10', 'equal'), ('q10', 'effort')]:
    cols = [y, 'anomT'] + lib.BASE + (['eff_q10'] if lab == 'effort' else []); z = g.dropna(subset=cols); x = z[cols] - z[cols].groupby(z.gid).transform('mean'); x['sp'] = z.sp.values; x['ng'] = 1
    for sp, d in x.groupby('sp'):
        ng = z.loc[d.index, 'gid'].nunique(); n = len(d)
        if n < 20 or n - ng - len(cols) < 8 or d.anomT.std() < 0.2: continue
        m = sm.OLS(d[y], d[cols[1:]]).fit(); dof = n - ng - (len(cols) - 1); se = m.bse['anomT'] * np.sqrt(m.df_resid / dof)                 # degrees of freedom corrected for the unit means
        out.append(dict(sp=sp, control=lab, slope=m.params['anomT'], se=se, units=n, cells=ng, oday=z.loc[d.index, 'oday'].mean(), cday=np.where(z.loc[d.index, 'lat'] < 0, (z.loc[d.index, 'cen'] + 182.5) % 365, z.loc[d.index, 'cen']).mean(), Tpre=z.loc[d.index, 'Tpre'].mean(), south=(z.loc[d.index, 'lat'] < 0).mean()))
o = pd.DataFrame(out).merge(tax, on='sp', how='left'); o.to_csv('results/species_slopes.tsv', sep='\t', index=False)
def dl(b, s):
    w = 1 / s ** 2; mu = (w * b).sum() / w.sum(); Q = (w * (b - mu) ** 2).sum(); tau2 = max(0, (Q - (len(b) - 1)) / (w.sum() - (w ** 2).sum() / w.sum())); w2 = 1 / (s ** 2 + tau2); mu2 = (w2 * b).sum() / w2.sum(); return mu2, w2.sum() ** -.5, tau2 ** .5
F = []
for lab, d in o.groupby('control'):
    d = d[d.se < 5]; mu, se, tau = dl(d.slope.values, d.se.values); rel = tau ** 2 / d.slope.var()
    F.append(dict(control=lab, family='ALL', species=len(d), mean=mu, lo=mu - 1.96 * se, hi=mu + 1.96 * se, sd_between=tau, share_negative=(d.slope < 0).mean())); print(lab, len(d), 'mean', mu, 'between-species SD', tau, 'raw SD', d.slope.std(), 'reliability', rel)
    for fam, x in d.groupby('family'):
        if len(x) >= 15: mu, se, tau = dl(x.slope.values, x.se.values); F.append(dict(control=lab, family=fam, species=len(x), mean=mu, lo=mu - 1.96 * se, hi=mu + 1.96 * se, sd_between=tau, share_negative=(x.slope < 0).mean()))
F = pd.DataFrame(F); F.to_csv('results/families.tsv', sep='\t', index=False); m = F[F.control == 'main'].sort_values('mean'); pd.set_option('display.width', 200); print(m.head(12).round(2).to_string(index=False)); print(m.tail(12).round(2).to_string(index=False))
