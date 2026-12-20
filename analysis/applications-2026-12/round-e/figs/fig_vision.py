"""Figure 2 (fig-vision): image models. Every number is read from a table file:
a  vision/results/sanity.tsv (photograph model: subset 'training species'; sheet model: subset 'both media')
b  vision/results/lineage-image.tsv (set flora, model photo)
c  ~/tmp/paper-d/gaps/universe_coverage.tsv, coverage_counts.tsv (world) and region_coverage.tsv (South America, China)
d  macro/out/patterns.tsv (trait height, model latitude)
Run: ~/tmp/paper-d/flowering/venv/bin/python fig_vision.py"""
import pandas as pd, numpy as np
from style import *

D = os.path.expanduser('~/tmp/paper-d')
fig = figure(146)

# ---------------------------------------------------------------- a
S = pd.read_csv(E + '/vision/results/sanity.tsv', sep='\t')
refs = [('indep', 'Two regional floras agree'), ('austraits', 'AusTraits'), ('gift', 'GIFT, other sources'), ('try', 'TRY, measured datasets'), ('westafrica', 'West African matrix')]
a = axmm(fig, 40, 6, 44, 38); letter(fig, 1, 1, 'a')
for i, (k, lab) in enumerate(refs):
    p = S[(S.set == k) & (S.model == 'photo') & (S.subset == 'both media')].iloc[0]; s = S[(S.set == k) & (S.model == 'sheet') & (S.subset == 'both media')].iloc[0]
    a.plot([p.mean_ba, s.mean_ba], [i, i], color=ZERO, lw=0.8, zorder=1)
    a.plot([p.mean_ba], [i], 'o', ms=4.2, color=PHOTO, mec='white', mew=0.5, zorder=3); a.plot([s.mean_ba], [i], 's', ms=3.8, color=SHEET, mec='white', mew=0.5, zorder=3)
    hi, lo = max(p.mean_ba, s.mean_ba), min(p.mean_ba, s.mean_ba)
    a.text(hi + 0.012, i, f'{hi:.3f}', va='center', ha='left', fontsize=6, color=PHOTO if p.mean_ba >= s.mean_ba else SHEET)
    a.text(lo - 0.012, i, f'{lo:.3f}', va='center', ha='right', fontsize=6, color=SHEET if p.mean_ba >= s.mean_ba else PHOTO)
    refs[i] = (k, f'{lab}\n{int(p.traits)} traits, {int(p.species):,} species')
a.set_yticks(range(5)); a.set_yticklabels([r[1] for r in refs], linespacing=1.12); a.set_ylim(4.6, -1.1); a.set_xlim(0.5, 0.95)
a.set_xlabel('Balanced accuracy, genera absent from training'); a.tick_params(axis='y', length=0)
a.text(0.5, -0.75, ' Photographs', color='#b57c00', fontsize=6.5, ha='left', va='center', fontweight='bold'); a.text(0.95, -0.75, 'Herbarium sheets', color=SHEET, fontsize=6.5, ha='right', va='center', fontweight='bold')

# ---------------------------------------------------------------- c (coverage)
U = pd.read_csv(D + '/gaps/universe_coverage.tsv', sep='\t'); C = pd.read_csv(D + '/gaps/coverage_counts.tsv', sep='\t'); R = pd.read_csv(E + '/vision/r2/region_coverage_unique.tsv', sep='\t')   # every species once per region (r2/region_coverage_unique.py)
u = U[(U.trait == 'height') & (U.group == 'all')].iloc[0]; c = C[(C.trait == 'height') & (C.curated == 'GIFT+AusTraits+TRY(measured datasets)')].set_index('ours')
rows = [('World', 100 * u.curated / u.species, 100 * c.loc['A', 'union'] / u.species, 100 * c.loc['B', 'union'] / u.species)]
for nm, lab in [('SOUTHERN AMERICA', 'South America'), ('China', 'China')]:
    r = R[R.name == nm].iloc[0]; rows.append((lab, r.tmp_height_cur, r.tmp_height_A, r.tmp_height_B))
b = axmm(fig, 40, 61, 44, 23); letter(fig, 1, 56, 'c')
for i, (lab, cu, fl, al) in enumerate(rows):
    b.barh(i, cu, height=0.56, color=CURATED, lw=0); b.barh(i, fl - cu, left=cu, height=0.56, color=FLORA, lw=0); b.barh(i, al - fl, left=fl, height=0.56, color=PHOTO, lw=0)
    b.text(cu - 1.2, i, f'{cu:.0f}', va='center', ha='right', fontsize=6, color='white'); b.text(fl - 1.2, i, f'{fl:.0f}', va='center', ha='right', fontsize=6, color='white'); b.text(al + 1.2, i, f'{al:.0f}', va='center', ha='left', fontsize=6, color=INK)
b.set_yticks(range(3)); b.set_yticklabels([r[0] for r in rows]); b.set_ylim(2.5, -1.25); b.set_xlim(0, 100); b.tick_params(axis='y', length=0); b.set_xlabel('Accepted species with a plant height (%)')
b.text(0, -0.78, ' Curated', color=CURATED, fontsize=6.5, va='center', fontweight='bold'); b.text(42, -0.78, '+ flora values', ha='center', color=FLORA, fontsize=6.5, va='center', fontweight='bold'); b.text(100, -0.78, '+ predictions', color='#b57c00', fontsize=6.5, va='center', ha='right', fontweight='bold')

# ---------------------------------------------------------------- d
P = pd.read_csv(E + '/macro/out/patterns.tsv', sep='\t'); P = P[(P.trait == 'height') & (P.model == 'latitude') & (P.coef == 'per 10 deg latitude')].set_index('set')
items = [('curated', 'Curated values', CURATED, True), ('flora only', 'Flora values', FLORA, True), ('same species curated&flora: curated', 'Species in both: curated', CURATED, True),
         ('same species curated&flora: flora', 'Species in both: flora', FLORA, True), ('curated, reweighted', 'Curated, reweighted to\nall accepted species', CURATED, False), ('flora only, reweighted', 'Flora, reweighted to\nall accepted species', FLORA, False)]
d = axmm(fig, 40, 100, 44, 34); letter(fig, 1, 97, 'd'); labs = []
for i, (k, lab, col, filled) in enumerate(items):
    r = P.loc[k]; pt(d, -r.est, i, -r.hi, -r.lo, col, filled=filled); d.text(-r.lo + 0.008, i, f'{-r.est:.3f}', va='center', ha='left', fontsize=6, color=INK)
    labs.append(f'{lab}\n{int(r.n):,} species' if i < 4 else lab)
d.set_yticks(range(6)); d.set_yticklabels(labs, linespacing=1.05); d.set_ylim(5.6, -0.6); d.set_xlim(0.12, 0.40); d.tick_params(axis='y', length=0)
d.set_xlabel('Decline of log$_{10}$ plant height\nper 10° of absolute latitude')

# ---------------------------------------------------------------- b (lineage and image)
L = pd.read_csv(E + '/vision/results/lineage-image.tsv', sep='\t'); L = L[(L.set == 'flora') & (L.model == 'photo')]
names = {'substrate': 'Epiphytic or terrestrial', 'habit': 'Growth habit', 'life_span': 'Life span', 'posture': 'Posture', 'spines': 'Spines'}
t = L[L.trait != 'MEAN'].sort_values('image_gain', ascending=False).reset_index(drop=True); m = L[L.trait == 'MEAN'].iloc[0]
c = axmm(fig, 124, 6, 55, 128); letter(fig, 92, 1, 'b')
def bar(y, r):
    c.barh(y, r.family_ba, height=0.62, color='#c9c9c9', lw=0); c.barh(y, r.image_gain, left=r.family_ba, height=0.62, color=PHOTO, lw=0)
    c.plot([r.chance, r.chance], [y - 0.31, y + 0.31], color=INK, lw=0.9, zorder=4)
    c.plot([r.family_ba + r.gain_lo, r.family_ba + r.gain_hi], [y, y], color=INK, lw=0.7, zorder=5)
    c.text(r.model_ba + 0.035 if r.gain_hi > r.image_gain else r.model_ba + 0.02, y, f'+{r.image_gain:.2f}', va='center', ha='left', fontsize=6, color=INK)
bar(0, m)
for i, r in t.iterrows(): bar(i + 1.6, r)
yt = [0] + [i + 1.6 for i in range(len(t))]
c.set_yticks(yt); c.set_yticklabels(['Mean of 26 traits'] + [names.get(x, x.replace('_', ' ').capitalize()) for x in t.trait]); c.set_ylim(yt[-1] + 0.6, -2.0); c.set_xlim(0, 1.04); c.tick_params(axis='y', length=0)
c.get_yticklabels()[0].set_fontweight('bold'); c.set_xlabel('Balanced accuracy, genera held out')
c.text(m.family_ba / 2, -1.1, 'most common value\nof the family', color='#777777', fontsize=6.5, ha='center', va='center', fontweight='bold', linespacing=1.1)
c.text(m.family_ba + m.image_gain / 2 + 0.03, -1.1, 'gain from\nthe image', color='#b57c00', fontsize=6.5, ha='center', va='center', fontweight='bold', linespacing=1.1)
c.text(m.chance, 0.8, 'chance', fontsize=6, color=INK, ha='center', va='center')
save(fig, 'fig-vision')
for nm, cu, fl, al in rows: print('b', nm, round(cu, 1), round(fl, 1), round(al, 1))
