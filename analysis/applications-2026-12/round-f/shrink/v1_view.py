"""Compact view of results_<I>.tsv: slopes as percent change (per decade, per C) with 95% interval."""
import sys, pandas as pd, numpy as np
R = pd.read_csv(f'results_{sys.argv[1]}.tsv', sep='\t'); pc = lambda b: (10 ** b - 1) * 100
KEYS = ['yr', 'aT6', 'aT3', 'aT12', 'aT6_lead', 'aT6_lag', 'aP6', 'mat', 'diff', 'aT6_dry', 'aT6_cold', 'aT_x_within', 'aT_x_family', 'yr_x_within', 'yr_x_family']
for _, r in R.iterrows():
    s = f"{r.test[:78]:78s} {r.outcome:4s} n={int(r.sheets):6d} sp={int(r.species):5d} | "
    for k in KEYS:
        if k in R.columns and pd.notna(r.get(k)):
            if k == 'yr' and not r.test.startswith('H1') and 'year x' not in r.test: continue
            s += f"{k} {pc(r[k]):+.2f}% ({pc(r[k + '_lo']):+.2f},{pc(r[k + '_hi']):+.2f})  "
    print(s)
