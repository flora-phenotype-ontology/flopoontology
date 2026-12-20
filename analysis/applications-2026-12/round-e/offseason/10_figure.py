"""Figure: (a) flowering share of photographs around the start and the end of the main season in the warmest and coldest third of years;
(b) ratio of the flowering share per degree C for the main analysis and the controls. Writes fig/offseason.pdf and .png (183 mm wide)."""
import numpy as np, pandas as pd, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.size': 7, 'font.family': 'sans-serif', 'font.sans-serif': ['DejaVu Sans', 'Arial', 'Helvetica'], 'axes.linewidth': 0.5, 'xtick.major.width': 0.5, 'ytick.major.width': 0.5, 'pdf.fonttype': 42})
BLUE, RED, GREY = '#0072B2', '#D55E00', '#666666'
P = pd.read_csv('results/profile.tsv', sep='\t'); M = pd.read_csv('results/models.tsv', sep='\t'); C = pd.read_csv('results/calendar.tsv', sep='\t'); X = pd.read_csv('results/calendar_extra.tsv', sep='\t')
fig = plt.figure(figsize=(183 / 25.4, 72 / 25.4)); pos = [[0.055, 0.17, 0.2, 0.75], [0.3, 0.17, 0.2, 0.75], [0.79, 0.17, 0.2, 0.75]]
for q, (side, xl) in enumerate([('start', 'Days from season start'), ('end', 'Days from season end')]):
    ax = fig.add_axes(pos[q])
    for third, col, lab in [('coldest third', BLUE, 'coldest third of years'), ('warmest third', RED, 'warmest third of years')]:
        p = P[(P.side == side) & (P.third == third)].sort_values('bin'); ax.plot(p.bin, 100 * p.share, '-o', color=col, ms=2, lw=0.9, label=lab)
    ax.axvline(0, color=GREY, lw=0.5, ls=':'); ax.set_xlabel(xl); ax.set_yscale('log'); ax.set_yticks([2, 5, 10, 20, 50, 90]); ax.set_yticklabels(['2', '5', '10', '20', '50', '90']); ax.set_ylim(1.3, 100)
    if q == 0: ax.set_ylabel('Photographs that show flowers (%)'); ax.legend(frameon=False, loc='lower right', handlelength=1.2, fontsize=6, borderaxespad=0.1)
    ax.text(-0.16 if q == 0 else -0.1, 1.03, 'ab'[q], transform=ax.transAxes, fontweight='bold', fontsize=8); ax.spines[['top', 'right']].set_visible(False)
ax = fig.add_axes(pos[2]); items = []
def m(test, variant='v50q90', cov='T+yr'): r = M[(M.test == test) & (M.variant == variant) & (M.covariates == cov)].iloc[0]; return r.ratio_per_C, r.ratio_lo, r.ratio_hi, int(r.species)
def c(test, source='detector, score >= 0.5', cov='T+yr'): r = C[(C.test == test) & (C.source == source) & (C.covariates.str.startswith(cov))].iloc[0]; return r.ratio_per_C, r.ratio_lo, r.ratio_hi, int(r.species)
items.append(('Before the season, spring temperature', m('positive control: share before the season against temperature of the 3 months before the season start'), RED))
items.append(('After the season (late half), its temperature', m('all zones'), 'k'))
items.append(('  1-30 days after the season end', m('by distance: 1-30 days after the season end'), 'k')); items.append(('  31-60 days', m('by distance: 31-60 days'), 'k')); items.append(('  61-90 days', m('by distance: 61-90 days'), 'k')); items.append(('  91 or more days', m('by distance: 91 or more days'), 'k'))
items.append(('  shuffled years', m('shuffled years (200 draws): mean, 2.5 and 97.5 percentile'), GREY))
items.append(('Autumn, north 30-65°, autumn temperature', c('autumn, N 30-65'), BLUE)); items.append(('  with year effects', c('autumn, N 30-65', cov='T+zone'), BLUE))
items.append(('  score 0.9 or more', c('autumn, N 30-65', 'detector, score >= 0.9'), BLUE)); items.append(('  photographs without annotation', c('autumn, N 30-65', 'detector, photographs without human annotation'), BLUE))
items.append(('  human annotations only', c('autumn, N 30-65', 'human annotations'), BLUE)); items.append(('  shuffled years', c('autumn, all zones, shuffled years (200 draws): mean and 2.5-97.5 percentiles'), GREY))
r = X[(X.test == 'season ended 60 days or more before September') & (X.outcome == 'k50')].iloc[0]; items.append(('  season ended 60 or more days earlier', (r.ratio_T, r.lo_T, r.hi_T, int(r.species)), BLUE))
items.append(('Winter, north 30-65°, winter temperature', c('winter, N 30-65'), 'k')); items.append(('Autumn, south 23-60°', c('autumn, S 23-60'), 'k'))
for y, (lab, (e, lo, hi, n), col) in enumerate(items):
    yy = len(items) - 1 - y; ax.plot([lo, hi], [yy, yy], color=col, lw=0.9); ax.plot(e, yy, 'o', color=col, ms=2.6); ax.text(1.97, yy, f'{n:,}', ha='right', va='center', fontsize=6, color=GREY)
ax.axvline(1, color=GREY, lw=0.5, ls=':'); ax.set_yticks(range(len(items))); ax.set_yticklabels([i[0] for i in items][::-1], fontsize=6); ax.set_xscale('log'); ax.set_xlim(0.7, 2.0); ax.set_xticks([0.8, 1, 1.25, 1.5]); ax.set_xticklabels(['0.8', '1', '1.25', '1.5']); ax.minorticks_off()
ax.set_xlabel('Flowering share, ratio per °C'); ax.text(1.97, len(items) - 0.35, 'species', ha='right', fontsize=6, color=GREY); ax.spines[['top', 'right']].set_visible(False); ax.text(-1.45, 1.03, 'c', transform=ax.transAxes, fontweight='bold', fontsize=8)
for t in ax.get_yticklabels(): t.set_ha('left')
ax.tick_params(axis='y', pad=133, length=0)
fig.savefig('fig/offseason.pdf'); fig.savefig('fig/offseason.png', dpi=300); print('ok')
