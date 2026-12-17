"""Q10: the same species in two regional floras: does the stated size differ in the direction of the climate difference between
the parts of its range that the two floras cover? Flora-pair fixed effects absorb the conventions of the authors."""
import json, itertools, numpy as np, pandas as pd, netCDF4 as nc, shapely, statsmodels.api as sm
from shapely.geometry import shape
R = 'REPO/'
NA = 'ABT ALA ARI ARK ASK BRC CAL CNT COL DEL FLA GEO IDA ILL INI IOW KAN KTY LAB LOU MAI MAN MAS MIC MIN MNT MRY MSI MSO NBR NCA NDA NEB NEV NFL NSC NUN NWH NWJ NWM NWT NWY OHI OKL ONT ORE PEI PEN QUE RHO SAS SCA SDA TEN TEX UTA VER VRG WAS WDC WIS WVA WYO YUK'.split()
FL = {'eflora-foc': 'CHC CHH CHI CHM CHN CHQ CHS CHT CHX TAI'.split(), 'eflora-fna': NA, 'nybg-naf': NA, 'eflora-fop': ['PAK'], 'flora-zimbabwe': ['ZIM'], 'powo-fz': 'ZAM ZIM MLW MOZ BOT CPV'.split(),
      'powo-ftea': 'KEN TAN UGA'.split(), 'flora-gabon': ['GAB'], 'flora-guianas': 'GUY SUR FRG'.split(), 'flora-malesiana': 'BOR JAW LSI MLY MOL PHI SUL SUM NWG BIS XMS'.split(), 'fdac': 'ZAI RWA BUR'.split(),
      'plants-tibet': ['CHT'], 'korup-flora': ['CMN'], 'powo-fsom': ['SOM'], 'powo-fiq': ['IRQ'], 'collenette': ['SAU'], 'ncvc': ['SAU'], 'illinois-wildflowers': ['ILL'], 'powo-cayman': ['CAY'], 'eflora-mfoc': ['CHC', 'CHS', 'CHN']}
# region climate 1961-1990: temperature, log precipitation
def clim(var):
    ds = nc.Dataset(f'../../florawindow/climate/cru_ts4.10.1901.2025.{var}.dat.nc'); a = np.ma.filled(ds[var][720:1080].astype('float32'), np.nan).reshape(30, 12, 360, 720); return a.mean(0)
T = clim('tmp').mean(0); Pm = clim('pre').sum(0); lat = np.arange(-89.75, 90, .5); lon = np.arange(-179.75, 180, .5); X, Y = np.meshgrid(lon, lat); rc = {}
for f in json.load(open(R + 'config/wgsrpd-level3.geojson'))['features']:
    g = shape(f['geometry']); x0, y0, x1, y1 = g.bounds; j = (lon >= x0 - .5) & (lon <= x1 + .5); i = (lat >= y0 - .5) & (lat <= y1 + .5)
    m = shapely.contains_xy(g, X[np.ix_(i, j)], Y[np.ix_(i, j)]) & np.isfinite(T[np.ix_(i, j)])
    if m.any(): rc[f['properties']['code']] = (float(T[np.ix_(i, j)][m].mean()), float(np.log10(Pm[np.ix_(i, j)][m].mean() + 1)))
n = pd.read_csv(R + 'local-corpora/wcvp/raw/wcvp_names.csv', sep='|', usecols=['plant_name_id', 'taxon_rank', 'taxon_status', 'taxon_name'], dtype=str); n = n[(n.taxon_rank == 'Species') & (n.taxon_status == 'Accepted')]
w = pd.read_csv(R + 'local-corpora/wcvp/raw/wcvp_distribution.csv', sep='|', usecols=['plant_name_id', 'area_code_l3', 'introduced', 'extinct', 'location_doubtful'], dtype={'plant_name_id': str})
w = w[(w.introduced == 0) & (w.extinct == 0) & (w.location_doubtful == 0)].merge(n, on='plant_name_id'); w = w[w.area_code_l3.isin(rc)]
w['T'] = w.area_code_l3.map(lambda c: rc[c][0]); w['P'] = w.area_code_l3.map(lambda c: rc[c][1])
s = pd.read_csv('sizes.tsv', sep='\t', quoting=3); s = s[s.source.isin(FL)]; U = {'mm': 1e-3, 'cm': 1e-2, 'm': 1.0, 'µm': 1e-6, 'μm': 1e-6}
s['hi'] = pd.to_numeric(s.high, errors='coerce').fillna(pd.to_numeric(s.low, errors='coerce')) * s.unit_symbol.map(U); s = s[(s.hi > 0) & ~s.taxon_name.str.contains(' var\\. | subsp\\. ', regex=True)]
s['trait'] = s.entity_label.replace({'leaf': 'leaf lamina'}) + ' ' + s.attribute_label if 'attribute_label' in s else None
s['trait'] = s.entity_label.replace({'leaf': 'leaf lamina', 'stem': 'whole plant'}) + ' ' + s.iloc[:, 4]
s = s[s.trait.isin(['leaf lamina length', 'leaf lamina width', 'whole plant height', 'seed length', 'fruit length', 'petal length', 'corolla length'])]
v = s.groupby(['taxon_name', 'source', 'trait']).hi.max().reset_index(); v['y'] = np.log10(v.hi)
cl = []
for src, codes in FL.items():
    x = w[w.area_code_l3.isin(codes)].groupby('taxon_name').agg(T=('T', 'mean'), P=('P', 'mean'), nreg=('T', 'size')).reset_index(); x['source'] = src; cl.append(x)
v = v.merge(pd.concat(cl), on=['taxon_name', 'source']); print(len(v), 'species x flora x trait values with a native range in the flora region')
pairs = v.merge(v, on=['taxon_name', 'trait'], suffixes=('_a', '_b')); pairs = pairs[pairs.source_a < pairs.source_b].copy()
pairs['dy'] = pairs.y_a - pairs.y_b; pairs['dT'] = pairs.T_a - pairs.T_b; pairs['dP'] = pairs.P_a - pairs.P_b; pairs['pair'] = pairs.source_a + ' / ' + pairs.source_b
pairs = pairs[pairs.dy.abs() < 1]; pairs.to_csv('pairs.tsv', sep='\t', index=False)
print(pairs.groupby('pair').taxon_name.nunique().sort_values(ascending=False).head(15).to_string()); print('same region pairs: r of log sizes', {t: round(np.corrcoef(z.y_a, z.y_b)[0, 1], 2) for t, z in pairs.groupby('trait')})
rows = []
for t, z in pairs.groupby('trait'):
    for tag, zz in [('all pairs', z), ('pairs with different regions', z[(z.dT.abs() > 0.01) | (z.dP.abs() > 0.001)])]:
        zz = zz[zz.groupby('pair').dy.transform('size') >= 20].copy()
        if len(zz) < 100: continue
        cols = ['dy', 'dT', 'dP']; x = zz[cols] - zz.groupby('pair')[cols].transform('mean')
        if x.dT.std() < 1e-6: continue
        m = sm.OLS(x.dy, x[['dT', 'dP']]).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(zz.taxon_name.str.split().str[0])[0]}); ci = m.conf_int()
        rows.append(dict(trait=t, set=tag, pairs=len(zz), species=zz.taxon_name.nunique(), flora_pairs=zz.pair.nunique(), pct_per_C=100 * (10 ** m.params['dT'] - 1), T_lo=100 * (10 ** ci.loc['dT', 0] - 1), T_hi=100 * (10 ** ci.loc['dT', 1] - 1), p_T=m.pvalues['dT'],
                         pct_per_doubling_rain=100 * (10 ** (m.params['dP'] * np.log10(2)) - 1), P_lo=100 * (10 ** (ci.loc['dP', 0] * np.log10(2)) - 1), P_hi=100 * (10 ** (ci.loc['dP', 1] * np.log10(2)) - 1), p_P=m.pvalues['dP'], sd_dT=x.dT.std(), sd_dP=x.dP.std()))
o = pd.DataFrame(rows); o.to_csv('results.tsv', sep='\t', index=False); pd.set_option('display.width', 250); print(o.round(3).to_string(index=False))
