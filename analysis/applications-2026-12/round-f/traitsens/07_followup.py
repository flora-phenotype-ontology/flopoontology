"""Follow-up of the two nominal results (annual, rhizome) and of the bulb result on sheets. POST HOC: added after 03_main.py and 06_herb.py were read.
(a) WCVP life form (curated, independent of the floras used here) as a second source, also on species without a flora value (held-out species);
(b) flora against predicted label on the same species; (c) rain x trait added; (d) trait labels permuted among species within family (200 draws);
(e) photographs restricted to species on sheets. -> out/followup.tsv"""
import sys; sys.dont_write_bytecode = True; sys.path.insert(0, '/mnt/data1/leechuck/paper-e/herb')
import numpy as np, pandas as pd, tlib
rng = np.random.default_rng(5); rows = []
w = pd.read_csv('/mnt/data2/leechuck/flopoontology/local-corpora/wcvp/raw/wcvp_names.csv', sep='|', usecols=['taxon_name', 'taxon_status', 'taxon_rank', 'lifeform_description'], dtype=str, quoting=3)
w = w[(w.taxon_status == 'Accepted') & (w.taxon_rank == 'Species') & w.lifeform_description.notna()].drop_duplicates('taxon_name').set_index('taxon_name').lifeform_description.str.lower()
woodyw = w.str.contains('tree|shrub|liana|bamboo|climber|epiphyt|succulent|lithophyte|parasit|hydro|helophyt')                # everything that is not a plain herb is left out of the herb contrasts
W = pd.DataFrame({'lf': w}); W['w_annual'] = np.where(w.isin(['annual', 'annual or biennial']), 1.0, np.where(~woodyw & w.str.contains('perennial|geophyte|hemicryptophyte') & ~w.str.contains('annual|biennial'), 0.0, np.nan))
W['w_geo'] = np.where(~woodyw & w.str.contains('bulbous geophyte|tuberous geophyte') & ~w.str.contains('annual'), 1.0, np.where(~woodyw & w.isin(['perennial', 'hemicryptophyte']), 0.0, np.nan))
W['w_bulb'] = np.where(~woodyw & w.str.contains('bulbous geophyte') & ~w.str.contains('annual'), 1.0, np.where(~woodyw & w.isin(['perennial', 'hemicryptophyte']), 0.0, np.nan))
W['w_rhiz'] = np.where(~woodyw & (w == 'rhizomatous geophyte'), 1.0, np.where(~woodyw & w.isin(['perennial', 'hemicryptophyte']), 0.0, np.nan))
def prep(g):
    for c in ['w_annual', 'w_geo', 'w_bulb', 'w_rhiz']: g[c] = g.taxon.map(W[c])
    g['p_annual'] = np.where(g.p_life_span == 'annual', 1.0, np.where(g.p_life_span == 'perennial', 0.0, np.nan)); g['p_woody'] = np.where(g.p_habit.isin(['tree', 'shrub']), 1.0, np.where(g.p_habit == 'herb', 0.0, np.nan))
    g['woody_all'] = g.woody.fillna(g.p_woody); g['annual_all'] = g.annual.fillna(g.p_annual); g['nonwoody_broad'] = (g.woody_all == 0) & (g.annual_all != 1) & (g.n_statements >= 10); return g
def run(z, tr, tag, y, base, layer, models=('M0', 'M2', 'M3', 'M4'), extra=[]):
    z = z[z[tr].notna()].copy(); n1 = z[z[tr] == 1].sp.nunique(); n0 = z[z[tr] == 0].sp.nunique()
    if min(n1, n0) < 15: rows.append(dict(data=layer, test=tag, model='too few species', n1=n1, n0=n0)); return
    z['Tx'] = z.anomT * z[tr]; c2 = [c for c in tlib.controls(z, 2) if not c.startswith('Tx_annual')]
    for e_ in extra: z[e_ + '_x'] = z[e_] * z[tr]
    ex = [e_ + '_x' for e_ in extra]
    for lab, xs, ab in [('M0', [], None), ('M2', c2, None), ('M3', c2, 'family'), ('M4', c2, 'genus')]:
        if lab not in models: continue
        r = tlib.fit(z, y, ['anomT', 'Tx'] + xs + ex + base, absorb=ab, want=['Tx']); e = tlib.out(tag, r, 'Tx', data=layer, model=lab, n1=n1, n0=n0)
        if r and ab: k = z.groupby(ab)[tr].agg(['min', 'max']); e['groups_with_both'] = int((k['min'] != k['max']).sum())
        rows.append(e)
    pd.DataFrame(rows).to_csv('out/followup.tsv', sep='\t', index=False)
# ---------------- photographs
g = prep(tlib.load()); N = g[g.region.isin(['NAm', 'Eur', 'EAs'])]; herbsp = set(pd.read_csv('data/herb_species.tsv', sep='\t').taxon)
for reg, z in [('N 30-65', N), ('North America', N[N.region == 'NAm']), ('Europe and western Asia', N[N.region == 'Eur']), ('eastern Asia', N[N.region == 'EAs']), ('S 23-60', g[g.region == 'S'])]:
    run(z[z.woody_all != 1], 'w_annual', f'annual against perennial herbs, WCVP life form | {reg}', 'q10', tlib.BASE, 'photographs')
    run(z[(z.woody_all != 1) & z.annual.isna()], 'w_annual', f'annual against perennial herbs, WCVP life form, species WITHOUT a flora life span (held-out species) | {reg}', 'q10', tlib.BASE, 'photographs')
    run(z[z.woody_all != 1], 'w_geo', f'bulbous or tuberous geophyte against other perennial herbs, WCVP life form | {reg}', 'q10', tlib.BASE, 'photographs')
    run(z[z.woody_all != 1], 'w_bulb', f'bulbous geophyte against other perennial herbs, WCVP life form | {reg}', 'q10', tlib.BASE, 'photographs')
    run(z[z.woody_all != 1], 'w_rhiz', f'rhizomatous geophyte against other perennial herbs, WCVP life form | {reg}', 'q10', tlib.BASE, 'photographs')
both = N[N.annual.notna() & N.p_annual.notna() & (N.woody != 1)]
run(both, 'annual', 'annual: flora label, species that also have a predicted life span', 'q10', tlib.BASE, 'photographs', models=('M2', 'M3')); run(both, 'p_annual', 'annual: predicted label, the same species', 'q10', tlib.BASE, 'photographs', models=('M2', 'M3'))
print('agreement flora / predicted annual on the same species', (both.drop_duplicates('sp').annual == both.drop_duplicates('sp').p_annual).mean(), both.sp.nunique())
bw = N[N.annual.notna() & N.w_annual.notna()].drop_duplicates('sp'); print('agreement flora / WCVP annual', (bw.annual == bw.w_annual).mean(), len(bw))
run(N[(N.woody == 0)], 'annual', 'annual (flora) among herbs + rain anomaly x annual', 'q10', tlib.BASE, 'photographs', models=('M2', 'M3'), extra=['anomP'])
run(N[(N.woody == 0) & N.taxon.isin(herbsp)], 'annual', 'annual (flora) among herbs, only species that are also on sheets', 'q10', tlib.BASE, 'photographs', models=('M2', 'M3'))
for w_ in (1, 2, 4, 6):                                                           # other preseason windows (months): is the annual contrast a matter of the window?
    z = N[N.woody == 0].copy(); z['anomT'] = z[[f'aT{k}' for k in range(w_)]].mean(1); run(z, 'annual', f'annual (flora) among herbs, {w_}-month window', 'q10', tlib.BASE, 'photographs', models=('M2',))
for y in ('med', 'q90'): run(N[N.woody == 0], 'annual', f'annual (flora) among herbs, outcome {y}', y, tlib.BASE, 'photographs', models=('M2', 'M3'))
# permutation within family
for tr, mask, tag in [('annual', (N.woody == 0) & N.annual.notna(), 'annual (flora) among herbs'), ('a_rhizome', N.nonwoody_broad & (N.geophyte == 0), 'rhizome, non-woody non-annual')]:
    z = N[mask & N.family.notna()].copy(); c2 = [c for c in tlib.controls(z, 2) if not (tr == 'annual' and c.startswith('Tx_annual'))]; z['Tx'] = z.anomT * z[tr]
    obs = tlib.fit(z, 'q10', ['anomT', 'Tx'] + c2 + tlib.BASE, want=['Tx'])['Tx']['est']; sp = z.drop_duplicates('sp')[['sp', 'family', tr]]; pl = []
    for _ in range(200):
        sh = sp.copy(); sh[tr] = sh.groupby('family')[tr].transform(lambda v: rng.permutation(v.values)); z['Tx'] = z.anomT * z.sp.map(sh.set_index('sp')[tr]); pl.append(tlib.fit(z, 'q10', ['anomT', 'Tx'] + c2 + tlib.BASE, want=['Tx'])['Tx']['est'])
    pl = np.array(pl); rows.append(dict(data='photographs', test=tag + ' | labels permuted among species within family (200 draws): est = observed, lo/hi = 2.5/97.5 percentile of permuted, se = SD of permuted', model='M2', est=obs, lo=np.quantile(pl, .025), hi=np.quantile(pl, .975), se=pl.std(), p=(1 + (np.abs(pl) >= abs(obs)).sum()) / 201))
    pd.DataFrame(rows).to_csv('out/followup.tsv', sep='\t', index=False)
del g, N
# ---------------- sheets
import phenlib
K = ['spk', 'cy', 'cx']; D = pd.read_parquet(phenlib.H + 'sheets.parquet', columns=['spk', 'lat', 'lon', 'year', 'doy', 'fl']); D = D[D.lat.notna() & (D.year >= 1902) & (D.year <= 2024) & (D.fl == 1)].copy()
D['cy'] = np.floor(D.lat / 2).astype('int16'); D['cx'] = np.floor(D.lon / 2).astype('int16'); D['yr'] = (D.year - 1970) / 10.0
h = phenlib.anomalies(D.merge(phenlib.centre(D, K, 5), on=K), 3, 0); h = h[h.conc >= .5].copy(); h['lat2'] = h.cy * 2 + 1
h['gid'] = h.groupby(K).ngroup().values; h = h[h.groupby('gid').rel.transform('size') >= 2].copy(); h['by'] = phenlib.block_year(h); h['sp'] = h.spk
h['cday'] = np.where(h.lat2 < 0, (h.cen + 182.5) % 365, h.cen); h['Tpre'] = h.normT; h['sdT'] = h.groupby('gid').anomT.transform('std')
h = prep(h.merge(pd.read_csv('data/traits_herb.tsv', sep='\t', low_memory=False), on='sp', how='left')); HN = h[(h.lat2 >= 30) & (h.lat2 < 65)]
phot = set(pd.read_csv('data/traits.tsv', sep='\t', usecols=['taxon']).taxon)
for reg, z in [('N 30-65', HN), ('N 30-65, North America', HN[HN.lon < -30]), ('N 30-65, from 1990', HN[HN.year >= 1990]), ('S 23-60 (Australia)', h[h.lat2 <= -23])]:
    run(z[z.woody_all != 1], 'w_annual', f'annual against perennial herbs, WCVP life form | {reg}', 'rel', ['anomP', 'yr'], 'sheets')
    run(z[z.woody_all != 1], 'w_geo', f'bulbous or tuberous geophyte against other perennial herbs, WCVP life form | {reg}', 'rel', ['anomP', 'yr'], 'sheets')
    run(z[z.woody_all != 1], 'w_bulb', f'bulbous geophyte against other perennial herbs, WCVP life form | {reg}', 'rel', ['anomP', 'yr'], 'sheets')
    run(z[z.woody_all != 1], 'w_rhiz', f'rhizomatous geophyte against other perennial herbs, WCVP life form | {reg}', 'rel', ['anomP', 'yr'], 'sheets')
print('done')
