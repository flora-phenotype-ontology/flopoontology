"""LaTeX tables and summary from spec_results.tsv and transect_pairs_results.tsv -> spec_table.tex, spec_effort_table.tex, spec_summary.tsv"""
import numpy as np, pandas as pd
from m_labels import LAB, ORDER
R = pd.read_csv('spec_results.tsv', sep='\t'); T = pd.read_csv('transect_pairs_results.tsv', sep='\t'); M = 1.0
t = T[T.y.str.startswith('gap') & T.edge.isin(['host plant', 'flower visit'])].copy(); t['group'] = t.edge.map({'host plant': 'Lepidoptera, larval hosts', 'flower visit': 'Lepidoptera, flowers'}); t['sample'] = t['sample']; t['spec'] = 'transect counts: ' + t.model.str.replace('transect onset, ', '').str.replace('transect onset', 'base').str.replace('transect ', ''); t.loc[t.model.str.startswith('opportunistic'), 'spec'] = 'observations on the transect pairs'
t['data'] = 'transects'; t['within_margin'] = (t.lo90 > -M) & (t.hi90 < M); A = pd.concat([R, t[['group', 'sample', 'spec', 'data', 'est', 'lo', 'hi', 'lo_sp', 'hi_sp', 'lo90', 'hi90', 'within_margin', 'insects', 'plants', 'units']]], ignore_index=True); A.to_csv('spec_all.tsv', sep='\t', index=False)
f = lambda x: (f'{x:.2f}' if x >= 0 else f'$-${-x:.2f}') if abs(round(x, 2)) > 0 else '0.00'; ci = lambda a, b: f'{f(a)} to {f(b)}'
G = ['Lepidoptera, larval hosts', 'Lepidoptera, flowers', 'Bees, flowers', 'Hoverflies, flowers']; S = ['all pairs', 'within 30 d']; L = []; summ = []
for g in G:
    for s in S:
        z = A[(A.group == g) & (A['sample'] == s)]; L.append(r'\addlinespace\multicolumn{8}{l}{' + g + ', ' + ('all pairs' if s == 'all pairs' else 'pairs within 30 days') + r'}\\')
        z = z.assign(lab=z.spec.map(LAB)); z = z.set_index('lab').loc[[o for o in ORDER if o in set(z.lab)]].reset_index()
        for r in z.itertuples(): L.append(f"\\quad {r.lab} & {f(r.est)} & {ci(r.lo, r.hi)} & {ci(r.lo_sp, r.hi_sp)} & {ci(r.lo90, r.hi90)} & {'yes' if r.within_margin else 'no'} & {int(r.insects):,} / {int(r.plants):,} & {int(r.units):,} \\\\")
    for s in S + ['both']:
        z = A[(A.group == g) & ((A['sample'] == s) | (s == 'both'))]
        for lab, q in [('all', z), ('observations', z[z.data == 'observations']), ('observations, same temperature', z[(z.data == 'observations') & ~z.spec.str.contains('season')])]:
            summ.append(dict(group=g, sample=s, set=lab, n=len(q), median=q.est.median(), min=q.est.min(), max=q.est.max(), within_margin=int(q.within_margin.sum()), above=int((q.lo90 >= M).sum()), below=int((q.hi90 <= -M).sum()), positive_sig=int((q.lo > 0).sum()), negative_sig=int((q.hi < 0).sum())))
open('spec_table.tex', 'w').write('\n'.join(L) + '\n'); pd.DataFrame(summ).to_csv('spec_summary.tsv', sep='\t', index=False); pd.set_option('display.width', 250); print(pd.DataFrame(summ).round(2).to_string(index=False))
E = []
for s in S:
    E.append(r'\addlinespace\multicolumn{5}{l}{' + ('All pairs' if s == 'all pairs' else 'Pairs within 30 days') + r'}\\')
    for sp, lab in [('base', 'No effort onset'), ('effort onset of the insect side', 'Insect side'), ('effort onset of the plant side', 'Plant side'), ('effort onsets of both sides', 'Both sides')]:
        for q, ql in [('insect', 'insect'), ('plant', 'plant'), ('est', 'interval')]:
            c = []
            for g in G:
                r = R[(R.group == g) & (R['sample'] == s) & (R.spec == sp)].iloc[0]; c.append(f"{f(r[q])} ({ci(r['lo'] if q == 'est' else r[q + '_lo'], r['hi'] if q == 'est' else r[q + '_hi'])})")
            E.append(f"\\quad {lab}, {ql} & " + ' & '.join(c) + r' \\')
open('spec_effort_table.tex', 'w').write('\n'.join(E) + '\n')
