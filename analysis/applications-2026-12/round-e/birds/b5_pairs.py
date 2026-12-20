"""Birds recorded at flowers (GloBI) against the flowering onset of those plants in the same 2-degree cell and year.
For each bird timing measure and stratum: days per degree C (temperature of the 3 months before the mean flowering onset) of the bird, the
plant and the interval (bird minus plant; positive = flowering moves ahead of the bird). Pair (bird x plant x cell) fixed effects,
covariates year, log records of both, log effort of both; standard errors clustered by bird species.
Writes r_pairs.tsv (Q1, Q2), r_controls.tsv, r_edges.tsv (Q7), r_plants.tsv (Q5), r_regions.tsv and r_cells.tsv (Q4), pairs_units.parquet."""
import numpy as np, pandas as pd
from lib import *
g = units(); tx = pd.read_csv(PD + 'flowering/data/obs-taxa.tsv', sep='\t').rename(columns={'species_taxon_id': 'sp', 'taxon': 'plant'})
fw = pd.read_parquet(PD + 'climq/d_groups.parquet').merge(tx, on='sp'); fw['p_on'] = fw.cen + fw.q10; fw['p_mon'] = fw.cen + fw.groupby(['sp', 'cy', 'cx']).q10.transform('mean')
fw = fw[['plant', 'cy', 'cx', 'py', 'p_on', 'p_mon', 'q10', 'n', 'logeff', 'anomT']].rename(columns={'q10': 'p_q10', 'n': 'p_n', 'logeff': 'p_logeff', 'anomT': 'p_anom'}); fw['logpn'] = np.log(fw.p_n); fw['p_anom_ref'] = fw.p_anom; fw['p_anom'] = anomaly(fw.cy.values, fw.cx.values, fw.py.values, fw.p_mon.values); print('plant units whose temperature window changes with the corrected year:', int((np.abs(fw.p_anom - fw.p_anom_ref) > 0.01).sum()), 'of', len(fw), '; N 30-65:', int(((np.abs(fw.p_anom - fw.p_anom_ref) > 0.01) & (fw.cy * 2 + 1 >= 30) & (fw.cy * 2 + 1 < 65)).sum())); fw = fw.dropna(subset=['p_anom'])
E = pd.read_csv('edges_pairs.tsv', sep='\t').rename(columns={'bird': 'species'}); R = pd.read_csv('edges_records.tsv.gz', sep='\t').rename(columns={'bird': 'species'})
old = pd.read_csv(PD + 'foodchain/vert_flower_edges.tsv', sep='\t', names=['species', 'plant']).drop_duplicates()
R['reg'] = np.where(R.lat.notna(), region(R.lat.fillna(0), R.lon.fillna(0)), 'none'); RS = R[R.reg != 'none'][['species', 'plant', 'reg']].drop_duplicates()
XS = ['p_anom', 'yr', 'logn', 'logpn', 'logeff', 'p_logeff']
def build(edges, lat=(30, 65)):
    q = fw[(fw.cy * 2 + 1 >= lat[0]) & (fw.cy * 2 + 1 < lat[1])].merge(edges[['species', 'plant']].drop_duplicates(), on='plant'); p = q.merge(g[(g.lat >= lat[0]) & (g.lat < lat[1])], on=['species', 'cy', 'cx', 'py'])
    p['pair'] = p.species + '|' + p.plant + '|' + p.cy.astype(str) + '_' + p.cx.astype(str); p['cell'] = p.cy.astype(str) + '_' + p.cx.astype(str); p['reg'] = region(p.lat, p.lon); return p
def run(p, m, cl='by', xs=XS, extra=None):
    z = p[p[m].notna()].copy(); z = z[z.groupby('pair').py.transform('count') >= 5]
    if z.species.nunique() < 4 or len(z) < 200: return dict(birds=z.species.nunique(), units=len(z))
    z['by'] = byid(z); z['int'] = z[m] - z.p_q10; z['gap'] = ((z.cen + z[m] - z.p_on + 182) % 365) - 182; r = dict(birds=z.species.nunique(), plants=z.plant.nunique(), pairs=z.pair.nunique(), cells=z.cell.nunique(), units=len(z), mean_gap=round(z.gap.mean(), 1))
    for y, lab in [('int', 'interval'), (m, 'bird'), ('p_q10', 'plant')]:
        mm = fe(z, y, xs + (extra or []), z.pair, z[cl]); e = est(mm, 'p_anom'); r[lab] = e['est']; r[lab + '_lo'] = e['lo']; r[lab + '_hi'] = e['hi']
        if cl == 'by': e = est(fe(z, y, xs + (extra or []), z.pair, z.species), 'p_anom'); r[lab + '_lo_sp'] = e['lo']; r[lab + '_hi_sp'] = e['hi']
    mm = fe(z, m, ['p_q10'] + xs[1:], z.pair, z[cl]); e = est(mm, 'p_q10'); r['sync'] = e['est']; r['sync_lo'] = e['lo']; r['sync_hi'] = e['hi']; return r
P = build(E); P.to_parquet('pairs_units.parquet', index=False); print('pairs N 30-65 (all GloBI flower edges):', len(P), P.species.nunique(), 'birds', P.plant.nunique(), 'plants')
def strata(p):
    spring = (p.cen >= 120) & (p.cen < 243)
    return [('all birds', p.conc >= 0), ('seasonal by records (conc >= 0.5) [earlier analysis]', p.conc >= 0.5), ('seasonal by share (amplitude >= 0.8)', p.amp >= 0.8), ('arrival step >= 0.8', p.step >= 0.8), ('hummingbirds, arrival step >= 0.8', (p.family == 'Trochilidae') & (p.step >= 0.8)), ('not hummingbirds, arrival step >= 0.8', (p.family != 'Trochilidae') & (p.step >= 0.8)), ('long, arrival step >= 0.8', (p.mig == 'long') & (p.step >= 0.8)), ('short, arrival step >= 0.8', (p.mig == 'short') & (p.step >= 0.8)), ('long, not hummingbirds, arrival step >= 0.8', (p.mig == 'long') & (p.family != 'Trochilidae') & (p.step >= 0.8)), ('resident (AVONET 1)', p.mig == 'resident'), ('partial migrant (AVONET 2)', p.mig == 'partial'),
            ('migrant, winters north of 22 N', p.mig == 'short'), ('migrant, winters south of 22 N', p.mig == 'long'), ('partial, amplitude >= 0.8', (p.mig == 'partial') & (p.amp >= 0.8)), ('short, amplitude >= 0.8', (p.mig == 'short') & (p.amp >= 0.8)),
            ('long, amplitude >= 0.8', (p.mig == 'long') & (p.amp >= 0.8)), ('hummingbirds', p.family == 'Trochilidae'), ('hummingbirds, amplitude >= 0.8', (p.family == 'Trochilidae') & (p.amp >= 0.8)),
            ('not hummingbirds, amplitude >= 0.8', (p.family != 'Trochilidae') & (p.amp >= 0.8)), ('summer visitors (centre May-Aug), amplitude >= 0.8', spring & (p.amp >= 0.8)), ('nectar or omnivore niche (AVONET), amplitude >= 0.8', p.niche.isin(['Nectarivore', 'Omnivore']) & (p.amp >= 0.8)),
            ('invertivore niche (AVONET), amplitude >= 0.8', (p.niche == 'Invertivore') & (p.amp >= 0.8))]
rows = []
for m in MEAS:
    for tag, mask in strata(P): rows.append(dict(measure=m, stratum=tag, **run(P[mask], m)))
r = pd.DataFrame(rows); r.to_csv('r_pairs.tsv', sep='\t', index=False); pd.set_option('display.width', 300); pd.set_option('display.max_rows', 900); pd.set_option('display.max_colwidth', 60)
C = ['measure', 'stratum', 'birds', 'plants', 'units', 'mean_gap', 'interval', 'interval_lo', 'interval_hi', 'interval_lo_sp', 'interval_hi_sp', 'bird', 'bird_lo', 'bird_hi', 'plant', 'plant_lo', 'plant_hi', 'sync']; print(r[C].to_string(index=False))
# ---- controls on the two main definitions
rows = []
for m, tag, sel in [('q10', 'conc >= 0.5', lambda p: p.conc >= 0.5), ('a50', 'arrival step >= 0.8', lambda p: p.step >= 0.8), ('alog', 'arrival step >= 0.8', lambda p: p.step >= 0.8)]:
    p = P[sel(P)].copy(); A = dict(measure=m, set=tag)
    rows.append(dict(**A, control='main', **run(p, m))); rows.append(dict(**A, control='clustered by bird species', **run(p, m, cl='species'))); rows.append(dict(**A, control='clustered by cell', **run(p, m, cl='cell'))); rows.append(dict(**A, control='clustered by plant', **run(p, m, cl='plant')))
    rows.append(dict(**A, control='observer onset of the cell as covariate', **run(p, m, extra=['eq10']))); rows.append(dict(**A, control='no year trend covariate', **run(p, m, xs=[x for x in XS if x != 'yr'])))
    rows.append(dict(**A, control='no record-count covariates', **run(p, m, xs=['p_anom', 'yr'])))
    rows.append(dict(**A, control='onsets within 60 days of each other', **run(p[(((p.cen + p.groupby('pair')[m].transform('mean') - p.groupby('pair').p_on.transform('mean') + 182) % 365) - 182).abs() <= 60], m)))
    for a, b in [(2008, 2016), (2017, 2025)]: rows.append(dict(**A, control=f'years {a}-{b} (pairs with 5+ years)', **run(p[(p.py >= a) & (p.py <= b)], m)))
    for rg in ['W North America', 'E North America', 'Europe', 'Asia']: rows.append(dict(**A, control='region: ' + rg, **run(p[p.reg == rg], m)))
    for a, b in [(30, 40), (40, 50), (50, 65)]: rows.append(dict(**A, control=f'latitude {a}-{b}', **run(p[(p.lat >= a) & (p.lat < b)], m)))
    # bird's own temperature window
    z = p[p[m].notna()].copy(); z['bmon'] = z.cen + z.groupby('pair')[m].transform('mean'); z['p_anom_keep'] = z.p_anom; z['p_anom'] = anomaly(z.cy.values, z.cx.values, z.py.values, z.bmon.values); z = z.dropna(subset=['p_anom']); rr = run(z, m); rows.append(dict(**A, control="temperature of the 3 months before the bird's own date (bird column only)", birds=rr.get('birds'), units=rr.get('units'), bird=rr.get('bird'), bird_lo=rr.get('bird_lo'), bird_hi=rr.get('bird_hi')))
    # one row per bird x cell x year (plants averaged)
    z = p[p[m].notna()].copy(); z = z[z.groupby('pair').py.transform('count') >= 5]; z['pd'] = z.p_q10 - z.groupby('pair').p_q10.transform('mean'); a = z.groupby(['species', 'cy', 'cx', 'py']).agg(p_q10=('pd', 'mean'), p_anom=('p_anom', 'mean'), logpn=('logpn', 'mean'), p_logeff=('p_logeff', 'mean'), b=(m, 'first'), yr=('yr', 'first'), logn=('logn', 'first'), logeff=('logeff', 'first'), cen=('cen', 'first'), p_on=('p_on', 'mean'), nplants=('plant', 'nunique')).reset_index().rename(columns={'b': m})
    a['pair'] = a.species + '|' + a.cy.astype(str) + '_' + a.cx.astype(str); a['cell'] = a.cy.astype(str) + '_' + a.cx.astype(str); a['plant'] = 'x'; rows.append(dict(**A, control='one row per bird x cell x year (plants averaged)', **run(a, m)))
    # warming-rate test: the temperature anomaly split into the linear trend of the cell and the year-to-year remainder
    z = p[p[m].notna()].copy(); z = z[z.groupby('pair').py.transform('count') >= 5]; z['int'] = z[m] - z.p_q10; c = z.drop_duplicates(['cell', 'py', 'pair'])[['pair', 'py', 'p_anom']]; sl = c.groupby('pair').apply(lambda d: np.polyfit(d.py, d.p_anom, 1)[0], include_groups=False).rename('tslope'); z = z.merge(sl, left_on='pair', right_index=True)
    z['trendT'] = z.tslope * z.yr; z['resT'] = z.p_anom - z.trendT - (z.p_anom - z.trendT).groupby(z.pair).transform('mean'); mm = fe(z, 'int', ['trendT', 'resT', 'yr', 'logn', 'logpn', 'logeff', 'p_logeff'], z.pair, byid(z)); e1 = est(mm, 'trendT'); e2 = est(mm, 'resT')
    rows.append(dict(**A, control='interval per degree of the cell-specific warming trend 2008-2025', birds=z.species.nunique(), units=len(z), interval=e1['est'], interval_lo=e1['lo'], interval_hi=e1['hi'])); rows.append(dict(**A, control='interval per degree of year-to-year anomaly (trend removed)', birds=z.species.nunique(), units=len(z), interval=e2['est'], interval_lo=e2['lo'], interval_hi=e2['hi']))
    # shuffled years (bird timing of another year of the same unit): expected bird slope 0, interval = -plant
    rs = np.random.default_rng(1); z = p[p[m].notna()].copy(); z[m] = z.groupby('pair')[m].transform(lambda v: rs.permutation(v.values)); rows.append(dict(**A, control='bird years shuffled within pair (placebo)', **run(z, m)))
c = pd.DataFrame(rows); c.to_csv('r_controls.tsv', sep='\t', index=False); C2 = ['measure', 'set', 'control', 'birds', 'plants', 'units', 'interval', 'interval_lo', 'interval_hi', 'bird', 'bird_lo', 'bird_hi', 'plant', 'plant_lo', 'plant_hi']; print(c[C2].to_string(index=False))
# ---- Q7 pairing artefacts
rows = []; Preg = P.merge(RS, on=['species', 'plant', 'reg'])
ES = [('all GloBI flower records (this extraction)', E), ('edge list of the earlier analysis', old), ('2+ records', E[E.records >= 2]), ('2+ studies', E[E.studies >= 2]), ('3+ records', E[E.records >= 3]), ('recorded as pollinates', E[E.pollinates > 0])]
for m, sel in [('q10', lambda p: p.conc >= 0.5), ('a50', lambda p: p.step >= 0.8)]:
    for tag, ed in ES:
        p = P.merge(ed[['species', 'plant']].drop_duplicates(), on=['species', 'plant']); rows.append(dict(measure=m, edges=tag, **run(p[sel(p)], m)))
    rows.append(dict(measure=m, edges='cell in the region where the interaction was recorded', **run(Preg[sel(Preg)], m)))
    p = Preg.merge(E[E.records >= 2][['species', 'plant']], on=['species', 'plant']); rows.append(dict(measure=m, edges='same region and 2+ records', **run(p[sel(p)], m)))
    ds = R.groupby(['species', 'plant']).ns.agg(lambda v: v.mode().iat[0]).rename('ns').reset_index(); top = P.merge(ds, on=['species', 'plant'])
    for ns in top[sel(top)].ns.value_counts().head(4).index: rows.append(dict(measure=m, edges='source: ' + ns, **run(top[sel(top) & (top.ns == ns)], m)))
    # random plants of the same cells instead of the recorded food plants (null for the pairing): same birds, plants not linked in GloBI
    rs = np.random.default_rng(2); ps = P[sel(P)]; cells = ps[['cy', 'cx']].drop_duplicates(); bu = g[(g.lat >= 30) & (g.lat < 65)].merge(ps[['species', 'cy', 'cx']].drop_duplicates(), on=['species', 'cy', 'cx'])
    fl = fw.merge(cells, on=['cy', 'cx']); pl = fl[['plant', 'cy', 'cx']].drop_duplicates(); pl = pl.groupby(['cy', 'cx']).sample(n=5, replace=True, random_state=3).drop_duplicates(); q = fl.merge(pl, on=['plant', 'cy', 'cx']).merge(bu, on=['cy', 'cx', 'py']); q = q.merge(E[['species', 'plant']].assign(linked=1), on=['species', 'plant'], how='left'); q = q[q.linked.isna()]
    q['pair'] = q.species + '|' + q.plant + '|' + q.cy.astype(str) + '_' + q.cx.astype(str); q['cell'] = q.cy.astype(str) + '_' + q.cx.astype(str); rows.append(dict(measure=m, edges='same birds with 5 random unlinked plants per cell (null for the pairing)', **run(q, m)))
e = pd.DataFrame(rows); e.to_csv('r_edges.tsv', sep='\t', index=False); print(e[['measure', 'edges', 'birds', 'plants', 'pairs', 'units', 'interval', 'interval_lo', 'interval_hi', 'bird', 'plant']].to_string(index=False))
# ---- Q5 which plants
S = pd.read_csv(PD + 'pollinators/species_table.tsv.gz', sep='\t').rename(columns={'taxon': 'plant'}); ins = ['s_bee', 's_other_hymenoptera', 's_fly', 's_syrphid', 's_butterfly', 's_moth', 's_lepidoptera_unspecified', 's_beetle']
S['insect_studies'] = S[ins].sum(1); S['bird_studies'] = S.s_birdany + S.s_hummingbird if 's_birdany' in S else 0
def has(col, vals): return S[col].fillna('').apply(lambda v: any(x in vals for x in v.split('|')))
S['fl_red'] = np.where(S.fl_flower_colour.notna(), has('fl_flower_colour', {'red', 'orange'}), np.nan); S['fl_tube'] = np.where(S.fl_corolla_shape.notna(), has('fl_corolla_shape', {'tubular', 'salverform', 'funnel'}), np.nan)
S['ph_red'] = np.where(S.ph_flower_colour.notna(), has('ph_flower_colour', {'red', 'orange'}), np.nan); S['ph_tube'] = np.where(S.ph_corolla_shape.notna(), has('ph_corolla_shape', {'tubular', 'salverform', 'funnel'}), np.nan)
S['red'] = S.fl_red.fillna(S.ph_red); S['tube'] = S.fl_tube.fillna(S.ph_tube); rows = []; Pm = P.merge(S[['plant', 'insect_studies', 's_birdany', 's_hummingbird', 's_bee', 'n_studies', 'fl_red', 'fl_tube', 'ph_red', 'ph_tube', 'red', 'tube']], on='plant', how='left')
desc = []
for tag, mask in [('plants of long-distance migrants (amplitude >= 0.8, not hummingbirds)', (Pm.mig == 'long') & (Pm.amp >= 0.8) & (Pm.family != 'Trochilidae')), ('plants of all seasonal non-hummingbirds (amplitude >= 0.8)', (Pm.amp >= 0.8) & (Pm.family != 'Trochilidae')), ('plants of hummingbirds', Pm.family == 'Trochilidae'), ('all plants in pairs', Pm.conc >= 0)]:
    d = Pm[mask].drop_duplicates('plant'); desc.append(dict(group=tag, plants=len(d), with_insect_visitors=(d.insect_studies > 0).mean(), with_bee_visitors=(d.s_bee > 0).mean(), median_insect_studies=d.insect_studies.median(), red_flora=d.fl_red.mean(), n_red_flora=d.fl_red.notna().sum(), tube_flora=d.fl_tube.mean(), n_tube_flora=d.fl_tube.notna().sum(), red_photo=d.ph_red.mean(), n_red_photo=d.ph_red.notna().sum(), tube_photo=d.ph_tube.mean(), n_tube_photo=d.ph_tube.notna().sum()))
allp = fw[(fw.cy * 2 + 1 >= 30) & (fw.cy * 2 + 1 < 65)][['plant']].drop_duplicates().merge(S, on='plant', how='left'); desc.append(dict(group='all plants with flowering onsets N 30-65 (reference)', plants=len(allp), with_insect_visitors=(allp.insect_studies > 0).mean(), with_bee_visitors=(allp.s_bee > 0).mean(), median_insect_studies=allp.insect_studies.median(), red_flora=allp.fl_red.mean(), n_red_flora=allp.fl_red.notna().sum(), tube_flora=allp.fl_tube.mean(), n_tube_flora=allp.fl_tube.notna().sum(), red_photo=allp.ph_red.mean(), n_red_photo=allp.ph_red.notna().sum(), tube_photo=allp.ph_tube.mean(), n_tube_photo=allp.ph_tube.notna().sum()))
dd = pd.DataFrame(desc); dd.to_csv('r_plants_describe.tsv', sep='\t', index=False); print(dd.round(3).T.to_string())
for m, sel in [('q10', lambda p: p.conc >= 0.5), ('a50', lambda p: p.step >= 0.8)]:
    p = Pm[sel(Pm)]
    for tag, mask in [('plants with insect visitors recorded', p.insect_studies > 0), ('plants with no insect visitor recorded', ~(p.insect_studies > 0)), ('plants with bee visitors in 3+ studies', p.s_bee >= 3), ('red or orange flowers (flora, else photographs)', p.red == 1), ('not red or orange', p.red == 0), ('tubular, funnel or salverform corolla (flora, else photographs)', p.tube == 1), ('other corolla', p.tube == 0),
                      ('red or orange, flora only', p.fl_red == 1), ('tubular, flora only', p.fl_tube == 1), ('red and tubular', (p.red == 1) & (p.tube == 1))]:
        rows.append(dict(measure=m, plants_class=tag, **run(p[mask], m)))
pl = pd.DataFrame(rows); pl.to_csv('r_plants.tsv', sep='\t', index=False); print(pl[['measure', 'plants_class', 'birds', 'plants', 'units', 'interval', 'interval_lo', 'interval_hi', 'bird', 'plant']].to_string(index=False))
# ---- Q4 accumulated shift per region and cell
W80 = window_trend(1980, 2025); W00 = window_trend(2000, 2025); rows = []
for m, sel in [('q10', lambda p: p.conc >= 0.5), ('a50', lambda p: p.step >= 0.8)]:
    p = P[sel(P)].copy(); p = p[p[m].notna()]; p = p[p.groupby('pair').py.transform('count') >= 5]; em = np.floor((p.p_mon % 365) / 30.4375).astype(int).clip(0, 11); p['dT80'] = W80[em, p.cy + 45, p.cx + 90]; p['dT00'] = W00[em, p.cy + 45, p.cx + 90]; pooled = run(p, m)
    for rg in ['all', 'W North America', 'E North America', 'Europe', 'Asia']:
        z = p if rg == 'all' else p[p.reg == rg]; rr = run(z, m)
        if 'interval' not in rr: continue
        d80 = z.drop_duplicates('pair').dT80.mean(); d00 = z.drop_duplicates('pair').dT00.mean()
        rows.append(dict(measure=m, region=rg, birds=rr['birds'], plants=rr['plants'], cells=rr['cells'], units=rr['units'], interval=rr['interval'], interval_lo=rr['interval_lo'], interval_hi=rr['interval_hi'], warming_1980_2025=round(d80, 2), warming_2000_2025=round(d00, 2),
                         shift_since_1980=round(rr['interval'] * d80, 1), shift_1980_lo=round(rr['interval_lo'] * d80, 1), shift_1980_hi=round(rr['interval_hi'] * d80, 1), shift_since_2000=round(rr['interval'] * d00, 1), shift_since_1980_pooled_slope=round(pooled['interval'] * d80, 1)))
    if m == 'a50':
        cc = p.groupby(['cy', 'cx']).agg(units=('py', 'size'), birds=('species', 'nunique'), plants=('plant', 'nunique'), dT80=('dT80', 'mean'), dT00=('dT00', 'mean')).reset_index(); cc['shift_since_1980'] = pooled['interval'] * cc.dT80; cc.to_csv('r_cells.tsv', sep='\t', index=False)
q4 = pd.DataFrame(rows); q4.to_csv('r_regions.tsv', sep='\t', index=False); print(q4.to_string(index=False))
# ---- southern temperate zone: sunbirds, honeyeaters and other flower birds
PS = build(E, (-60, -22)); rows = []
for m in ('q10', 'a50'):
    for tag, mask in [('S 23-60 all birds', PS.conc >= 0), ('S 23-60 honeyeaters, sunbirds, white-eyes, sugarbirds', PS.family.isin(['Meliphagidae', 'Nectariniidae', 'Zosteropidae', 'Promeropidae'])), ('S 23-60 hummingbirds', PS.family == 'Trochilidae'), ('S 23-60 amplitude >= 0.5', PS.amp >= 0.5)]: rows.append(dict(measure=m, stratum=tag, **run(PS[mask], m)))
so = pd.DataFrame(rows); so.to_csv('r_south.tsv', sep='\t', index=False); print(so.to_string(index=False))
