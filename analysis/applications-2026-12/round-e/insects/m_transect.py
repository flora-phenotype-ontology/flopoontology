"""Interval on standardised insect data: butterfly onsets from transect counts (bms_units.parquet: 10th percentile of individuals counted per species x
2-degree cell x year, five schemes) paired with the flowering onset (photographs) of their linked plants in the same cell and year. The same pairs are also
fitted with the opportunistic onset of the butterfly (transect records removed). -> transect_pairs_results.tsv, transect_pairs.parquet"""
import numpy as np, pandas as pd
from lib import PD, anomaly, fe2, blockyear
K = ['sp', 'cy', 'cx']; circ = lambda x: ((x + 182) % 365) - 182
U = pd.read_parquet('bms_units.parquet')
pl = pd.read_parquet(PD + 'climq/d_groups.parquet'); tx = pd.read_csv(PD + 'flowering/data/obs-taxa.tsv', sep='\t').rename(columns={'species_taxon_id': 'sp', 'taxon': 'plant'}); pl = pl.merge(tx, on='sp')
pl['p_on'] = pl.cen + pl.q10; pl['p_mon'] = pl.cen + pl.groupby(K).q10.transform('mean'); pl['p_anom'] = anomaly(pl.cy.values, pl.cx.values, pl.py.values, pl.p_mon.values); pl = pl.dropna(subset=['p_anom'])
pe = pd.read_parquet('plant_effort.parquet').rename(columns={'year': 'py'})[['cy', 'cx', 'py', 'p_effq10', 'p_effmed']]; ps = pd.read_parquet('plant_share.parquet').rename(columns={'year': 'py'})[['sp', 'cy', 'cx', 'py', 'p_share50']]
pl = pl.merge(pe, on=['cy', 'cx', 'py'], how='left').merge(ps, on=['sp', 'cy', 'cx', 'py'], how='left').rename(columns={'n': 'p_n', 'logeff': 'p_logeff', 'conc': 'p_conc'})[['plant', 'cy', 'cx', 'py', 'p_on', 'p_mon', 'p_n', 'p_logeff', 'p_anom', 'p_conc', 'p_effq10', 'p_effmed', 'p_share50']]
pl['p_effq10'] = pl.p_effq10.astype(float); pl['p_effmed'] = pl.p_effmed.astype(float)
host = pd.read_csv(PD + 'foodchain/edges.tsv.gz', sep='\t', usecols=['cons', 'taxon', 'group']); host = host[host.group == 'lepidoptera'][['cons', 'taxon']].rename(columns={'cons': 'species', 'taxon': 'plant'}).drop_duplicates(); host['edge'] = 'host plant'
fl = pd.read_csv(PD + 'foodchain/lep_flower_edges.tsv', sep='\t', names=['species', 'plant']); fl = fl[fl.species != fl.plant]; fl['edge'] = 'flower visit'; edges = pd.concat([host, fl])
U['py'] = U.year; p = U.drop(columns=['sp']).merge(edges, on='species').merge(pl, on=['plant', 'cy', 'cx', 'py'])
p['pair'] = p.species + '|' + p.plant + '|' + p.cy.astype(str) + '_' + p.cx.astype(str) + '|' + p.edge; p = p[p.groupby('pair').py.transform('count') >= 5].reset_index(drop=True)
p['gap_t'] = circ(p.t_q10 - p.p_on); p['gap_o'] = circ(p.o_q10 - p.p_on); p['gap_t_med'] = circ(p.t_med - p.p_on); p['gap_t_share'] = circ(p.t_q10 - p.p_share50); p['p_rel'] = circ(p.p_on - p.p_mon); p['logpn'] = np.log(p.p_n); p['mgap'] = p.groupby('pair').gap_t.transform('mean'); p['mgap_o'] = p.groupby('pair').gap_o.transform('mean')
p.to_parquet('transect_pairs.parquet', index=False); print('pairs', len(p), p.species.nunique(), p.plant.nunique(), p.groupby('edge').size().to_dict(), flush=True); rows = []
def add(z, edge, sample, model, y, xs):
    z = z.dropna(subset=[y] + xs)
    if z.species.nunique() < 10 or len(z) < 200: return
    o = fe2(z, y, xs, z.pair, [blockyear(z), z.species])['p_anom']; b = o[0]; se = o[1][0][2]
    rows.append(dict(edge=edge, sample=sample, model=model, y=y, est=b, lo=o[1][0][0], hi=o[1][0][1], lo90=b - 1.645 * se, hi90=b + 1.645 * se, lo_sp=o[1][1][0], hi_sp=o[1][1][1], insects=z.species.nunique(), plants=z.plant.nunique(), units=len(z), pairs=z.pair.nunique(), clusters=blockyear(z).nunique(), mean_gap=z[y].mean() if y.startswith('gap') else np.nan))
    r = rows[-1]; print(f"{edge:13s} {sample:18s} {model:42s} {y:11s} {r['est']:6.2f} ({r['lo']:.2f}, {r['hi']:.2f}) 90% ({r['lo90']:.2f}, {r['hi90']:.2f}) [sp {r['lo_sp']:.2f}, {r['hi_sp']:.2f}] {r['insects']}/{r['plants']}/{r['units']} cl {r['clusters']}", flush=True)
for e in ['host plant', 'flower visit', 'both']:
    z0 = p if e == 'both' else p[p.edge == e]
    for sample, z in [('all pairs', z0), ('within 30 d', z0[z0.mgap.abs() <= 30])]:
        T = ['p_anom', 'yr', 'logind', 'logpn', 'p_logeff']; O = ['p_anom', 'yr', 'logn', 'logpn', 'p_logeff']
        add(z, e, sample, 'transect onset', 'gap_t', T); add(z, e, sample, 'transect onset', 't_q10', T); add(z, e, sample, 'transect onset', 'p_rel', T)
        add(z, e, sample, 'transect onset, no covariates', 'gap_t', ['p_anom'])
        add(z, e, sample, 'transect median day', 'gap_t_med', T)
        add(z, e, sample, 'transect onset, share-based flowering onset', 'gap_t_share', ['p_anom', 'yr', 'logind', 'p_logeff'])
        add(z, e, sample, 'transect onset + plant effort onset', 'gap_t', T + ['p_effq10', 'p_effmed']); add(z, e, sample, 'transect onset + plant effort onset', 'p_rel', T + ['p_effq10', 'p_effmed'])
        add(z, e, sample, 'opportunistic onset, same pairs', 'gap_o', O); add(z, e, sample, 'opportunistic onset, same pairs', 'o_q10', O)
        mq = z.groupby('pair').t_q10.transform('mean'); add(z[mq >= 121], e, sample, 'transect onset, onset after 1 May', 'gap_t', T)
pd.DataFrame(rows).to_csv('transect_pairs_results.tsv', sep='\t', index=False)
