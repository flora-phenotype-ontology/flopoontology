"""POST HOC checks (written after seeing results_B.tsv).  Writes posthoc.tsv and posthoc.json."""
import json, numpy as np, pandas as pd, statsmodels.api as sm
from shlib import *
z = np.load('data/pred.npz', allow_pickle=True); cols = [str(c) for c in z['cols']]
PR = pd.DataFrame(z['P'], columns=cols); PR['gbifID'] = z['ids']
D = pd.read_parquet('data/sheets.parquet').merge(PR, on='gbifID'); D = D[D.dated & (D.taxon != '')].copy(); D['species'] = D.taxon
D['yr'] = (D.year - 1960) / 10.0; D['logh'] = np.log10(D.h); D['gbifsrc'] = (D.src == 'gbif-cache') * 1.0; D['inst2'] = D.inst.where(D.inst != '', 'unknown')
D['blk'] = np.floor(D.cy / 3) * 1000 + np.floor(D.cx / 3); D['unit'] = D.species + '|' + D.cy.astype(str) + '|' + D.cx.astype(str)
D['A_lw'] = D.A_mlp_leaf_length - D.A_mlp_leaf_width
G = D[D.lat.notna() & D.aT6.notna()].copy(); u = G.groupby('unit').agg(n=('yr', 'size'), span=('year', lambda y: y.max() - y.min())); G = G.join(u, on='unit')
ang = G.doy * 2 * np.pi / 365.25; G['s'] = np.sin(ang); G['c'] = np.cos(ang); m = G.groupby('unit')[['s', 'c']].transform('mean')
cen = (np.arctan2(m.s, m.c) * 365.25 / (2 * np.pi)) % 365.25; G['rel'] = (((G.doy - cen) + 182.625) % 365.25 - 182.625) / 100.0; G['rel2'] = G.rel ** 2
COV = ['rel', 'rel2', 'det_fl', 'gbifsrc', 'logh']; CL = ['blk', 'year']; res = []; ex = {}
def add(r):
    if r: res.append(r); print({k: (round(float(v), 5) if isinstance(v, (float, np.floating)) else v) for k, v in r.items() if not k.endswith('_sdw')}, flush=True)
OUTS = {'B len': 'B_ridge_len', 'B lw': 'B_ridge_lw', 'B wid': 'B_ridge_wid', 'A len': 'A_mlp_leaf_length', 'A lw': 'A_lw', 'A wid': 'A_mlp_leaf_width'}

# 1. decade profile (is the trend gradual, or a step?): decade dummies, unit + herbarium FE, reference 1950s
P1 = G[(G.n >= 2)].copy(); P1['dec'] = (np.floor(P1.year / 10) * 10).astype(int).clip(1900, 2010); decs = [d for d in sorted(P1.dec.unique()) if d != 1950]
for d in decs: P1[f'd{d}'] = (P1.dec == d) * 1.0
for nm, c in OUTS.items():
    add(fe_fit(P1, c, [f'd{d}' for d in decs] + COV, ['unit', 'inst2'], CL, 'P1 decade profile, units >= 2 sheets: ' + nm))
# the same without coordinates: all dated sheets, species x country + herbarium
Dc = D[D.country != ''].copy(); Dc['uc'] = Dc.species + '|' + Dc.country; Dc['blk'] = pd.factorize(Dc.country)[0]; Dc['dec'] = (np.floor(Dc.year / 10) * 10).astype(int).clip(1900, 2010)
for d in decs: Dc[f'd{d}'] = (Dc.dec == d) * 1.0
for nm, c in OUTS.items():
    add(fe_fit(Dc, c, [f'd{d}' for d in decs] + ['det_fl', 'gbifsrc', 'logh'], ['uc', 'inst2'], CL, 'P1 decade profile, all dated sheets, species x country: ' + nm))

# 2. LeafMachine3 measurements themselves against year (no model): within species, sheets with a ruler and >= 3 leaves
L = pd.read_csv('data/lm3_sheets.tsv', sep='\t').merge(D[['gbifID', 'species', 'year', 'yr', 'inst2', 'det_fl', 'logh', 'gbifsrc', 'country', 'B_ridge_lw', 'B_ridge_len', 'A_lw', 'A_mlp_leaf_length']], on='gbifID')
L = L[(L.n_len >= 3)].copy(); L['blk'] = pd.factorize(L.country)[0]
for y in ('med_lw', 'med_len', 'med_wid', 'p90_len', 'B_ridge_lw', 'B_ridge_len', 'A_lw'):
    add(fe_fit(L, y, ['yr'], ['species'], CL, 'P2 LM3-measured sheets, species FE: ' + y))
    add(fe_fit(L, y, ['yr', 'det_fl', 'gbifsrc', 'logh'], ['species', 'inst2'], CL, 'P2 LM3-measured sheets, species + herbarium FE: ' + y))
ex['lm3_dated_sheets'] = int(len(L)); ex['lm3_year_sd_within_species'] = float((L.year - L.groupby('species').year.transform('mean')).std())

# 3. does the year trend scale with local warming?  warming of the cell = mean anomaly of the sheet's 12 months, as a function of year: use aT12 trend per 6-degree block
b = G.groupby('blk').apply(lambda d: np.polyfit(d.yr, d.aT12, 1)[0] if len(d) >= 200 and d.yr.std() > 1 else np.nan, include_groups=False).rename('warm_rate'); P3 = G.join(b, on='blk').dropna(subset=['warm_rate'])
P3['yr_x_warm'] = P3.yr * (P3.warm_rate - P3.warm_rate.mean()); ex['warm_rate_C_per_decade'] = dict(mean=float(P3.warm_rate.mean()), sd=float(P3.warm_rate.std()), blocks=int(P3.blk.nunique()))
for nm, c in OUTS.items():
    add(fe_fit(P3[P3.n >= 2], c, ['yr', 'yr_x_warm'] + COV, ['unit', 'inst2'], CL, 'P3 year x local warming rate (C per decade), units >= 2: ' + nm))

# 4. rain: placebo and replication, all units with >= 2 sheets and units with >= 5
for nm, c in OUTS.items():
    for lab, Z in (('units >= 5', G[G.n >= 5]), ('units >= 2', G[G.n >= 2])):
        add(fe_fit(Z, c, ['aT6', 'aP6', 'aT6_lead', 'aP6_lead', 'yr'] + COV, ['unit', 'inst2'], CL, f'P4 before and one-year-after windows together, {lab}: {nm}'))
    Z = G[G.n >= 2]
    add(fe_fit(Z[Z.year < 1970], c, ['aT6', 'aP6', 'yr'] + COV, ['unit', 'inst2'], CL, 'P4 units >= 2, before 1970: ' + nm)); add(fe_fit(Z[Z.year >= 1970], c, ['aT6', 'aP6', 'yr'] + COV, ['unit', 'inst2'], CL, 'P4 units >= 2, from 1970: ' + nm))
    add(fe_fit(Z[Z.country.isin(['US', 'CA'])], c, ['aT6', 'aP6', 'yr'] + COV, ['unit', 'inst2'], CL, 'P4 units >= 2, North America: ' + nm)); add(fe_fit(Z[~Z.country.isin(['US', 'CA'])], c, ['aT6', 'aP6', 'yr'] + COV, ['unit', 'inst2'], CL, 'P4 units >= 2, rest of the world: ' + nm))
    add(fe_fit(Z[Z.annP < 500], c, ['aT6', 'aP6', 'yr'] + COV, ['unit', 'inst2'], CL, 'P4 units >= 2, dry sites: ' + nm)); add(fe_fit(Z[Z.annP >= 1000], c, ['aT6', 'aP6', 'yr'] + COV, ['unit', 'inst2'], CL, 'P4 units >= 2, wet sites: ' + nm))
    add(fe_fit(Z, c, ['aT6', 'aP6', 'yr'] + COV, [['unit', 'inst2']], CL, 'P4 units >= 2, unit x herbarium FE: ' + nm))
    add(fe_fit(Z, c, ['aT12', 'aP12', 'yr'] + COV, ['unit', 'inst2'], CL, 'P4 units >= 2, 12 months: ' + nm))

# 5. between-species against within-species temperature slope of leaf length (flora values for the between-species slope)
T = pd.read_csv('/mnt/data2/leechuck/flopoontology/local-corpora/trait-vision/applications/species-traits.tsv', sep='\t', usecols=['taxon', 'family', 'genus', 'leaf_length', 'mat', 'logmap'], na_values=['NA']).dropna()
X = sm.add_constant(T[['mat', 'logmap']]); m0 = sm.OLS(T.leaf_length, X).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(T.family)[0]})
Tf = T[T.groupby('family').taxon.transform('size') >= 2]; xf = Tf[['leaf_length', 'mat', 'logmap']] - Tf.groupby('family')[['leaf_length', 'mat', 'logmap']].transform('mean')
m1 = sm.OLS(xf.leaf_length, xf[['mat', 'logmap']]).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(Tf.family)[0]})
Tg = T[T.groupby('genus').taxon.transform('size') >= 2]; xg = Tg[['leaf_length', 'mat', 'logmap']] - Tg.groupby('genus')[['leaf_length', 'mat', 'logmap']].transform('mean')
m2 = sm.OLS(xg.leaf_length, xg[['mat', 'logmap']]).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(Tg.genus)[0]})
ex['between_species_flora_leaf_length_pct_per_C'] = {k: dict(species=int(n), est=float(pct(m.params['mat'])), lo=float(pct(m.conf_int().loc['mat', 0])), hi=float(pct(m.conf_int().loc['mat', 1])))
                                                     for k, m, n in (('all species', m0, len(T)), ('within family', m1, len(Tf)), ('within genus', m2, len(Tg)))}
# the same between-species slope with the ruler head's species means on the sheets' own site temperatures (same instrument, same climate source)
sm_ = G.groupby('species').agg(y=('B_ridge_len', 'mean'), mat=('mat', 'mean'), lp=('annP', lambda v: np.log10(v.mean() + 10)), n=('mat', 'size')).dropna(); sm_ = sm_[sm_.n >= 3]
mb = sm.OLS(sm_.y, sm.add_constant(sm_[['mat', 'lp']])).fit(); ex['between_species_ruler_head_pct_per_C'] = dict(species=int(len(sm_)), est=float(pct(mb.params['mat'])), lo=float(pct(mb.conf_int().loc['mat', 0])), hi=float(pct(mb.conf_int().loc['mat', 1])))
print(json.dumps(ex, indent=1))
pd.DataFrame(res).to_csv('posthoc.tsv', sep='\t', index=False, float_format='%.6g'); json.dump(ex, open('posthoc.json', 'w'), indent=1)
