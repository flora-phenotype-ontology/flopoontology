"""Validation of the opportunistic insect onsets against standardised butterfly transect counts that GBIF holds (UKBMS, WCBS, Swedish, Flemish and Irish schemes;
download gbif/bms.zip, counts per dataset x species x 2-degree cell x day). The transect records are part of the Lepidoptera download, so the opportunistic side is
recomputed WITHOUT them (record counts per species x cell x day minus transect record counts). Transect timing is weighted by individuals counted.
-> bms_results.tsv, bms_units.parquet"""
import numpy as np, pandas as pd, pyarrow.parquet as pq, zipfile
from lib import PD, anomaly, fe2, blockyear
z = zipfile.ZipFile('gbif/bms.zip'); t = pd.read_csv(z.open(z.namelist()[0]), sep='\t'); t.columns = [c.lower() for c in t.columns]; d = pd.to_datetime(dict(year=t.year, month=t.month, day=t.day), errors='coerce'); t = t[d.notna()].copy(); t['doy'] = d[d.notna()].dt.day_of_year
t['ind'] = t.ind.fillna(t.n).clip(lower=1); t['cy'] = t.cy.astype(int); t['cx'] = t.cx.astype(int); print(t.groupby('datasetkey').agg(records=('n', 'sum'), individuals=('ind', 'sum'), species=('species', 'nunique')).to_string(), flush=True)
names = pd.read_csv(PD + 'foodchain/lep_species.tsv', sep='\t'); t = t.merge(names, on='species'); cells = set(zip(t.cy, t.cx)); cellcode = np.array(sorted({(a + 45) * 180 + b + 90 for a, b in cells})); spset = np.unique(t.sp.values)
pf = pq.ParquetFile(PD + 'foodchain/lep_obs.parquet'); A = []
for k in range(pf.metadata.num_row_groups):
    d = pf.read_row_group(k, columns=['sp', 'year', 'doy', 'lat', 'lon']).to_pandas(); d = d[(d.year >= 2008) & (d.year <= 2025)]; d['cy'] = np.floor(d.lat / 2).astype(int); d['cx'] = np.floor(d.lon / 2).astype(int)
    d = d[np.isin((d.cy + 45) * 180 + d.cx + 90, cellcode) & np.isin(d.sp, spset)]; A.append(d.groupby(['sp', 'cy', 'cx', 'year', 'doy']).size().rename('all').reset_index())
a = pd.concat(A).groupby(['sp', 'cy', 'cx', 'year', 'doy'])['all'].sum().reset_index(); tt = t.groupby(['sp', 'cy', 'cx', 'year', 'doy']).agg(tn=('n', 'sum'), ind=('ind', 'sum')).reset_index()
m = a.merge(tt, on=['sp', 'cy', 'cx', 'year', 'doy'], how='outer').fillna(0); m['opp'] = (m['all'] - m.tn).clip(lower=0); print('records: all', int(m['all'].sum()), 'transect', int(m.tn.sum()), 'opportunistic', int(m.opp.sum()), 'transect days missing from our download', int((m.tn > m['all']).sum()), flush=True)
def wq(m, w, q):
    x = m[m[w] > 0].sort_values(['sp', 'cy', 'cx', 'year', 'doy']); g = x.groupby(['sp', 'cy', 'cx', 'year']); cum = g[w].cumsum(); tot = g[w].transform('sum'); o = x[cum >= q * tot].groupby(['sp', 'cy', 'cx', 'year']).doy.first(); return o
U = pd.DataFrame({'t_q10': wq(m, 'ind', .1), 't_med': wq(m, 'ind', .5), 'o_q10': wq(m, 'opp', .1), 'o_med': wq(m, 'opp', .5)})
g = m.groupby(['sp', 'cy', 'cx', 'year']); U['t_ind'] = g.ind.sum(); U['t_days'] = g.ind.apply(lambda x: (x > 0).sum()); U['o_n'] = g.opp.sum(); U = U.reset_index().dropna(); U = U[(U.t_ind >= 30) & (U.t_days >= 5) & (U.o_n >= 10)]
U = U[U.groupby(['sp', 'cy', 'cx']).year.transform('count') >= 5].copy(); U['sc'] = U.sp.astype(str) + '_' + U.cy.astype(str) + '_' + U.cx.astype(str); U = U.merge(names, on='sp'); U['lat'] = U.cy * 2 + 1
mon = U.groupby('sc').t_q10.transform('mean'); U['anomT'] = anomaly(U.cy.values, U.cx.values, U.year.values, mon.values); U['yr'] = U.year - 2016.5; U['logn'] = np.log(U.o_n); U['logind'] = np.log(U.t_ind); U = U.dropna(subset=['anomT']); U.to_parquet('bms_units.parquet', index=False)
rows = []
def run(z, tag):
    if z.species.nunique() < 5: return
    for a_, b_, nm in [('t_q10', 'o_q10', '10th percentile'), ('t_med', 'o_med', 'median day')]:
        X = z[[a_, b_]] - z[[a_, b_]].groupby(z.sc).transform('mean'); r = np.corrcoef(X[a_], X[b_])[0, 1]; o1 = fe2(z, b_, [a_], z.sc, [blockyear(z, 'year')])[a_]
        rows.append(dict(subset=tag, quantity=nm, test='year-to-year anomalies: correlation', est=r, species=z.species.nunique(), units=len(z))); rows.append(dict(subset=tag, quantity=nm, test='slope of opportunistic on transect anomaly', est=o1[0], lo=o1[1][0][0], hi=o1[1][0][1], species=z.species.nunique(), units=len(z)))
        for y, cov, lab in [(a_, 'logind', 'transect'), (b_, 'logn', 'opportunistic')]:
            o2 = fe2(z, y, ['anomT', 'yr', cov], z.sc, [blockyear(z, 'year')])['anomT']; rows.append(dict(subset=tag, quantity=nm, test=f'{lab}: days per degree C', est=o2[0], lo=o2[1][0][0], hi=o2[1][0][1], species=z.species.nunique(), units=len(z)))
        z2 = z.assign(dif=z[b_] - z[a_]); o3 = fe2(z2, 'dif', ['anomT', 'yr', 'logn', 'logind'], z2.sc, [blockyear(z2, 'year')])['anomT']; rows.append(dict(subset=tag, quantity=nm, test='opportunistic minus transect: days per degree C', est=o3[0], lo=o3[1][0][0], hi=o3[1][0][1], species=z.species.nunique(), units=len(z)))
run(U, 'all units'); mq = U.groupby('sc').t_q10.transform('mean'); run(U[mq >= 121], 'transect onset after 1 May (not cut by the count season)'); run(U[mq < 121], 'transect onset before 1 May'); run(U[U.o_n >= 50], 'at least 50 opportunistic records'); run(U[U.cx < -2], 'Ireland and west Britain cells'); run(U[U.cx >= 4], 'Sweden cells')
o = pd.DataFrame(rows); o.to_csv('bms_results.tsv', sep='\t', index=False); pd.set_option('display.width', 250); print(o.round(3).to_string(index=False))
