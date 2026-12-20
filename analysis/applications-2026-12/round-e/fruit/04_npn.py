"""USA-NPN ground observations: flowering and fruiting sensitivity on the same species, sites and years.
Flower records: ~/tmp/paper-d/flowering/npn/by_species (open flowers / first flower / first bloom). Fruit records: npn/by_species here
(516 Fruits = any fruit, unripe included; 124 First fruit; 390/202 Ripe fruits; 60/73 First fruit ripe; 227 Ripe seeds).
Onset = first 'yes' of the year per individual with a 'no' at most BR days before; pairs within the individual and year, fruit not before the flower;
mean over individuals per species x site x year; species x sites with >= 3 years. Model: onset ~ temperature anomaly (CRU, 2-degree cell, 3 months
ending in the month of the mean onset at the site) + year + species x site fixed effects, SE clustered by species."""
import glob, json, os, numpy as np, pandas as pd, flib as F
C = F.Clim(); cols = ['site_id', 'latitude', 'longitude', 'species_id', 'genus', 'species', 'individual_id', 'phenophase_id', 'first_yes_year', 'first_yes_doy', 'numdays_since_prior_no']
def load(pat):
    r = []
    for f in glob.glob(pat):
        try: d = json.load(open(f))
        except Exception: continue
        if isinstance(d, list) and d: r.append(pd.DataFrame(d)[cols])
    return pd.concat(r, ignore_index=True)
FL = load(os.path.expanduser('~/tmp/paper-d/flowering/npn/by_species/*.json')); FR = load('npn/by_species/*.json'); print('raw records: flower', len(FL), 'fruit', len(FR), 'species', FL.species_id.nunique(), FR.species_id.nunique())
print(FR.phenophase_id.value_counts().to_dict()); sj = json.load(open(os.path.expanduser('~/tmp/paper-d/flowering/npn/species.json'))); ftype = {s['species_id']: s.get('functional_type') for s in sj}
def first(N, BR):
    N = N[(N.first_yes_doy > 0) & (N.numdays_since_prior_no >= 0) & (N.numdays_since_prior_no <= BR)]
    return N.groupby(['species_id', 'site_id', 'individual_id', 'first_yes_year']).agg(doy=('first_yes_doy', 'min'), lat=('latitude', 'first'), lon=('longitude', 'first')).reset_index().rename(columns={'first_yes_year': 'year'})
rows = []; ID = ['species_id', 'site_id', 'individual_id', 'year']
def prep(u):
    u = u[(u.year >= 2009) & (u.year <= 2025) & (u.lat >= 24) & (u.lat < 65)]; u = u[u.groupby(['species_id', 'site_id']).year.transform('count') >= 3].copy()
    u['sp'] = u.species_id; u['cy'] = np.floor(u.lat / 2).astype(int); u['cx'] = np.floor(u.lon / 2).astype(int); u['py'] = u.year; u['fe'] = u.species_id.astype(str) + '_' + u.site_id.astype(str); u['ft'] = u.species_id.map(ftype); return u
for BR in (14, 7, 30):
    fl = first(FL, BR); anyf = first(FR[FR.phenophase_id.isin([516, 124])], BR); ripe = first(FR[FR.phenophase_id.isin([390, 202, 60, 73, 227])], BR)
    for name, a, b in [('any fruit', fl, anyf), ('ripe fruit', fl, ripe), ('any fruit -> ripe fruit (fl = any fruit)', anyf, ripe)]:
        p = a.merge(b[ID + ['doy']], on=ID, suffixes=('_fl', '_fr')); p = p[p.doy_fr >= p.doy_fl]
        u = prep(p.groupby(['species_id', 'site_id', 'year']).agg(fl=('doy_fl', 'mean'), fr=('doy_fr', 'mean'), lat=('lat', 'first'), lon=('lon', 'first')).reset_index())
        u = F.ground_block(u, C, rows, f'NPN {name}, bracket {BR} d: ', strata=(BR == 14))
        if BR == 14:
            u.to_csv(f"npn_units_{name.split(' (')[0].replace(' ', '_').replace('->', 'to')}.tsv", sep='\t', index=False); woody = u.ft.fillna('').str.contains('broadleaf|conifer|Pine|cactus', case=False)
            for lab, bb in [('woody', woody), ('herbs and grasses', ~woody)]:
                z = u[bb]; rows.append(F.fit(z, 'fl', ['T_fl', 'yr'], f'NPN {name}, {lab}: first flower ~ T before flowering', fe='fe')); rows.append(F.fit(z, 'fr', ['T_fl', 'yr'], f'NPN {name}, {lab}: first fruit ~ T before flowering', fe='fe')); rows.append(F.fit(z, 'gap', ['T_fl', 'yr'], f'NPN {name}, {lab}: interval ~ T before flowering', fe='fe'))
    if BR == 14:   # the three phases on identical individuals and years
        m = fl.merge(anyf[ID + ['doy']], on=ID, suffixes=('', '_u')).merge(ripe[ID + ['doy']].rename(columns={'doy': 'doy_r'}), on=ID); m = m[(m.doy_u >= m.doy) & (m.doy_r >= m.doy_u)]
        u = prep(m.groupby(['species_id', 'site_id', 'year']).agg(d=('doy', 'mean'), d_u=('doy_u', 'mean'), d_r=('doy_r', 'mean'), lat=('lat', 'first'), lon=('lon', 'first')).reset_index()); u['T_fl'], _ = C.win(u, u.groupby('fe').d.transform('mean')); u['yr'] = u.py - 2017
        for y, lab in [('d', 'first flower'), ('d_u', 'first fruit (any)'), ('d_r', 'first ripe fruit')]: rows.append(F.fit(u, y, ['T_fl', 'yr'], f'NPN same units, three phases, T before flowering: {lab}', fe='fe', extra=dict(mean_gap=(u[y] - u.d).mean())))
        for name, fr in [('flower', fl), ('any fruit', anyf), ('ripe fruit', ripe)]:   # unpaired: every site-year of the phase, own window
            u = prep(fr.groupby(['species_id', 'site_id', 'year']).agg(on=('doy', 'mean'), lat=('lat', 'first'), lon=('lon', 'first')).reset_index()); u['T'], _ = C.win(u, u.groupby('fe').on.transform('mean')); u['yr'] = u.py - 2017
            rows.append(F.fit(u, 'on', ['T', 'yr'], f'NPN unpaired {name}: onset ~ T of the 3 months before its own mean onset', fe='fe'))
F.show(rows).to_csv('r04_npn.tsv', sep='\t', index=False)
