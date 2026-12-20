"""Figure of agent shrink: (a) the gate, (b) decade profile by instrument, (c) responses to temperature and rain, space against time."""
import numpy as np, pandas as pd, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.size': 7, 'font.family': 'sans-serif', 'font.sans-serif': ['DejaVu Sans', 'Arial'], 'axes.linewidth': 0.5, 'xtick.major.width': 0.5, 'ytick.major.width': 0.5, 'pdf.fonttype': 42})
BL, OR, GR = '#0072B2', '#D55E00', '#666666'; pc = lambda b: (10 ** np.asarray(b, float) - 1) * 100
z = np.load('data/pred.npz', allow_pickle=True); cols = [str(c) for c in z['cols']]; PR = pd.DataFrame(z['P'], columns=cols); PR['gbifID'] = z['ids']
L = pd.read_csv('data/lm3_sheets.tsv', sep='\t').merge(PR, on='gbifID'); L = L[(L.cf_source == 'measured_from_ruler') & (L.n_len >= 3)]; L = L[L.groupby('taxon').med_len.transform('size') >= 3]
fig, ax = plt.subplots(1, 3, figsize=(183 / 25.4, 62 / 25.4), gridspec_kw={'width_ratios': [1, 1.1, 1.0]}, constrained_layout=True)
a = ax[0]; x = L.med_len - L.groupby('taxon').med_len.transform('mean'); y = L.B_ridge_len - L.groupby('taxon').B_ridge_len.transform('mean'); y2 = L.A_mlp_leaf_length - L.groupby('taxon').A_mlp_leaf_length.transform('mean')
a.hexbin(x, y, gridsize=45, extent=(-0.5, 0.5, -0.5, 0.5), cmap='Blues', mincnt=1, bins='log', linewidths=0); a.plot([-0.5, 0.5], [-0.5, 0.5], color=GR, lw=0.5, ls='--')
a.set_xlim(-0.5, 0.5); a.set_ylim(-0.5, 0.5); a.set_xticks([-0.4, 0, 0.4]); a.set_xlabel('Measured length, sheet $-$ species mean (log$_{10}$)'); a.set_ylabel('Predicted, sheet $-$ species mean (log$_{10}$)')
a.text(0.04, 0.96, f'ruler head r = {np.corrcoef(x, y)[0, 1]:.2f}\nflora head r = {np.corrcoef(x, y2)[0, 1]:.2f}\n{len(L):,} sheets\n{L.taxon.nunique():,} species', transform=a.transAxes, va='top')
a.set_title('a  Size within species', loc='left', fontsize=7, fontweight='bold')
P = pd.read_csv('posthoc.tsv', sep='\t'); a = ax[1]; decs = [1900, 1910, 1920, 1930, 1940, 1960, 1970, 1980, 1990, 2000, 2010]
for nm, col, lab, off in (('B len', BL, 'ruler head', -1.2), ('A len', OR, 'flora head', 1.2)):
    r = P[P.test == 'P1 decade profile, all dated sheets, species x country: ' + nm].iloc[0]
    xs = [d + 5 + off for d in decs] + [1955 + off]; e = [r[f'd{d}'] for d in decs] + [0]; lo = [r[f'd{d}_lo'] for d in decs] + [0]; hi = [r[f'd{d}_hi'] for d in decs] + [0]
    o = np.argsort(xs); xs, e, lo, hi = np.array(xs)[o], pc(np.array(e)[o]), pc(np.array(lo)[o]), pc(np.array(hi)[o])
    a.errorbar(xs, e, yerr=[e - lo, hi - e], color=col, marker='o', ms=2.5, lw=0.8, elinewidth=0.6, label=lab)
a.axhline(0, color=GR, lw=0.5); a.set_xlabel('Decade of collection'); a.set_ylabel('Leaf length against the 1950s (%)'); a.legend(frameon=False, loc='upper left')
a.set_title('b  Trend by instrument', loc='left', fontsize=7, fontweight='bold')
a = ax[2]; rows = []
for I, col in (('B', BL), ('A', OR)):
    R = pd.read_csv(f'results_{I}.tsv', sep='\t'); R = R[R.outcome == 'len']
    h2 = R[R.test == 'H2 PRIMARY 6 months, unit + herbarium FE'].iloc[0]; pl = R[R.test == 'H2 placebo: same months one year AFTER collection'].iloc[0]; h3 = R[R.test.str.startswith('H3 PRIMARY')].iloc[0]
    k = np.log10(2) / np.log10(np.e)                      # rain coefficient is per unit of natural log; per doubling = x ln 2
    rows += [(0, col, h2.aT6, h2.aT6_lo, h2.aT6_hi, 1), (1, col, pl.aT6_lead, pl.aT6_lead_lo, pl.aT6_lead_hi, 1), (2, col, h2.aP6, h2.aP6_lo, h2.aP6_hi, np.log(2)), (3, col, pl.aP6_lead, pl.aP6_lead_lo, pl.aP6_lead_hi, np.log(2)),
             (4, col, h3.mat, h3.mat_lo, h3.mat_hi, 1), (5, col, h3.aT12, h3.aT12_lo, h3.aT12_hi, 1)]
labs = ['Warmer 6 months before\ncollection (per °C)', 'the same months one\nyear later (placebo)', 'Wetter 6 months before\n(per doubling of rain)', 'the same months one\nyear later (placebo)', 'Warmer site, same\nspecies (per °C)', 'Warmer year, same\nspecies (per °C)']
for i, col, b, lo, hi, f in rows:
    yy = -i + (0.14 if col == BL else -0.14); e, l, h = pc(b * f), pc(lo * f), pc(hi * f); a.errorbar([e], [yy], xerr=[[e - l], [h - e]], color=col, marker='o', ms=2.5, elinewidth=0.8, lw=0)
a.axvline(0, color=GR, lw=0.5); a.set_yticks([-i for i in range(6)]); a.set_yticklabels(labs); a.set_xlabel('Change of leaf length (%)')
for yy in (-1.5, -3.5): a.axhline(yy, color=GR, lw=0.3, ls=':')
a.set_title('c  Weather, space and time', loc='left', fontsize=7, fontweight='bold')
for a in ax: a.spines[['top', 'right']].set_visible(False)
fig.savefig('fig_shrink.pdf'); fig.savefig('fig_shrink.png', dpi=300)
