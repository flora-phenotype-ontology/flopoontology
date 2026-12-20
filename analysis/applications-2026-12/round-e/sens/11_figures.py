"""Figure panels. figs/sens_mechanism.(pdf|png): a linearity, b winter against preseason warming, c onset, peak, end, length.
figs/sens_variation.(pdf|png): a map of the sensitivity per 2-degree cell, b sensitivity against the flowering date."""
import numpy as np, pandas as pd, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.size': 7, 'font.family': 'sans-serif', 'font.sans-serif': ['DejaVu Sans', 'Arial'], 'axes.linewidth': .5, 'xtick.major.width': .5, 'ytick.major.width': .5, 'axes.spines.top': False, 'axes.spines.right': False, 'pdf.fonttype': 42})
B, O, G, V, K = '#0072B2', '#E69F00', '#009E73', '#D55E00', '#444444'; mm = 1 / 25.4; RB = 'results_by/'
def lab(ax, s): ax.text(-0.16, 1.04, s, transform=ax.transAxes, fontsize=8, fontweight='bold', va='bottom')
# ---------- figure 1
fig, ax = plt.subplots(1, 3, figsize=(183 * mm, 66 * mm), gridspec_kw=dict(wspace=.42, left=.07, right=.99, bottom=.27, top=.92))
b = pd.read_csv('results/linear_bins.tsv', sep='\t'); L = pd.read_csv(RB + 'linear.tsv', sep='\t')
for nm, c, mk in [('N 30-65', B, 'o'), ('N 23-30', O, 's'), ('S 23-60', V, '^')]:
    x = b[b.region == nm]; s = L[(L.test == nm + ' | linear slope')].est.iloc[0]; n = int(L[(L.test == nm + ' | linear slope')].species.iloc[0])
    ax[0].errorbar(x.d, x.onset, yerr=1.96 * x.se, fmt=mk, ms=2.5, color=c, lw=.6, label=f"{nm.replace('N ', '').replace('S ', '')}° {nm[0]} ({n:,} species)"); xx = np.array([x.d.min(), x.d.max()]); ax[0].plot(xx, s * xx, color=c, lw=.7)
ax[0].axhline(0, color='#bbbbbb', lw=.4, zorder=0); ax[0].axvline(0, color='#bbbbbb', lw=.4, zorder=0); ax[0].set_xlabel('Preseason temperature relative to the\nmean of the species in the cell (°C)'); ax[0].set_ylabel('Onset relative to the mean (days)'); ax[0].legend(frameon=False, fontsize=5.5, loc='upper right', handletextpad=.2, borderaxespad=0); lab(ax[0], 'a')
W = pd.read_csv(RB + 'winter.tsv', sep='\t'); bins = [(-40, -10), (-10, -5), (-5, 0), (0, 5), (5, 10), (10, 15)]; xl = ['< -10', '-10 to -5', '-5 to 0', '0 to 5', '5 to 10', '10 to 15']
for term, c, mk, lb, off in [('anomT', B, 'o', 'three months before onset', -.1), ('aTwin', V, 's', 'cold season before that', .1)]:
    r = [W[(W.test == f'N | cold-season mean {lo} to {hi} C') & (W.term == term)].iloc[0] for lo, hi in bins]; e = np.array([q.est for q in r])
    ax[1].errorbar(np.arange(6) + off, e, yerr=[e - np.array([q.lo for q in r]), np.array([q.hi for q in r]) - e], fmt=mk + '-', ms=3, color=c, lw=.7, label=lb)
ax[1].axhline(0, color='#bbbbbb', lw=.4, zorder=0); ax[1].set_xticks(range(6)); ax[1].set_xticklabels(xl, rotation=30, ha='right'); ax[1].set_xlabel('Cold-season mean temperature (°C)'); ax[1].set_ylabel('Change of flowering onset (days per °C)')
ax[1].legend(frameon=False, fontsize=5.5, loc='lower left', title='Warming of the', title_fontsize=5.5, borderaxespad=0); ax[1].text(.98, .97, 'delay', transform=ax[1].transAxes, ha='right', va='top', color='#888888', fontsize=6); ax[1].set_ylim(-6.6, .8); lab(ax[1], 'b')
S = pd.read_csv(RB + 'season.tsv', sep='\t'); ph = [('onset (10th percentile)', 'Onset'), ('peak (median)', 'Peak'), ('end (90th percentile)', 'End'), ('length (90th minus 10th percentile)', 'Length')]
for nm, c, off, lb in [('N 30-65', B, -.12, '30-65° N'), ('S 23-60', V, .12, '23-60° S')]:
    r = [S[S.test == f'{nm} | {p} | temperature before onset'].iloc[0] for p, _ in ph]; e = np.array([q.est for q in r]); ax[2].errorbar(np.arange(4) + off, e, yerr=[e - np.array([q.lo for q in r]), np.array([q.hi for q in r]) - e], fmt='o', ms=3, color=c, lw=.7, label=lb)
ax[2].axhline(0, color='#bbbbbb', lw=.4, zorder=0); ax[2].set_xticks(range(4)); ax[2].set_xticklabels([p for _, p in ph]); ax[2].set_ylabel('Change per °C of warming (days)'); ax[2].set_xlabel('Part of the flowering season'); ax[2].legend(frameon=False, fontsize=5.5, loc='upper left', borderaxespad=0); lab(ax[2], 'c')
fig.savefig('figs/sens_mechanism.pdf'); fig.savefig('figs/sens_mechanism.png', dpi=400); plt.close(fig)
# ---------- figure 2
fig = plt.figure(figsize=(183 * mm, 66 * mm)); a0 = fig.add_axes([.05, .14, .6, .8]); a1 = fig.add_axes([.735, .2, .255, .72])
land = ~np.isnan(np.load('data/cru2_tmp.npy')[0]); a0.pcolormesh(np.arange(-180, 181, 2), np.arange(-90, 91, 2), np.where(land, 1, np.nan), cmap='Greys', vmin=0, vmax=6, rasterized=True)
C = pd.read_csv('results/cells.tsv', sep='\t'); C = C[(C['size'] == 2) & (C.control == 'main') & (C.se < 2)]; M = np.full((90, 180), np.nan); M[((C.lat - 1) / 2 + 45).astype(int), ((C.lon - 1) / 2 + 90).astype(int)] = C.est
pc = a0.pcolormesh(np.arange(-180, 181, 2), np.arange(-90, 91, 2), M, cmap='PuOr_r', vmin=-8, vmax=8, rasterized=True); a0.set_xlim(-170, 180); a0.set_ylim(-50, 72); a0.set_aspect(1.25)
a0.set_xlabel('Longitude (°)'); a0.set_ylabel('Latitude (°)'); cax = a0.inset_axes([.03, .22, .2, .035]); cb = fig.colorbar(pc, cax=cax, orientation='horizontal'); cb.set_label('Change of onset\n(days per °C)', fontsize=5.5); cb.ax.tick_params(labelsize=5.5, length=2); cb.set_ticks([-8, -4, 0, 4, 8]); cb.outline.set_linewidth(.4); a0.text(-0.07, 1.03, 'a', transform=a0.transAxes, fontsize=8, fontweight='bold')
D = pd.read_csv(RB + 'byday.tsv', sep='\t'); D = D[D.region == 'N 30-65']
for cls, ctl, c, mk, lb in [('centre of the flowering season', 'main', B, 'o', 'by centre of the flowering season'), ('mean onset day from the other half of the years (two halves combined)', 'main', O, 's', 'by mean onset in the other years')]:
    x = D[(D.classification == cls) & (D.control == ctl) & (D.species >= 100)].sort_values('mid'); a1.errorbar(x.mid, x.est, yerr=[x.est - x.lo, x.hi - x.est], fmt=mk + '-', ms=3, color=c, lw=.7, label=lb)
a1.axhline(0, color='#bbbbbb', lw=.4, zorder=0); a1.set_xlabel('Flowering date (day of year)'); a1.set_ylabel('Change of onset (days per °C)'); a1.legend(frameon=False, fontsize=5.5, loc='lower left', borderaxespad=0); a1.set_ylim(-5.6, .3); a1.text(-0.2, 1.04, 'b', transform=a1.transAxes, fontsize=8, fontweight='bold')
fig.savefig('figs/sens_variation.pdf', dpi=400); fig.savefig('figs/sens_variation.png', dpi=400); plt.close(fig); print('ok')
