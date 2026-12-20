#!/usr/bin/env python
"""Figure: spinescence follows rainfall, not the richness of large herbivores (flora values). 183 mm wide, 7 pt sans serif,
Okabe-Ito colours. a: share of spinescent species (adjusted for family and flora source) by rainfall class and tercile of
present-natural large-herbivore richness; b: odds ratios from the models. Output fig_spines.pdf / .png"""
import numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.size': 7, 'font.family': 'sans-serif', 'font.sans-serif': ['DejaVu Sans', 'Arial', 'Helvetica'], 'axes.linewidth': 0.5, 'pdf.fonttype': 42,
                     'xtick.major.width': 0.5, 'ytick.major.width': 0.5, 'axes.spines.top': False, 'axes.spines.right': False})
rng = np.random.default_rng(9)
M = pd.read_parquet('data/species2.parquet'); A = pd.read_parquet('data/areas.parquet'); Hc = pd.read_csv('out/herbivores_by_country.tsv', sep='\t')
M = M.join(A.merge(Hc[['area', 'pn10_union', 'cur10_union']], on='area', how='left').groupby('taxon')[['pn10_union', 'cur10_union']].mean())
d = M[M.cw_spiny.notna() & M.pn10_union.notna() & M.logmap.notna()].copy()
d['rain'] = pd.cut(d.logmap, [0, 2.8, 3.1, 9], labels=['dry\n(<630 mm)', 'middle', 'wet\n(>1,260 mm)']); d['herb'] = pd.qcut(d.pn10_union, 3, labels=['low', 'middle', 'high'])
d['adj'] = d.cw_spiny - d.groupby(['family', 'cw_source']).cw_spiny.transform('mean') + d.cw_spiny.mean()
C = {'low': '#56B4E9', 'middle': '#E69F00', 'high': '#D55E00'}
fig, ax = plt.subplots(1, 2, figsize=(183 / 25.4, 62 / 25.4), gridspec_kw={'width_ratios': [1, 1.0], 'wspace': 1.45})
a = ax[0]; rec = []
rains = list(d.rain.cat.categories)
terc = d.groupby('herb', observed=True).pn10_union.agg(['min', 'max'])
for j, h in enumerate(['low', 'middle', 'high']):
    for i, r in enumerate(rains):
        g = d[(d.rain == r) & (d.herb == h)]; gen = g.groupby('genus').adj.agg(['sum', 'size']); k = len(gen)
        bs = [(lambda ix: gen['sum'].values[ix].sum() / gen['size'].values[ix].sum())(rng.integers(0, k, k)) for _ in range(1000)]
        m, lo, hi = g.adj.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5); rec.append(dict(rain=r.replace('\n', ' '), herbivores=h, n=len(g), raw_share=g.cw_spiny.mean(), adjusted_share=m, lo=lo, hi=hi))
        a.errorbar(i + (j - 1) * 0.22, 100 * m, yerr=[[100 * (m - lo)], [100 * (hi - m)]], fmt='o', ms=3.5, color=C[h], lw=0.8, capsize=1.5,
                   label=f"{h} ({terc.loc[h, 'min']:.0f}-{terc.loc[h, 'max']:.0f} species)" if i == 0 else None)
a.set_xticks(range(3)); a.set_xticklabels(rains); a.set_xlabel('Rainfall of the native range'); a.set_ylabel('Spinescent species (%)\nadjusted for family and flora')
a.set_ylim(0, 12.5); a.legend(title='Large herbivore species (present-natural)', frameon=False, fontsize=6, title_fontsize=6, loc='upper left', handletextpad=0.2, borderaxespad=0.1, labelspacing=0.3)
a.text(-0.28, 1.04, 'a', transform=a.transAxes, fontweight='bold', fontsize=8)
pd.DataFrame(rec).to_csv('out/fig_spines_a.tsv', sep='\t', index=False, float_format='%.4f')
# b: odds ratios

# estimates fitted to convergence (10_herb_checks.py, 11_herb_refit.py) replace those of the first fit
def _refit(H, base):
    R = pd.read_csv(base + 'out/herb_refit.tsv', sep='\t'); C = pd.read_csv(base + 'out/herb_checks.tsv', sep='\t'); C = C[C.model == 'family and flora-source effects, converged'].assign(term=lambda d: d.term.replace({'z_pn': 'z_pn10_union'}))
    m = [('B pn10_union', 'all', C), ('C cur10_union', 'all', R[R.model == 'C current richness']), ('D legacy 10_union', 'all', R[R.model == 'D current and lost richness']), ('B pn10_union', 'old world', R[R.model == 'B Old World']),
         ('B pn10_union', 'new world and australasia', R[R.model == 'B New World and Australasia']), ('B pn10_union', 'woody', R[R.model == 'B woody'])]
    H = H.copy(); n = 0
    for model, sub, src in m:
        for r in src.itertuples():
            k = (H.model == model) & (H.subset == sub) & (H.outcome == 'cw_spiny') & (H.term == r.term)
            if k.any(): H.loc[k, ['OR', 'OR_lo', 'OR_hi']] = [r.OR, r.OR_lo, r.OR_hi]; n += int(k.sum())
    print('rows replaced by converged fits', n); return H
H = _refit(pd.read_csv('out/herb_models.tsv', sep='\t'), ''); X = pd.read_csv('out/herb_extra.tsv', sep='\t')
def h(model, subset, outcome, term):
    r = H[(H.model == model) & (H.subset == subset) & (H.outcome == outcome) & (H.term == term)].iloc[0]; return r.OR, r.OR_lo, r.OR_hi, int(r.n)
def x(model, outcome, term):
    r = X[(X.model == model) & (X.outcome == outcome) & (X.term == term)].iloc[0]; return r.OR, r.OR_lo, r.OR_hi, int(r.n)
rain = h('B pn10_union', 'all', 'cw_spiny', 'logmap'); k2 = np.log10(2); dry = (rain[0] ** -k2, rain[2] ** -k2, rain[1] ** -k2, rain[3])
items = [('Halving of rainfall', dry, '#000000', 'D'), None,
         ('Herbivores, present-natural: all species', h('B pn10_union', 'all', 'cw_spiny', 'z_pn10_union'), '#0072B2', 'o'),
         ('  woody species', h('B pn10_union', 'woody', 'cw_spiny', 'z_pn10_union'), '#0072B2', 'o'),
         ('  Old World', h('B pn10_union', 'old world', 'cw_spiny', 'z_pn10_union'), '#0072B2', 'o'),
         ('  New World and Australasia', h('B pn10_union', 'new world and australasia', 'cw_spiny', 'z_pn10_union'), '#0072B2', 'o'),
         ('  no family effect', x('no family effect, source effect', 'cw_spiny', 'z_pn10_union'), '#0072B2', 'o'),
         ('  one global source (WFO)', x('WFO source only, family effect', 'cw_spiny', 'z_pn10_union'), '#0072B2', 'o'),
         ('  megaherbivores (1,000 kg or more)', h('B pn1000_union', 'all', 'cw_spiny', 'z_pn1000_union'), '#0072B2', 'o'), None,
         ('Herbivores, current', h('C cur10_union', 'all', 'cw_spiny', 'z_cur10_union'), '#009E73', 's'),
         ('Herbivores lost (at fixed current)', h('D legacy 10_union', 'all', 'cw_spiny', 'z_lost10_union'), '#CC79A7', '^'),
         ('Africa, woody species, current', x('post hoc: Africa, woody, current richness', 'cw_spiny', 'z_cur10_union'), '#009E73', 's')]
b = ax[1]; y = 0; yt, yl = [], []
for it in items:
    if it is None: y -= 0.5; continue
    lab, (o, lo, hi, n), col, mk = it
    b.errorbar(o, y, xerr=[[o - lo], [hi - o]], fmt=mk, ms=3.5, color=col, lw=0.8, capsize=1.5); yt.append(y); yl.append(lab)
    b.text(1.02, y, f'{o:.2f} ({lo:.2f}-{hi:.2f}); {n:,}', transform=b.get_yaxis_transform(), va='center', fontsize=5.5); y -= 1
b.axvline(1, color='0.5', lw=0.5, ls='--'); b.set_xscale('log'); b.set_xlim(0.6, 2.0); b.set_xticks([0.7, 1, 1.5, 2]); b.set_xticklabels(['0.7', '1', '1.5', '2']); b.minorticks_off()
b.set_yticks(yt); b.set_yticklabels(yl, fontsize=6); b.set_xlabel('Odds ratio of being spinescent\n(herbivores: per 14 species, 1 s.d.)')
b.text(-1.12, 1.04, 'b', transform=b.transAxes, fontweight='bold', fontsize=8)
fig.subplots_adjust(left=0.085, right=0.80, bottom=0.22, top=0.92)
fig.savefig('fig_spines.pdf'); fig.savefig('fig_spines.png', dpi=300)
print(pd.DataFrame(rec).to_string())
