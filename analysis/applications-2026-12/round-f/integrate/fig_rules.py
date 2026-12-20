#!/usr/bin/env python
"""Main Figure 5 (fig-rules): rules of plant form tested on whole floras. 183 mm wide, 7 pt sans serif, Okabe-Ito colours.
Every plotted number is read from the result tables of the agents leafclimate, syndromes and morphospace."""
import re, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
B = '/mnt/data1/leechuck/paper-f/'
plt.rcParams.update({'font.size': 7, 'font.family': 'sans-serif', 'font.sans-serif': ['DejaVu Sans', 'Arial', 'Helvetica'], 'axes.linewidth': 0.5, 'xtick.major.width': 0.5,
                     'ytick.major.width': 0.5, 'pdf.fonttype': 42, 'axes.spines.top': False, 'axes.spines.right': False, 'legend.frameon': False})
OI = dict(blue='#0072B2', orange='#E69F00', green='#009E73', verm='#D55E00', sky='#56B4E9', purple='#CC79A7', grey='#777777')
def ci(s):
    m = re.match(r'\s*(-?[\d.]+) \((-?[\d.]+), (-?[\d.]+)\)', s); return tuple(float(x) for x in m.groups())
fig = plt.figure(figsize=(183 / 25.4, 126 / 25.4))
ax = [fig.add_axes(p) for p in ([0.075, 0.585, 0.40, 0.37], [0.675, 0.585, 0.31, 0.37], [0.215, 0.085, 0.20, 0.36], [0.755, 0.085, 0.215, 0.36])]
def letter(a, s, dx): a.text(dx, 1.04, s, transform=a.transAxes, fontweight='bold', fontsize=8, va='bottom')

# a: untoothed share against temperature, flora values, botanical countries with 30 or more scored species
O = pd.read_csv(B + 'leafclimate/out/country_P.tsv', sep='\t'); S = pd.read_csv(B + 'leafclimate/out/regional_H1_H4_slopes.tsv', sep='\t')
S = S[(S.estimator == 'F') & (S.min_species == 30) & S.max_mat_sd.isna()].set_index('growth')
a = ax[0]
h = O[(O.growth == 'herb') & O.P_F.notna() & (O.n_fl >= 30)]; t = O[(O.growth == 'tree') & O.P_F.notna() & (O.n_fl >= 30)]
assert len(t) == S.loc['tree', 'units'] == 235 and len(h) == S.loc['herb', 'units'] == 301
a.scatter(h.mat, h.P_F, s=3, color='0.78', linewidths=0, zorder=1, label=f'herbs ({len(h)} countries)')
zone = np.where(t.lat > 23.5, 'n', np.where(t.lat < -23.5, 's', 't'))
for z, col, mk, lab, sz in (('n', OI['blue'], 'o', 'trees, north of 23.5° N', 9), ('t', OI['green'], 's', 'trees, tropics', 8), ('s', OI['verm'], '^', 'trees, south of 23.5° S', 22)):
    x = t[zone == z]; a.scatter(x.mat, x.P_F, s=sz, color=col, marker=mk, linewidths=0.3 if z == 's' else 0, edgecolors='k', alpha=0.95 if z == 's' else 0.6, zorder=4 if z == 's' else 3, label=f'{lab} ({len(x)})')
xx = np.array([h.mat.min(), h.mat.max()]); a.plot(xx, S.loc['herb', 'intercept'] + S.loc['herb', 'slope'] * xx, color='0.35', lw=0.9, ls='--', zorder=2)
xx = np.array([t.mat.min(), t.mat.max()]); a.plot(xx, S.loc['tree', 'intercept'] + S.loc['tree', 'slope'] * xx, color='k', lw=0.9, zorder=5)
a.set_xlim(-14, 30); a.set_ylim(0, 1.02); a.set_xlabel('Mean annual temperature of the botanical country (°C)'); a.set_ylabel('Share of dicot species\nwith untoothed leaves')
a.legend(loc='upper left', fontsize=6, handletextpad=0.1, borderaxespad=0.1, labelspacing=0.25, bbox_to_anchor=(0.0, 1.03))
a.text(29.5, 0.035, 'solid, fit to trees; dashed, fit to herbs', ha='right', fontsize=6, color='0.25'); letter(a, 'a', -0.17)

# b: share reproduced by family membership
R = pd.read_csv(B + 'leafclimate/out/H2_H3_composition_same_species.tsv', sep='\t'); R = R[(R.measure == 'fl_untoothed') & (R['rank'] == 'family')]
Bm = pd.read_csv(B + 'leafclimate/out/composition_benchmark.tsv', sep='\t'); Bm = Bm[(Bm.measure == 'fl_untoothed') & (Bm['rank'] == 'family')].set_index('growth')
def r(g, test, col): return ci(R[(R.growth == g) & (R.test == test)][col].iloc[0])
AO, OC = 'all other species', 'species of other continents only'
rows = [('Relation with temperature,\nwoody dicots', r('woody', AO, 'share_from_composition'), r('woody', OC, 'share_from_composition'), ci(Bm.loc['woody', 'sim pure adaptation'])),
        ('Relation with temperature,\ntrees', r('tree', AO, 'share_from_composition'), r('tree', OC, 'share_from_composition'), ci(Bm.loc['tree', 'sim pure adaptation']))]
b = ax[1]
for i, (lab, ao, oc, sim) in enumerate(rows):
    y = len(rows) - 1 - i
    b.errorbar(100 * sim[0], y - 0.26, xerr=[[100 * (sim[0] - sim[1])], [100 * (sim[2] - sim[0])]], fmt='D', ms=3, mfc='w', color=OI['grey'], lw=0.7, capsize=1.5, label='expected if margin followed only the\ntemperature of each species (simulation)' if i == 0 else None)
    b.errorbar(100 * oc[0], y, xerr=[[100 * (oc[0] - oc[1])], [100 * (oc[2] - oc[0])]], fmt='s', ms=3.5, color=OI['purple'], lw=0.8, capsize=1.5, label='family means from other continents' if i == 0 else None)
    b.errorbar(100 * ao[0], y + 0.26, xerr=[[100 * (ao[0] - ao[1])], [100 * (ao[2] - ao[0])]], fmt='o', ms=3.5, color='k', lw=0.8, capsize=1.5, label='family means from all other species' if i == 0 else None)
b.axvline(100, color='0.5', lw=0.5, ls=':'); b.set_xlim(0, 105); b.set_ylim(-1.6, 1.55); b.set_yticks(range(2)); b.set_yticklabels([x[0] for x in rows][::-1], fontsize=6.5)
b.set_xlabel('Share reproduced by family membership (%)'); hd, lb = b.get_legend_handles_labels(); b.legend(hd[::-1], lb[::-1], loc='lower left', fontsize=6, handletextpad=0.2, borderaxespad=0.0, labelspacing=0.3, bbox_to_anchor=(-0.02, -0.02)); letter(b, 'b', -0.60)

# c: odds of spinescence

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
H = _refit(pd.read_csv(B + 'syndromes/out/herb_models.tsv', sep='\t'), B + 'syndromes/'); H = H[(H.subset == 'all') & (H.outcome == 'cw_spiny')]
def hm(model, term):
    x = H[(H.model == model) & (H.term == term)].iloc[0]; return x.OR, x.OR_lo, x.OR_hi, int(x.n)
rain = hm('B pn10_union', 'logmap'); k = np.log10(2); dry = (rain[0] ** -k, rain[2] ** -k, rain[1] ** -k, rain[3])
items = [('Large herbivores, living and\nextinct (per 14 species)', hm('B pn10_union', 'z_pn10_union'), OI['blue'], 'o'),
         ('Large herbivores, living\n(per 14 species)', hm('C cur10_union', 'z_cur10_union'), OI['blue'], 'o'),
         ('Large herbivores lost, at equal\nliving richness (per 14 species)', hm('D legacy 10_union', 'z_lost10_union'), OI['blue'], 'o'),
         ('Rainfall of the native\nrange, halved', dry, OI['orange'], 's'),
         ('Temperature of the native\nrange, per °C', hm('B pn10_union', 'mat'), OI['orange'], 's')]
c = ax[2]; assert all(it[1][3] == 52942 for it in items)
for i, (lab, (o, lo, hi, n), col, mk) in enumerate(items):
    y = len(items) - 1 - i; c.errorbar(o, y, xerr=[[o - lo], [hi - o]], fmt=mk, ms=3.5, color=col, lw=0.8, capsize=1.5)
    c.text(1.03, y, f'{o:.2f} ({lo:.2f} to {hi:.2f})', transform=c.get_yaxis_transform(), va='center', fontsize=6)
c.axvline(1, color='0.5', lw=0.5, ls=':'); c.set_xscale('log'); c.set_xlim(0.68, 1.75); c.set_xticks([0.7, 0.8, 1, 1.25, 1.5]); c.set_xticklabels(['0.7', '0.8', '1', '1.25', '1.5']); c.minorticks_off()
c.set_yticks(range(len(items))); c.set_yticklabels([it[0] for it in items][::-1], fontsize=6.5); c.set_ylim(-0.6, len(items) - 0.4)
c.set_xlabel('Odds ratio of spinescence within families'); letter(c, 'c', -1.0)

# d: forms at equal numbers of species, wet tropical against temperate
P = pd.read_csv(B + 'morphospace/out/pack_ratio.tsv', sep='\t'); P = P[(P.subset == 'all') & (P.zone_a == 'wet tropical') & (P.zone_b == 'temperate')].set_index('traits')
Z = pd.read_csv(B + 'morphospace/out/wcvp_zone_richness.tsv', sep='\t').set_index('climate_description').species; rich = Z['wet tropical'] / Z['temperate']
d = ax[3]; labs = [f'Species of the zone\n({Z["wet tropical"]:,} and {Z["temperate"]:,})']
d.barh(3, rich - 1, left=1, height=0.5, color='0.8'); d.plot([rich], [3], '|', color='k', ms=8); d.text(rich + 0.03, 3, f'{rich:.2f}', va='center', fontsize=6)
for i, kn in enumerate(('k4', 'k6', 'k8')):
    x = P.loc[kn]; y = 2 - i; d.errorbar(x.ratio_forms, y, xerr=[[x.ratio_forms - x.ratio_lo], [x.ratio_hi - x.ratio_forms]], fmt='o', ms=3.5, color=OI['green'], lw=0.8, capsize=1.5)
    d.text(x.ratio_hi + 0.04, y, f'{x.ratio_forms:.2f} ({x.ratio_lo:.2f} to {x.ratio_hi:.2f})', va='center', fontsize=6); labs.append(f'Forms, {kn[1]} traits\n({int(x.n_a):,} and {int(x.n_b):,} species)')
d.axvline(1, color='0.5', lw=0.5, ls=':'); d.set_xlim(0.8, 2.15); d.set_ylim(-0.6, 3.6); d.set_yticks([3, 2, 1, 0]); d.set_yticklabels(labs, fontsize=6.5)
d.set_xlabel('Wet tropics relative to temperate zone'); letter(d, 'd', -0.85)
fig.savefig('fig-rules.pdf'); fig.savefig('fig-rules.png', dpi=300)
for lab, ao, oc, sim in rows: print(lab.replace('\n', ' '), ao, oc, sim)
for it in items: print(it[0].replace('\n', ' '), it[1])
print(P.loc[['k4', 'k6', 'k8'], ['n_a', 'n_b', 'rarefied_to', 'ratio_forms', 'ratio_lo', 'ratio_hi']], rich)
print('zones', pd.Series(zone).value_counts().to_dict())
