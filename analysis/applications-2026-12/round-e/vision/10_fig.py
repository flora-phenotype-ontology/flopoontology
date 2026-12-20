"""Figure panels. a: accuracy per trait split into chance, lineage (family-majority guess) and image gain.
b: balanced accuracy by climate, continent, flora coverage, clade and photographs. c: reliability of the stated confidence and of
the expected accuracy of the predicted layer, tropical against other species. d: prediction shrinkage of sizes."""
import pandas as pd, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.size': 7, 'font.family': 'sans-serif', 'font.sans-serif': ['DejaVu Sans', 'Arial', 'Helvetica'], 'axes.linewidth': 0.5, 'xtick.major.width': 0.5,
                     'ytick.major.width': 0.5, 'pdf.fonttype': 42, 'axes.spines.top': False, 'axes.spines.right': False, 'legend.frameon': False})
BLUE, ORANGE, GREY, GREEN, VERM = '#0072B2', '#E69F00', '#999999', '#009E73', '#D55E00'
mm = 1 / 25.4
nice = lambda t: t.replace('_', ' ')
L = pd.read_csv('results/lineage-image.tsv', sep='\t')

def panel_a(ax, s='flora'):
    d = L[(L.set == s) & (L.model == 'photo') & (L.trait != 'MEAN')].sort_values('model_ba'); y = np.arange(len(d))
    ax.barh(y, d.chance, color='#DDDDDD', height=0.72, label='chance (1 / classes)')
    ax.barh(y, d.family_ba - d.chance, left=d.chance, color=ORANGE, height=0.72, label='lineage: usual value of the family')
    gain = d.model_ba - d.family_ba
    ax.barh(y, gain, left=d.family_ba, color=BLUE, height=0.72, label='image: gain of FLOPOVision-Photo')
    ax.errorbar(d.model_ba, y, xerr=[d.image_gain - d.gain_lo, d.gain_hi - d.image_gain], fmt='none', ecolor='k', elinewidth=0.5)
    ax.plot(d.d3_ba, y, '|', color='k', ms=4, mew=0.8, label='encoder trained without names')
    ax.set_yticks(y); ax.set_yticklabels([nice(t) for t in d.trait]); ax.set_ylim(-0.7, len(d) - 0.3)
    ax.set_xlim(0, 1); ax.set_xlabel('Balanced accuracy, genera held out'); ax.legend(loc='lower left', bbox_to_anchor=(-0.42, 1.0), ncol=2, fontsize=6, handlelength=1.2, columnspacing=1.0, borderaxespad=0.2)

def panel_b(ax):
    W = pd.read_csv('results/where.tsv', sep='\t'); W = W[(W.model == 'photo') & (W.set == 'flora')]
    groups = [('trop', ['not tropical', 'tropical'], 'Climate of the range'),
              ('coverage', ['>50%', '15-50%', 'flora coverage <15%'], 'Native range covered by floras'),
              ('continent', ['NORTHERN AMERICA', 'EUROPE', 'AFRICA', 'ASIA-TEMPERATE', 'ASIA-TROPICAL', 'SOUTHERN AMERICA', 'AUSTRALASIA'], 'Continent'),
              ('clade', ['dicots', 'monocots', 'gymnosperms', 'ferns and lycophytes'], 'Clade'),
              ('photos', ['1000+', '100-999', '30-99', '10-29', '3-9', '1-2'], 'Photographs per species')]
    y = 0; ticks, labs = [], []
    for v, lv, title in groups:
        ax.text(0.455, y, title, fontsize=6.5, fontweight='bold', va='center', ha='left'); y += 1
        for l in lv:
            r = W[(W.variable == v) & (W.level == l)]
            if not len(r): continue
            r = r.iloc[0]
            ax.errorbar(r.ba, y, xerr=[[r.ba - r.lo], [r.hi - r.ba]], fmt='o', ms=3, color=VERM if l in ('tropical', 'flora coverage <15%') else BLUE, elinewidth=0.6)
            ticks.append(y); labs.append(l.replace('flora coverage ', '').capitalize().replace('Northern america', 'North America').replace('Southern america', 'South America')
                                          .replace('Asia-temperate', 'Temperate Asia').replace('Asia-tropical', 'Tropical Asia').replace('Ferns and lycophytes', 'Ferns, lycophytes') + f'  (n = {int(r.species):,})'); y += 1
        y += 0.4
    ax.set_yticks(ticks); ax.set_yticklabels(labs, fontsize=6); ax.invert_yaxis(); ax.set_xlim(0.45, 0.8)
    ax.set_xlabel('Balanced accuracy within the group')

def panel_c(ax):
    P = pd.read_csv('results/predicted-layer-calibration.tsv', sep='\t'); P = P[P.variable == 'ALL REFERENCES']
    for l, col, lab in [('tropical', VERM, 'tropical range'), ('not tropical', BLUE, 'other ranges')]:
        d = P[P.level.str.startswith('expected accuracy') & P.level.str.endswith(', ' + l)]
        ax.errorbar(d.expected, d.observed, yerr=[d.gap - d.gap_lo, d.gap_hi - d.gap], fmt='o-', ms=3, lw=0.8, color=col, label=lab, elinewidth=0.6)
    ax.plot([0.35, 1], [0.35, 1], color=GREY, lw=0.5, ls='--'); ax.set_xlim(0.35, 1); ax.set_ylim(0.35, 1)
    ax.set_xlabel('Expected accuracy stated in the release'); ax.set_ylabel('Share right against curated databases'); ax.legend(loc='upper left', fontsize=6)

def panel_d(ax):
    D = pd.read_csv('results/size-slopes.tsv', sep='\t'); D = D[(D.model == 'photo') & (D.set == 'flora') & ~D.trait.str.startswith('n_')].sort_values('pred_on_ref_all')
    y = np.arange(len(D))
    for k, col, lab, off in [('all', BLUE, 'all species', -0.22), ('within_family', ORANGE, 'within families', 0), ('within_genus', VERM, 'within genera', 0.22)]:
        ax.errorbar(D['pred_on_ref_' + k], y + off, xerr=[D['pred_on_ref_' + k] - D[f'pred_on_ref_{k}_lo'], D[f'pred_on_ref_{k}_hi'] - D['pred_on_ref_' + k]], fmt='o', ms=2.5, color=col, label=lab, elinewidth=0.6)
    ax.axvline(1, color=GREY, lw=0.5, ls='--'); ax.set_yticks(y); ax.set_yticklabels([nice(t) for t in D.trait]); ax.set_xlim(0, 1.05)
    ax.set_xlabel('Slope of predicted on flora size (log$_{10}$)\n1 = no shrinkage'); ax.legend(loc='lower left', fontsize=6, handletextpad=0.2)

import sys
fig, ax = plt.subplots(figsize=(89 * mm, 105 * mm)); panel_a(ax); fig.tight_layout(pad=0.3); fig.savefig('figs/panel-lineage-image.pdf'); fig.savefig('figs/panel-lineage-image.png', dpi=300); plt.close(fig)
fig, ax = plt.subplots(figsize=(89 * mm, 105 * mm)); panel_b(ax); fig.tight_layout(pad=0.3); fig.savefig('figs/panel-where.pdf'); fig.savefig('figs/panel-where.png', dpi=300); plt.close(fig)
fig, axs = plt.subplots(1, 2, figsize=(183 * mm, 70 * mm), gridspec_kw={'width_ratios': [1, 1.25]})
panel_c(axs[0]); panel_d(axs[1])
for a, l in zip(axs, 'ab'): a.text(-0.02, 1.03, l, transform=a.transAxes, fontsize=8, fontweight='bold', ha='right')
fig.tight_layout(pad=0.4); fig.savefig('figs/supp-calibration-shrinkage.pdf'); fig.savefig('figs/supp-calibration-shrinkage.png', dpi=300); plt.close(fig)
