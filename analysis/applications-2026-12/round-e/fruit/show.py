"""print a result table compactly: first regressor with both intervals. usage: python show.py r04_npn.tsv [grep]"""
import sys, pandas as pd
o = pd.read_csv(sys.argv[1], sep='\t'); pd.set_option('display.width', 250); pd.set_option('display.max_colwidth', 110); pd.set_option('display.max_rows', 500)
if len(sys.argv) > 2: o = o[o.test.str.contains(sys.argv[2])]
X = ['T_fl', 'T_fr', 'T_int', 'T', 'aT', 'fl', 'q10', 'dec']
def first(r):
    for c in X:
        if c in r and pd.notna(r.get(c)): return pd.Series({'x': c, 'b': r[c], 'lo': r[c + '_lo'], 'hi': r[c + '_hi'], 'sp_lo': r.get(c + '_splo'), 'sp_hi': r.get(c + '_sphi'), 'T_after': r.get('T_after'), 'Ta_lo': r.get('T_after_lo'), 'Ta_hi': r.get('T_after_hi'), 'both': r.get('both'), 'both_lo': r.get('both_lo'), 'both_hi': r.get('both_hi'), 'gap': r.get('mean_gap')})
print(pd.concat([o[['test', 'units', 'species']].assign(test=o.test.str.slice(0, 95)), o.apply(first, axis=1)], axis=1).round(2).to_string(index=False))
