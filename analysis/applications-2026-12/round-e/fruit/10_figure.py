"""Figure: (a) days per degree C of pre-flowering warming, flowering against fruiting on the same units, photographs and two ground networks;
(b) change of the flower-to-fruit interval per degree before flowering, per degree after the flowering month, and for a degree in both.
Reads r05_paired.tsv, r04_npn.tsv, r08_cnc.tsv, r06_atten.tsv. Writes fig_fruit.pdf/.png (183 mm wide) and fig_fruit_data.tsv."""
import pandas as pd, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.size': 7, 'font.family': 'sans-serif', 'font.sans-serif': ['DejaVu Sans', 'Arial', 'Helvetica'], 'axes.linewidth': 0.5, 'xtick.major.width': 0.5, 'ytick.major.width': 0.5, 'pdf.fonttype': 42})
P = pd.read_csv('r05_paired.tsv', sep='\t'); N = pd.read_csv('r04_npn.tsv', sep='\t'); C = pd.read_csv('r08_cnc.tsv', sep='\t'); A = pd.read_csv('r06_atten.tsv', sep='\t')
def g(T, test, c='T_fl'): r = T[T.test == test].iloc[0]; return r[c], r[c + '_lo'], r[c + '_hi'], int(r.species), int(r.units)
S = [('Photo-\ngraphs,\nany fruit', P, 'N 30-65: ', 'flowering onset ~ T before flowering', 'fruiting onset ~ T before flowering', 'interval ~ T before flowering', 'interval ~ T before flowering + T after flowering month'),
     ('USA-NPN,\nfirst\nfruit', N, 'NPN any fruit, bracket 14 d: ', 'first flower ~ T before flowering', 'first fruit ~ T before flowering', 'interval ~ T before flowering', 'interval ~ T before flowering + T after flowering month'),
     ('USA-NPN,\nripe\nfruit', N, 'NPN ripe fruit, bracket 14 d: ', 'first flower ~ T before flowering', 'first fruit ~ T before flowering', 'interval ~ T before flowering', 'interval ~ T before flowering + T after flowering month'),
     ('Reserves,\nunripe\nfruit', C, 'CNC first unripe fruit: ', 'first flower ~ T before flowering', 'first fruit ~ T before flowering', 'interval ~ T before flowering', 'interval ~ T before flowering + T after flowering month'),
     ('Reserves,\nripe\nfruit', C, 'CNC first ripe fruit: ', 'first flower ~ T before flowering', 'first fruit ~ T before flowering', 'interval ~ T before flowering', 'interval ~ T before flowering + T after flowering month'),
     ('Reserves,\nseed\ndispersal', C, 'CNC onset of fruit dispersal: ', 'first flower ~ T before flowering', 'first fruit ~ T before flowering', 'interval ~ T before flowering', 'interval ~ T before flowering + T after flowering month')]
BL, OR, GR, PU = '#0072B2', '#D55E00', '#009E73', '#CC79A7'; rows = []
fig, ax = plt.subplots(1, 2, figsize=(183 / 25.4, 62 / 25.4), gridspec_kw={'width_ratios': [1, 1.15]})
for i, (lab, T, pre, a, b, c, d2) in enumerate(S):
    fl = g(T, pre + a); fr = g(T, pre + b); it = g(T, pre + c); t1 = g(T, pre + d2); t2 = g(T, pre + d2, 'T_after'); t3 = g(T, pre + d2, 'both')
    for x, v, col, mk, nm in [(i - .14, fl, BL, 'o', 'flowering'), (i + .14, fr, OR, 's', 'fruiting')]:
        ax[0].errorbar(x, -v[0], yerr=[[v[2] - v[0]], [v[0] - v[1]]], fmt=mk, color=col, ms=3.5, lw=0.8, capsize=1.5); rows.append(dict(panel='a', source=lab.replace('\n', ' '), quantity=nm, estimate=v[0], lo=v[1], hi=v[2], species=v[3], units=v[4]))
    for x, v, col, mk, nm in [(i - .22, t1, BL, 'o', 'interval, 1 C before flowering'), (i, t2, GR, '^', 'interval, 1 C after the flowering month'), (i + .22, t3, 'k', 'D', 'interval, 1 C in both')]:
        ax[1].errorbar(x, v[0], yerr=[[v[0] - v[1]], [v[2] - v[0]]], fmt=mk, color=col, ms=3.5, lw=0.8, capsize=1.5); rows.append(dict(panel='b', source=lab.replace('\n', ' '), quantity=nm, estimate=v[0], lo=v[1], hi=v[2], species=v[3], units=v[4]))
    rows.append(dict(panel='-', source=lab.replace('\n', ' '), quantity='interval, T before flowering only', estimate=it[0], lo=it[1], hi=it[2], species=it[3], units=it[4]))
    ax[0].text(i, 0.25, f'{fl[3]:,}', ha='center', va='bottom', fontsize=5.5, color='0.35')
for k, a_ in enumerate(ax):
    a_.set_xticks(range(len(S))); a_.set_xticklabels([s[0] for s in S], fontsize=6); a_.spines[['top', 'right']].set_visible(False); a_.tick_params(length=2); a_.text(-0.2, 1.03, 'ab'[k], transform=a_.transAxes, fontsize=8, fontweight='bold')
ax[0].set_ylabel('Advance per °C of warming in the three\nmonths before flowering (days)'); ax[0].set_ylim(0, 5.6); ax[0].text(-0.45, 0.6, 'species:', fontsize=5.5, color='0.35', ha='left')
ax[0].plot([], [], 'o', color=BL, ms=3.5, label='First flowers'); ax[0].plot([], [], 's', color=OR, ms=3.5, label='First fruit, same plants or units'); ax[0].legend(frameon=False, loc='upper right', fontsize=6, handletextpad=0.2)
ax[1].axhline(0, color='0.5', lw=0.5); ax[1].set_ylabel('Change of the interval from first flower\nto first fruit per °C (days)')
ax[1].plot([], [], 'o', color=BL, ms=3.5, label='Warming before flowering'); ax[1].plot([], [], '^', color=GR, ms=3.5, label='Warming after the flowering month'); ax[1].plot([], [], 'D', color='k', ms=3.5, label='Both'); ax[1].set_ylim(-3.6, 3.9); ax[1].legend(frameon=False, loc='upper right', fontsize=6, handletextpad=0.2, ncol=1, borderaxespad=0)
fig.tight_layout(w_pad=1.5); fig.savefig('fig_fruit.pdf'); fig.savefig('fig_fruit.png', dpi=300); pd.DataFrame(rows).round(3).to_csv('fig_fruit_data.tsv', sep='\t', index=False); print(pd.DataFrame(rows).round(2).to_string(index=False))
