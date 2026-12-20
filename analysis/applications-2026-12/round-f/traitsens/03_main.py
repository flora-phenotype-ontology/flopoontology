"""All planned contrasts: T x trait in the pooled model, control ladder M0-M4, regions, year halves, activity controls, shuffled-year placebo. -> out/main.tsv"""
import numpy as np, pandas as pd, tlib, sys
rng = np.random.default_rng(11); g = tlib.load(); rows = []
g['herb'] = (g.woody == 0); g['perherb'] = (g.woody == 0) & (g.annual == 0)
# predicted layer versions (second layer)
g['p_annual'] = np.where(g.p_life_span == 'annual', 1.0, np.where(g.p_life_span == 'perennial', 0.0, np.nan)); g['p_woody'] = np.where(g.p_habit.isin(['tree', 'shrub']), 1.0, np.where(g.p_habit == 'herb', 0.0, np.nan))
g['woody_all'] = g.woody.fillna(g.p_woody); g['annual_all'] = g.annual.fillna(g.p_annual)
g['p_deciduous'] = np.where(g.p_leaf_persistence == 'deciduous', 1.0, np.where(g.p_leaf_persistence == 'evergreen', 0.0, np.nan))
g['p_tubular'] = np.where(g.p_corolla_shape.isin(['tubular', 'funnel', 'salverform', 'two-lipped', 'urn']), 1.0, np.where(g.p_corolla_shape.isin(['rotate', 'bell']), 0.0, np.nan))
g['p_rbp'] = np.where(g.p_flower_colour.isin(['red', 'blue', 'purple']), 1.0, np.where(g.p_flower_colour.isin(['white', 'yellow']), 0.0, np.nan))
g['nonwoody_broad'] = (g.woody_all == 0) & (g.annual_all != 1) & (g.n_statements >= 10)                     # herbs not known or predicted to be annual, with a flora description
g['gram'] = np.where(g.wind_group == 'graminoid', 1.0, np.where(g.wind_group == 'animal', 0.0, np.nan)); g['windforb'] = np.where(g.wind_group == 'wind forb', 1.0, np.where(g.wind_group == 'animal', 0.0, np.nan))
# contrast: (hypothesis, name, trait column, subset mask, layer)
C = [('H1', 'wind- against animal-pollinated (family list)', 'wind_family', g.wind_family.notna(), 'family list'),
     ('H1', 'graminoids against animal-pollinated herbs (not woody by flora or prediction)', 'gram', g.woody_all != 1, 'family list'),
     ('H1', 'wind-pollinated forbs against animal-pollinated herbs (not woody)', 'windforb', g.woody_all != 1, 'family list'),
     ('H1', 'wind form in the flora (spikelet, catkin or no petals)', 'wind_form', g.wind_form.notna(), 'flora'),
     ('H2', 'corolla tube described, among species with corolla statements', 'a_corolla_tube', g.a_corolla == 1, 'flora'),
     ('H2', 'tubular/funnel/salverform/two-lipped/urn against rotate/bell corolla', 'f_tubular', g.f_tubular.notna(), 'flora'),
     ('H2', 'tubular/salverform/two-lipped against rotate (strict)', 'f_tubular_strict', g.f_tubular_strict.notna(), 'flora'),
     ('H2', 'bilateral against radial symmetry (flora statements)', 'a_zygo', g.a_zygo.notna(), 'flora'),
     ('H2', 'bilateral against radial symmetry (family-level)', 'zygo_family', g.zygo_family.notna(), 'family list'),
     ('H2', 'red/blue/purple against white/yellow flowers', 'f_redbluepurple', g.f_redbluepurple.notna(), 'flora'),
     ('H2', 'red/blue/purple/pink against white/yellow/green flowers', 'f_beecolour', g.f_beecolour.notna(), 'flora'),
     ('H3', 'geophyte (bulb, corm or tuber) among perennial herbs (flora growth and life span)', 'geophyte', g.perherb, 'flora'),
     ('H3', 'geophyte among non-woody, non-annual species with a description (growth/life span from flora or prediction)', 'geophyte', g.nonwoody_broad, 'flora + predicted growth'),
     ('H3', 'geophyte, all species with a description', 'geophyte', g.n_statements >= 10, 'flora'),
     ('H3', 'bulb only, non-woody non-annual with a description', 'a_bulb', g.nonwoody_broad, 'flora + predicted growth'),
     ('H3', 'rhizome among perennial herbs (flora growth and life span)', 'a_rhizome', g.perherb & (g.geophyte == 0), 'flora'),
     ('H3', 'rhizome, non-woody non-annual with a description, geophytes excluded', 'a_rhizome', g.nonwoody_broad & (g.geophyte == 0), 'flora + predicted growth'),
     ('H4', 'annual against perennial among herbs (flora)', 'annual', g.herb & g.annual.notna(), 'flora'),
     ('H4', 'annual against perennial, all species with a flora life span', 'annual', g.annual.notna() & (g.woody != 1), 'flora'),
     ('H4', 'annual against perennial among herbs, predicted layer only (species without flora life span)', 'p_annual', g.annual.isna() & (g.woody_all == 0), 'predicted'),
     ('H5', 'deciduous against evergreen among woody species (flora)', 'f_deciduous', (g.woody_all == 1) & g.f_deciduous.notna(), 'flora'),
     ('H5', 'deciduous against evergreen, all species with flora leaf persistence', 'f_deciduous', g.f_deciduous.notna(), 'flora'),
     ('H5', 'deciduous against evergreen among woody species, predicted layer only', 'p_deciduous', (g.woody_all == 1) & g.f_deciduous.isna(), 'predicted'),
     ('H2', 'tubular against rotate/bell corolla, predicted layer only', 'p_tubular', g.f_tubular.isna(), 'predicted'),
     ('H2', 'red/blue/purple against white/yellow, predicted layer only', 'p_rbp', g.f_redbluepurple.isna(), 'predicted'),
     ('known', 'woody against herb (flora)', 'woody', g.woody.notna(), 'flora'),
     ('known', 'woody against herb (predicted only)', 'p_woody', g.woody.isna(), 'predicted')]
REG = {'N 30-65': ['NAm', 'Eur', 'EAs'], 'North America': ['NAm'], 'Europe and western Asia': ['Eur'], 'eastern Asia': ['EAs'], 'S 23-60': ['S'], 'N 23-30': ['N23-30']}
def ladder(z, tr, tag, full=True):
    z = z.copy(); z['Tx'] = z.anomT * z[tr]; o = []
    c1 = tlib.controls(z, 1); c2 = tlib.controls(z, 2)
    drop = {'woody': ['Tx_woody', 'Tx_woody_na'], 'annual': ['Tx_annual', 'Tx_annual_na'], 'p_woody': ['Tx_woody', 'Tx_woody_na'], 'p_annual': ['Tx_annual', 'Tx_annual_na']}.get(tr, [])
    c1 = [c for c in c1 if c not in drop]; c2 = [c for c in c2 if c not in drop]
    for lab, xs, ab in [('M0 trait alone', [], None), ('M1 + flowering date, woody, annual', c1, None), ('M2 + cell climate', c2, None), ('M3 within family', c2, 'family'), ('M4 within genus', c2, 'genus')]:
        if not full and not lab.startswith(('M2', 'M3')): continue
        r = tlib.fit(z, 'q10', ['anomT', 'Tx'] + xs + tlib.BASE, absorb=ab, want=['Tx', 'anomT'])
        e = tlib.out(tag, r, 'Tx', model=lab); 
        if r and ab: k = z.groupby(ab)[tr].agg(['min', 'max']); e['groups_with_both'] = int((k['min'] != k['max']).sum()); e['species_in_mixed_groups'] = int(z[z[ab].isin(k.index[k['min'] != k['max']])].sp.nunique())
        if r and 'anomT' in r: e['slope_ref'] = r['anomT']['est']
        o.append(e)
    return o, c2
for hyp, name, tr, mask, layer in C:
    for reg, rl in REG.items():
        z = g[mask & g.region.isin(rl) & g[tr].notna()]; n1 = z[z[tr] == 1].sp.nunique(); n0 = z[z[tr] == 0].sp.nunique()
        if min(n1, n0) < 15: rows.append(dict(hyp=hyp, contrast=name, layer=layer, region=reg, model='too few species', n1=n1, n0=n0)); continue
        o, c2 = ladder(z, tr, name, full=True)
        for e in o: e.update(hyp=hyp, contrast=name, layer=layer, region=reg, n1=n1, n0=n0, variant='main'); rows.append(e)
        if reg != 'N 30-65': continue
        z = z.copy(); z['Tx'] = z.anomT * z[tr]; tlib.controls(z, 2)
        drop = ['Tx_woody', 'Tx_woody_na'] if tr in ('woody', 'p_woody') else (['Tx_annual', 'Tx_annual_na'] if tr in ('annual', 'p_annual') else []); c2 = [c for c in c2 if c not in drop]
        for h in (0, 1):                                                                      # year halves
            e = tlib.out(name, tlib.fit(z[z.py % 2 == h], 'q10', ['anomT', 'Tx'] + c2 + tlib.BASE, want=['Tx']), 'Tx', model='M2 + cell climate'); e.update(hyp=hyp, contrast=name, layer=layer, region=reg, n1=n1, n0=n0, variant=f'season years {"even" if h == 0 else "odd"}'); rows.append(e)
        for vlab, y, add in [('effort onset as covariate', 'q10', ['eff_q10']), ('equal numbers', 's10_q10', []), ('share-based onset', 'share50', []), ('median day', 'med', [])]:
            for ml, ab in [('M2 + cell climate', None), ('M3 within family', 'family')]:
                e = tlib.out(name, tlib.fit(z, y, ['anomT', 'Tx'] + c2 + tlib.BASE + add, absorb=ab, want=['Tx']), 'Tx', model=ml); e.update(hyp=hyp, contrast=name, layer=layer, region=reg, n1=n1, n0=n0, variant=vlab); rows.append(e)
        pl = []
        for _ in range(20):
            zz = tlib.shuffle_years(z, ['anomT', 'anomP'], rng); zz['Tx'] = zz.anomT * zz[tr]; tlib.controls(zz, 2); r = tlib.fit(zz, 'q10', ['anomT', 'Tx'] + c2 + tlib.BASE, want=['Tx'])
            if r and 'Tx' in r: pl.append(r['Tx']['est'])
        rows.append(dict(hyp=hyp, contrast=name, layer=layer, region=reg, model='M2 + cell climate', variant='placebo: years shuffled (20 draws; est = mean, lo/hi = min/max, se = SD)', est=np.mean(pl), lo=np.min(pl), hi=np.max(pl), se=np.std(pl), n1=n1, n0=n0))
    pd.DataFrame(rows).to_csv('out/main.tsv', sep='\t', index=False); print(name, 'done', flush=True)
o = pd.DataFrame(rows); pd.set_option('display.width', 280, 'display.max_colwidth', 70, 'display.max_rows', 3000)
print(o[(o.variant == 'main')][['hyp', 'contrast', 'region', 'model', 'est', 'lo', 'hi', 'p', 'n1', 'n0', 'units', 'groups_with_both']].round(3).to_string(index=False))
