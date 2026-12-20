"""Key estimates with both kinds of interval (errors clustered by species, as in the paper; and by 6-degree block x season year). -> results/key_table.tsv"""
import pandas as pd, glob, os
rows = []
for f in sorted(glob.glob('results_by/*.tsv')):
    b = os.path.basename(f)
    if b in ('cells.tsv', 'byday.tsv', 'lagprofile.tsv', 'linear_bins.tsv'): continue
    a = pd.read_csv(f, sep='\t'); s = pd.read_csv('results/' + b, sep='\t')
    if 'test' not in a: continue
    a = a[~a.test.str.contains('placebo')]; s = s[~s.test.str.contains('placebo')]
    m = a.merge(s[['test', 'term', 'lo', 'hi']], on=['test', 'term'], suffixes=('_block_year', '_species'), how='left'); m.insert(0, 'table', b[:-4]); rows.append(m)
k = pd.concat(rows)[['table', 'test', 'term', 'est', 'lo_species', 'hi_species', 'lo_block_year', 'hi_block_year', 'species', 'units']]; k.to_csv('results/key_table.tsv', sep='\t', index=False); print(len(k))
