"""Figure: response of plant and insect timing to temperature and rainfall. Values from climq/d_results.tsv, foodchain/fruit_results.tsv, foodchain/s2_results.tsv."""
import sys, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
PL, AN, INK, GRID = '#1f6fb2', '#c8641a', '#222222', '#d9d9d9'
plt.rcParams.update({'font.size': 8, 'font.family': 'DejaVu Sans', 'axes.spines.top': False, 'axes.spines.right': False, 'axes.edgecolor': '#888888', 'axes.linewidth': 0.6, 'xtick.color': '#555555', 'ytick.color': INK, 'pdf.fonttype': 42})
fig, ax = plt.subplots(1, 3, figsize=(7.6, 3.4), gridspec_kw={'width_ratios': [1.15, 1, 1.1], 'wspace': 1.35})
def rows(a, items, xlabel, zero=True):
    n = len(items)
    for i, (lab, v, lo, hi, c, note) in enumerate(items):
        y = n - 1 - i; a.plot([lo, hi], [y, y], color=c, lw=1.6, solid_capstyle='round'); a.plot([v], [y], 'o', color=c, ms=5, mec='white', mew=0.8)
        a.text(v, y + 0.2, f'{v:.1f}', ha='center', va='bottom', fontsize=6.5, color='#555555')
    a.set_yticks(range(n)); a.set_yticklabels([r[0] + (f'  ({r[5]})' if r[5] else '') for r in items][::-1]); a.set_ylim(-0.6, n - 0.3); a.set_xlabel(xlabel); a.tick_params(length=2)
    if zero: a.axvline(0, color='#888888', lw=0.6, zorder=0)
    a.grid(axis='x', color=GRID, lw=0.4); a.set_axisbelow(True)
rows(ax[0], [('Flowering, 30–65° N', 3.34, 3.25, 3.43, PL, '5,512 species'), ('Flowering, 23–30° N', 3.46, 2.91, 4.01, PL, '1,111'), ('Flowering, 23–60° S', 3.26, 2.61, 3.92, PL, '2,257'),
             ('Fruiting, 30–65° N', 1.68, 1.35, 2.01, PL, '2,414'), ('   fleshy fruit', 2.08, 1.33, 2.82, PL, '354'), ('   dry fruit', 1.49, 1.07, 1.90, PL, '1,422'),
             ('Butterflies and moths,\n30–65° N', 5.11, 4.97, 5.24, AN, '3,655')], 'Advance of onset (days per °C)')
ax[0].set_xlim(0, 5.6); ax[0].set_title('a', loc='left', fontweight='bold', x=-1.25)
rows(ax[1], [('30–65° N', 1.59, 1.38, 1.80, PL, ''), ('23–30° N', -3.01, -4.32, -1.69, PL, ''), ('23–60° S,\nunder 800 mm', -1.66, -2.73, -0.60, PL, ''), ('23–60° S,\n800 mm or more', 0.24, -0.90, 1.38, PL, '')], 'Shift of flowering onset\n(days per doubling of rainfall)')
ax[1].set_xlim(-4.8, 2.6); ax[1].set_title('b', loc='left', fontweight='bold', x=-0.85); ax[1].text(-4.7, -0.5, 'earlier', fontsize=6.5, color='#555555'); ax[1].text(2.5, -0.5, 'later', fontsize=6.5, color='#555555', ha='right')
rows(ax[2], [('Host plants: insect', 3.54, 3.07, 4.01, AN, ''), ('   plant', 3.76, 3.67, 3.84, PL, ''), ('   change of interval', 0.25, -0.19, 0.70, INK, ''),
             ('Flower visits: insect', 3.33, 3.00, 3.67, AN, ''), ('   plant', 3.47, 3.41, 3.53, PL, ''), ('   change of interval', 0.24, -0.10, 0.59, INK, ''),
             ('Migrant birds at flowers', 0.12, -0.13, 0.37, '#7a3e9d', ''), ('   plant', 3.23, 2.70, 3.76, PL, ''), ('   change of interval', 3.06, 2.30, 3.81, INK, '')], 'Days per °C')
ax[2].set_xlim(-0.6, 4.8); ax[2].set_title('c', loc='left', fontweight='bold', x=-1.05)
fig.savefig(sys.argv[1], bbox_inches='tight'); fig.savefig(sys.argv[1].replace('.pdf', '.png'), dpi=200, bbox_inches='tight')
