"""Figure: (a) timing response of flowering to temperature by latitude band (share-based estimator, H5);
(b) month of peak flowering relative to the rain peak, woody against herbaceous species (H6). 183 mm wide, 7 pt sans serif."""
import numpy as np, pandas as pd, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.size': 7, 'font.family': 'sans-serif', 'font.sans-serif': ['DejaVu Sans', 'Arial', 'Helvetica'], 'axes.linewidth': 0.5, 'xtick.major.width': 0.5, 'ytick.major.width': 0.5, 'pdf.fonttype': 42, 'axes.spines.top': False, 'axes.spines.right': False})
BLUE, ORANGE, GREY = '#0072B2', '#D55E00', '#555555'
R = pd.read_csv('results/h5_profile.tsv', sep='\t'); P = R[(R.test == 'latitude band') & (R.term == 'TxS')].copy(); P['a'] = P.band.str.split('-').str[0].astype(float); P['b'] = P.band.str.split('-').str[1].astype(float); P['mid'] = (P.a + P.b) / 2
H5 = pd.read_csv('results/h5.tsv', sep='\t'); tr = H5[(H5.band == 'tropics') & (H5.subset == 'all species-cells') & (H5.test == 'shift') & (H5.term == 'TxS')].iloc[0]
fig, ax = plt.subplots(1, 2, figsize=(183 / 25.4, 70 / 25.4), gridspec_kw={'width_ratios': [1.45, 1]})
a = ax[0]; a.axvspan(0, 22, color='#F0E442', alpha=0.18, lw=0); a.axhline(0, color='k', lw=0.5); a.axhline(-3.4, color=GREY, lw=0.5, ls=':'); a.text(65.5, -3.25, 'main text,\n30-65° N', color=GREY, ha='right', va='bottom', fontsize=6)
for sub, col, off, mk, lab in [('north', BLUE, -0.5, 'o', 'northern hemisphere'), ('south', ORANGE, 0.5, 's', 'southern hemisphere')]:
    z = P[(P.subset == sub) & (P.units >= 2000)].sort_values('mid')
    a.errorbar(z.mid + off, z.est, yerr=[z.est - z.lo, z.hi - z.est], fmt=mk, color=col, ms=3.5, lw=0.8, capsize=1.5, label=lab)
a.errorbar([11], [tr.est], yerr=[[tr.est - tr.lo], [tr.hi - tr.est]], fmt='D', color='k', ms=4.5, lw=1.1, capsize=2, label=f'all tropical cells ({int(tr.species):,} species)')
a.set_xlim(0, 66); a.set_ylim(-11, 13); a.set_xlabel('Absolute latitude (degrees)'); a.set_ylabel('Shift of flowering per °C of the three\npreceding months (days; negative = earlier)'); a.set_xticks([0, 10, 22, 30, 40, 50, 66])
a.text(11, 12.2, 'tropics', ha='center', va='top', fontsize=7); a.legend(frameon=False, loc='upper right', fontsize=6, handletextpad=0.3, borderaxespad=0.2); a.set_title('a', loc='left', fontweight='bold', fontsize=8)
b = ax[1]; h = pd.read_csv('results/h6_hist.tsv', sep='\t'); W = pd.read_csv('results/h6_wethalf.tsv', sep='\t').iloc[0]
b.axvspan(-3, 3, color='#56B4E9', alpha=0.15, lw=0); b.step(np.r_[h.month_from_rain_peak - .5, 6], np.r_[h.herb, h.herb.iloc[-1]] * 100, where='post', color=BLUE, lw=1.2, label=f'herbaceous ({int(W.n_herb):,} species-cells)')
b.step(np.r_[h.month_from_rain_peak - .5, 6], np.r_[h.woody, h.woody.iloc[-1]] * 100, where='post', color=ORANGE, lw=1.2, label=f'woody ({int(W.n_woody):,})')
b.axhline(100 / 12, color=GREY, lw=0.5, ls=':'); b.set_xlim(-6, 6); b.set_ylim(0, 19); b.set_xticks([-6, -3, 0, 3, 6]); b.set_xlabel('Peak of flowering, months from the rain peak'); b.set_ylabel('Share of species-cells (%)')
b.text(0, 18.6, 'wet half of the year', ha='center', va='top', fontsize=6.5); b.legend(frameon=False, loc='upper left', bbox_to_anchor=(0, 0.9), fontsize=6, handlelength=1.2); b.set_title('b', loc='left', fontweight='bold', fontsize=8)
fig.tight_layout(pad=0.4, w_pad=1.2); fig.savefig('figs/fig_tropics.pdf'); fig.savefig('figs/fig_tropics.png', dpi=300)
print(P[(P.units >= 2000) & (P.subset != 'both hemispheres')][['band', 'subset', 'est', 'lo', 'hi', 'units', 'species']].round(2).to_string())
