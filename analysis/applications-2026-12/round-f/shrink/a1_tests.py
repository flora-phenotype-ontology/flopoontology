"""H1-H5: within-species change of predicted leaf size and shape with year and temperature.  python a1_tests.py INSTRUMENT
INSTRUMENT = B (ruler head) or A (flora head, MLP).  Writes results_<I>.tsv and extra_<I>.json."""
import sys, json, numpy as np, pandas as pd, statsmodels.api as sm
from shlib import *
I = sys.argv[1]; rng = np.random.default_rng(1)
z = np.load('data/pred.npz', allow_pickle=True); cols = [str(c) for c in z['cols']]
PR = pd.DataFrame(z['P'], columns=cols); PR['gbifID'] = z['ids']
OUT = {'B': dict(len='B_ridge_len', wid='B_ridge_wid', area='B_ridge_area', lw='B_ridge_lw'),
       'A': dict(len='A_mlp_leaf_length', wid='A_mlp_leaf_width', area='A_mlp_leaf_area'),
       'R': dict(len='A_ridge_leaf_length', wid='A_ridge_leaf_width', area='A_ridge_leaf_area')}[I]
D = pd.read_parquet('data/sheets.parquet').merge(PR, on='gbifID')
D = D[D.dated & (D.taxon != '')].copy(); D['species'] = D.taxon
for k, c in OUT.items(): D[k] = D[c]
if 'lw' not in OUT: D['lw'] = D.len - D.wid
D['yr'] = (D.year - 1960) / 10.0                                    # decades
D['logh'] = np.log10(D.h); D['gbifsrc'] = (D.src == 'gbif-cache') * 1.0
D['blk'] = np.floor(D.cy / 3) * 1000 + np.floor(D.cx / 3); D['unit'] = D.species + '|' + D.cy.astype(str) + '|' + D.cx.astype(str)
D['inst2'] = D.inst.where(D.inst != '', 'unknown')
print('dated sheets with prediction', len(D), 'species', D.species.nunique(), 'located', int(D.lat.notna().sum()))
G = D[D.lat.notna() & D.aT6.notna()].copy()
# day of year relative to the unit's circular mean
ang = G.doy * 2 * np.pi / 365.25; G['s'] = np.sin(ang); G['c'] = np.cos(ang); m = G.groupby('unit')[['s', 'c']].transform('mean')
cen = (np.arctan2(m.s, m.c) * 365.25 / (2 * np.pi)) % 365.25; G['rel'] = (((G.doy - cen) + 182.625) % 365.25 - 182.625) / 100.0; G['rel2'] = G.rel ** 2
u = G.groupby('unit').agg(n=('yr', 'size'), span=('year', lambda y: y.max() - y.min())); G = G.join(u, on='unit')
COV = ['rel', 'rel2', 'det_fl', 'gbifsrc', 'logh']; CL = ['blk', 'year']
res = []
def add(r):
    if r: res.append(r); print({k: (round(v, 5) if isinstance(v, float) else v) for k, v in r.items() if not k.endswith('_sdw')}, flush=True)
REG = {'North America (US, CA)': ['US', 'CA'], 'Latin America': ['BR', 'MX', 'CR', 'PE', 'EC', 'VE', 'PA', 'CO', 'BO', 'AR', 'GT', 'NI', 'HN', 'CL', 'PY', 'GY', 'SR', 'GF', 'BZ', 'SV', 'UY', 'CU', 'DO', 'JM', 'PR', 'HT'],
       'Africa': None, 'Asia-Pacific': None}
AF = set('GA TZ CM CD MG ZA KE ET UG ZM ZW MW MZ AO NG GH CI LR SL GN SN ML BF NE TD CF CG GQ RW BI SO SD SS ER DJ NA BW SZ LS TG BJ GM GW MR MA DZ TN LY EG ST KM SC MU RE'.split())
AS = set('CN RU IN ID MY PH TH VN LA KH MM NP BT LK JP KR TW PG AU NZ FJ SB NC VU PK BD KZ MN IR TR'.split())
def region(c):
    if c in ('US', 'CA'): return 'North America'
    if c in REG['Latin America']: return 'Latin America'
    if c in AF: return 'Africa'
    if c in AS: return 'Asia-Pacific'
    return 'other'
G['region'] = G.country.map(region); D['region'] = D.country.map(region)

# ------------------------------------------------------------------ H1: year trend
H1 = G[(G.n >= 5) & (G.span >= 30)]
for y in ('len', 'area', 'wid', 'lw'):
    add(fe_fit(H1, y, ['yr'], ['unit'], CL, 'H1 unit FE, no covariates'))
    add(fe_fit(H1, y, ['yr'] + COV, ['unit'], CL, 'H1 unit FE + covariates'))
    add(fe_fit(H1, y, ['yr'] + COV, ['unit', 'inst2'], CL, 'H1 PRIMARY unit + herbarium FE + covariates'))
for y in ('len', 'lw'):
    add(fe_fit(H1[H1.det_fl >= 0.8], y, ['yr'] + COV, ['unit', 'inst2'], CL, 'H1 flowering sheets (score >= 0.8)'))
    add(fe_fit(H1[H1.det_fl < 0.3], y, ['yr'] + COV, ['unit', 'inst2'], CL, 'H1 sheets without flowers (score < 0.3)'))
    for rg in ('North America', 'Latin America', 'Africa', 'Asia-Pacific'):
        add(fe_fit(H1[H1.region == rg], y, ['yr'] + COV, ['unit', 'inst2'], CL, 'H1 ' + rg))
    add(fe_fit(H1[H1.year < 1970], y, ['yr'] + COV, ['unit', 'inst2'], CL, 'H1 before 1970'))
    add(fe_fit(H1[H1.year >= 1970], y, ['yr'] + COV, ['unit', 'inst2'], CL, 'H1 from 1970'))
    add(fe_fit(H1[H1.src == 'publisher'], y, ['yr'] + COV[:3] + ['logh'], ['unit', 'inst2'], CL, 'H1 publisher images only'))
    add(fe_fit(G[G.n >= 2], y, ['yr'] + COV, ['unit', 'inst2'], CL, 'H1 all units with >= 2 sheets'))
    add(fe_fit(G[G.n >= 2], y, ['yr'] + COV, [['unit', 'inst2']], CL, 'H1 unit x herbarium FE (same species, cell and herbarium)'))
    # all dated sheets (no coordinates needed): species x country and herbarium FE
    Dc = D[D.country != ''].copy(); Dc['uc'] = Dc.species + '|' + Dc.country; Dc['blk'] = pd.factorize(Dc.country)[0]
    add(fe_fit(Dc, y, ['yr', 'det_fl', 'gbifsrc', 'logh'], ['uc', 'inst2'], CL, 'H1 secondary: all dated sheets, species x country + herbarium FE (clusters country x year)'))
    Dc['uci'] = Dc.uc + '|' + Dc.inst2
    add(fe_fit(Dc, y, ['yr', 'det_fl', 'gbifsrc', 'logh'], ['uci'], CL, 'H1 secondary: all dated sheets, species x country x herbarium FE'))

# ------------------------------------------------------------------ H2: temperature of the 6 months before collection
H2 = G[G.n >= 5]
X2 = ['aT6', 'aP6', 'yr'] + COV
for y in ('len', 'area', 'wid', 'lw'):
    add(fe_fit(H2, y, X2, ['unit', 'inst2'], CL, 'H2 PRIMARY 6 months, unit + herbarium FE'))
for y in ('len', 'lw'):
    add(fe_fit(H2, y, ['aT6', 'aP6', 'yr'], ['unit'], CL, 'H2 unit FE, no covariates'))
    add(fe_fit(H2, y, ['aT3', 'aP3', 'yr'] + COV, ['unit', 'inst2'], CL, 'H2 3 months'))
    add(fe_fit(H2, y, ['aT12', 'aP12', 'yr'] + COV, ['unit', 'inst2'], CL, 'H2 12 months'))
    add(fe_fit(H2, y, ['aT6_lead', 'aP6_lead', 'yr'] + COV, ['unit', 'inst2'], CL, 'H2 placebo: same months one year AFTER collection'))
    add(fe_fit(H2, y, ['aT6', 'aT6_lead', 'aP6', 'yr'] + COV, ['unit', 'inst2'], CL, 'H2 before and placebo-after in one model'))
    add(fe_fit(H2, y, ['aT6', 'aT6_lag', 'aP6', 'yr'] + COV, ['unit', 'inst2'], CL, 'H2 with the year before'))
    add(fe_fit(G[G.n >= 2], y, X2, ['unit', 'inst2'], CL, 'H2 all units with >= 2 sheets'))
    add(fe_fit(H2[H2.det_fl >= 0.8], y, X2, ['unit', 'inst2'], CL, 'H2 flowering sheets'))
    add(fe_fit(H2[H2.det_fl < 0.3], y, X2, ['unit', 'inst2'], CL, 'H2 sheets without flowers'))
    for rg in ('North America', 'Latin America', 'Africa', 'Asia-Pacific'):
        add(fe_fit(H2[H2.region == rg], y, X2, ['unit', 'inst2'], CL, 'H2 ' + rg))
    add(fe_fit(H2[H2.year < 1970], y, X2, ['unit', 'inst2'], CL, 'H2 before 1970')); add(fe_fit(H2[H2.year >= 1970], y, X2, ['unit', 'inst2'], CL, 'H2 from 1970'))
    add(fe_fit(H2[H2.annP < 500], y, X2, ['unit', 'inst2'], CL, 'H2 dry sites (< 500 mm)')); add(fe_fit(H2[H2.annP >= 1000], y, X2, ['unit', 'inst2'], CL, 'H2 wet sites (>= 1000 mm)'))
    add(fe_fit(H2[H2.mat < 10], y, X2, ['unit', 'inst2'], CL, 'H2 cold sites (MAT < 10 C)')); add(fe_fit(H2[H2.mat >= 20], y, X2, ['unit', 'inst2'], CL, 'H2 warm sites (MAT >= 20 C)'))
    add(fe_fit(H2[H2.lat.abs() >= 23.5], y, X2, ['unit', 'inst2'], CL, 'H2 outside the tropics')); add(fe_fit(H2[H2.lat.abs() < 23.5], y, X2, ['unit', 'inst2'], CL, 'H2 tropics'))
    Z = H2.copy(); Z['dry'] = (Z.annP < 500) * 1.0; Z['aT6_dry'] = Z.aT6 * Z.dry; Z['cold'] = (Z.mat < 10) * 1.0; Z['aT6_cold'] = Z.aT6 * Z.cold
    add(fe_fit(Z, y, ['aT6', 'aT6_dry', 'aT6_cold', 'aP6', 'yr'] + COV, ['unit', 'inst2'], CL, 'H2 interactions with dry and cold sites'))
# shuffle placebo
sh = {}
for y in ('len', 'lw'):
    Z = H2.dropna(subset=[y] + X2).copy(); draws = []
    gid = pd.factorize(Z.unit)[0]
    for b in range(50):
        o = np.lexsort((rng.random(len(Z)), gid)); src = Z.iloc[np.argsort(gid, kind='stable')]            # permute rows within unit
        Zs = Z.iloc[np.argsort(gid, kind='stable')].copy(); Zs[['aT6', 'aP6']] = Z.iloc[o][['aT6', 'aP6']].values
        r = fe_fit(Zs, y, X2, ['unit', 'inst2'], CL); draws.append(r['aT6'])
    sh[y] = dict(mean=float(np.mean(draws)), sd=float(np.std(draws)), lo=float(np.min(draws)), hi=float(np.max(draws)))
print('shuffle', sh)

# ------------------------------------------------------------------ H3: spatial cline against year-to-year response (species FE)
S3 = G.copy(); S3['logP'] = np.log10(S3.annP + 10)
sp = S3.groupby('species').agg(ncell=('unit', 'nunique'), tr=('mat', lambda v: v.max() - v.min())); S3 = S3.join(sp, on='species'); S3 = S3[(S3.ncell >= 3) & (S3.tr >= 3)]
ex = {'shuffle': sh}
def contrast(z, y, cols, fe, a, b, tag):
    z = z.dropna(subset=[y] + cols).copy(); groups = [pd.factorize(z[f])[0] for f in fe]
    cnt = np.bincount(groups[0]); keep = cnt[groups[0]] >= 2; z = z[keep]; groups = [pd.factorize(g[keep])[0] for g in groups]
    x = demean(z, [y] + cols, groups); cl = pd.factorize(pd.MultiIndex.from_frame(z[CL]))[0]
    m = sm.OLS(x[y].values, x[cols].values).fit(cov_type='cluster', cov_kwds={'groups': cl}); V = m.cov_params(); ia, ib = cols.index(a), cols.index(b)
    d = m.params[ia] - m.params[ib]; se = np.sqrt(V[ia, ia] + V[ib, ib] - 2 * V[ia, ib]); ci = m.conf_int()
    r = dict(test=tag, outcome=y, sheets=len(z), species=z.species.nunique(), units=int(groups[0].max() + 1), clusters=int(cl.max() + 1))
    for k, c in enumerate(cols): r[c] = m.params[k]; r[c + '_lo'] = ci[k, 0]; r[c + '_hi'] = ci[k, 1]
    r['diff'] = d; r['diff_lo'] = d - 1.96 * se; r['diff_hi'] = d + 1.96 * se; add(r)
for y in ('len', 'area', 'wid', 'lw'):
    contrast(S3, y, ['mat', 'aT12', 'logP', 'aP12', 'yr', 'det_fl', 'gbifsrc', 'logh'], ['species', 'inst2'], 'mat', 'aT12', 'H3 PRIMARY species + herbarium FE: spatial (mat) against temporal (aT12)')
for y in ('len', 'lw'):
    contrast(S3, y, ['mat', 'aT12', 'logP', 'aP12', 'yr', 'det_fl', 'gbifsrc', 'logh'], ['species'], 'mat', 'aT12', 'H3 species FE only')
    S3['spi'] = S3.species + '|' + S3.inst2
    contrast(S3, y, ['mat', 'aT12', 'logP', 'aP12', 'yr', 'det_fl', 'gbifsrc', 'logh'], ['spi'], 'mat', 'aT12', 'H3 species x herbarium FE (cline within one herbarium)')
    contrast(S3, y, ['mat', 'aT6', 'logP', 'aP6', 'yr', 'det_fl', 'gbifsrc', 'logh'], ['species', 'inst2'], 'mat', 'aT6', 'H3 with the 6-month anomaly')
    for rg in ('North America', 'Latin America', 'Africa', 'Asia-Pacific'):
        contrast(S3[S3.region == rg], y, ['mat', 'aT12', 'logP', 'aP12', 'yr', 'det_fl', 'gbifsrc', 'logh'], ['species', 'inst2'], 'mat', 'aT12', 'H3 ' + rg)

# ------------------------------------------------------------------ H4: do traits predict the response?
T = pd.read_csv('/mnt/data2/leechuck/flopoontology/local-corpora/trait-vision/applications/species-traits.tsv', sep='\t', usecols=['taxon', 'family', 'growth', 'annual', 'leaf_length'], na_values=['NA']).rename(columns={'taxon': 'species', 'family': 'fam', 'leaf_length': 'flora_len'})
Z = H2.merge(T, on='species', how='left')
Z['woody'] = np.where(Z.growth == 'woody', 1.0, np.where(Z.growth == 'herb', 0.0, np.nan))
for mod in ('woody', 'annual', 'flora_len'):
    for y in ('len', 'lw'):
        z4 = Z.dropna(subset=[mod, 'fam']).copy(); fm = z4.groupby('fam')[mod].transform('mean')
        z4['aT_x_within'] = z4.aT6 * (z4[mod] - fm); z4['aT_x_family'] = z4.aT6 * (fm - z4[mod].mean())
        add(fe_fit(z4, y, ['aT6', 'aT_x_within', 'aT_x_family', 'aP6', 'yr'] + COV, ['unit', 'inst2'], CL, f'H4 aT6 x {mod} (within family; family mean separately)'))
        z4['yr_x_within'] = z4.yr * (z4[mod] - fm); z4['yr_x_family'] = z4.yr * (fm - z4[mod].mean())
        add(fe_fit(z4, y, ['yr', 'yr_x_within', 'yr_x_family'] + COV, ['unit', 'inst2'], CL, f'H4 year x {mod} (within family; family mean separately)'))
for gname, k in (('woody', Z.woody == 1), ('herb', Z.woody == 0), ('annual', Z.annual == 1)):
    for y in ('len', 'lw'): add(fe_fit(Z[k], y, X2, ['unit', 'inst2'], CL, 'H4 subset ' + gname))
R = pd.DataFrame(res); R.insert(0, 'instrument', I); R.to_csv(f'results_{I}.tsv', sep='\t', index=False, float_format='%.6g'); json.dump(ex, open(f'extra_{I}.json', 'w'), indent=1)
print('rows', len(R))
