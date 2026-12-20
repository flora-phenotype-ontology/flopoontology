"""Permutation P values: share of label permutations (species within family) with |estimate| >= |observed| (primary model)."""
import glob, pandas as pd
m = pd.read_csv('results/main.tsv', sep='\t'); out = []
for f in sorted(glob.glob('results/perm_H*.tsv')):
    p = pd.read_csv(f, sep='\t')
    for (t, term), d in p.groupby(['test', 'term']):
        if term == 'T_unass': continue
        o = m[(m.test == t) & (m.term == term) & m.model.str.startswith(d.model.iloc[0][:3]) & (m.outcome == 'q10')].est.iloc[0]
        out.append(dict(test=t, term=term, observed=o, draws=len(d), perm_mean=d.est.mean(), perm_sd=d.est.std(), p_two_sided=((d.est.abs() >= abs(o)).sum() + 1) / (len(d) + 1)))
o = pd.DataFrame(out); o.to_csv('results/perm_summary.tsv', sep='\t', index=False); pd.set_option('display.width', 250, 'display.max_colwidth', 95); print(o.round(3).to_string(index=False))
