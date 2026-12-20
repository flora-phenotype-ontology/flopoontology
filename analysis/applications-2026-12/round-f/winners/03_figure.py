"""Figure panel: difference in the flowering response (days per C) between groups. Reads results/*.tsv.
Run: TMPDIR=./tmp python 03_figure.py -> figs/winners_tracking.pdf, .png (89 mm wide, 7 pt sans serif, Okabe-Ito colours)"""
import os, pandas as pd, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.size': 7, 'font.family': 'sans-serif', 'font.sans-serif': ['Arial', 'Helvetica', 'DejaVu Sans'], 'axes.linewidth': .5, 'pdf.fonttype': 42})
m = pd.read_csv('results/main.tsv', sep='\t'); r = pd.read_csv('results/rep.tsv', sep='\t'); p = pd.read_csv('results/posthoc.tsv', sep='\t')
def get(d, test, term, model=None, subset=None):
    x = d[(d.test == test) & (d.term == term)]
    if model: x = x[x.model.str.startswith(model)]
    if subset: x = x[x.subset == subset]
    x = x.iloc[0]; return x.est, x.lo, x.hi
H2 = 'H2 introduced vs native species'; H1 = 'H1 same species, introduced vs native cell'; BLUE, ORANGE, GREY, GREEN = '#0072B2', '#D55E00', '#555555', '#009E73'
R = [('Introduced minus native species', None, None),
     ('All, 30-65° N', get(m, H2, 'T_intro', 'M2'), BLUE),
     ('North America', get(r, H2, 'T_intro', subset='North America'), BLUE), ('Europe and western Asia', get(r, H2, 'T_intro', subset='Europe and western Asia'), BLUE),
     ('Eastern Asia', get(r, H2, 'T_intro', subset='eastern Asia'), BLUE), ('23-60° S', get(r, H2, 'T_intro', subset='southern hemisphere 23-60 S'), BLUE),
     ('Herbaceous species', get(p, 'H2 post hoc: non-woody species (WCVP life form)', 'T_intro', 'M2'), BLUE), ('Woody species', get(p, 'H2 post hoc: woody species (WCVP life form)', 'T_intro', 'M2'), BLUE),
     ('Woody, eastern N America', get(p, 'H2 post hoc: eastern North America, woody (WCVP)', 'T_intro', 'M2'), BLUE),
     ('Same species', None, None), ('Introduced minus native range', get(m, H1, 'T_intro', 'M1 + species-specific slopes'), ORANGE),
     ('Native species at home', None, None), ('Naturalised elsewhere minus not', get(m, 'H3 native units: naturalised elsewhere (binary)', 'T_natelse', 'M2'), GREEN),
     ('Check of the method', None, None), ('Woody minus herbaceous', get(p, 'positive control (post hoc): woody vs not, WCVP life form, native units', 'T_woody', 'M1'), GREY)]
fig, ax = plt.subplots(figsize=(89 / 25.4, 78 / 25.4)); n = len(R); fig.subplots_adjust(left=.47, right=.98, top=.99, bottom=.16); ax.set_ylim(-.7, n - .1); ax.set_xlim(-2.9, 2.1); fig.canvas.draw(); ax.axvspan(-.5, .5, color='#EEEEEE', lw=0); ax.axvline(0, color='k', lw=.5); ax.axvline(-.7, color='k', lw=.5, ls=(0, (3, 2)))
for i, (lab, v, c) in enumerate(R):
    y = n - 1 - i
    if v is None: fig.text(0.01, ax.transData.transform((0, y))[1] / fig.bbox.height, lab, ha='left', va='center', fontweight='bold'); continue
    ax.plot([v[1], v[2]], [y, y], color=c, lw=1, solid_capstyle='butt'); ax.plot(v[0], y, 'o', color=c, ms=3.2); ax.text(-0.02, y, lab, transform=ax.get_yaxis_transform(), ha='right', va='center')
ax.set_yticks([]); ax.text(-.78, 1, 'Gallinat et al. 2025', ha='right', va='center', fontsize=6)
ax.set_xlabel('Difference in response (days per °C)\nnegative: first group advances more'); [ax.spines[s].set_visible(False) for s in ('left', 'right', 'top')]; ax.tick_params(width=.5, length=2)
fig.subplots_adjust(left=.47, right=.98, top=.99, bottom=.16); os.makedirs('figs', exist_ok=True); fig.savefig('figs/winners_tracking.pdf'); fig.savefig('figs/winners_tracking.png', dpi=400)
