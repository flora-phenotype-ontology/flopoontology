"""Figure panels. a: sensitivity of spring arrival (four measures) by migration class against the flowering of the plants the birds visit.
b: change of the interval between arrival and flowering per degree, for every bird timing measure and the main controls."""
import pandas as pd, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.size': 7, 'font.family': 'sans-serif', 'axes.linewidth': 0.5, 'xtick.major.width': 0.5, 'ytick.major.width': 0.5, 'pdf.fonttype': 42})
A = pd.read_csv('r_alone.tsv', sep='\t'); A = A[A.controls == 'standard']; P = pd.read_csv('r_pairs.tsv', sep='\t'); C = pd.read_csv('r_controls.tsv', sep='\t'); E = pd.read_csv('r_edges.tsv', sep='\t')
col = {'q10': '#0072B2', 'sq10': '#56B4E9', 'a50': '#E69F00', 'alog': '#D55E00', 'plant': '#009E73'}; lab = {'q10': 'first records (10th percentile)', 'sq10': '10th percentile of share', 'a50': 'share crosses half of arrival step', 'alog': 'logistic fit of share'}
G = [('Migrants wintering\nnorth of 22 N', 'spring dates only (day 45-200): short, arrival step >= 0.8', 'short, arrival step >= 0.8'), ('Migrants wintering\nsouth of 22 N', 'spring dates only (day 45-200): long, arrival step >= 0.8', 'long, arrival step >= 0.8'),
     ('Hummingbirds', 'spring dates only (day 45-200): hummingbirds, arrival step >= 0.8', 'hummingbirds, arrival step >= 0.8'), ('All birds with\nan arrival step', 'spring dates only (day 45-200): arrival step >= 0.8', 'arrival step >= 0.8')]
fig, ax = plt.subplots(figsize=(89 / 25.4, 95 / 25.4)); yt = []
for i, (name, sa, sp) in enumerate(G):
    y0 = -i * 1.0; yt.append(y0)
    for k, m in enumerate(['q10', 'sq10', 'a50', 'alog']):
        r = A[(A.measure == m) & (A.stratum == sa)].iloc[0]; y = y0 + 0.3 - k * 0.13; ax.errorbar(r.est, y, xerr=[[r.est - r.lo], [r.hi - r.est]], fmt='o', ms=3, color=col[m], lw=0.8, label=lab[m] if i == 0 else None)
    r = P[(P.measure == 'a50') & (P.stratum == sp)].iloc[0]; ax.errorbar(r.plant, y0 - 0.3, xerr=[[r.plant - r.plant_lo], [r.plant_hi - r.plant]], fmt='s', ms=3, color=col['plant'], lw=0.8, label='flowering onset of the plants they visit' if i == 0 else None)
ax.axvline(0, color='0.5', lw=0.5); ax.set_yticks(yt); ax.set_yticklabels([g[0] for g in G]); ax.set_xlabel('Shift of date per degree of warming (days per °C)'); ax.legend(frameon=False, fontsize=6, loc='upper center', bbox_to_anchor=(0.3, -0.16), ncol=1)
for s in ('top', 'right'): ax.spines[s].set_visible(False)
fig.tight_layout(); fig.savefig('fig_a_arrival_vs_flowering.pdf'); fig.savefig('fig_a_arrival_vs_flowering.png', dpi=400); plt.close(fig)
rows = [(f'Arrival: {lab[m]}', P[(P.measure == m) & (P.stratum == 'arrival step >= 0.8')].iloc[0]) for m in ['q10', 'sq10', 'a50', 'alog']]
rows.append(('Arrival: mean day of share near arrival', P[(P.measure == 'amean') & (P.stratum == 'arrival step >= 0.8')].iloc[0]))
c = C[C.measure == 'a50'].set_index('control'); e = E[E.measure == 'a50'].set_index('edges')
rows += [('Hummingbirds only', P[(P.measure == 'a50') & (P.stratum == 'hummingbirds, arrival step >= 0.8')].iloc[0]), ('Other birds only', P[(P.measure == 'a50') & (P.stratum == 'not hummingbirds, arrival step >= 0.8')].iloc[0]),
         ('Interaction recorded twice or more', e.loc['2+ records']), ('Cell in region of the record', e.loc['cell in the region where the interaction was recorded']), ('One row per bird, cell and year', c.loc['one row per bird x cell x year (plants averaged)']),
         ('Onsets within 60 days', c.loc['onsets within 60 days of each other']), ('Eastern North America', c.loc['region: E North America']), ('Western North America', c.loc['region: W North America']), ('Europe', c.loc['region: Europe']),
         ('Random plants of the cell, not linked', e.loc['same birds with 5 random unlinked plants per cell (null for the pairing)'])]
fig, ax = plt.subplots(figsize=(89 / 25.4, 75 / 25.4))
for i, (name, r) in enumerate(rows):
    ax.errorbar(r.interval, -i, xerr=[[r.interval - r.interval_lo], [r.interval_hi - r.interval]], fmt='o', ms=3, color='#0072B2' if i < 5 else ('#CC79A7' if i == len(rows) - 1 else '#000000'), lw=0.8)
ax.axvline(0, color='0.5', lw=0.5); ax.set_yticks(-np.arange(len(rows))); ax.set_yticklabels([r[0] for r in rows]); ax.set_xlabel('Flowering advance beyond\nbird arrival (days per °C)'); ax.set_xlim(-0.5, 8)
for s in ('top', 'right'): ax.spines[s].set_visible(False)
fig.tight_layout(); fig.savefig('fig_b_interval_controls.pdf'); fig.savefig('fig_b_interval_controls.png', dpi=400); plt.close(fig)
