"""Q1-Q3 (birds alone): sensitivity of each timing measure to the temperature of the 3 months before it, N 30-65, by migration class;
species-level slopes and comparison with the published slopes compiled by Usui et al. 2017. Writes r_alone.tsv, r_species.tsv, r_usui.tsv."""
import numpy as np, pandas as pd, statsmodels.api as sm
from lib import *
g = units(); g = g[(g.lat >= 30) & (g.lat < 65)].copy(); g['unit'] = g.species + '_' + g.cy.astype(str) + '_' + g.cx.astype(str); rows = []; sprow = []
print(len(g), 'unit-years', g.species.nunique(), 'species; class of species:'); print(g.drop_duplicates('species').mig.value_counts())
STR = [('all species', g.conc >= 0), ('seasonal by records (conc >= 0.5)', g.conc >= 0.5), ('seasonal by share (amplitude >= 0.8)', g.amp >= 0.8), ('arrival step >= 0.8', g.step >= 0.8), ('long, arrival step >= 0.8', (g.mig == 'long') & (g.step >= 0.8)), ('short, arrival step >= 0.8', (g.mig == 'short') & (g.step >= 0.8)), ('partial, arrival step >= 0.8', (g.mig == 'partial') & (g.step >= 0.8)), ('resident, arrival step >= 0.8', (g.mig == 'resident') & (g.step >= 0.8)), ('hummingbirds, arrival step >= 0.8', (g.family == 'Trochilidae') & (g.step >= 0.8)), ('resident (AVONET 1)', g.mig == 'resident'), ('partial migrant (AVONET 2)', g.mig == 'partial'),
       ('migrant, winters north of 22 N', g.mig == 'short'), ('migrant, winters south of 22 N', g.mig == 'long'), ('resident, amplitude >= 0.8', (g.mig == 'resident') & (g.amp >= 0.8)), ('partial, amplitude >= 0.8', (g.mig == 'partial') & (g.amp >= 0.8)),
       ('short, amplitude >= 0.8', (g.mig == 'short') & (g.amp >= 0.8)), ('long, amplitude >= 0.8', (g.mig == 'long') & (g.amp >= 0.8)), ('hummingbirds', g.family == 'Trochilidae'), ('hummingbirds, amplitude >= 0.8', (g.family == 'Trochilidae') & (g.amp >= 0.8)),
       ('Usui short', g.usui_distance == 'short'), ('Usui long', g.usui_distance == 'long'), ('spring arrival (centre May-Aug), amplitude >= 0.8', (g.amp >= 0.8) & (g.cen >= 120) & (g.cen < 243) & (g.mig.isin(['short', 'long', 'partial'])))]
SPRING = True
for m in MEAS:
    z = g[g[m].notna()].copy(); z = z[z.groupby('unit').py.transform('count') >= 5]; z['mon'] = z.cen + z.groupby('unit')[m].transform('mean'); z['anomT'] = anomaly(z.cy.values, z.cx.values, z.py.values, z.mon.values); z = z.dropna(subset=['anomT']); z['spring'] = ((z.mon % 365) >= 45) & ((z.mon % 365) <= 200)
    for tag, mask in STR + [('spring dates only (day 45-200): ' + t, k & True) for t, k in STR if 'step' in t or t.startswith('migrant')]:
        zz = z[mask.reindex(z.index)]
        if tag.startswith('spring dates only'): zz = zz[zz.spring]
        if zz.species.nunique() < 5: continue
        for ctl, xs in [('standard', ['anomT', 'yr', 'logn', 'logeff']), ('plus observer onset', ['anomT', 'yr', 'logn', 'logeff', 'eq10'])]:
            if ctl != 'standard' and m not in ('q10', 'a50'): continue
            rows.append(dict(measure=m, stratum=tag, controls=ctl, mean_day=round((zz.mon % 365).mean()), **est2(zz, m, xs, zz.unit, 'anomT'), species=zz.species.nunique(), units=len(zz), cells=zz[['cy', 'cx']].drop_duplicates().shape[0]))
    if m in ('q10', 'a50', 'alog', 'sq10'):
        for s, zz in z[((z.amp >= 0.8) | (z.conc >= 0.5)) & z.spring].groupby('species'):
            if len(zz) < 60 or zz.unit.nunique() < 5: continue
            mm = fe(zz, m, ['anomT', 'yr', 'logn', 'logeff'], zz.unit, byid(zz)); sprow.append(dict(species=s, measure=m, slope=mm.params['anomT'], se=mm.bse['anomT'], units=len(zz), mig=zz.mig.iat[0], family=zz.family.iat[0], mean_day=(zz.mon % 365).mean()))
r = pd.DataFrame(rows); r.to_csv('r_alone.tsv', sep='\t', index=False); pd.set_option('display.width', 250); pd.set_option('display.max_rows', 500); print(r.to_string(index=False))
s = pd.DataFrame(sprow); s.to_csv('r_species.tsv', sep='\t', index=False)
# ---- published slopes (Usui et al. 2017 compilation): days per degree C, spring arrival
u = pd.read_csv('ext/usui/usui.csv', encoding='latin-1'); u['Species'] = u.Species.str.strip(); u = u[u.Predictor.str.strip() == 'temperature']; u['Slope'] = pd.to_numeric(u.Slope, errors='coerce'); print(u.Response_variable.value_counts())
us = u.groupby('Species').agg(pub=('Slope', 'mean'), pub_med=('Slope', 'median'), n_est=('Slope', 'size'), dist=('Migration_distance', 'first')).reset_index(); out = []
for m in ('q10', 'a50', 'alog', 'sq10'):
    x = s[s.measure == m].merge(us, left_on='species', right_on='Species')
    if len(x) < 8: continue
    w = 1 / (x.se ** 2 + 0.25); rr = np.corrcoef(x.slope, x.pub)[0, 1]; from scipy import stats; rho = stats.spearmanr(x.slope, x.pub)
    out.append(dict(measure=m, species=len(x), ours_mean=x.slope.mean(), ours_wmean=np.average(x.slope, weights=w), published_mean=x.pub.mean(), published_median=x.pub_med.median(), pearson=rr, spearman=rho.statistic, p=rho.pvalue, both_negative=((x.slope < 0) & (x.pub < 0)).mean(),
                    ours_short=x.slope[x.dist == 'short'].mean(), ours_long=x.slope[x.dist == 'long'].mean(), pub_short=x.pub[x.dist == 'short'].mean(), pub_long=x.pub[x.dist == 'long'].mean(), n_short=(x.dist == 'short').sum(), n_long=(x.dist == 'long').sum()))
    x.to_csv(f'r_usui_species_{m}.tsv', sep='\t', index=False)
o = pd.DataFrame(out); o.to_csv('r_usui.tsv', sep='\t', index=False); print(o.round(3).T.to_string())
