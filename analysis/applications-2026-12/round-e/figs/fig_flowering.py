"""Figure 3 (fig-flowering): response of flowering to temperature. Every number is read from a table file:
a  sens/results_by/linear_bins.tsv (binned means), sens/results_by/linear.tsv (slope, block-by-year interval), sens/results/cells.tsv (map;
   2-degree cells, control 'main'), land mask from sens/data/cru2_tmp.npy
b  herb/pheno_results.tsv, herb/pheno_status.tsv, herb/pheno_status_periods.tsv
c  sens/results_by/linear.tsv
d  sens/results_by/winter.tsv (term aTwin)
e  sens/results_by/season.tsv; fruit/r05_paired.tsv, r04_npn.tsv, r08_cnc.tsv
All estimates are plotted as advance (minus the coefficient of the table). Run: ~/tmp/paper-d/flowering/venv/bin/python fig_flowering.py"""
import pandas as pd, numpy as np
from style import *

rd = lambda p: pd.read_csv(E + '/' + p, sep='\t')
fig = figure(183)
zero = lambda ax, horizontal=True: (ax.axhline if horizontal else ax.axvline)(0, color=ZERO, lw=0.5, zorder=0)

# ---------------------------------------------------------------- a
letter(fig, 1, 1, 'a')
a = axmm(fig, 15, 5, 58, 44)
B = rd('sens/results_by/linear_bins.tsv'); B = B[B.region == 'N 30-65']; L = rd('sens/results_by/linear.tsv').set_index('test'); s = L.loc['N 30-65 | linear slope']
xx = np.array([B.d.min() - 0.1, B.d.max() + 0.1]); a.plot(xx, s.est * xx, color=PLANT, lw=0.9, zorder=2)
a.plot(B.d, B.onset, 'o', ms=3.2, mfc=PLANT, mec='white', mew=0.4, zorder=3)
zero(a); zero(a, False); a.set_xlabel('Temperature of the three months before onset,\nrelative to the mean of the species in the cell (°C)'); a.set_ylabel('Flowering onset relative to the mean (days)')
a.text(0.97, 0.95, f'{-s.est:.2f} days earlier per °C\n({-s.hi:.2f} to {-s.lo:.2f})\n{int(s.species):,} species, {int(s.units):,} units', transform=a.transAxes, ha='right', va='top', fontsize=6.5, color=INK, linespacing=1.25)
a.text(0.03, 0.04, '30 to 65° N', transform=a.transAxes, fontsize=6.5, color=GREY)
m = axmm(fig, 90, 6, 91, 41)
land = ~np.isnan(np.load(E + '/sens/data/cru2_tmp.npy')[0]); ex, ey = np.arange(-180, 181, 2), np.arange(-90, 91, 2)
m.pcolormesh(ex, ey, np.where(land, 1.0, np.nan), cmap='Greys', vmin=0, vmax=7, rasterized=True)
C = rd('sens/results/cells.tsv'); C = C[(C['size'] == 2) & (C.control == 'main')]; M = np.full((90, 180), np.nan); M[((C.lat - 1) / 2 + 45).astype(int), ((C.lon - 1) / 2 + 90).astype(int)] = -C.est
pc = m.pcolormesh(ex, ey, M, cmap='PuOr', vmin=-8, vmax=8, rasterized=True); m.set_xlim(-170, 180); m.set_ylim(-50, 72)
m.set_xticks([-120, -60, 0, 60, 120]); m.set_xticklabels(['120° W', '60° W', '0°', '60° E', '120° E']); m.set_yticks([-30, 0, 30, 60]); m.set_yticklabels(['30° S', '0°', '30° N', '60° N'])
for sp in m.spines.values(): sp.set_visible(False)
m.tick_params(length=0)
cax = m.inset_axes([0.03, 0.30, 0.20, 0.035]); cb = fig.colorbar(pc, cax=cax, orientation='horizontal'); cb.set_ticks([-8, -4, 0, 4, 8]); cb.ax.tick_params(labelsize=6, length=1.5); cb.outline.set_linewidth(0.3)
cax.set_title('Advance of onset\n(days per °C)', fontsize=6, pad=2)
m.text(0.03, 0.03, f'{len(C)} cells,\nadvance in {100 * (C.est < 0).mean():.0f}%', transform=m.transAxes, fontsize=6.5, color=INK, linespacing=1.15)

# ---------------------------------------------------------------- c (linearity)
letter(fig, 82, 62, 'c')
b = axmm(fig, 96, 66, 31, 40); b2 = axmm(fig, 139, 66, 41, 40)
for i, k in enumerate(['coolest third of years', 'middle third', 'warmest third']):
    r = L.loc['N 30-65 | three segments: slope in the ' + k]; pt(b, i, -r.est, -r.hi, -r.lo, PLANT, horizontal=False); b.text(i + 0.13, -r.est, f'{-r.est:.2f}', fontsize=6, va='center', color=INK)
b.set_xticks(range(3)); b.set_xticklabels(['Coolest', 'Middle', 'Warmest']); b.set_xlim(-0.5, 2.6); b.set_ylim(0, 5); b.set_xlabel('Third of the years of a species\nin a cell, by temperature'); b.set_ylabel('Advance of flowering onset (days per °C)')
for i, k in enumerate(['three segments: warmest minus coolest third', 'change of slope in 2018-2025']):
    r = L.loc['N 30-65 | ' + k]; pt(b2, i, r.est, r.lo, r.hi, PLANT, horizontal=False, marker='D', ms=3.2); b2.text(i + 0.14, r.est + 0.22, f'{r.est:.2f}', fontsize=6, va='center', color=INK)
zero(b2); b2.set_xticks(range(2)); b2.set_xticklabels(['Warmest\nminus coolest\nthird', '2018–2025\nminus\n2008–2017']); b2.set_xlim(-0.6, 1.6); b2.set_ylim(-2.5, 2.5); b2.set_ylabel('Decline of the advance (days per °C)', labelpad=1)

# ---------------------------------------------------------------- d (cold season)
letter(fig, 1, 126, 'd')
c = axmm(fig, 15, 130, 58, 38); Wn = rd('sens/results_by/winter.tsv'); Wn = Wn[Wn.term == 'aTwin'].set_index('test')
bins = [(-40, -10), (-10, -5), (-5, 0), (0, 5), (5, 10), (10, 15)]
for suffix, off, mk, filled, lab in [('', -0.2, 'o', True, 'All species'), (' | herb (flora value)', 0.0, 's', False, 'Herbs'), (' | woody (flora value)', 0.2, '^', False, 'Woody species')]:
    for i, (lo, hi) in enumerate(bins):
        r = Wn.loc[f'N | cold-season mean {lo} to {hi} C{suffix}']
        if np.isfinite(r.est): pt(c, i + off, -r.est, -r.hi, -r.lo, PLANT, horizontal=False, marker=mk, filled=filled, ms=3.4)
    j = {'All species': 0, 'Herbs': 1, 'Woody species': 2}[lab]; c.plot([0.03], [0.93 - 0.075 * j], mk, ms=3.4, mfc=PLANT if filled else 'white', mec=PLANT, mew=0.8, transform=c.transAxes); c.text(0.06, 0.93 - 0.075 * j, lab, transform=c.transAxes, va='center', fontsize=6.5)
zero(c); c.set_xticks(range(6)); c.set_xticklabels(['< −10', '−10 to −5', '−5 to 0', '0 to 5', '5 to 10', '10 to 15']); c.set_xlim(-0.6, 5.6); c.set_ylim(-1.2, 5.4)
c.set_xlabel('Mean temperature of the cold season (°C)'); c.set_ylabel('Advance of flowering onset per °C\nof cold-season warming (days)')

# ---------------------------------------------------------------- e (season and fruit)
letter(fig, 78, 126, 'e')
d = axmm(fig, 91, 130, 39, 38); d2 = axmm(fig, 142, 130, 38, 38)
S = rd('sens/results_by/season.tsv').set_index('test'); P = rd('fruit/r05_paired.tsv').set_index('test'); labs = []
for i, (k, lab) in enumerate([('onset (10th percentile)', 'Onset'), ('peak (median)', 'Peak'), ('end (90th percentile)', 'End')]):
    r = S.loc[f'N 30-65 | {k} | temperature before onset']; pt(d, i, -r.est, -r.hi, -r.lo, PLANT, horizontal=False); d.text(i + 0.16, -r.est, f'{-r.est:.1f}', fontsize=6, va='center'); labs.append(lab); n1 = int(r.species)
for i, (k, lab) in enumerate([('flowering onset ~ T before flowering', 'First\nflowers'), ('fruiting onset ~ T before flowering', 'First\nfruit')]):
    r = P.loc['N 30-65: ' + k]; pt(d, i + 3.5, -r.T_fl, -r.T_fl_hi, -r.T_fl_lo, PLANT, horizontal=False, marker='s', ms=3.3); d.text(i + 3.66, -r.T_fl, f'{-r.T_fl:.2f}', fontsize=6, va='center'); labs.append(lab); n2 = int(r.species)
d.set_xticks([0, 1, 2, 3.5, 4.5]); d.set_xticklabels(labs); d.set_xlim(-0.5, 5.3); d.set_ylim(0, 5); d.set_ylabel('Advance per °C before\nflowering onset (days)')
d.text(1, 4.75, f'Flowering season\n{n1:,} species', ha='center', va='top', fontsize=6, color=GREY); d.text(4.1, 4.75, f'Same units\n{n2:,} species', ha='center', va='top', fontsize=6, color=GREY); d.axvline(2.85, color=ZERO, lw=0.5)
N = rd('fruit/r04_npn.tsv').set_index('test'); K = rd('fruit/r08_cnc.tsv').set_index('test'); xl = []
for i, (T, pre, lab) in enumerate([(N, 'NPN any fruit, bracket 14 d: ', 'USA-NPN,\nfirst fruit'), (N, 'NPN ripe fruit, bracket 14 d: ', 'USA-NPN,\nripe fruit'), (K, 'CNC first ripe fruit: ', 'Reserves,\nripe fruit')]):
    one = T.loc[pre + 'interval ~ T before flowering']; two = T.loc[pre + 'interval ~ T before flowering + T after flowering month']
    pt(d2, i - 0.25, one.T_fl, one.T_fl_lo, one.T_fl_hi, GROUND, horizontal=False, marker='D', ms=3.0); pt(d2, i, two.T_fl, two.T_fl_lo, two.T_fl_hi, GROUND, horizontal=False, marker='o')
    pt(d2, i + 0.25, two.T_after, two.T_after_lo, two.T_after_hi, GROUND, horizontal=False, marker='o', filled=False); xl.append(f'{lab}\n{int(one.species)} species')
zero(d2); d2.set_xticks(range(3)); d2.set_xticklabels(xl, fontsize=5.6); d2.set_xlim(-0.6, 2.6); d2.set_ylim(-3.8, 5.2); d2.set_ylabel('Change of the interval from first\nflower to first fruit (days per °C)', labelpad=1)
for j, (mk, filled, lab) in enumerate([('D', True, '°C before flowering, single term'), ('o', True, '°C before flowering, joint model'), ('o', False, '°C after flowering, joint model')]):
    d2.plot([0.05], [0.95 - 0.075 * j], mk, ms=3.0 if mk == 'D' else 3.4, mfc=GROUND if filled else 'white', mec=GROUND, mew=0.8, transform=d2.transAxes); d2.text(0.10, 0.95 - 0.075 * j, lab, transform=d2.transAxes, va='center', fontsize=6)

# ---------------------------------------------------------------- b (herbarium sheets)
letter(fig, 1, 62, 'b')
e = axmm(fig, 33, 66, 42, 47); H = rd('herb/pheno_results.tsv').set_index('test'); Sp = rd('herb/pheno_status_periods.tsv').set_index('test')
St = rd('herb/pheno_status.tsv'); St = St[(St.negatives == 'sterile or bud') & (St.side == 'before the mean day')].set_index('band')
rows = [('h', '30 to 65° N'), ('p', 'Photographs, median day', H.loc['photographs 2008-2025 | N 30-65 | all species | med (units = species x cell x year)'], None)]
for band, head in [('N 30-65', None), ('S 23-60', 'Australia')]:
    if head: rows.append(('h', head))
    rows.append(('s', 'Sheets, all years', H.loc[f'labels | {band} | all years'], St.loc[band]))
    rows += [('s', lab, H.loc[f'labels | {band} | {k}'], Sp.loc[f'{band} | {k}']) for k, lab in [('before 1950', 'Before 1950'), ('1950-1989', '1950–1989'), ('1990 onward', '1990 onward')]]
y = 0; yt, yl = [], []; ne = {'day': [], 'status': []}
for row in rows:
    if row[0] == 'h':
        y += 0.35; e.text(-0.03, y, row[1], transform=e.get_yaxis_transform(), ha='right', va='center', fontsize=6.5, fontweight='bold'); y += 1; continue
    kind, lab, r, t = row
    if kind == 'p': pt(e, -r.anomT, y, -r.anomT_hi, -r.anomT_lo, PHOTO, marker='s')
    else:
        pt(e, -r.anomT, y - 0.19, -r.anomT_hi, -r.anomT_lo, SHEET, marker='o', ms=3.3); pt(e, -t.days_per_C, y + 0.19, -t.days_hi, -t.days_lo, SHEET, marker='D', ms=2.9, filled=False)
        ne['day'].append(int(r.species)); ne['status'].append(int(t.species))
    yt.append(y); yl.append(lab); y += 1
e.plot([0, 0], [0.9, y - 0.4], color=ZERO, lw=0.5, zorder=0); e.set_yticks(yt); e.set_yticklabels(yl, fontsize=6.5); e.set_ylim(y - 0.4, -1.9); e.set_xlim(-5.6, 8.8); e.set_xticks([-4, -2, 0, 2, 4, 6, 8]); e.tick_params(axis='y', length=0); e.set_xlabel('Advance of flowering (days per °C)')
for k, (mk, filled, lab) in enumerate([('o', True, 'Sheets, day of collection'), ('D', False, 'Sheets, in flower at a given date')]):
    e.plot([0.04], [0.965 - 0.062 * k], mk, ms=3.3 if mk == 'o' else 2.9, mfc=SHEET if filled else 'white', mec=SHEET, mew=0.8, transform=e.transAxes); e.text(0.09, 0.965 - 0.062 * k, lab, transform=e.transAxes, va='center', fontsize=6.5)
print('e species', {k: (min(v), max(v)) for k, v in ne.items()}, ne)
save(fig, 'fig-flowering')
