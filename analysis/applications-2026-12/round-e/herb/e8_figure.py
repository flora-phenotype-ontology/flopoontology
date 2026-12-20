"""Figure panels: (a) days per degree C from sheets by period and from photographs, northern temperate band;
(b) rain effect by region, sheets against photographs.  183 mm wide, 7 pt sans serif."""
import pandas as pd, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.size': 7, 'font.family': 'sans-serif', 'axes.linewidth': 0.5, 'xtick.major.width': 0.5, 'ytick.major.width': 0.5, 'pdf.fonttype': 42})
r = pd.read_csv('pheno_results.tsv', sep='\t').set_index('test'); ph = pd.read_csv('/home/leechuck/tmp/paper-d/climq/d_results.tsv', sep='\t').set_index('subset')
BL, OR, GR, VE = '#0072B2', '#D55E00', '#666666', '#009E73'
fig = plt.figure(figsize=(183 / 25.4, 80 / 25.4)); ax = [fig.add_axes([0.285, 0.17, 0.19, 0.76]), fig.add_axes([0.77, 0.17, 0.21, 0.62])]
st = pd.read_csv('pheno_status.tsv', sep='\t'); st = st[(st.negatives == 'sterile or bud') & (st.side == 'before the mean day')].set_index('band')
def R(key): x = r.loc[key]; return x.anomT, x.anomT_lo, x.anomT_hi, int(x.species)
def S(band): x = st.loc[band]; return x.days_per_C, x.days_lo, x.days_hi, int(x.species)
A = [('North 30-65°', None, None),
     ('Photographs 2008-2025, onset', R('photographs 2008-2025 | N 30-65 | all species | q10 (units = species x cell x year)'), OR), ('Photographs 2008-2025, median day', R('photographs 2008-2025 | N 30-65 | all species | med (units = species x cell x year)'), OR),
     ('Sheets 1902-2024, collection day', R('labels | N 30-65 | all years'), BL), ('   before 1950', R('labels | N 30-65 | before 1950'), BL), ('   1950-1989', R('labels | N 30-65 | 1950-1989'), BL), ('   1990 onward', R('labels | N 30-65 | 1990 onward'), BL),
     ('Sheets, flowers found by the detector', R('detector only (balanced threshold) | N 30-65'), VE), ('Sheets, flowering status at a given date', S('N 30-65'), 'k'),
     ('Sterile sheets, collection day (control)', R('non-flowering | sterile or vegetative sheets, within 90 days of the mean flowering day'), GR),
     ('South 23-60° (Australia)', None, None), ('Sheets 1902-2024, collection day', R('labels | S 23-60 | all years'), BL), ('Sheets, flowering status at a given date', S('S 23-60'), 'k')]
y = 0; yt = []; yl = []
for lab, v, col in A:
    if v is not None:
        ax[0].errorbar(v[0], y, xerr=[[v[0] - v[1]], [v[2] - v[0]]], fmt='o', ms=3.5, color=col, lw=0.9, capsize=1.5)
        ax[0].text(1.02, y, f'{v[3]:,} spp.', transform=ax[0].get_yaxis_transform(), va='center', fontsize=6, color=GR)
    yt.append(y); yl.append(lab); y -= 1
ax[0].axvline(0, color='k', lw=0.5); ax[0].set_yticks(yt); ax[0].set_yticklabels(yl); [t.set_fontweight('bold') for t, (l, v, c) in zip(ax[0].get_yticklabels(), A) if v is None]; ax[0].set_xlabel('Shift of flowering date (days per °C of the 3 preceding months)')
ax[0].spines[['top', 'right']].set_visible(False); fig.text(0.01, 0.95, 'a', fontsize=9, fontweight='bold')
B = [('North 30-65°', 'labels | N 30-65 | all years', 'N 30-65'), ('North 30-65°, under 500 mm', 'rain | N 30-65, under 500 mm', 'N 30-65, under 500 mm'), ('North 23-30°', 'labels | N 23-30 | all years', 'N 23-30'),
     ('South 23-60°, under 800 mm', 'rain | S 23-60, under 800 mm', 'S 23-60, under 800 mm'), ('South 23-60°, 800 mm or more', 'rain | S 23-60, 800 mm or more', 'S 23-60, 800 mm or more')]
y = 0; yt = []; yl = []
for lab, ks, kp in B:
    if ks in r.index:
        x = r.loc[ks]; ax[1].errorbar(x.anomP, y + 0.15, xerr=[[x.anomP - x.anomP_lo], [x.anomP_hi - x.anomP]], fmt='o', ms=3.5, color=BL, lw=0.9, capsize=1.5, label='Herbarium sheets 1902-2024' if y == 0 else None)
    if kp in ph.index:
        x = ph.loc[kp]; ax[1].errorbar(x.per_doubling_rain, y - 0.15, xerr=[[x.per_doubling_rain - x.P_lo], [x.P_hi - x.per_doubling_rain]], fmt='s', ms=3.2, color=OR, lw=0.9, capsize=1.5, label='Photographs 2008-2025' if y == 0 else None)
    yt.append(y); yl.append(lab); y -= 1
ax[1].axvline(0, color='k', lw=0.5); ax[1].set_yticks(yt); ax[1].set_yticklabels(yl); ax[1].set_xlabel('Shift of flowering date\n(days per doubling of rainfall)'); ax[1].legend(frameon=False, fontsize=6, loc='lower center', bbox_to_anchor=(0.1, 1.0), ncol=1)
ax[1].spines[['top', 'right']].set_visible(False); fig.text(0.55, 0.95, 'b', fontsize=9, fontweight='bold')
fig.savefig('fig_herb_phenology.pdf'); fig.savefig('fig_herb_phenology.png', dpi=300)
