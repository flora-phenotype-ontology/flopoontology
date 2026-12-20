"""Check: mean balanced accuracy over traits per reference set, against the published benchmark scores."""
import pandas as pd, numpy as np, json
from lib import *
c = load_cat(['taxon', 'trait', 'set', 'ref', 'photo_top', 'photo_hit', 'd3_top', 'd3_hit', 'sheet_top', 'sheet_hit', 'gate_top', 'gate_hit'])
sp = species()[['taxon', 'training_species']]
c = c.merge(sp, on='taxon', how='left')
rows = []
for s in ['flora'] + SETS:
    for m in ['photo', 'd3', 'sheet', 'gate']:
        for sub, mask in [('all', c.set == s), ('training species', (c.set == s) & (c.training_species == 1)),
                          ('both media', (c.set == s) & c.photo_top.notna() & c.sheet_top.notna())]:
            S = Scorer(c[mask], m); b = S.ba(min_class=1, min_trait=1)
            rows.append(dict(set=s, model=m, subset=sub, traits=len(b), pairs=len(S.d), species=len(S.spu), mean_ba=np.mean(list(b.values())) if b else np.nan))
r = pd.DataFrame(rows); r.to_csv('results/sanity.tsv', sep='\t', index=False, float_format='%.4f'); print(r.to_string())
