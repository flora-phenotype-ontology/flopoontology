"""Specification table for the change of the interval (insect onset minus flowering onset) per degree C, for the four groups, on all pairs and on pairs
within 30 days; every specification with the insect slope, the plant slope and the interval under the same covariates; 95% intervals by 6-degree block x year
and by species, 90% interval for the two one-sided tests against a margin of 1 day per degree. -> spec_results.tsv"""
import sys, numpy as np, pandas as pd
from lib import fe2, blockyear
M = 1.0; circ = lambda x: ((x + 182) % 365) - 182; rows = []
BASE = ['species', 'family', 'plant', 'edge', 'pair', 'sp', 'cy', 'cx', 'py', 'conc', 'p_conc', 'mon', 'i_on', 'p_on', 'p_mon', 'gap', 'i_rel', 'p_rel', 'gap_fix', 'q10fix', 'q10', 'gap_med', 'med', 'gap_share', 'gap_share25', 'p_share50', 'p_share25', 'p_share_rel', 'p_anom', 'i_anom', 'mgap', 'yr', 'logn', 'logpn', 'logeff', 'p_logeff', 'i_effq10', 'i_effmed', 'p_effq10', 'p_effmed']
def load(tag, share):
    P = pd.read_parquet(f'pairs_{tag}.parquet', columns=BASE)
    if share is not None:
        S = pd.read_parquet(f'insect_share_{share}.parquet')[['sp', 'cy', 'cx', 'py', 'i_share50', 'i_share25']]; P = P.merge(S, on=['sp', 'cy', 'cx', 'py'], how='left')
        P['gap_is'] = circ(P.i_share50 - P.p_on); P['gap_bs'] = circ(P.i_share50 - P.p_share50); P['i_share_rel'] = circ(P.i_share50 - P.mon); P['gap_is25'] = circ(P.i_share25 - P.p_on); P['gap_bs25'] = circ(P.i_share25 - P.p_share25)
    P['i_fix_rel'] = P.q10fix; P['i_med_rel'] = P.med; P['p_share25_rel'] = circ(P.p_share25 - P.p_mon); return P
def fit(z, y, xs, term='p_anom'):
    z = z.dropna(subset=[y] + xs)
    if z.species.nunique() < 15 or len(z) < 200: return None
    o = fe2(z, y, xs, z.pair, [blockyear(z), z.species])[term]; return dict(est=o[0], se=o[1][0][2], lo=o[1][0][0], hi=o[1][0][1], lo_sp=o[1][1][0], hi_sp=o[1][1][1], insects=z.species.nunique(), plants=z.plant.nunique(), units=len(z))
def spec(group, sample, z, name, ygap, yi, yp, xs, data='observations'):
    need = [c for c in (ygap, yi, yp) if c]; z = z.dropna(subset=need + xs); g = fit(z, ygap, xs)
    if g is None: return
    r = dict(group=group, sample=sample, spec=name, data=data, **{k: g[k] for k in ('est', 'lo', 'hi', 'lo_sp', 'hi_sp', 'insects', 'plants', 'units')}); r['lo90'] = g['est'] - 1.645 * g['se']; r['hi90'] = g['est'] + 1.645 * g['se']; r['within_margin'] = (r['lo90'] > -M) & (r['hi90'] < M)
    for lab, y in (('insect', yi), ('plant', yp)):
        if y: f = fit(z, y, xs); r.update({lab: f['est'], lab + '_lo': f['lo'], lab + '_hi': f['hi']})
    rows.append(r); print(f"{group:28s} {sample:12s} {name:44s} {r['est']:6.2f} ({r['lo']:.2f}, {r['hi']:.2f}) 90% ({r['lo90']:.2f}, {r['hi90']:.2f}) sp ({r['lo_sp']:.2f}, {r['hi_sp']:.2f}) {'IN ' if r['within_margin'] else 'out'} ins {r.get('insect', np.nan):6.2f} pl {r.get('plant', np.nan):6.2f}  {r['insects']}/{r['plants']}/{r['units']}", flush=True)
def run(group, z0, share=True, data='observations'):
    for sample, z in [('all pairs', z0), ('within 30 d', z0[z0.mgap.abs() <= 30])]:
        X0 = ['p_anom', 'yr', 'logn', 'logpn', 'logeff', 'p_logeff']; nI = ['p_anom', 'yr', 'logpn', 'logeff', 'p_logeff']; nP = ['p_anom', 'yr', 'logn', 'logeff', 'p_logeff']; nB = ['p_anom', 'yr', 'logeff', 'p_logeff']
        pre = '' if data == 'observations' else 'specimens only: '
        spec(group, sample, z, pre + 'base', 'gap', 'i_rel', 'p_rel', X0, data)
        if data != 'observations':
            spec(group, sample, z, pre + 'effort onsets of both sides', 'gap', 'i_rel', 'p_rel', X0 + ['i_effq10', 'i_effmed', 'p_effq10', 'p_effmed'], data); continue
        spec(group, sample, z, 'no covariates', 'gap', 'i_rel', 'p_rel', ['p_anom'])
        spec(group, sample, z, 'insect: 10 records per unit', 'gap_fix', 'i_fix_rel', 'p_rel', nI)
        spec(group, sample, z, 'insect: median day', 'gap_med', 'i_med_rel', 'p_rel', X0)
        spec(group, sample, z, 'plant: share-based onset (0.5)', 'gap_share', 'i_rel', 'p_share_rel', nP)
        spec(group, sample, z, 'plant: share-based onset (0.25)', 'gap_share25', 'i_rel', 'p_share25_rel', nP)
        if share:
            spec(group, sample, z, 'insect: share-based onset (0.5)', 'gap_is', 'i_share_rel', 'p_rel', nI)
            spec(group, sample, z, 'both sides: share-based onset (0.5)', 'gap_bs', 'i_share_rel', 'p_share_rel', nB)
            spec(group, sample, z, 'both sides: share-based onset (0.25)', 'gap_bs25', None, None, nB)
        spec(group, sample, z, 'effort onset of the insect side', 'gap', 'i_rel', 'p_rel', X0 + ['i_effq10', 'i_effmed'])
        spec(group, sample, z, 'effort onset of the plant side', 'gap', 'i_rel', 'p_rel', X0 + ['p_effq10', 'p_effmed'])
        spec(group, sample, z, 'effort onsets of both sides', 'gap', 'i_rel', 'p_rel', X0 + ['i_effq10', 'i_effmed', 'p_effq10', 'p_effmed'])
        if share: spec(group, sample, z, 'both sides share-based + effort onsets of both sides', 'gap_bs', 'i_share_rel', 'p_share_rel', nB + ['i_effq10', 'i_effmed', 'p_effq10', 'p_effmed'])
        zs = z[(z.conc >= 0.5) & (z.p_conc >= 0.5)]; spec(group, sample, zs, 'both partners seasonal', 'gap', 'i_rel', 'p_rel', X0)
        # temperature of the insect's own season
        zz = z.dropna(subset=['gap', 'i_anom']); f = fit(zz, 'gap', ['i_anom', 'yr', 'logn', 'logpn', 'logeff', 'p_logeff'], 'i_anom')
        if f:
            r = dict(group=group, sample=sample, spec='temperature of the insect season', data=data, **{k: f[k] for k in ('est', 'lo', 'hi', 'lo_sp', 'hi_sp', 'insects', 'plants', 'units')}); r['lo90'] = f['est'] - 1.645 * f['se']; r['hi90'] = f['est'] + 1.645 * f['se']; r['within_margin'] = (r['lo90'] > -M) & (r['hi90'] < M); rows.append(r)
            C = ['yr', 'logn', 'logpn', 'logeff', 'p_logeff']; a = fit(zz, 'i_rel', ['i_anom'] + C, 'i_anom'); b = fit(zz, 'p_rel', ['p_anom'] + C, 'p_anom'); d = a['est'] - b['est']; se = np.hypot(a['se'], b['se']); a2 = fe2(zz, 'i_rel', ['i_anom'] + C, zz.pair, [zz.species])['i_anom'][1][0][2]; b2 = fe2(zz, 'p_rel', ['p_anom'] + C, zz.pair, [zz.species])['p_anom'][1][0][2]; s2 = np.hypot(a2, b2)
            r = dict(group=group, sample=sample, spec='each partner on its own season (difference)', data=data, est=d, lo=d - 1.96 * se, hi=d + 1.96 * se, lo_sp=d - 1.96 * s2, hi_sp=d + 1.96 * s2, lo90=d - 1.645 * se, hi90=d + 1.645 * se, insects=a['insects'], plants=a['plants'], units=a['units'], insect=a['est'], insect_lo=a['lo'], insect_hi=a['hi'], plant=b['est'], plant_lo=b['lo'], plant_hi=b['hi']); r['within_margin'] = (r['lo90'] > -M) & (r['hi90'] < M); rows.append(r)
            print(f"{group:28s} {sample:12s} own season difference {d:6.2f} ({r['lo']:.2f}, {r['hi']:.2f}); insect-season T {rows[-2]['est']:.2f} ({rows[-2]['lo']:.2f}, {rows[-2]['hi']:.2f})", flush=True)
        pd.DataFrame(rows).to_csv('spec_results.partial.tsv', sep='\t', index=False)
P = load('lep', 'lep')
for e, lab in [('host plant', 'Lepidoptera, larval hosts'), ('flower visit', 'Lepidoptera, flowers')]: run(lab, P[P.edge == e])
del P; P = load('bee_obs', 'bee'); run('Bees, flowers', P[P.family != 'Syrphidae']); run('Hoverflies, flowers', P[P.family == 'Syrphidae']); del P
P = load('bee_spec', None); run('Bees, flowers', P[P.family != 'Syrphidae'], False, 'specimens'); run('Hoverflies, flowers', P[P.family == 'Syrphidae'], False, 'specimens')
pd.DataFrame(rows).to_csv('spec_results.tsv', sep='\t', index=False)
