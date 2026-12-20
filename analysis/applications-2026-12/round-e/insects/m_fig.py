"""Specification figure: interval change per degree C under every specification, four groups (panels), all pairs and pairs within 30 days. -> figs/insects_spec.pdf/.png"""
import numpy as np, pandas as pd, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from m_labels import LAB, ORDER
A = pd.read_csv('spec_all.tsv', sep='\t'); A['lab'] = A.spec.map(LAB); assert A.lab.notna().all(), A[A.lab.isna()].spec.unique()
plt.rcParams.update({'font.size': 7, 'font.family': 'sans-serif', 'font.sans-serif': ['DejaVu Sans', 'Arial', 'Helvetica'], 'axes.linewidth': 0.5, 'xtick.major.width': 0.5, 'ytick.major.width': 0.5, 'pdf.fonttype': 42})
G = ['Lepidoptera, larval hosts', 'Lepidoptera, flowers', 'Bees, flowers', 'Hoverflies, flowers']; fig, axs = plt.subplots(1, 4, figsize=(183 / 25.4, 105 / 25.4), sharey=True, sharex=True); C = '#0072B2'
for k, (ax, g) in enumerate(zip(axs, G)):
    ax.axvspan(-1, 1, color='0.88', lw=0, zorder=0); ax.axvline(0, color='0.3', lw=0.5, zorder=1)
    for i, lab in enumerate(ORDER):
        for s, off, fc in [('all pairs', 0.17, C), ('within 30 d', -0.17, 'white')]:
            z = A[(A.group == g) & (A['sample'] == s) & (A.lab == lab)]
            if len(z): r = z.iloc[0]; ax.errorbar(r.est, -i + off, xerr=[[r.est - r.lo], [r.hi - r.est]], fmt='o', ms=3, lw=0.7, color=C, mfc=fc, mec=C, mew=0.7, zorder=3, label=({'all pairs': 'all pairs', 'within 30 d': 'pairs within 30 days'}[s] if i == 0 else None))
    ax.set_title(g, fontsize=7); ax.text(0.0, 1.035, 'abcd'[k], transform=ax.transAxes, fontsize=8, fontweight='bold', va='bottom', ha='right'); ax.set_xlim(-3.6, 5.8); ax.set_xticks([-2, 0, 2, 4]); ax.spines[['top', 'right']].set_visible(False); ax.tick_params(axis='y', length=0)
    for y in (-13.5, -15.5, -17.5): ax.axhline(y, color='0.75', lw=0.4, ls=':')
axs[0].set_yticks(-np.arange(len(ORDER))); axs[0].set_yticklabels(ORDER); axs[0].set_ylim(-len(ORDER) + 0.4, 0.6); axs[3].legend(frameon=False, fontsize=6, loc='lower right', handletextpad=0.2, borderaxespad=0.1)
fig.supxlabel('Change of the interval between insect onset and flowering onset (days per °C)', fontsize=7, x=0.62, y=0.012); fig.subplots_adjust(left=0.275, right=0.995, top=0.94, bottom=0.105, wspace=0.08)
fig.savefig('figs/insects_spec.pdf'); fig.savefig('figs/insects_spec.png', dpi=200)
