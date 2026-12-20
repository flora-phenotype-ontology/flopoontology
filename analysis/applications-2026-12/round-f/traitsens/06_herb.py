"""Replication on herbarium sheets 1902-2024 (paper-e/herb): day of a flowering sheet relative to the unit mean ~ T + T x trait + rain + year, fixed effects species x 2-degree cell,
errors two-way (6-degree block x season year, species). Same contrasts and control ladder as 03_main.py. -> out/herb.tsv"""
import sys; sys.dont_write_bytecode = True; sys.path.insert(0, '/mnt/data1/leechuck/paper-e/herb')
import numpy as np, pandas as pd, tlib, phenlib
K = ['spk', 'cy', 'cx']; rows = []
D = pd.read_parquet(phenlib.H + 'sheets.parquet', columns=['spk', 'lat', 'lon', 'year', 'doy', 'fl']); D = D[D.lat.notna() & (D.year >= 1902) & (D.year <= 2024) & (D.fl == 1)].copy()
D['cy'] = np.floor(D.lat / 2).astype('int16'); D['cx'] = np.floor(D.lon / 2).astype('int16'); D['yr'] = (D.year - 1970) / 10.0
g = phenlib.anomalies(D.merge(phenlib.centre(D, K, 5), on=K), 3, 0); g = g[g.conc >= .5].copy(); g['lat2'] = g.cy * 2 + 1
g['gid'] = g.groupby(K).ngroup().values; g = g[g.groupby('gid').rel.transform('size') >= 2].copy(); g['by'] = phenlib.block_year(g); g['sp'] = g.spk
g['cday'] = np.where(g.lat2 < 0, (g.cen + 182.5) % 365, g.cen); g['Tpre'] = g.normT; g['sdT'] = g.groupby('gid').anomT.transform('std')
t = pd.read_csv('data/traits_herb.tsv', sep='\t', low_memory=False).drop(columns=['taxon']); g = g.merge(t, on='sp', how='left'); print('sheets', len(g), 'species', g.sp.nunique(), flush=True)
g['p_annual'] = np.where(g.p_life_span == 'annual', 1.0, np.where(g.p_life_span == 'perennial', 0.0, np.nan)); g['p_woody'] = np.where(g.p_habit.isin(['tree', 'shrub']), 1.0, np.where(g.p_habit == 'herb', 0.0, np.nan))
g['woody_all'] = g.woody.fillna(g.p_woody); g['annual_all'] = g.annual.fillna(g.p_annual); g['herb'] = g.woody == 0; g['perherb'] = (g.woody == 0) & (g.annual == 0); g['nonwoody_broad'] = (g.woody_all == 0) & (g.annual_all != 1) & (g.n_statements >= 10)
g['gram'] = np.where(g.wind_group == 'graminoid', 1.0, np.where(g.wind_group == 'animal', 0.0, np.nan)); g['windforb'] = np.where(g.wind_group == 'wind forb', 1.0, np.where(g.wind_group == 'animal', 0.0, np.nan)); g['windtree'] = np.where(g.wind_group == 'wind tree', 1.0, np.where(g.wind_group == 'animal', 0.0, np.nan))
C = [('H1', 'wind- against animal-pollinated (family list)', 'wind_family', g.wind_family.notna()), ('H1', 'graminoids against animal-pollinated herbs (not woody by flora or prediction)', 'gram', g.woody_all != 1),
     ('H1', 'wind-pollinated forbs against animal-pollinated herbs (not woody)', 'windforb', g.woody_all != 1), ('H1', 'wind-pollinated trees against animal-pollinated woody species', 'windtree', g.woody_all == 1),
     ('H1', 'wind form in the flora (spikelet, catkin or no petals)', 'wind_form', g.wind_form.notna()),
     ('H2', 'corolla tube described, among species with corolla statements', 'a_corolla_tube', g.a_corolla == 1), ('H2', 'tubular/funnel/salverform/two-lipped/urn against rotate/bell corolla', 'f_tubular', g.f_tubular.notna()),
     ('H2', 'bilateral against radial symmetry (flora statements)', 'a_zygo', g.a_zygo.notna()), ('H2', 'bilateral against radial symmetry (family-level)', 'zygo_family', g.zygo_family.notna()),
     ('H2', 'red/blue/purple against white/yellow flowers', 'f_redbluepurple', g.f_redbluepurple.notna()), ('H2', 'red/blue/purple/pink against white/yellow/green flowers', 'f_beecolour', g.f_beecolour.notna()),
     ('H3', 'geophyte (bulb, corm or tuber) among perennial herbs (flora growth and life span)', 'geophyte', g.perherb), ('H3', 'geophyte among non-woody, non-annual species with a description (growth/life span from flora or prediction)', 'geophyte', g.nonwoody_broad),
     ('H3', 'geophyte, all species with a description', 'geophyte', g.n_statements >= 10), ('H3', 'bulb only, non-woody non-annual with a description', 'a_bulb', g.nonwoody_broad), ('H3', 'bulb only, all species with a description', 'a_bulb', g.n_statements >= 10),
     ('H3', 'rhizome among perennial herbs (flora growth and life span)', 'a_rhizome', g.perherb & (g.geophyte == 0)), ('H3', 'rhizome, non-woody non-annual with a description, geophytes excluded', 'a_rhizome', g.nonwoody_broad & (g.geophyte == 0)),
     ('H4', 'annual against perennial among herbs (flora)', 'annual', g.herb & g.annual.notna()), ('H4', 'annual against perennial, all species with a flora life span', 'annual', g.annual.notna() & (g.woody != 1)),
     ('H5', 'deciduous against evergreen among woody species (flora)', 'f_deciduous', (g.woody_all == 1) & g.f_deciduous.notna()), ('H5', 'deciduous against evergreen, all species with flora leaf persistence', 'f_deciduous', g.f_deciduous.notna()),
     ('known', 'woody against herb (flora)', 'woody', g.woody.notna())]
BASE = ['anomP', 'yr']
for hyp, name, tr, mask in C:
    for reg, rm in [('N 30-65', (g.lat2 >= 30) & (g.lat2 < 65)), ('S 23-60 (Australia)', g.lat2 <= -23), ('N 30-65, before 1970', (g.lat2 >= 30) & (g.lat2 < 65) & (g.year < 1970)), ('N 30-65, from 1970', (g.lat2 >= 30) & (g.lat2 < 65) & (g.year >= 1970))]:
        z = g[mask & rm & g[tr].notna()].copy(); n1 = z[z[tr] == 1].sp.nunique(); n0 = z[z[tr] == 0].sp.nunique()
        if min(n1, n0) < 15: rows.append(dict(hyp=hyp, contrast=name, region=reg, model='too few species', n1=n1, n0=n0)); continue
        z['Tx'] = z.anomT * z[tr]; c2 = tlib.controls(z, 2)
        drop = ['Tx_woody', 'Tx_woody_na'] if tr == 'woody' else (['Tx_annual', 'Tx_annual_na'] if tr == 'annual' else []); c2 = [c for c in c2 if c not in drop]
        for lab, xs, ab in [('M0 trait alone', [], None), ('M2 + flowering date, woody, annual, cell climate', c2, None), ('M3 within family', c2, 'family')]:
            r = tlib.fit(z, 'rel', ['anomT', 'Tx'] + xs + BASE, absorb=ab, want=['Tx', 'anomT']); e = tlib.out(name, r, 'Tx', model=lab, hyp=hyp, contrast=name, region=reg, n1=n1, n0=n0)
            if r and ab: k = z.groupby(ab)[tr].agg(['min', 'max']); e['groups_with_both'] = int((k['min'] != k['max']).sum())
            if r and 'anomT' in r: e['slope_ref'] = r['anomT']['est']
            rows.append(e)
    pd.DataFrame(rows).to_csv('out/herb.tsv', sep='\t', index=False); print(name, 'done', flush=True)
