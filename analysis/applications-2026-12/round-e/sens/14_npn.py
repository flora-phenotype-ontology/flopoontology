"""Year-by-year validation: photograph onset anomaly against USA-NPN first-flower anomaly of the same species, region and year. -> results_by/npn_yearly.tsv"""
import glob, json, os, numpy as np, pandas as pd, statsmodels.api as sm, lib
rows = []
for f in glob.glob(os.path.expanduser('~/tmp/paper-d/flowering/npn/by_species/*.json')):
    try: d = json.load(open(f))
    except Exception: continue
    if isinstance(d, list) and d: rows.append(pd.DataFrame(d)[['site_id', 'latitude', 'longitude', 'genus', 'species', 'individual_id', 'first_yes_year', 'first_yes_doy', 'numdays_since_prior_no']])
N = pd.concat(rows, ignore_index=True); N = N[(N.first_yes_doy > 0) & (N.numdays_since_prior_no >= 0) & (N.numdays_since_prior_no <= 14)]      # first 'yes' preceded by a 'no' at most 14 days earlier
N['taxon'] = N.genus.str.strip() + ' ' + N.species.str.strip().str.split().str[0]
ind = N.groupby(['taxon', 'site_id', 'individual_id', 'first_yes_year']).agg(doy=('first_yes_doy', 'min'), lat=('latitude', 'first'), lon=('longitude', 'first')).reset_index()
su = ind.groupby(['taxon', 'site_id', 'first_yes_year']).agg(onset=('doy', 'mean'), lat=('lat', 'first'), lon=('lon', 'first')).reset_index().rename(columns={'first_yes_year': 'year'})
tx = pd.read_csv('/home/leechuck/tmp/paper-d/flowering/data/obs-taxa.tsv', sep='\t'); su['sp'] = su.taxon.map(dict(zip(tx.taxon, tx.species_taxon_id))); su = su[su.sp.notna() & (su.year >= 2008) & (su.year <= 2025)].copy(); su['sp'] = su.sp.astype(int)
su = su[su.groupby(['sp', 'site_id']).year.transform('count') >= 3]; su['a'] = su.onset - su.groupby(['sp', 'site_id']).onset.transform('mean')   # anomaly at the site, sites with 3 or more years
print('NPN site-years', len(su), 'species', su.sp.nunique())
g = lib.load(); g = g[(g.lat >= 24) & (g.lat <= 72) & (g.lon < -50)].copy(); out = []
def run(size, min_sites, seasonal):
    P = g[g.conc >= .5] if seasonal else g
    P = P.assign(ry=np.floor(P.lat / size), rx=np.floor(P.lon / size)); S = su.assign(ry=np.floor(su.lat / size), rx=np.floor(su.lon / size))
    n = S.groupby(['sp', 'ry', 'rx', 'year']).agg(npn=('a', 'mean'), sites=('a', 'size')).reset_index(); n = n[n.sites >= min_sites]
    P = P.assign(p=P.q10 - P.groupby('gid').q10.transform('mean'), p10=P.s10_q10 - P.groupby('gid').s10_q10.transform('mean'), w=1.0)
    p = P.groupby(['sp', 'ry', 'rx', 'py']).agg(photo=('p', 'mean'), photo10=('p10', 'mean'), anomT=('anomT', 'mean'), anomP=('anomP', 'mean'), eff_q10=('eff_q10', 'mean'), logn=('logn', 'mean'), logeff=('logeff', 'mean'), lat=('lat', 'mean'), lon=('lon', 'mean')).reset_index().rename(columns={'py': 'year'})
    m = p.merge(n, on=['sp', 'ry', 'rx', 'year']); m['k'] = pd.factorize(m.sp.astype(str) + '_' + m.ry.astype(str) + '_' + m.rx.astype(str))[0]; m = m[m.groupby('k').year.transform('count') >= 3]
    if len(m) < 100: return
    m['by'] = pd.factorize((np.floor(m.lat / 6) * 1000 + np.floor(m.lon / 6)).astype(int).astype(str) + '_' + m.year.astype(str))[0]; m['yr'] = m.year - 2016.5
    for lab, y, xs in [('photograph on ground anomaly', 'photo', ['npn']), ('same, equal numbers', 'photo10', ['npn']), ('with temperature, rain, year, log n, log effort', 'photo', ['npn', 'anomT', 'anomP', 'yr', 'logn', 'logeff']), ('with these and effort onset', 'photo', ['npn', 'anomT', 'anomP', 'yr', 'logn', 'logeff', 'eff_q10']),
                       ('ground anomaly on temperature (days per degree)', 'npn', ['anomT']), ('photograph anomaly on temperature, same unit-years', 'photo', ['anomT', 'anomP', 'yr', 'logn', 'logeff'])]:
        c = [y] + xs; x = m[c] - m[c].groupby(m.k).transform('mean'); f = sm.OLS(x[y], x[xs]).fit(cov_type='cluster', cov_kwds={'groups': m.by.values}); t = xs[0]; ci = f.conf_int().loc[t]
        if len(xs) > 1 and t == 'npn': ry_ = sm.OLS(x[y], x[xs[1:]]).fit().resid; rx_ = sm.OLS(x[t], x[xs[1:]]).fit().resid; r = np.corrcoef(ry_, rx_)[0, 1]
        else: r = np.corrcoef(x[y], x[t])[0, 1]
        out.append(dict(region=f'{size}-degree', min_sites=min_sites, species_set='seasonal' if seasonal else 'all', model=lab, term=t, slope=f.params[t], lo=ci[0], hi=ci[1], r=r, species=m.sp.nunique(), unit_years=len(m), regions=m.k.nunique(), sd_photo=x.photo.std() if 'photo' in x else np.nan, sd_npn=x.npn.std() if 'npn' in x else np.nan))
for size in (2, 6):
    for ms in (1, 3):
        for seas in (True, False): run(size, ms, seas)
o = pd.DataFrame(out); os.makedirs('results_by', exist_ok=True); o.to_csv('results_by/npn_yearly.tsv', sep='\t', index=False); pd.set_option('display.width', 250, 'display.max_colwidth', 60); print(o.round(3).to_string(index=False))
# ---- ceiling: how well does one ground site predict another site of the same species in the same region and year?
rng = np.random.default_rng(8); C = []
for size in (2, 6):
    S = su.assign(ry=np.floor(su.lat / size), rx=np.floor(su.lon / size)); S['by'] = pd.factorize((np.floor(S.lat / 6) * 1000 + np.floor(S.lon / 6)).astype(int).astype(str) + '_' + S.year.astype(str))[0]
    S['u'] = rng.random(len(S)); S = S.sort_values('u'); S['rk'] = S.groupby(['sp', 'ry', 'rx', 'year']).cumcount(); S['nn'] = S.groupby(['sp', 'ry', 'rx', 'year']).a.transform('size'); T = S[S.nn >= 2]
    a = T[T.rk == 0].set_index(['sp', 'ry', 'rx', 'year']); b = T[T.rk == 1].set_index(['sp', 'ry', 'rx', 'year']); j = a[['a', 'by']].join(b[['a']], rsuffix='_other').reset_index()
    f = sm.OLS(j.a, j[['a_other']]).fit(cov_type='cluster', cov_kwds={'groups': j.by.values}); ci = f.conf_int().loc['a_other']
    C.append(dict(region=f'{size}-degree', model='one ground site on another site, same species, region and year', slope=f.params['a_other'], lo=ci[0], hi=ci[1], r=np.corrcoef(j.a, j.a_other)[0, 1], species=j.sp.nunique(), unit_years=len(j)))
c = pd.DataFrame(C); c.to_csv('results_by/npn_ceiling.tsv', sep='\t', index=False); print(c.round(3).to_string(index=False))
