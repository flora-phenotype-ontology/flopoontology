"""Each partner against the temperature of its own season (3 months before its own mean onset), within pairs: insect sensitivity, plant sensitivity, and
their difference = expected change of the interval under one degree of warming in both seasons (errors: 6-degree block x year; the difference is taken from a
stacked fit on the interval with both temperatures: coefficient of insect temperature + coefficient of plant temperature is NOT used; instead gap is regressed
on both temperatures jointly and reported). Usage: j_own.py TAG -> own_window_TAG.tsv"""
import sys, numpy as np, pandas as pd
from lib import fe2, blockyear
tag = sys.argv[1]; P = pd.read_parquet(f'pairs_{tag}.parquet', columns=['species', 'family', 'plant', 'edge', 'pair', 'cy', 'cx', 'py', 'gap', 'i_rel', 'p_rel', 'p_anom', 'i_anom', 'mgap', 'yr', 'logn', 'logpn', 'logeff', 'p_logeff']); rows = []
groups = [('Lepidoptera, ' + e, P[P.edge == e]) for e in P.edge.unique()] if tag == 'lep' else [('bees, flower visit', P[P.family != 'Syrphidae']), ('hoverflies, flower visit', P[P.family == 'Syrphidae'])]
C = ['yr', 'logn', 'logpn', 'logeff', 'p_logeff']
if tag != 'lep':
    B = P[P.family != 'Syrphidae']; gen = B.species.str.split().str[0]
    groups += [(f + ', flower visit', B[B.family == f]) for f in ['Andrenidae', 'Apidae', 'Halictidae', 'Megachilidae', 'Colletidae']] + [(g_ + ', flower visit', B[gen == g_]) for g_ in ['Andrena', 'Osmia', 'Bombus', 'Lasioglossum']] + [('Andrena + Osmia, flower visit', B[gen.isin(['Andrena', 'Osmia'])]), ('bees without Apis mellifera, flower visit', B[B.species != 'Apis mellifera']), ('solitary bees (no Apis, Bombus), flower visit', B[~gen.isin(['Apis', 'Bombus'])])]
for label, z in groups:
    for nm, sub in [('all pairs', z.mgap.abs() >= 0), ('mean interval within 30 d', z.mgap.abs() <= 30), ('insect earlier by > 30 d', z.mgap < -30), ('insect later by > 30 d', z.mgap > 30)]:
        q = z[sub]
        if q.species.nunique() < 15: continue
        by = blockyear(q); mi = fe2(q, 'i_rel', ['i_anom'] + C, q.pair, [by])['i_anom']; mp = fe2(q, 'p_rel', ['p_anom'] + C, q.pair, [by])['p_anom']; mj = fe2(q, 'gap', ['p_anom', 'i_anom'] + C, q.pair, [by]); bi, bp = mi[0], mp[0]; si, sp_ = mi[1][0][2], mp[1][0][2]; d = bi - bp; sd = np.hypot(si, sp_)
        r = dict(data=tag, group=label, subset=nm, insects=q.species.nunique(), plants=q.plant.nunique(), units=len(q), insect_own=bi, insect_lo=bi - 1.96 * si, insect_hi=bi + 1.96 * si, plant_own=bp, plant_lo=bp - 1.96 * sp_, plant_hi=bp + 1.96 * sp_, diff=d, diff_lo=d - 1.96 * sd, diff_hi=d + 1.96 * sd,
                 joint_plant_T=mj['p_anom'][0], joint_plant_T_lo=mj['p_anom'][1][0][0], joint_plant_T_hi=mj['p_anom'][1][0][1], joint_insect_T=mj['i_anom'][0], joint_insect_T_lo=mj['i_anom'][1][0][0], joint_insect_T_hi=mj['i_anom'][1][0][1], corr_T=np.corrcoef(q.i_anom, q.p_anom)[0, 1])
        rows.append(r); print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()}, flush=True)
pd.DataFrame(rows).to_csv(f'own_window_{tag}.tsv', sep='\t', index=False)
