"""Synthesis table across consumer groups (synthesis.tsv), relation of interval change to consumer sensitivity across strata, and the figure (figs/insects_pace.pdf/png)."""
import numpy as np, pandas as pd, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
R = pd.concat([pd.read_csv(f'results_{t}.tsv', sep='\t') for t in ('lep', 'bee_obs')]); O = pd.concat([pd.read_csv(f'own_window_{t}.tsv', sep='\t') for t in ('lep', 'bee_obs')])
def get(subset, model, y): 
    r = R[(R.subset == subset) & (R.model == model) & (R.y == y)]; return r.iloc[0] if len(r) else None
f = lambda r: f'{r.est:.2f} ({r.lo:.2f}, {r.hi:.2f})' if r is not None else ''
rows = []
for lab, own, pair in [('Lepidoptera, larval host plants', 'Lepidoptera, N 30-65', 'Lepidoptera, host plant'), ('Lepidoptera, flowers visited', 'Lepidoptera, N 30-65', 'Lepidoptera, flower visit'), ('Bees, flowers visited', 'bees, N 30-65', 'bees, flower visit'), ('Hoverflies, flowers visited', 'hoverflies, N 30-65', 'hoverflies, flower visit')]:
    b = get(pair, 'base', 'gap'); o = O[(O.group == pair) & (O.subset == 'all pairs')].iloc[0]; o30 = O[(O.group == pair) & (O.subset == 'mean interval within 30 d')].iloc[0]; w = get(own, 'q10', 'q10')
    rows.append({'consumer group': lab, 'own sensitivity, all units (d/C)': f(w), 'species (own)': int(w.insects), 'consumer in pairs, plant-season temperature': f(get(pair, 'base', 'i_rel')), 'plant in pairs': f(get(pair, 'base', 'p_rel')), 'interval change': f(b),
                 'interval change, pairs within 30 d': f(get(pair, 'mean interval within 30 d', 'gap')), 'consumer, own-season temperature': f'{o.insect_own:.2f} ({o.insect_lo:.2f}, {o.insect_hi:.2f})', 'consumer minus plant, each on own season': f'{o["diff"]:.2f} ({o.diff_lo:.2f}, {o.diff_hi:.2f})',
                 'same, pairs within 30 d': f'{o30["diff"]:.2f} ({o30.diff_lo:.2f}, {o30.diff_hi:.2f})', 'consumer species': int(b.insects), 'plant species': int(b.plants), 'pair units': int(b.units), 'interval errors': '6-degree block x year'})
rows.append({'consumer group': 'Birds (seasonal), flowers visited [foodchain/report.md step 3]', 'own sensitivity, all units (d/C)': '-0.77 (-0.88, -0.66)', 'species (own)': 353, 'consumer in pairs, plant-season temperature': '-0.12 (-0.37, 0.13)', 'plant in pairs': '-3.23 (-3.76, -2.70)', 'interval change': '3.06 (2.30, 3.81)',
             'interval change, pairs within 30 d': '', 'consumer, own-season temperature': '', 'consumer minus plant, each on own season': '', 'same, pairs within 30 d': '', 'consumer species': 63, 'plant species': 239, 'pair units': 28897, 'interval errors': 'by species (not recomputed here)'})
S = pd.DataFrame(rows); S.to_csv('synthesis.tsv', sep='\t', index=False); print(S.T.to_string())
# across strata: interval change against consumer sensitivity (both in pairs, plant-season temperature)
b = R[(R.analysis == 'pair') & (R.model == 'base')].pivot_table(index=['data', 'subset'], columns='y', values=['est', 'lo', 'hi'], aggfunc='first'); b.columns = [f'{c[1]}_{c[0]}' for c in b.columns]; b = b.reset_index().dropna(subset=['gap_est', 'i_rel_est'])
b = b[~b.subset.str.contains('onset|two peaks')]; se = (b.gap_hi - b.gap_lo) / 3.92; sl = np.polyfit(b.i_rel_est, b.gap_est, 1, w=1 / se); print('strata', len(b), 'slope of interval change on consumer sensitivity', sl, 'plant sensitivity across strata: mean', b.p_rel_est.mean(), 'sd', b.p_rel_est.std(), 'corr plant~consumer', np.corrcoef(b.i_rel_est, b.p_rel_est)[0, 1])
b.to_csv('strata_points.tsv', sep='\t', index=False); open('strata_fit.txt', 'w').write(f'strata {len(b)}; weighted slope {sl[0]:.3f}, intercept {sl[1]:.3f}; plant sensitivity mean {b.p_rel_est.mean():.2f}, sd {b.p_rel_est.std():.2f}; correlation plant with consumer sensitivity {np.corrcoef(b.i_rel_est, b.p_rel_est)[0, 1]:.2f}\n')
# ---- figure
plt.rcParams.update({'font.size': 7, 'font.family': 'sans-serif', 'font.sans-serif': ['DejaVu Sans', 'Arial', 'Helvetica'], 'axes.linewidth': 0.5, 'xtick.major.width': 0.5, 'ytick.major.width': 0.5, 'pdf.fonttype': 42})
COL = {'Lepidoptera': '#0072B2', 'bees': '#E69F00', 'hoverflies': '#009E73', 'birds': '#D55E00', 'other': '#999999'}
fig, (a, c) = plt.subplots(1, 2, figsize=(183 / 25.4, 80 / 25.4), gridspec_kw={'width_ratios': [1, 1.25]})
main = {'Lepidoptera, host plant': ('Lepidoptera', 'Butterflies and moths,\nhost plants', 'o'), 'Lepidoptera, flower visit': ('Lepidoptera', 'Butterflies and moths,\nflowers', 's'), 'bees, flower visit': ('bees', 'Bees', 'o'), 'hoverflies, flower visit': ('hoverflies', 'Hoverflies', 'o')}
xx = np.linspace(-6.5, 0.5, 10); pm = np.mean([get(k, 'base', 'p_rel').est for k in main]); a.plot(xx, xx - pm, color='0.6', lw=0.6, ls='--', zorder=1); a.axhline(0, color='0.3', lw=0.5, zorder=1)
for _, r in b.iterrows():
    if r.subset in main: continue
    g_ = 'Lepidoptera' if r.data == 'lep' else ('hoverflies' if 'hoverfl' in r.subset else 'bees'); a.plot(r.i_rel_est, r.gap_est, '.', color=COL[g_], ms=3, alpha=0.45, mec='none', zorder=2)
for k, (g_, lab, mk) in main.items():
    r = b[b.subset == k].iloc[0]; a.errorbar(r.i_rel_est, r.gap_est, yerr=[[r.gap_est - r.gap_lo], [r.gap_hi - r.gap_est]], xerr=[[r.i_rel_est - r.i_rel_lo], [r.i_rel_hi - r.i_rel_est]], fmt=mk, color=COL[g_], ms=4.5, lw=0.8, mec='k', mew=0.4, zorder=4, label=lab.replace('\n', ' '))
a.errorbar(-0.12, 3.06, yerr=[[3.06 - 2.30], [3.81 - 3.06]], xerr=[[0.25], [0.25]], fmt='D', color=COL['birds'], ms=4.5, lw=0.8, mec='k', mew=0.4, zorder=4, label='Birds at flowers')
a.set_xlabel('Shift of consumer onset (days per °C)'); a.set_ylabel('Change of the interval between consumer onset\nand flowering onset (days per °C)'); a.legend(frameon=False, fontsize=6, loc='upper left', bbox_to_anchor=(0.0, 0.9), handletextpad=0.3); a.set_xlim(-6.6, 0.6); a.set_ylim(-3.2, 4.6)
a.text(-6.4, 4.1, 'consumer falls behind', fontsize=6, color='0.3'); a.text(-2.9, -2.95, 'consumer moves ahead', fontsize=6, color='0.3'); a.text(-0.02, 1.04, 'a', transform=a.transAxes, fontsize=8, fontweight='bold', va='bottom', ha='right')
# panel b: the interval change under each control
ctrl = [('base', 'gap', 'Main model'), ('insect equal numbers (10)', 'gap_fix', 'Equal numbers of insect records'), ('plant share onset (0.5)', 'gap_share', 'Share-based flowering onset'), ('insect median day', 'gap_med', 'Median day of the insect'), ('both partners seasonal', 'gap', 'Both partners seasonal'),
        ('mean interval within 30 d', 'gap', 'Pairs within 30 days'), ('OWN', '', 'Each partner on its own season'), ('shuffled years (5)', 'gap', 'Shuffled years')]
off = {'Lepidoptera, host plant': 0.3, 'Lepidoptera, flower visit': 0.1, 'bees, flower visit': -0.1, 'hoverflies, flower visit': -0.3}
for i, (m, y, lab) in enumerate(ctrl):
    for k, (g_, lb, mk) in main.items():
        if m == 'OWN': o = O[(O.group == k) & (O.subset == 'all pairs')].iloc[0]; e, lo, hi = o['diff'], o.diff_lo, o.diff_hi
        else:
            r = get(k, m, y)
            if r is None: continue
            e, lo, hi = r.est, r.lo, r.hi
        c.errorbar(e, -i + off[k], xerr=[[e - lo], [hi - e]], fmt=mk, color=COL[g_], ms=3.2, lw=0.7, mec='k', mew=0.3)
c.axvline(0, color='0.3', lw=0.5); c.axvspan(2.30, 3.81, color=COL['birds'], alpha=0.15, lw=0); c.text(3.05, 0.42, 'birds', color=COL['birds'], fontsize=6, ha='center')
c.set_yticks(-np.arange(len(ctrl))); c.set_yticklabels([x[2] for x in ctrl]); c.set_ylim(-len(ctrl) + 0.4, 0.7); c.set_xlabel('Change of the interval (days per °C)'); c.text(-0.02, 1.04, 'b', transform=c.transAxes, fontsize=8, fontweight='bold', va='bottom', ha='right')
for s in ('top', 'right'): a.spines[s].set_visible(False); c.spines[s].set_visible(False)
fig.tight_layout(); fig.savefig('figs/insects_pace.pdf'); fig.savefig('figs/insects_pace.png', dpi=300)
