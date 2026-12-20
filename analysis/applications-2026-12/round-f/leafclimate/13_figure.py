#!/usr/bin/env python
"""Figure: the leaf-margin rule on the regional floras of the world. 183 mm wide, 7 pt sans serif, Okabe-Ito colours.
Every plotted number is read from out/country_P.tsv, out/check_hemisphere_extratropics.tsv, out/regional_H4_ratio.tsv."""
import numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from lib import *
plt.rcParams.update({'font.size': 7, 'font.family': 'sans-serif', 'font.sans-serif': ['DejaVu Sans', 'Arial', 'Helvetica'], 'axes.linewidth': 0.5, 'xtick.major.width': 0.5, 'ytick.major.width': 0.5, 'pdf.fonttype': 42, 'axes.spines.top': False, 'axes.spines.right': False})
O = pd.read_csv('out/country_P.tsv', sep='\t'); O = O[O.group != 'Antarctic']; O['n_C'] = O.n_fl + O.n_un_C; O['n_F'] = O.n_fl
COL = {'north': '#0072B2', 'tropics': '#009E73', 'south': '#D55E00'}; MK = {'north': 'o', 'tropics': 's', 'south': '^'}; LAB = {'north': 'north of 23.5° N', 'tropics': 'tropics', 'south': 'south of 23.5° S'}
zone = lambda lat: np.where(lat > 23.5, 'north', np.where(lat < -23.5, 'south', 'tropics'))
fig, ax = plt.subplots(2, 2, figsize=(183 / 25.4, 130 / 25.4)); ax = ax.ravel(); fig.subplots_adjust(left=0.075, right=0.975, bottom=0.085, top=0.955, wspace=0.42, hspace=0.42)
def panel(a, g, est, title, wolfe=True):
    d = O[(O.growth == g) & O['P_' + est].notna() & (O['n_' + est] >= 30)].copy(); d['z'] = zone(d.lat)
    for z in ('north', 'tropics', 'south'):
        x = d[d.z == z]; a.scatter(x.mat, x['P_' + est], s=4 + np.minimum(x['n_' + est], 300) / 30, c=COL[z], marker=MK[z], alpha=0.65, linewidths=0, label=f'{LAB[z]} ({len(x)})')
    b = wls(d.mat.values, d['P_' + est].values, np.minimum(d['n_' + est].values, 300.)); xx = np.array([d.mat.min(), d.mat.max()]); a.plot(xx, b[0] + b[1] * xx, 'k-', lw=0.8)
    if wolfe: t = np.array([1.2, 29]); a.plot(t, (t - 1.141) / 30.6, color='0.45', ls='--', lw=0.7)
    a.set_xlim(-15, 30); a.set_ylim(0, 1.02); a.set_xlabel('Mean annual temperature of the botanical country (°C)'); a.set_ylabel('Share of species with untoothed leaves'); a.set_title(title, loc='left', fontsize=7, pad=3)
    a.text(0.03, 0.97, f'slope {b[1]:.3f} per °C, {len(d)} countries', transform=a.transAxes, va='top', fontsize=6.5)
    return d
panel(ax[0], 'tree', 'C', 'a  Dicot trees, flora values and photographs')
ax[0].legend(loc='lower right', fontsize=6, frameon=False, handletextpad=0.2, borderaxespad=0.3)
panel(ax[1], 'tree', 'F', 'b  Dicot trees, flora values only')
panel(ax[2], 'herb', 'C', 'c  Dicot herbs, flora values and photographs', wolfe=False)
ax[1].text(0.97, 0.05, 'dashed: Wolfe (1979) calibration\nsolid: fit to the countries', transform=ax[1].transAxes, ha='right', fontsize=6, color='0.25')
# d: offsets
H = pd.read_csv('out/check_hemisphere_extratropics.tsv', sep='\t'); H = H[H.growth == 'tree']
items = [('MAT', 'all three landmasses'), ('MAT, southern Africa alone', 'Africa'), ('MAT, southern Southern America alone', 'South America'), ('MAT, southern Australasia alone', 'Australasia'), ('MAT + log rain + cold-month min + seasonality', 'all three; winter cold,\nrain, seasonality held')]
EC = {'F': '#000000', 'C': '#CC79A7', 'PH': '#E69F00'}; EL = {'F': 'flora values', 'C': 'flora + photographs', 'PH': 'photographs'}
for i, (cov, lab) in enumerate(items):
    for j, est in enumerate(('F', 'C', 'PH')):
        r = H[(H.covariates == cov) & (H.estimator == est)]
        if len(r) == 0: continue
        r = r.iloc[0]; y = len(items) - 1 - i + (1 - j) * 0.22
        ax[3].errorbar(r.offset, y, xerr=[[r.offset - r.lo], [r.hi - r.offset]], fmt='o', ms=2.5, color=EC[est], lw=0.7, label=EL[est] if i == 0 else None)
ax[3].axvline(0, color='0.5', lw=0.5); ax[3].set_yticks(range(len(items))); ax[3].set_yticklabels([l for _, l in items][::-1], fontsize=6.5); ax[3].set_xlim(-0.02, 0.62)
ax[3].set_xlabel('Southern minus northern untoothed share, equal temperature'); ax[3].set_title('d  Dicot trees outside the tropics, 95% intervals', loc='left', fontsize=7, pad=3); ax[3].legend(fontsize=6, frameon=False, loc='lower right', handletextpad=0.2, borderaxespad=0.3)
fig.savefig('fig_leafclimate.pdf'); fig.savefig('fig_leafclimate.png', dpi=300); print('ok')
