"""Figure 4 (fig-consumers): consumers against their plants. Every number is read from a table file:
a, b  insects/results_lep.tsv and insects/results_bee_obs.tsv (analysis 'pair'; y = gap, i_rel, p_rel; model 'base', for bees 'mean interval within 30 d');
      birds/r_pairs.tsv (measure a50, stratum 'arrival step >= 0.8')
c     insects/bms_results.tsv
d     birds/r_alone.tsv (strata 'spring dates only (day 45-200): migrant, winters south/north of 22 N', controls 'standard')
Sensitivities are plotted as advance (minus the coefficient of the table); the change of the interval keeps the sign of the table.
Run: ~/tmp/paper-d/flowering/venv/bin/python fig_consumers.py"""
import pandas as pd, numpy as np
from style import *

rd = lambda p: pd.read_csv(E + '/' + p, sep='\t')
fig = figure(129)
R = pd.concat([rd('insects/results_lep.tsv'), rd('insects/results_bee_obs.tsv')]); R = R[R.analysis == 'pair']
def ins(subset, model):
    g = R[(R.subset == subset) & (R.model == model)].set_index('y')
    return dict(gap=tuple(g.loc['gap', ['est', 'lo', 'hi']]), cons=tuple(-g.loc['i_rel', ['est', 'hi', 'lo']]), plant=tuple(-g.loc['p_rel', ['est', 'hi', 'lo']]), n=(int(g.loc['gap', 'insects']), int(g.loc['gap', 'plants'])))
bp = rd('birds/r_pairs.tsv'); bp = bp[(bp.measure == 'a50') & (bp.stratum == 'arrival step >= 0.8')].iloc[0]
G = [('Butterflies and moths,\nlarval host plants', ins('Lepidoptera, host plant', 'base'), INSECT, 'o', 'insect'), ('Butterflies and moths,\nflowers visited', ins('Lepidoptera, flower visit', 'base'), INSECT, 's', 'insect'),
     ('Bees and flowers,\npairs within 30 days', ins('bees, flower visit', 'mean interval within 30 d'), INSECT, '^', 'bee'), ('Hoverflies,\nflowers visited', ins('hoverflies, flower visit', 'base'), INSECT, 'D', 'hoverfly'),
     ('Migrant birds,\nflowers visited', dict(gap=(bp.interval, bp.interval_lo, bp.interval_hi), cons=(-bp.bird, -bp.bird_hi, -bp.bird_lo), plant=(-bp.plant, -bp.plant_hi, -bp.plant_lo), n=(int(bp.birds), int(bp.plants))), BIRD, 'o', 'bird')]

# ---------------------------------------------------------------- a
letter(fig, 1, 1, 'a')
a = axmm(fig, 50, 6, 46, 48); a.axvline(0, color=ZERO, lw=0.5, zorder=0); yl = []
for i, (lab, g, col, mk, unit) in enumerate(G):
    e, lo, hi = g['gap']; pt(a, e, i, lo, hi, col, marker=mk, ms=3.8 if mk != 'D' else 3.3); a.text(hi + 0.15, i, f'{e:.2f}'.replace('-', '−'), va='center', fontsize=6, color=INK)
    yl.append(f"{lab}\n{g['n'][0]:,} species, {g['n'][1]:,} plants")
a.set_yticks(range(5)); a.set_yticklabels(yl, fontsize=6.2, linespacing=1.1); a.set_ylim(4.6, -1.0); a.text(-0.15, -0.72, 'consumer\nadvances more', ha='right', va='center', fontsize=6, color=GREY, linespacing=1.05); a.text(0.15, -0.72, 'plants\nadvance more', ha='left', va='center', fontsize=6, color=GREY, linespacing=1.05); a.set_xlim(-3.4, 5.6); a.tick_params(axis='y', length=0)
a.set_xlabel('Change of the interval from flowering onset\nto consumer onset (days per °C)')

# ---------------------------------------------------------------- b
letter(fig, 101, 1, 'b')
b = axmm(fig, 122, 6, 48, 48); b.plot([0, 6.5], [0, 6.5], color=LINE, lw=0.6, ls=(0, (3, 2)), zorder=1); b.text(1.0, 1.12, 'equal advance', rotation=45, rotation_mode='anchor', ha='left', va='bottom', fontsize=6, color=GREY)
where = [(-0.9, 1.0, 'right'), (0.85, -1.35, 'left'), (0.75, -0.55, 'left'), (-0.9, 0.75, 'right'), (0.0, 0.8, 'center')]
for (lab, g, col, mk, unit), (dx, dy, ha) in zip(G, where):
    x, xlo, xhi = g['plant']; y, ylo, yhi = g['cons']; b.plot([xlo, xhi], [y, y], color=col, lw=0.7, zorder=2); b.plot([x, x], [ylo, yhi], color=col, lw=0.7, zorder=2)
    b.plot([x], [y], mk, ms=3.8 if mk != 'D' else 3.3, mfc=col, mec='white', mew=0.4, zorder=3)
    b.annotate(lab.split(',')[0].replace('Bees and flowers', 'Bees').replace('Butterflies and moths', 'Butterflies and moths,\n' + ('host plants' if mk == 'o' else 'flowers')), xy=(x, y), xytext=(x + dx, y + dy), fontsize=6, ha=ha, va='center', color=INK, linespacing=1.05,
               arrowprops=dict(arrowstyle='-', lw=0.4, color=LINE, shrinkA=1, shrinkB=3))
b.set_xlim(0, 6.5); b.set_ylim(0, 6.5); b.set_xticks(range(7)); b.set_yticks(range(7))
b.set_xlabel('Advance of flowering onset of the plants (days per °C)'); b.set_ylabel('Advance of consumer onset (days per °C)')

# ---------------------------------------------------------------- c
letter(fig, 1, 73, 'c')
c = axmm(fig, 15, 77, 62, 38); M = rd('insects/bms_results.tsv'); xl = []
for i, (sub, q, lab) in enumerate([('all units', '10th percentile', 'Onset,\nall schemes'), ('all units', 'median day', 'Median day,\nall schemes'), ('Sweden cells', '10th percentile', 'Onset,\nSweden')]):
    g = M[(M.subset == sub) & (M.quantity == q)].set_index('test')
    for k, off, filled in [('transect: days per degree C', -0.13, True), ('opportunistic: days per degree C', 0.13, False)]:
        r = g.loc[k]; pt(c, i + off, -r.est, -r.hi, -r.lo, INSECT, horizontal=False, filled=filled); c.text(i + off + (-0.09 if filled else 0.09), -r.est, f'{-r.est:.2f}', fontsize=6, va='center', ha='right' if filled else 'left')
    xl.append(f'{lab}\n{int(r.species)} species')
c.set_xticks(range(3)); c.set_xticklabels(xl); c.set_xlim(-0.6, 2.6); c.set_ylim(0, 7.6); c.set_ylabel('Advance of butterfly flight\n(days per °C)')
for j, (filled, lab) in enumerate([(True, 'Transect counts'), (False, 'Opportunistic records')]):
    c.plot([0.04], [0.95 - 0.085 * j], 'o', ms=3.6, mfc=INSECT if filled else 'white', mec=INSECT, mew=0.8, transform=c.transAxes); c.text(0.07, 0.95 - 0.085 * j, lab, transform=c.transAxes, va='center', fontsize=6.5)

# ---------------------------------------------------------------- d
letter(fig, 93, 73, 'd')
d = axmm(fig, 108, 77, 72, 38); A = rd('birds/r_alone.tsv'); A = A[A.controls == 'standard']; ns = {}
for j, (st, filled, lab) in enumerate([('spring dates only (day 45-200): migrant, winters south of 22 N', True, 'Winter south of 22° N'), ('spring dates only (day 45-200): migrant, winters north of 22 N', False, 'Winter further north')]):
    for i, m in enumerate(['q10', 'sq10', 'a50', 'alog', 'amean']):
        r = A[(A.measure == m) & (A.stratum == st)].iloc[0]; pt(d, i + (-0.12 if filled else 0.12), -r.est, -r.hi, -r.lo, BIRD, horizontal=False, filled=filled); ns.setdefault(lab, []).append(int(r.species))
    n = ns[lab]; d.plot([0.04], [0.95 - 0.085 * j], 'o', ms=3.6, mfc=BIRD if filled else 'white', mec=BIRD, mew=0.8, transform=d.transAxes)
    d.text(0.07, 0.95 - 0.085 * j, f'{lab} ({min(n)} species)' if min(n) == max(n) else f'{lab} ({min(n)} to {max(n)} species)', transform=d.transAxes, va='center', fontsize=6.5)
d.axhline(0, color=ZERO, lw=0.5, zorder=0); d.set_xticks(range(5)); d.set_xticklabels(['First\nrecords', 'Share,\n10th percentile', 'Arrival\nstep', 'Logistic\nfit', 'Mean day\nnear arrival']); d.set_xlim(-0.6, 4.6); d.set_ylim(-0.3, 1.75)
d.set_ylabel('Advance of spring arrival\n(days per °C)'); d.set_xlabel('Measure of arrival')
save(fig, 'fig-consumers')
for lab, g, *_ in G: print(lab.replace('\n', ' '), {k: tuple(round(float(v), 2) for v in g[k]) for k in ('gap', 'cons', 'plant')}, g['n'])
print(ns)
