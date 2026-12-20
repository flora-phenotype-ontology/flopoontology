"""Task 3 and 4: flowering day of herbarium sheets against temperature and rain of the preceding 3 months, 1901-2024.
Unit of fixed effects: species x 2-degree cell (as in the photograph analysis).  Writes pheno_results.tsv, pheno_species_slopes.tsv, pheno_extra.json."""
import numpy as np, pandas as pd, json, statsmodels.api as sm
from phenlib import *
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 40)
THR = json.load(open('detector/thresholds.json')); K = ['spk', 'cy', 'cx']; rng = np.random.default_rng(0)
D = pd.read_parquet('sheets.parquet'); D = D[D.lat.notna() & (D.year >= 1902) & (D.year <= 2024)].copy()
D['cy'] = np.floor(D.lat / 2).astype('int16'); D['cx'] = np.floor(D.lon / 2).astype('int16'); D['yr'] = (D.year - 1970) / 10.0
print('dated georeferenced sheets 1902-2024:', len(D), 'species', D.spk.nunique())
rows = []; extra = {}
def add(r, **kw):
    if r is not None: r.update(kw); rows.append(r); print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items() if k in ('test', 'sheets', 'species', 'anomT', 'anomT_lo', 'anomT_hi', 'anomP', 'anomP_lo', 'anomP_hi')}, flush=True)

def build(flow, others=None, nmin=5, months=3, lag=0):
    """Centres from the flowering sheets `flow`; returns flowering sheets (and `others` placed on the same centres) with anomalies."""
    cen = centre(flow, K, nmin); a = anomalies(flow.merge(cen, on=K), months, lag)
    b = anomalies(others.merge(cen, on=K), months, lag) if others is not None else None
    return a, b

# ---------------------------------------------------------------- main set: record labels, whole archive
F = D[D.fl == 1]; print('sheets labelled flowering:', len(F), 'species', F.spk.nunique())
g, _ = build(F); g = g[g.conc >= 0.5].copy(); g['lat2'] = g.cy * 2 + 1
print('in species x cell units with >= 5 flowering sheets and one season (concentration >= 0.5):', len(g), 'species', g.spk.nunique(), 'units', g.groupby(K).ngroups)
extra['main_set'] = dict(sheets=len(g), species=int(g.spk.nunique()), units=int(g.groupby(K).ngroups), by_period={p: int(f(g.year).sum()) for p, f in PERIODS}, by_band={b: int(f(g.lat2).sum()) for b, f in BANDS})
for b, fb in BANDS:
    z = g[fb(g.lat2)]
    add(fit(z, K, tag=f'labels | {b} | all years'), set='labels', band=b, period='all')
    for p, fp in PERIODS: add(fit(z[fp(z.year)], K, tag=f'labels | {b} | {p}'), set='labels', band=b, period=p)
add(fit(g, K, tag='labels | all bands | all years'), set='labels', band='all', period='all')
for p, fp in PERIODS: add(fit(g[fp(g.year)], K, tag=f'labels | all bands | {p}'), set='labels', band='all', period=p)
N = g[BANDS[0][1](g.lat2)].copy()                                                          # northern temperate band: controls
# change over the century: one model, unit x period fixed effects, a slope per period
N['per'] = np.select([f(N.year) for _, f in PERIODS], [0, 1, 2]); Kp = K + ['per']
z = N[N.groupby(Kp).rel.transform('size') >= 2].copy()
for k in range(3): z[f'T{k}'] = z.anomT * (z.per == k)
cols = ['T0', 'T1', 'T2', 'anomP', 'yr']; gid = z.groupby(Kp).ngroup().values; x = z[['rel'] + cols] - z[['rel'] + cols].groupby(gid).transform('mean')
m = sm.OLS(x.rel, x[cols]).fit(cov_type='cluster', cov_kwds={'groups': block_year(z)}); V = m.cov_params()
for a_, b_ in ((2, 0), (2, 1), (1, 0)):
    dlt = m.params[f'T{a_}'] - m.params[f'T{b_}']; se = np.sqrt(V.loc[f'T{a_}', f'T{a_}'] + V.loc[f'T{b_}', f'T{b_}'] - 2 * V.loc[f'T{a_}', f'T{b_}'])
    extra[f'change N 30-65: {PERIODS[a_][0]} minus {PERIODS[b_][0]}'] = dict(diff=dlt, lo=dlt - 1.96 * se, hi=dlt + 1.96 * se, sheets=len(z), species=int(z.spk.nunique()))
# same species x cell units present before 1950 and from 1990
both = N.groupby(K).per.transform(lambda s: (s == 0).sum() >= 2 and (s == 2).sum() >= 2).astype(bool)
for p, fp in PERIODS: add(fit(N[both & fp(N.year)], K, tag=f'labels | N 30-65 | {p} | units present before 1950 and from 1990'), set='labels same units', band='N 30-65', period=p)
# sensitivity against temperature anomaly as a continuous change: decade interaction
z = N.copy(); z['Txyr'] = z.anomT * z.yr; add(fit(z, K, cols=('anomT', 'Txyr', 'anomP', 'yr'), tag='labels | N 30-65 | anomaly x decade interaction (Txyr = change of slope per decade)'), set='labels', band='N 30-65', period='interaction')
if rows[-1].get('Txyr') is not None: extra['slope change per decade N 30-65'] = {k: rows[-1][k] for k in ('Txyr', 'Txyr_lo', 'Txyr_hi')}
# ---------------------------------------------------------------- controls, northern band
add(fit(N, K, cols=('anomT',), tag='control | temperature only'), set='control', band='N 30-65', period='all')
add(fit(N, K, cols=('anomT', 'anomP'), tag='control | no year trend'), set='control', band='N 30-65', period='all')
add(fit(N[N.day != 1], K, tag='control | first days of months dropped'), set='control', band='N 30-65', period='all')
add(fit(N[N.rel.abs() <= 90], K, tag='control | within 90 days of the mean day'), set='control', band='N 30-65', period='all')
add(fit(N, K, y='rel', cols=('anomT', 'anomP', 'yr'), tag='control | seasonal species only (concentration >= 0.8)') if False else fit(N[N.conc >= 0.8], K, tag='control | concentration >= 0.8'), set='control', band='N 30-65', period='all')
add(fit(N[N.nn >= 20], K, tag='control | units with >= 20 flowering sheets'), set='control', band='N 30-65', period='all')
z = N.copy(); z['ins'] = z.inst; add(fit(z, K + ['ins'], tag='control | species x cell x herbarium fixed effects'), set='control', band='N 30-65', period='all')
z = N.copy(); z['dec'] = z.year // 10; add(fit(z, K + ['dec'], cols=('anomT', 'anomP'), tag='control | species x cell x decade fixed effects'), set='control', band='N 30-65', period='all')
z = N.drop_duplicates(K + ['year', 'doy']); add(fit(z, K, tag='control | one sheet per species, cell and day (duplicates removed)'), set='control', band='N 30-65', period='all')
ps = []
for it in range(50):
    z = N.copy(); o = z.groupby(K).anomT.transform(lambda s: rng.permutation(s.values)); z['anomT'] = o.values
    r = fit(z, K, tag='shuffle'); ps.append(r['anomT'])
extra['placebo: anomalies shuffled among sheets within species x cell (50 draws)'] = dict(mean=float(np.mean(ps)), sd=float(np.std(ps)), min=float(np.min(ps)), max=float(np.max(ps)))
print('placebo', extra['placebo: anomalies shuffled among sheets within species x cell (50 draws)'])
for months, lag, name in ((1, 0, 'month of the mean day only'), (2, 0, '2 months'), (3, 1, '3 months ending 1 month earlier'), (3, 3, '3 months ending 3 months earlier'), (3, 6, '3 months ending 6 months earlier'), (3, -3, 'placebo: the 3 months AFTER the mean flowering month'), (3, -6, 'placebo: months 4 to 6 after')):
    a, _ = build(F, months=months, lag=lag); a = a[(a.conc >= 0.5)]; a = a[BANDS[0][1](a.cy * 2 + 1)]
    add(fit(a, K, tag=f'window | {name}'), set='window', band='N 30-65', period='all')
# both windows in one model: before and after
a, _ = build(F, lag=-3); a = a[(a.conc >= 0.5)]; a = a[BANDS[0][1](a.cy * 2 + 1)][['gbifID', 'anomT']].rename(columns={'anomT': 'anomT_after'})
z = N.merge(a, on='gbifID'); add(fit(z, K, cols=('anomT', 'anomT_after', 'anomP', 'yr'), tag='window | before and after in one model (anomT = before)'), set='window', band='N 30-65', period='all')
if rows[-1].get('anomT_after') is not None: extra['after-window coefficient with before-window in the model'] = {k: rows[-1][k] for k in ('anomT_after', 'anomT_after_lo', 'anomT_after_hi')}
# collecting effort: mean day of all OTHER dated sheets (62 M record archive) of the same cell and year
C = pd.read_csv('ibex/cellyear.tsv', sep='\t'); cc = C.groupby(['cy', 'cx'])[['ssin', 'scos']].sum().reset_index().rename(columns={'ssin': 'cs', 'scos': 'ccs'})
z = N.merge(C, on=['cy', 'cx', 'year'], how='left').merge(cc, on=['cy', 'cx'], how='left'); ang = z.doy * 2 * np.pi / 365.25
om = np.arctan2(z.ssin - np.sin(ang), z.scos - np.cos(ang)) * 365.25 / (2 * np.pi); cm = np.arctan2(z.cs, z.ccs) * 365.25 / (2 * np.pi)
z['eff_day'] = ((om - cm + 182.625) % 365.25) - 182.625; z['logeff'] = np.log(z.n.clip(lower=1)); z = z[z.n >= 21]
add(fit(z, K, tag='effort | sheets in cell-years with >= 20 other sheets, no covariate'), set='effort', band='N 30-65', period='all')
add(fit(z, K, cols=('anomT', 'anomP', 'yr', 'eff_day', 'logeff'), tag='effort | + mean day of all other sheets of the cell-year, log number'), set='effort', band='N 30-65', period='all')
add(fit(z, K, y='eff_day', cols=('anomT', 'anomP', 'yr'), tag='effort | outcome = mean day of all other sheets of the cell-year'), set='effort', band='N 30-65', period='all')
# ---------------------------------------------------------------- sheets that do not show flowers, on the flowering centres
ST = D[(D.fl == 0) & (D.fr == 0)]; FR = D[(D.fl == 0) & (D.fr == 1)]
U = pd.read_csv('ibex/unlabelled.tsv.gz', sep='\t').rename(columns={'speciesKey': 'spk', 'institutionCode': 'inst'}); U = U[(U.year >= 1902) & (U.year <= 2024)]
U['cy'] = np.floor(U.lat / 2).astype('int16'); U['cx'] = np.floor(U.lon / 2).astype('int16'); U['yr'] = (U.year - 1970) / 10.0
units = N[K].drop_duplicates()
for name, O in (('sterile or vegetative sheets', ST), ('fruit-only sheets', FR), ('sheets without a label (all other sheets of the species)', U)):
    _, b = build(F, O); b = b[b.conc >= 0.5].merge(units, on=K)
    add(fit(b, K, tag=f'non-flowering | {name}, all'), set='non-flowering', band='N 30-65', period='all')
    add(fit(b[b.rel.abs() <= 90], K, tag=f'non-flowering | {name}, within 90 days of the mean flowering day'), set='non-flowering', band='N 30-65', period='all')
    if name.startswith('sterile'):
        # same units, flowering sheets
        uu = b[K].drop_duplicates(); add(fit(N.merge(uu, on=K), K, tag='non-flowering | flowering sheets of the units that have sterile sheets'), set='non-flowering', band='N 30-65', period='all')
# ---------------------------------------------------------------- southern temperate band in detail (priority: the photograph estimate there is fragile)
S = g[g.lat2 <= -23].copy(); extra['southern set by country'] = S.countryCode.value_counts().head(10).to_dict()
REG = [('Australia', ['AU']), ('New Zealand', ['NZ']), ('southern Africa', ['ZA', 'NA', 'BW', 'LS', 'SZ', 'ZW', 'MZ']), ('southern South America', ['AR', 'CL', 'UY', 'PY', 'BR', 'BO', 'PE'])]
for nm, cc_ in REG: add(fit(S[S.countryCode.isin(cc_)], K, tag=f'south | {nm}'), set='south', band='S 23-60', period='all')
add(fit(S[S.lat2 <= -30], K, tag='south | S 30-60 only'), set='south', band='S 30-60', period='all')
add(fit(S, K, cols=('anomT',), tag='south | temperature only'), set='south', band='S 23-60', period='all')
add(fit(S[S.day != 1], K, tag='south | first days of months dropped'), set='south', band='S 23-60', period='all')
add(fit(S[S.conc >= 0.8], K, tag='south | concentration >= 0.8'), set='south', band='S 23-60', period='all')
add(fit(S.drop_duplicates(K + ['year', 'doy']), K, tag='south | one sheet per species, cell and day'), set='south', band='S 23-60', period='all')
z = S.copy(); z['dec'] = z.year // 10; add(fit(z, K + ['dec'], cols=('anomT', 'anomP'), tag='south | species x cell x decade fixed effects'), set='south', band='S 23-60', period='all')
ps = []
for it in range(50):
    z = S.copy(); z['anomT'] = z.groupby(K).anomT.transform(lambda s: rng.permutation(s.values)).values; ps.append(fit(z, K, tag='shuffle')['anomT'])
extra['south placebo: anomalies shuffled within species x cell (50 draws)'] = dict(mean=float(np.mean(ps)), sd=float(np.std(ps)), min=float(np.min(ps)), max=float(np.max(ps)))
a, _ = build(F, lag=-3); a = a[(a.conc >= 0.5) & (a.cy * 2 + 1 <= -23)]; add(fit(a, K, tag='south | placebo: the 3 months AFTER the mean flowering month'), set='south', band='S 23-60', period='all')
z = S.merge(a[['gbifID', 'anomT']].rename(columns={'anomT': 'anomT_after'}), on='gbifID'); add(fit(z, K, cols=('anomT', 'anomT_after', 'anomP', 'yr'), tag='south | before and after in one model (anomT = before)'), set='south', band='S 23-60', period='all')
z = S.merge(C, on=['cy', 'cx', 'year'], how='left').merge(cc, on=['cy', 'cx'], how='left'); ang = z.doy * 2 * np.pi / 365.25
om = np.arctan2(z.ssin - np.sin(ang), z.scos - np.cos(ang)) * 365.25 / (2 * np.pi); cm_ = np.arctan2(z.cs, z.ccs) * 365.25 / (2 * np.pi)
z['eff_day'] = ((om - cm_ + 182.625) % 365.25) - 182.625; z['logeff'] = np.log(z.n.clip(lower=1)); z = z[z.n >= 21]
add(fit(z, K, tag='south | effort: cell-years with >= 20 other sheets, no covariate'), set='south', band='S 23-60', period='all')
add(fit(z, K, cols=('anomT', 'anomP', 'yr', 'eff_day', 'logeff'), tag='south | effort: + mean day of all other sheets of the cell-year'), set='south', band='S 23-60', period='all')
unitsS = S[K].drop_duplicates()
for name, O in (('sterile or vegetative sheets', ST), ('fruit-only sheets', FR), ('sheets without a label', U)):
    _, b = build(F, O); b = b[b.conc >= 0.5].merge(unitsS, on=K); add(fit(b[b.rel.abs() <= 90], K, tag=f'south | non-flowering: {name}, within 90 days of the mean flowering day'), set='south', band='S 23-60', period='all')
# share-based: probability that a labelled sheet shows flowers, early vs late in the season, against temperature (effort in numerator and denominator)
LB = D[(D.fl >= 0)]; _, b = build(F, LB); b = b[b.conc >= 0.5].merge(units, on=K); b = b[b.rel.abs() <= 120].copy()
b['isfl'] = (b.fl == 1) * 1.0; b['early'] = (b.rel < 0) * 1.0; b['Tearly'] = b.anomT * b.early; b['Tlate'] = b.anomT * (1 - b.early)
add(fit(b, K, y='isfl', cols=('Tearly', 'Tlate', 'early', 'yr'), tag='share | P(sheet in flower) per C, before (Tearly) and after (Tlate) the mean flowering day; labelled sheets'), set='share', band='N 30-65', period='all')
if rows[-1].get('Tearly') is not None: extra['share of labelled sheets in flower per C'] = {k: rows[-1][k] for k in ('Tearly', 'Tearly_lo', 'Tearly_hi', 'Tlate', 'Tlate_lo', 'Tlate_hi', 'sheets', 'species')}
# ---------------------------------------------------------------- species-fixed-effect (space and time) model, Park-style
gs, _ = (lambda c: (anomalies(F.assign(hem=(F.lat < 0) * 1).merge(c, on=['spk', 'hem'])), None))(centre(F.assign(hem=(F.lat < 0) * 1), ['spk', 'hem'], 10))
gs = gs[gs.conc >= 0.5]; zz = gs[(gs.lat >= 30) & (gs.lat < 65)]
add(fit(zz, ['spk', 'hem'], cols=('anomT', 'normT', 'anomP', 'yr'), tag='species fixed effects | N 30-65 | year-to-year (anomT) and across space (normT)'), set='species FE', band='N 30-65', period='all')
if rows[-1].get('normT') is not None: extra['space-for-time (normT), species fixed effects, N 30-65'] = {k: rows[-1][k] for k in ('normT', 'normT_lo', 'normT_hi', 'anomT', 'anomT_lo', 'anomT_hi', 'sheets', 'species')}
# ---------------------------------------------------------------- rain strata (task 4)
for tag, sub in (('N 30-65, under 500 mm', (g.lat2 >= 30) & (g.lat2 < 65) & (g.annP < 500)), ('N 30-65, 500 mm or more', (g.lat2 >= 30) & (g.lat2 < 65) & (g.annP >= 500)), ('N 30-65, mean window temperature under 10 C', (g.lat2 >= 30) & (g.lat2 < 65) & (g.normT < 10)), ('N 30-65, mean window temperature 10 C or more', (g.lat2 >= 30) & (g.lat2 < 65) & (g.normT >= 10)),
                 ('S 23-60, under 800 mm', (g.lat2 <= -23) & (g.annP < 800)), ('S 23-60, 800 mm or more', (g.lat2 <= -23) & (g.annP >= 800)), ('tropics, under 1,000 mm', (g.lat2.abs() < 23) & (g.annP < 1000)), ('tropics, 1,000 mm or more', (g.lat2.abs() < 23) & (g.annP >= 1000))):
    add(fit(g[sub], K, tag=f'rain | {tag}'), set='rain', band=tag, period='all')
    for p, fp in PERIODS: add(fit(g[sub & fp(g.year)], K, tag=f'rain | {tag} | {p}'), set='rain', band=tag, period=p)
# ---------------------------------------------------------------- detector-only sheets (pilot sheets with no usable record label)
DT = D[(D['class'] == 'no label') & D.det_fl.notna()]
for nm, thr in (('balanced threshold', THR['flower']), ('score >= 0.8', 0.8)):
    Fd = DT[DT.det_fl >= thr]; a, _ = build(Fd, nmin=3); a = a[a.conc >= 0.5]; a['lat2'] = a.cy * 2 + 1
    for b_, fb in BANDS: add(fit(a[fb(a.lat2)], K, tag=f'detector only ({nm}) | {b_}'), set='detector', band=b_, period='all')
    aN = a[BANDS[0][1](a.lat2)]
    for p, fp in PERIODS: add(fit(aN[fp(aN.year)], K, tag=f'detector only ({nm}) | N 30-65 | {p}'), set='detector', band='N 30-65', period=p)
Fn = DT[DT.det_fl < 0.3]; a, _ = build(Fn, nmin=3); a = a[a.conc >= 0.5]; add(fit(a[BANDS[0][1](a.cy * 2 + 1)], K, tag='detector only | sheets scored NOT flowering (< 0.3), own centres | N 30-65'), set='detector', band='N 30-65', period='all')
a, _ = build(DT, nmin=3); a = a[a.conc >= 0.5]; add(fit(a[BANDS[0][1](a.cy * 2 + 1)], K, tag='detector only | ALL unlabelled pilot sheets whatever the score | N 30-65'), set='detector', band='N 30-65', period='all')
# labels and detector together
FA = D[(D.fl == 1) | ((D['class'] == 'no label') & (D.det_fl >= THR['flower']))]; a, _ = build(FA); a = a[a.conc >= 0.5]; a['lat2'] = a.cy * 2 + 1
for b_, fb in BANDS: add(fit(a[fb(a.lat2)], K, tag=f'labels or detector | {b_}'), set='labels+detector', band=b_, period='all')
# ---------------------------------------------------------------- species shared with the photograph analysis
tx = pd.read_csv('/home/leechuck/tmp/paper-d/flowering/data/obs-taxa.tsv', sep='\t'); ph = pd.read_csv('/home/leechuck/tmp/paper-d/flowering/results/species_slopes_q10_n10.tsv', sep='\t').merge(tx, left_on='sp', right_on='species_taxon_id')
pg = pd.read_parquet('/home/leechuck/tmp/paper-d/climq/d_groups.parquet', columns=['sp', 'cy', 'cx', 'cen', 'conc', 'med', 'q10', 'n']).merge(tx, left_on='sp', right_on='species_taxon_id')
names = D[['spk', 'species']].drop_duplicates('spk'); N = N.merge(names.rename(columns={'species': 'name'}), on='spk'); g2 = g.merge(names.rename(columns={'species': 'name'}), on='spk')
inph = N.name.isin(set(pg.taxon)); extra['photo overlap'] = dict(species_in_photo_units=int(N[inph].spk.nunique()), sheets=int(inph.sum()))
add(fit(N[inph], K, tag='photo species | sheets of species in the photograph model, N 30-65, all years'), set='photo overlap', band='N 30-65', period='all')
for p, fp in PERIODS: add(fit(N[inph & fp(N.year)], K, tag=f'photo species | N 30-65 | {p}'), set='photo overlap', band='N 30-65', period=p)
add(fit(N[~inph], K, tag='photo species | sheets of species NOT in the photograph model, N 30-65'), set='photo overlap', band='N 30-65', period='all')
# photograph model on the same species (re-fit of d_rain on the overlap)
pgf = pd.read_parquet('/home/leechuck/tmp/paper-d/climq/d_groups.parquet').merge(tx, left_on='sp', right_on='species_taxon_id'); pgf = pgf[(pgf.conc >= 0.5) & (pgf.lat >= 30) & (pgf.lat < 65)]
def pfit(z, y, tag):
    gid = pd.factorize(z.sp.astype(str) + '_' + z.cy.astype(str) + '_' + z.cx.astype(str))[0]; cols = [y, 'anomT', 'anomP', 'yr', 'logn', 'logeff']; x = z[cols] - z[cols].groupby(gid).transform('mean')
    m = sm.OLS(x[y], x[cols[1:]]).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize((z.cy.astype('int64') // 3) * 1000000 + (z.cx.astype('int64') // 3) * 10000 + z.py.astype('int64'))[0]}); ci = m.conf_int()
    return dict(test=tag, sheets=len(z), species=int(z.sp.nunique()), anomT=m.params['anomT'], anomT_lo=ci.loc['anomT', 0], anomT_hi=ci.loc['anomT', 1], anomP=m.params['anomP'] * np.log(2), anomP_lo=ci.loc['anomP', 0] * np.log(2), anomP_hi=ci.loc['anomP', 1] * np.log(2))
shared = set(N.name)
for y in ('q10', 'med'):
    add(pfit(pgf, y, f'photographs 2008-2025 | N 30-65 | all species | {y} (units = species x cell x year)'), set='photo', band='N 30-65', period='2008-2025')
    add(pfit(pgf[pgf.taxon.isin(shared)], y, f'photographs 2008-2025 | N 30-65 | species shared with sheets | {y}'), set='photo', band='N 30-65', period='2008-2025')
# mean flowering day: sheets vs photographs, per species x cell
cs = g2.groupby(['name', 'cy', 'cx']).agg(cen_s=('cen', 'first'), n_s=('rel', 'size')).reset_index(); cp = pg.groupby(['taxon', 'cy', 'cx']).agg(cen_p=('cen', 'first'), medp=('med', 'mean')).reset_index(); cp['day_p'] = (cp.cen_p + cp.medp) % 365
cm = cs.merge(cp, left_on=['name', 'cy', 'cx'], right_on=['taxon', 'cy', 'cx']); dd = ((cm.cen_s - cm.day_p + 182.625) % 365.25) - 182.625
cr = np.corrcoef(np.cos((cm.cen_s - cm.day_p) * 2 * np.pi / 365.25), np.ones(len(cm)))[0, 1] if False else None
extra['mean flowering day, sheets against photographs (species x cell)'] = dict(units=len(cm), species=int(cm.name.nunique()), median_difference_days=float(dd.median()), mean_abs_difference=float(dd.abs().mean()), within_30_days=float((dd.abs() <= 30).mean()),
    pearson_r_northern_units=float(np.corrcoef(cm.cen_s[cm.cy >= 15], cm.day_p[cm.cy >= 15])[0, 1]) if (cm.cy >= 15).sum() > 10 else None)
cm.to_csv('pheno_meanday_sheets_vs_photos.tsv', sep='\t', index=False)
# species slopes from sheets
sl = []
for (spk, name), z in N.groupby(['spk', 'name']):
    if len(z) < 30: continue
    gid = z.groupby(K).ngroup().values; x = z[['rel', 'anomT', 'yr']] - z[['rel', 'anomT', 'yr']].groupby(gid).transform('mean')
    if x.anomT.std() < 0.3: continue
    m = sm.OLS(x.rel, x[['anomT', 'yr']]).fit(); sl.append((spk, name, m.params['anomT'], m.bse['anomT'] * np.sqrt(len(z) / max(len(z) - gid.max() - 3, 1)), len(z), int(gid.max() + 1), z.cen.mean(), z.year.median()))
sl = pd.DataFrame(sl, columns=['spk', 'taxon', 'slope_sheet', 'se_sheet', 'sheets', 'units', 'mean_day', 'median_year']); sl.to_csv('pheno_species_slopes.tsv', sep='\t', index=False)
def remean(s, se):
    w = 1 / se**2; mu = np.sum(w * s) / np.sum(w); q = np.sum(w * (s - mu)**2); tau2 = max(0, (q - (len(s) - 1)) / (np.sum(w) - np.sum(w**2) / np.sum(w))); w2 = 1 / (se**2 + tau2); mu2 = np.sum(w2 * s) / np.sum(w2); return float(mu2), float(1 / np.sqrt(np.sum(w2))), float(np.sqrt(tau2))
mu, se_, tau = remean(sl.slope_sheet.values, sl.se_sheet.values); extra['species slopes from sheets'] = dict(species=len(sl), random_effects_mean=mu, lo=mu - 1.96 * se_, hi=mu + 1.96 * se_, between_species_sd=tau, mean_se=float(sl.se_sheet.mean()), reliability=float(tau**2 / (tau**2 + np.mean(sl.se_sheet**2))))
q = sl.merge(ph, on='taxon'); q.to_csv('pheno_species_slopes_vs_photos.tsv', sep='\t', index=False)
if len(q) >= 20:
    from scipy.stats import spearmanr, pearsonr
    w = 1 / (q.se_sheet**2 + q.se**2); r, p = pearsonr(q.slope_sheet, q.slope); rs, ps_ = spearmanr(q.slope_sheet, q.slope)
    mw = lambda v: np.sum(w * v) / np.sum(w); rw = mw((q.slope_sheet - mw(q.slope_sheet)) * (q.slope - mw(q.slope))) / np.sqrt(mw((q.slope_sheet - mw(q.slope_sheet))**2) * mw((q.slope - mw(q.slope))**2))
    bs = [];
    for _ in range(1000):
        i = rng.integers(0, len(q), len(q)); bs.append(np.corrcoef(q.slope_sheet.values[i], q.slope.values[i])[0, 1])
    good = q[(q.se_sheet < 2.5) & (q.se < 2.5)]; m1 = remean(q.slope_sheet.values, q.se_sheet.values); m2 = remean(q.slope.values, q.se.values)
    extra['species ranking, sheets against photographs'] = dict(species=len(q), pearson=float(r), lo=float(np.percentile(bs, 2.5)), hi=float(np.percentile(bs, 97.5)), p=float(p), spearman=float(rs), spearman_p=float(ps_), weighted_r=float(rw),
        precise_species=len(good), precise_pearson=float(np.corrcoef(good.slope_sheet, good.slope)[0, 1]) if len(good) > 10 else None,
        mean_sheet=m1[0], mean_sheet_lo=m1[0] - 1.96 * m1[1], mean_sheet_hi=m1[0] + 1.96 * m1[1], mean_photo=m2[0], mean_photo_lo=m2[0] - 1.96 * m2[1], mean_photo_hi=m2[0] + 1.96 * m2[1],
        reliability_sheet=float(m1[2]**2 / (m1[2]**2 + np.mean(q.se_sheet**2))), reliability_photo=float(m2[2]**2 / (m2[2]**2 + np.mean(q.se**2))))
o = pd.DataFrame(rows); o.to_csv('pheno_results.tsv', sep='\t', index=False); json.dump(extra, open('pheno_extra.json', 'w'), indent=1, default=float)
print(json.dumps(extra, indent=1, default=float))
