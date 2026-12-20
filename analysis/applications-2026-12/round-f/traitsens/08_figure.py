"""Figure: difference of the flowering response to temperature between trait classes (days per degree C), photographs and herbarium sheets, and the change of
the insect-flower interval by flower form. 183 mm wide, 7 pt sans serif, Okabe-Ito colours. -> figs/traitsens.pdf, .png, figs/traitsens_data.tsv"""
import numpy as np, pandas as pd, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.size': 7, 'font.family': 'sans-serif', 'font.sans-serif': ['DejaVu Sans', 'Arial', 'Helvetica'], 'axes.linewidth': .5, 'pdf.fonttype': 42, 'xtick.major.width': .5, 'ytick.major.width': .5})
BL, OR, GR, BK = '#0072B2', '#D55E00', '#009E73', '#222222'
m = pd.read_csv('out/main.tsv', sep='\t'); m = m[(m.variant == 'main') & (m.region == 'N 30-65')]; h = pd.read_csv('out/herb.tsv', sep='\t'); h = h[h.region == 'N 30-65']; f = pd.concat([pd.read_csv('out/followup.tsv', sep='\t').query("data == 'photographs'"), pd.read_csv('out/followup_sheets.tsv', sep='\t')]); p = pd.read_csv('out/pairs.tsv', sep='\t')
def get(d, contrast, model, col='contrast'):
    r = d[(d[col] == contrast) & d.model.astype(str).str.startswith(model)]
    return (r.iloc[0].est, r.iloc[0].lo, r.iloc[0].hi, int(r.iloc[0].n1), int(r.iloc[0].n0)) if len(r) and np.isfinite(r.iloc[0].est) else None
ROWS = [('Life history', None, None, None),
        ('Annual against perennial herbs (flora)', 'annual against perennial among herbs (flora)', 'annual against perennial among herbs (flora)', None),
        ('Annual against perennial herbs (WCVP)', None, None, 'annual against perennial herbs, WCVP life form | N 30-65'),
        ('Woody against herbaceous (flora)', 'woody against herb (flora)', 'woody against herb (flora)', None),
        ('Deciduous against evergreen woody species', 'deciduous against evergreen among woody species (flora)', 'deciduous against evergreen among woody species (flora)', None),
        ('Storage organs', None, None, None),
        ('Bulb, corm or tuber against other herbs', 'geophyte among non-woody, non-annual species with a description (growth/life span from flora or prediction)', 'geophyte among non-woody, non-annual species with a description (growth/life span from flora or prediction)', None),
        ('Rhizome against none', 'rhizome, non-woody non-annual with a description, geophytes excluded', 'rhizome, non-woody non-annual with a description, geophytes excluded', None),
        ('Pollination', None, None, None),
        ('Wind- against animal-pollinated', 'wind- against animal-pollinated (family list)', 'wind- against animal-pollinated (family list)', None),
        ('Flower form (marks of specialisation)', None, None, None),
        ('Tubular against open corolla', 'tubular/funnel/salverform/two-lipped/urn against rotate/bell corolla', 'tubular/funnel/salverform/two-lipped/urn against rotate/bell corolla', None),
        ('Bilateral against radial (family-level)', 'bilateral against radial symmetry (family-level)', 'bilateral against radial symmetry (family-level)', None),
        ('Red, blue, purple against white, yellow', 'red/blue/purple against white/yellow flowers', 'red/blue/purple against white/yellow flowers', None)]
fig, (a, b) = plt.subplots(1, 2, figsize=(183 / 25.4, 95 / 25.4), gridspec_kw=dict(width_ratios=[1.5, 1], wspace=.62, left=.335, right=.965, top=.86, bottom=.14)); out = []
y = 0; yt = []; yl = []
for lab, cm, ch, cf in ROWS:
    if cm is None and cf is None: a.text(-0.02, y, lab, transform=a.get_yaxis_transform(), ha='right', va='center', fontweight='bold'); y += 1; continue
    yt.append(y); yl.append(lab)
    for dy, d, col, model, colr, mk, fill, name in [(-.27, m, 'contrast', 'M2', BL, 'o', True, 'photographs'), (0, m, 'contrast', 'M3', BL, 'o', False, 'photographs, within family'), (.27, h, 'contrast', 'M2', OR, 's', True, 'herbarium sheets')]:
        key = cm if d is m else ch; r = None
        if cf is not None: r = get(f[f.data == ('photographs' if d is m else 'sheets')], cf, model, 'test')
        elif key: r = get(d, key, model)
        if r is None: continue
        a.plot([r[1], r[2]], [y + dy] * 2, color=colr, lw=.8); a.plot(r[0], y + dy, mk, color=colr, mfc=colr if fill else 'white', ms=3.2, mew=.8)
        out.append(dict(panel='a', row=lab, series=name, est=r[0], lo=r[1], hi=r[2], n_class=r[3], n_reference=r[4]))
    y += 1
a.axvspan(-.5, .5, color='#dddddd', lw=0, zorder=0); a.axvline(0, color=BK, lw=.5); a.set_yticks(yt); a.set_yticklabels(yl); a.set_ylim(y - .4, -.7); a.set_xlim(-2.8, 2.2)
a.set_xlabel('Difference of the flowering response (days per °C)\nnegative: the first class advances more'); a.spines[['top', 'right']].set_visible(False); a.tick_params(length=2)
for name, colr, mk, fill in [('photographs', BL, 'o', True), ('photographs, within family', BL, 'o', False), ('herbarium sheets', OR, 's', True)]: a.plot([], [], mk, color=colr, mfc=colr if fill else 'white', ms=3.2, mew=.8, label=name)
a.legend(frameon=False, loc='lower left', bbox_to_anchor=(-.75, 1.01), ncol=3, handletextpad=.2, columnspacing=1, borderpad=0, fontsize=6); a.text(-.86, 1.1, 'a', transform=a.transAxes, fontweight='bold', fontsize=8)
G = [('Bees', 'bees'), ('Bees, within 30 days', 'bees, pairs within 30 days'), ('Hoverflies', 'hoverflies'), ('Butterflies and moths\nat flowers', 'Lepidoptera at flowers')]; T = [('specialised (tubular corolla, corolla tube or bilateral) against open', 'tubular or bilateral', GR, 'o'), ('red/blue/purple against white/yellow', 'red, blue or purple', '#CC79A7', 'D')]
for i, (lab, gk) in enumerate(G):
    for j, (tk, tl, colr, mk) in enumerate(T):
        r = p[(p.group == gk) & (p.test == tk) & p.outcome.astype(str).str.startswith('interval') & p.model.astype(str).str.startswith('P1')]
        if not len(r): continue
        r = r.iloc[0]; yy = i + (j - .5) * .3; b.plot([r.lo, r.hi], [yy, yy], color=colr, lw=.8); b.plot(r.est, yy, mk, color=colr, ms=3.2); out.append(dict(panel='b', row=lab.replace('\n', ' '), series=tl, est=r.est, lo=r.lo, hi=r.hi, n_class=r.n1, n_reference=r.n0))
for tk, tl, colr, mk in T: b.plot([], [], mk, color=colr, ms=3.2, label=tl)
b.axvspan(-.5, .5, color='#dddddd', lw=0, zorder=0); b.axvline(0, color=BK, lw=.5); b.set_yticks(range(len(G))); b.set_yticklabels([g_[0] for g_ in G]); b.set_ylim(len(G) - .5, -.5); b.set_xlim(-1.5, 1.5)
b.set_xlabel('Difference of the change of the\ninsect-flower interval (days per °C)', fontsize=6.5); b.spines[['top', 'right']].set_visible(False); b.tick_params(length=2); b.legend(frameon=False, loc='lower left', bbox_to_anchor=(-.75, 1.01), ncol=2, handletextpad=.2, columnspacing=1, borderpad=0, fontsize=6); b.text(-.5, 1.1, 'b', transform=b.transAxes, fontweight='bold', fontsize=8)
fig.savefig('figs/traitsens.pdf'); fig.savefig('figs/traitsens.png', dpi=400); pd.DataFrame(out).round(3).to_csv('figs/traitsens_data.tsv', sep='\t', index=False); print(pd.DataFrame(out).round(2).to_string())
