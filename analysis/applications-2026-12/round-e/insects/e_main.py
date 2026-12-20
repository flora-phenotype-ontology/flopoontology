"""Main analysis. For a consumer data set (lep | bee_obs | bee_spec | bee_all): own sensitivity of the onset to temperature, and pairs with plants in the
same 2-degree cell and season year (N 30-65): insect, plant and interval (insect onset minus flowering onset) per degree C, with controls.
Usage: e_main.py TAG   -> results_TAG.tsv, pairs_TAG.parquet, units_TAG.parquet"""
import sys, numpy as np, pandas as pd
from lib import PD, anomaly, fe, fe2, blockyear
tag = sys.argv[1]; rng = np.random.default_rng(11); K = ['sp', 'cy', 'cx']; rows = []
BUTTER = {'Papilionidae', 'Pieridae', 'Nymphalidae', 'Lycaenidae', 'Riodinidae', 'Hesperiidae'}
if tag == 'lep':
    names = pd.read_csv(PD + 'foodchain/lep_species.tsv', sep='\t').merge(pd.read_csv(PD + 'foodchain/lep_family.tsv', sep='\t').drop_duplicates('species'), on='species', how='left'); names['genus'] = names.species.str.split().str[0]; names['egrp'] = 0; pre = 'lep'
else:
    names = pd.read_csv('bees_species.tsv', sep='\t'); names['egrp'] = np.where(names.family == 'Syrphidae', 2, 1); pre = tag
g = pd.read_parquet(pre + '_units.parquet').merge(names, on='sp'); E = pd.read_parquet(pre + '_effort.parquet').rename(columns={'year': 'py'})
g['mon'] = g.cen + g.groupby(K).q10.transform('mean'); g['anomT'] = anomaly(g.cy.values, g.cx.values, g.py.values, g.mon.values); g['lat'] = g.cy * 2 + 1
g = g.merge(E, on=['egrp', 'cy', 'cx', 'py'], how='left').dropna(subset=['anomT', 'i_eff']); g['logeff'] = np.log(g.i_eff); g['logn'] = np.log(g.n); g['yr'] = g.py - 2016.5; g['sc'] = g.sp.astype(str) + '_' + g.cy.astype(str) + '_' + g.cx.astype(str)
g['i_effq10'] = g.i_effq10.astype(float); g['i_effmed'] = g.i_effmed.astype(float)
if tag == 'lep':
    t = pd.read_csv('lep_traits.tsv', sep='\t'); g = g.merge(t, on='species', how='left')
    g['ow'] = np.where(g.eu_overwinter.isin(list('ELPA')), g.eu_overwinter, np.where(g.lt_diapause.isin(list('ELPA')), g.lt_diapause, None))
    g['volt'] = np.where(g.eu_volt_max.notna(), np.where(g.eu_volt_max <= 1, 'one', 'more'), np.where(g.lt_voltinism == 'U', 'one', np.where(g.lt_voltinism.isin(['B', 'M']), 'more', None)))
    g['butterfly'] = g.family.isin(BUTTER)
g.to_parquet(f'units_{tag}.parquet', index=False); print(tag, len(g), 'units', g.sp.nunique(), 'species', flush=True)
def shuffled(z, col, grp, reps=5):
    pid = pd.factorize(grp)[0]; o0 = np.argsort(pid, kind='stable'); x = z[col].values; out = []
    for _ in range(reps):
        o1 = np.lexsort((rng.random(len(z)), pid)); new = np.empty(len(z)); new[o0] = x[o1]; out.append(new)
    return out
import os
DONE = {(r['analysis'], r['subset'], r['model'], r['y']): r for r in pd.read_csv(f'results_{tag}.partial.tsv', sep='\t').to_dict('records')} if os.path.exists(f'results_{tag}.partial.tsv') else {}
def add(analysis, subset, model, y, z, xs, grp, cl, nsp, npl=np.nan, term=None, extra=None):
    if (analysis, subset, model, y) in DONE: rows.append(DONE[(analysis, subset, model, y)]); return
    z = z.dropna(subset=[y] + xs)
    if len(z) < 50: return
    term = term or xs[0]; o = fe2(z, y, xs, grp.loc[z.index], [blockyear(z), cl.loc[z.index]])[term]
    r = dict(data=tag, analysis=analysis, subset=subset, model=model, y=y, est=o[0], lo=o[1][0][0], hi=o[1][0][1], lo_sp=o[1][1][0], hi_sp=o[1][1][1], insects=z[nsp].nunique(), plants=(z[npl].nunique() if isinstance(npl, str) else np.nan), units=len(z)); r.update(extra or {}); rows.append(r); pd.DataFrame(rows).to_csv(f'results_{tag}.partial.tsv', sep='\t', index=False)
    print(f"{analysis:5s} {subset:45s} {model:28s} {y:9s} {r['est']:6.2f} ({r['lo']:.2f}, {r['hi']:.2f}) [by species {r['lo_sp']:.2f}, {r['hi_sp']:.2f}]  {r['insects']} sp, {r['units']} units", flush=True)
# ---------- own sensitivity
def own(z, subset, full=False):
    if z.sp.nunique() < 15: return
    add('own', subset, 'q10', 'q10', z, ['anomT', 'yr', 'logn', 'logeff'], z.sc, z.species, 'species')
    add('own', subset, 'median', 'med', z, ['anomT', 'yr', 'logn', 'logeff'], z.sc, z.species, 'species')
    if not full: return
    add('own', subset, 'q10, equal numbers (10)', 'q10fix', z, ['anomT', 'yr', 'logeff'], z.sc, z.species, 'species')
    add('own', subset, 'q10 + effort onset', 'q10', z, ['anomT', 'yr', 'logn', 'logeff', 'i_effq10', 'i_effmed'], z.sc, z.species, 'species')
    add('own', subset, 'effort onset itself', 'i_effq10', z, ['anomT', 'yr', 'logeff'], z.sc, z.species, 'species')
    sh = shuffled(z, 'anomT', z.sc); zz = z.copy(); es = []
    for s in sh: zz['anomT'] = s; es.append(fe(zz, 'q10', ['anomT', 'yr', 'logn', 'logeff'], zz.sc, zz.species).params['anomT'])
    rows.append(dict(data=tag, analysis='own', subset=subset, model='shuffled years (5)', y='q10', est=np.mean(es), lo=np.min(es), hi=np.max(es), insects=z.species.nunique(), units=len(z)))
N = g[(g.lat >= 30) & (g.lat < 65) & (g.conc >= 0.5)]
def strata(z):
    out = []
    if tag == 'lep':
        out += [('Lepidoptera', z, True), ('butterflies', z[z.butterfly], False), ('moths', z[~z.butterfly & z.family.notna()], False)]
        out += [(f'butterflies overwintering as {n}', z[z.ow == k], False) for k, n in zip('ELPA', ['egg', 'larva', 'pupa', 'adult'])]
        out += [(f'butterflies overwintering as {n} (European table only)', z[z.eu_overwinter == k], False) for k, n in zip('ELPA', ['egg', 'larva', 'pupa', 'adult'])]
        out += [('butterflies, one generation', z[z.volt == 'one'], False), ('butterflies, two or more generations', z[z.volt == 'more'], False)]
        out += [('butterflies, host one species or genus (European table)', z[z.eu_hostspec.isin(['species', 'genus'])], False), ('butterflies, host family or polyphagous (European table)', z[z.eu_hostspec.isin(['family', 'polyphagous'])], False)]
        out += [('butterflies, one host family (LepTraits)', z[z.lt_hostfam == 1], False), ('butterflies, two or more host families (LepTraits)', z[z.lt_hostfam >= 2], False)]
    else:
        bee = z[z.family != 'Syrphidae']
        out += [('bees', bee, True), ('hoverflies', z[z.family == 'Syrphidae'], True), ('bees without Apis mellifera', bee[bee.species != 'Apis mellifera'], False)]
        out += [(f, bee[bee.family == f], False) for f in ['Andrenidae', 'Apidae', 'Halictidae', 'Megachilidae', 'Colletidae', 'Melittidae']]
        out += [(ge, bee[bee.genus == ge], False) for ge in ['Andrena', 'Osmia', 'Bombus', 'Colletes', 'Anthophora', 'Nomada', 'Lasioglossum', 'Halictus', 'Megachile', 'Eucera']]
        out += [('Andrena + Osmia', bee[bee.genus.isin(['Andrena', 'Osmia'])], False)]
    mo = z.mon % 365
    out += [('onset before day 120 (species x cell mean)', z[mo < 120], False), ('onset day 120-180', z[(mo >= 120) & (mo < 180)], False), ('onset day 180 or later', z[mo >= 180], False)]
    return out
for name, z, full in strata(N): own(z, name + ', N 30-65', full)
for name, sub in [('N 23-30', (g.lat >= 23) & (g.lat < 30) & (g.conc >= 0.5)), ('S 23-60', (g.lat <= -23) & (g.conc >= 0.5)), ('N 30-65, all species', (g.lat >= 30) & (g.lat < 65))]: own(g[sub], 'all, ' + name)
if tag == 'lep':   # first generation of species x cells with two generations
    z = N[N.med1.notna() & N.butterfly]; own(z, 'butterflies with two peaks, whole season', False); z = z.assign(logn1=np.log(z.n1))
    add('own', 'butterflies with two peaks, first generation', 'median of first generation', 'med1', z, ['anomT', 'yr', 'logn1', 'logeff'], z.sc, z.species, 'species')
    z = N[N.med1.notna()]; own(z, 'Lepidoptera with two peaks, whole season', False); z = z.assign(logn1=np.log(z.n1))
    add('own', 'Lepidoptera with two peaks, first generation', 'median of first generation', 'med1', z, ['anomT', 'yr', 'logn1', 'logeff'], z.sc, z.species, 'species')
# ---------- pairs
pl = pd.read_parquet(PD + 'climq/d_groups.parquet'); tx = pd.read_csv(PD + 'flowering/data/obs-taxa.tsv', sep='\t').rename(columns={'species_taxon_id': 'sp', 'taxon': 'plant'}); pl = pl.merge(tx, on='sp')
pl['p_on'] = pl.cen + pl.q10; pl['p_mon'] = pl.cen + pl.groupby(K).q10.transform('mean'); pl['anomT'] = anomaly(pl.cy.values, pl.cx.values, pl.py.values, pl.p_mon.values); pl = pl.dropna(subset=['anomT']); pe = pd.read_parquet('plant_effort.parquet').rename(columns={'year': 'py'})[['cy', 'cx', 'py', 'p_effq10', 'p_effmed']]
ps = pd.read_parquet('plant_share.parquet').rename(columns={'year': 'py'})[['sp', 'cy', 'cx', 'py', 'p_share50', 'p_share25']]; pl = pl.merge(pe, on=['cy', 'cx', 'py'], how='left').merge(ps, on=['sp', 'cy', 'cx', 'py'], how='left')
pl = pl.rename(columns={'n': 'p_n', 'logeff': 'p_logeff', 'anomT': 'p_anom', 'conc': 'p_conc'})[['plant', 'cy', 'cx', 'py', 'p_on', 'p_mon', 'p_n', 'p_logeff', 'p_anom', 'p_conc', 'p_effq10', 'p_effmed', 'p_share50', 'p_share25']]
pl['p_effq10'] = pl.p_effq10.astype(float); pl['p_effmed'] = pl.p_effmed.astype(float)
if tag == 'lep':
    host = pd.read_csv(PD + 'foodchain/edges.tsv.gz', sep='\t', usecols=['cons', 'taxon', 'group']); host = host[host.group == 'lepidoptera'][['cons', 'taxon']].rename(columns={'cons': 'species', 'taxon': 'plant'}).drop_duplicates(); host['edge'] = 'host plant'
    fl = pd.read_csv(PD + 'foodchain/lep_flower_edges.tsv', sep='\t', names=['species', 'plant']); fl = fl[fl.species != fl.plant]; fl['edge'] = 'flower visit'; edges = pd.concat([host, fl])
    ng = host.assign(gen=host.plant.str.split().str[0]).groupby('species').agg(host_genera=('gen', 'nunique'), host_species=('plant', 'nunique')).reset_index()
else:
    fl = pd.read_csv('flower_edges.tsv', sep='\t')[['species', 'plant', 'records', 'studies']]; fl['edge'] = 'flower visit'; edges = fl; ng = fl.groupby('species').agg(fl_plants=('plant', 'nunique')).reset_index()
g['i_on'] = g.cen + g.q10; gi = g[(g.lat >= 30) & (g.lat < 65)]
pc = gi[['species', 'cy', 'cx']].drop_duplicates().merge(edges, on='species').merge(pl[['plant', 'cy', 'cx']].drop_duplicates(), on=['plant', 'cy', 'cx'])
p = pc.merge(gi, on=['species', 'cy', 'cx']).merge(pl, on=['plant', 'cy', 'cx', 'py']).merge(ng, on='species', how='left'); del pc; circ = lambda x: ((x + 182) % 365) - 182
p['gap'] = circ(p.i_on - p.p_on); p['pair'] = p.species + '|' + p.plant + '|' + p.cy.astype(str) + '_' + p.cx.astype(str) + '|' + p.edge; p = p[p.groupby('pair').py.transform('count') >= 5].reset_index(drop=True)
p['logpn'] = np.log(p.p_n); p['i_rel'] = p.q10; p['p_rel'] = circ(p.p_on - p.p_mon); p['gap_fix'] = p.gap + p.q10fix - p.q10; p['gap_share'] = circ(p.i_on - p.p_share50); p['gap_share25'] = circ(p.i_on - p.p_share25); p['p_share_rel'] = circ(p.p_share50 - p.p_mon)
p['mgap'] = p.groupby('pair').gap.transform('mean'); p['cell'] = p.cy.astype(str) + '_' + p.cx.astype(str); p['i_anom'] = p.anomT; p['gap_med'] = circ(p.cen + p.med - p.p_on)
p.drop(columns=[c for c in ['records', 'studies', 'eu_family', 'lt_family', 'trough', 'sc'] if c in p]).to_parquet(f'pairs_{tag}.parquet', index=False); print('pairs', len(p), p.species.nunique(), p.plant.nunique(), flush=True)
X0 = ['p_anom', 'yr', 'logn', 'logpn', 'logeff', 'p_logeff']
def pairs(z, subset, full=False):
    if z.species.nunique() < 15: return
    ex = dict(mean_gap=z.gap.mean(), pairs=z.pair.nunique())
    for y, lab in [('gap', 'interval'), ('i_rel', 'insect'), ('p_rel', 'plant')]: add('pair', subset, 'base', y, z, X0, z.pair, z.species, 'species', 'plant', extra=ex)
    add('pair', subset, 'effort onsets of both sides', 'gap', z, X0 + ['i_effq10', 'i_effmed', 'p_effq10', 'p_effmed'], z.pair, z.species, 'species', 'plant')
    if not full: return
    add('pair', subset, 'effort onsets of both sides', 'i_rel', z, X0 + ['i_effq10', 'i_effmed', 'p_effq10', 'p_effmed'], z.pair, z.species, 'species', 'plant')
    add('pair', subset, 'effort onsets of both sides', 'p_rel', z, X0 + ['i_effq10', 'i_effmed', 'p_effq10', 'p_effmed'], z.pair, z.species, 'species', 'plant')
    add('pair', subset, 'insect equal numbers (10)', 'gap_fix', z, ['p_anom', 'yr', 'logpn', 'logeff', 'p_logeff'], z.pair, z.species, 'species', 'plant')
    add('pair', subset, 'insect median day', 'gap_med', z, X0, z.pair, z.species, 'species', 'plant')
    add('pair', subset, 'plant share onset (0.5)', 'gap_share', z, ['p_anom', 'yr', 'logn', 'logeff', 'p_logeff'], z.pair, z.species, 'species', 'plant')
    add('pair', subset, 'plant share onset (0.5)', 'p_share_rel', z, ['p_anom', 'yr', 'logn', 'logeff', 'p_logeff'], z.pair, z.species, 'species', 'plant')
    add('pair', subset, 'plant share onset (0.5) + insect effort onset', 'gap_share', z, ['p_anom', 'yr', 'logn', 'logeff', 'p_logeff', 'i_effq10', 'i_effmed'], z.pair, z.species, 'species', 'plant')
    add('pair', subset, 'plant share onset (0.25)', 'gap_share25', z, ['p_anom', 'yr', 'logn', 'logeff', 'p_logeff'], z.pair, z.species, 'species', 'plant')
    add('pair', subset, 'no covariates', 'gap', z, ['p_anom'], z.pair, z.species, 'species', 'plant')
    add('pair', subset, 'insect window temperature', 'gap', z, ['i_anom', 'yr', 'logn', 'logpn', 'logeff', 'p_logeff'], z.pair, z.species, 'species', 'plant')
    zs = z[(z.conc >= 0.5) & (z.p_conc >= 0.5)]; add('pair', subset, 'both partners seasonal', 'gap', zs, X0, zs.pair, zs.species, 'species', 'plant')
    for lab, sub in [('mean interval within 30 d', z.mgap.abs() <= 30), ('insect earlier (mean interval < 0)', z.mgap < 0), ('insect earlier by 0-30 d', (z.mgap < 0) & (z.mgap >= -30)), ('insect earlier by > 30 d', z.mgap < -30),
                     ('insect later (mean interval > 0)', z.mgap > 0), ('insect later by 0-30 d', (z.mgap > 0) & (z.mgap <= 30)), ('insect later by > 30 d', z.mgap > 30)]:
        zz = z[sub]
        for y in ('gap', 'i_rel', 'p_rel'): add('pair', subset, lab, y, zz, X0, zz.pair, zz.species, 'species', 'plant', extra=dict(mean_gap=zz.gap.mean(), pairs=zz.pair.nunique()))
    sh = shuffled(z, 'p_anom', z.pair); zz = z.copy(); es = []
    for s in sh: zz['p_anom'] = s; es.append(fe(zz, 'gap', X0, zz.pair, zz.species).params['p_anom'])
    rows.append(dict(data=tag, analysis='pair', subset=subset, model='shuffled years (5)', y='gap', est=np.mean(es), lo=np.min(es), hi=np.max(es), insects=z.species.nunique(), plants=z.plant.nunique(), units=len(z)))
for e in p.edge.unique():
    z = p[p.edge == e]
    if tag == 'lep':
        pairs(z, f'Lepidoptera, {e}', True)
        for name, zz, _ in strata(z)[1:]: pairs(zz, f'{name}, {e}')
        if e == 'host plant':
            pairs(z[z.host_species == 1], 'one host species in GloBI, host plant'); pairs(z[z.host_genera == 1], 'one host genus in GloBI, host plant'); pairs(z[(z.host_genera >= 2) & (z.host_genera < 5)], '2-4 host genera in GloBI, host plant'); pairs(z[z.host_genera >= 5], '5+ host genera in GloBI, host plant')
        z1 = z[z.med1.notna()].copy(); z1['gap1'] = circ(z1.cen + z1.med1 - z1.p_on); z1['logn1'] = np.log(z1.n1)
        add('pair', f'Lepidoptera with two peaks, {e}', 'median of first generation', 'gap1', z1, ['p_anom', 'yr', 'logn1', 'logpn', 'logeff', 'p_logeff'], z1.pair, z1.species, 'species', 'plant')
        add('pair', f'Lepidoptera with two peaks, {e}', 'insect median day', 'gap_med', z1, X0, z1.pair, z1.species, 'species', 'plant'); add('pair', f'Lepidoptera with two peaks, {e}', 'base', 'gap', z1, X0, z1.pair, z1.species, 'species', 'plant')
    else:
        for name, zz, full in strata(z): pairs(zz, f'{name}, {e}', full)
pd.DataFrame(rows).to_csv(f'results_{tag}.tsv', sep='\t', index=False)
