#!/usr/bin/env python
"""Post hoc: red flowers in North America against Europe alone and against temperate Asia alone, within shared genera
(species confined to one side), photograph layer (one model on both sides) and flora values. Output out/colour_pairs_posthoc.tsv"""
import numpy as np, pandas as pd
from lib import strat
rng = np.random.default_rng(8)
M = pd.read_parquet('data/species2.parquet'); A = pd.read_parquet('data/areas.parquet')
for c in ('red', 'white', 'yellow'): M['ph_' + c] = (M.ph_colour == c).astype(float).where(M.ph_colour.notna())
M['ph_redor'] = M.ph_colour.isin(['red', 'orange']).astype(float).where(M.ph_colour.notna()); M['ph_redpink'] = M.ph_colour.isin(['red', 'orange', 'pink']).astype(float).where(M.ph_colour.notna())
M['fl_redor'] = ((M.fl_red + M.fl_orange) > 0).astype(float).where(M.fl_colour.notna())
cs = A.groupby('taxon').continent.agg(lambda s: '|'.join(sorted(set(s)))); M['conts'] = cs.reindex(M.index)
rows = []
for other in ('EUROPE', 'ASIA-TEMPERATE'):
    for lo in (0, 30):
        D = M[M.conts.isin(['NORTHERN AMERICA', other]) & (M.abslat >= lo)].copy(); D['isl'] = (D.conts == 'NORTHERN AMERICA').astype(int)
        for y in ('ph_red', 'ph_redor', 'ph_redpink', 'ph_p_red', 'ph_tubular', 'fl_red', 'fl_redor', 'ph_white', 'ph_yellow'):
            for level in ('genus', 'family'):
                r = strat(D, y, level, 0 if y == 'ph_p_red' else 1, rng, nboot=1000, nperm=500)
                if r: r.update(contrast=f'North America (1) against {other} (0)', min_latitude=lo, trait=y, within=level); rows.append(r)
R = pd.DataFrame(rows); R.to_csv('out/colour_pairs_posthoc.tsv', sep='\t', index=False, float_format='%.4f')
print(R[['contrast', 'min_latitude', 'trait', 'within', 'strata', 'n_1', 'n_0', 'mean_1', 'mean_0', 'OR', 'OR_lo', 'OR_hi', 'diff', 'p_perm']].round(3).to_string(index=False))
