#!/usr/bin/env python
"""Summary figure (183 mm): a, each canonical pattern estimated from curated values, the curated sample reweighted to the world
flora, flora values only, and all layers (raw and reweighted), with 95% intervals and the published estimate where one exists;
b, share of species with a height value by life form and zone, per layer. -> fig_macro.pdf/png"""
import numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.size': 7, 'font.family': 'sans-serif', 'font.sans-serif': ['DejaVu Sans', 'Arial', 'Helvetica'], 'axes.linewidth': 0.5, 'xtick.major.width': 0.5, 'ytick.major.width': 0.5, 'pdf.fonttype': 42})
P = pd.read_csv('out/patterns.tsv', sep='\t')
SETS = [('curated', 'Curated databases', '#D55E00', 'o'), ('curated, reweighted', 'Curated, reweighted to world flora', '#E69F00', 's'), ('flora only', 'Flora values only', '#0072B2', 'o'),
        ('flora only, reweighted', 'Flora values, reweighted', '#56B4E9', 's'), ('all layers', 'All layers', '#000000', 'o'), ('all layers, reweighted', 'All layers, reweighted', '#777777', 's')]
PAN = [('height', 'latitude', 'per 10 deg latitude', 'Plant height\n(log$_{10}$ m per 10° latitude)', -0.244, 'Moles 2009'),
       ('seed_length', 'latitude', 'per 10 deg latitude', 'Seed length\n(log$_{10}$ m per 10° latitude)', None, None),
       ('leaf_area', 'latitude', 'per 10 deg latitude', 'Leaf area\n(log$_{10}$ m$^2$ per 10° latitude)', None, None),
       ('leaf_area', 'climate', 'per log10 MAP', 'Leaf area\n(log$_{10}$ m$^2$ per tenfold rainfall)', None, None),
       ('fruit_length', 'latitude', 'per 10 deg latitude', 'Fruit length\n(log$_{10}$ m per 10° latitude)', None, None),
       ('woody', 'latitude', 'per 10 deg latitude', 'Woody species\n(share per 10° latitude)', None, None),
       ('annual', 'latitude', 'per 10 deg latitude', 'Annual species\n(share per 10° latitude)', None, None),
       ('annual', 'climate', 'per log10 MAP', 'Annual species\n(share per tenfold rainfall)', None, None),
       ('fleshy', 'latitude', 'per 10 deg latitude', 'Fleshy-fruited species\n(share per 10° latitude)', None, None),
       ('seed_mass', 'latitude', 'per 10 deg latitude', 'Seed mass, curated only\n(log$_{10}$ g per 10° latitude)', -0.418, 'Moles 2007')]
fig = plt.figure(figsize=(183 / 25.4, 105 / 25.4)); gs = fig.add_gridspec(2, 5, left=0.02, right=0.99, top=0.83, bottom=0.11, wspace=0.12, hspace=0.75)
for i, (t, m, c, lab, pub, pubn) in enumerate(PAN):
    ax = fig.add_subplot(gs[i // 5, i % 5]); d = P[(P.trait == t) & (P.model == m) & (P.coef == c)].set_index('set')
    for j, (s, _, col, mk) in enumerate(SETS):
        if s not in d.index or not np.isfinite(d.est[s]): continue
        r = d.loc[s]; ax.plot([r.lo, r.hi], [-j, -j], color=col, lw=1); ax.plot(r.est, -j, mk, color=col, ms=3.2, mfc=col if mk == 'o' else 'white', mew=0.8)
    if t in ('woody', 'annual') and 'WCVP life form (reference)' in d.index:
        ax.axvline(d.est['WCVP life form (reference)'], color='#009E73', lw=0.8, ls='--')
    if pub is not None: ax.axvline(pub, color='#CC79A7', lw=0.8, ls=':')
    ax.axvline(0, color='0.8', lw=0.5, zorder=0); ax.set_yticks([]); ax.set_ylim(-len(SETS) + 0.4, 0.6); ax.set_xlabel(lab, fontsize=6.5, labelpad=1.5)
    for sp in ('left', 'right', 'top'): ax.spines[sp].set_visible(False)
    ax.tick_params(labelsize=6, length=2, pad=1); ax.locator_params(axis='x', nbins=4)
    ax.text(0.0, 1.03, 'abcdefghij'[i], transform=ax.transAxes, fontsize=8, fontweight='bold', va='bottom')
h = [plt.Line2D([], [], color=col, marker=mk, ms=3.2, lw=1, mfc=col if mk == 'o' else 'white', label=lab) for _, lab, col, mk in SETS]
h += [plt.Line2D([], [], color='#009E73', lw=0.8, ls='--', label='WCVP life form, 279,080 species'), plt.Line2D([], [], color='#CC79A7', lw=0.8, ls=':', label='Published, species x site data (Moles et al. 2009, 2007)')]
fig.legend(handles=h, loc='upper center', ncol=3, frameon=False, fontsize=6, bbox_to_anchor=(0.5, 1.0), columnspacing=1.2, handlelength=1.8)
fig.savefig('fig_macro.pdf'); fig.savefig('fig_macro.png', dpi=300); print('ok')

# ---- second figure (89 mm): who is in the curated height sample ----
C = pd.read_csv('out/composition_height.tsv', sep='\t'); order = ['tree', 'shrub', 'subshrub', 'climber', 'epiphyte', 'perennial herb', 'geophyte', 'annual']
fig, axs = plt.subplots(1, 2, figsize=(89 / 25.4, 62 / 25.4), sharey=True); fig.subplots_adjust(left=0.25, right=0.98, top=0.8, bottom=0.17, wspace=0.12)
for ax, zone, ttl in zip(axs, ['range mean latitude < 23.44', '>= 23.44'], ['Tropical ranges', 'Extratropical ranges']):
    d = C[C.zone == zone].set_index('lifeform').reindex(order); y = np.arange(len(order))
    ax.barh(y - 0.2, d.share_of_all * 100, 0.38, color='#999999', label='All species (WCVP)'); ax.barh(y + 0.2, d.share_of_curated_height_sample * 100, 0.38, color='#D55E00', label='Species with a curated height')
    ax.set_yticks(y); ax.set_yticklabels([o.capitalize() for o in order]); ax.set_xlabel('Share of species (%)'); ax.text(0.5, 1.02, ttl, transform=ax.transAxes, ha='center', fontsize=7)
    for sp in ('right', 'top'): ax.spines[sp].set_visible(False)
    ax.tick_params(length=2)
axs[0].invert_yaxis(); fig.legend(*axs[0].get_legend_handles_labels(), frameon=False, fontsize=6, loc='upper center', ncol=2, handlelength=1)
fig.savefig('fig_sample.pdf'); fig.savefig('fig_sample.png', dpi=300)
