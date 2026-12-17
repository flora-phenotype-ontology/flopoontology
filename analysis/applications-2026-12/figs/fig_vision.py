"""Figure: image models on genera absent from training, by reference, and coverage of plant height by layer. Values from the Results text."""
import sys, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
PH, SH, INK, GRID = '#1f6fb2', '#c8641a', '#222222', '#d9d9d9'
plt.rcParams.update({'font.size': 8, 'font.family': 'DejaVu Sans', 'axes.spines.top': False, 'axes.spines.right': False, 'axes.edgecolor': '#888888', 'axes.linewidth': 0.6, 'xtick.color': '#555555', 'ytick.color': INK, 'pdf.fonttype': 42})
fig, ax = plt.subplots(1, 2, figsize=(7.4, 2.5), gridspec_kw={'width_ratios': [1.1, 1], 'wspace': 0.85})
refs = [('Two regional floras agree', 0.780, 0.749), ('AusTraits', 0.868, 0.838), ('GIFT, other sources', 0.649, 0.584), ('TRY, seven datasets', 0.704, 0.731), ('West African matrix', 0.714, 0.707)]
a = ax[0]; n = len(refs)
for i, (lab, p, s) in enumerate(refs):
    y = n - 1 - i; a.plot([p, s], [y, y], color='#bbbbbb', lw=1.2, zorder=1); a.plot([p], [y], 'o', color=PH, ms=6, mec='white', mew=0.8); a.plot([s], [y], 's', color=SH, ms=5.5, mec='white', mew=0.8)
    hi, lo = (p, s) if p >= s else (s, p); a.text(hi + 0.012, y, f'{hi:.2f}', va='center', fontsize=6.5, color='#555555'); a.text(lo - 0.012, y, f'{lo:.2f}', va='center', ha='right', fontsize=6.5, color='#555555')
a.set_yticks(range(n)); a.set_yticklabels([r[0] for r in refs][::-1]); a.set_xlim(0.5, 0.95); a.set_ylim(-0.6, n - 0.2); a.axvline(0.5, color='#888888', lw=0.6); a.set_xlabel('Balanced accuracy, 26 categorical traits\n(chance 0.5)'); a.grid(axis='x', color=GRID, lw=0.4); a.set_axisbelow(True); a.tick_params(length=2)
a.plot([], [], 'o', color=PH, ms=6, label='FLOPOVision-Photo'); a.plot([], [], 's', color=SH, ms=5.5, label='FLOPOVision-Sheet'); a.legend(frameon=False, fontsize=7, loc='lower right', bbox_to_anchor=(1.02, 1.0), ncol=2, handletextpad=0.2, columnspacing=1.0); a.set_title('a', loc='left', fontweight='bold', x=-0.72)
b = ax[1]; regs = [('World', 19, 30, 40), ('South America', 26, None, 61), ('China', 21, None, 84)]; C = ['#9db7cf', '#5b8fbd', '#1f4e79']
for i, (lab, cur, fl, al) in enumerate(regs):
    y = len(regs) - 1 - i; b.barh(y, al, height=0.5, color=C[2], edgecolor='white', linewidth=1)
    if fl: b.barh(y, fl, height=0.5, color=C[1], edgecolor='white', linewidth=1)
    b.barh(y, cur, height=0.5, color=C[0], edgecolor='white', linewidth=1); b.text(al + 1.5, y, f'{al}%', va='center', fontsize=6.5, color='#555555'); b.text(cur - 1.5, y, f'{cur}%', va='center', ha='right', fontsize=6.5, color=INK)
    if fl: b.text(fl - 1.5, y, f'{fl}%', va='center', ha='right', fontsize=6.5, color='white')
b.set_yticks(range(len(regs))); b.set_yticklabels([r[0] for r in regs][::-1]); b.set_xlim(0, 100); b.set_ylim(-0.6, len(regs) - 0.2); b.set_xlabel('Accepted species with a plant height (%)'); b.tick_params(length=2)
for c, l in zip(C, ['curated databases', 'with flora values', 'with predictions']): b.barh([-5], [0], color=c, label=l)
b.legend(frameon=False, fontsize=7, loc='lower left', bbox_to_anchor=(-0.02, 1.0), ncol=3, handlelength=0.9, handletextpad=0.3, columnspacing=0.8); b.set_title('b', loc='left', fontweight='bold', x=-0.5)
fig.savefig(sys.argv[1], bbox_inches='tight'); fig.savefig(sys.argv[1].replace('.pdf', '.png'), dpi=200, bbox_inches='tight')
