#!/usr/bin/env python
"""H6: (a) flower colour shares against latitude within families; (b) red and tubular flowers against the richness of
specialised flower birds, and North America against Europe and temperate Asia within genera.
Output out/colour_models.tsv, out/colour_bands.tsv, out/colour_pairs.tsv"""
import warnings, numpy as np, pandas as pd
from lib import fit_logit, strat
warnings.filterwarnings('ignore'); rng = np.random.default_rng(3)
M = pd.read_parquet('data/species2.parquet'); A = pd.read_parquet('data/areas.parquet')
B = pd.read_csv('out/birds_by_country.tsv', sep='\t').replace(-1, np.nan); B['birds'] = B[['Trochilidae', 'Nectariniidae', 'Meliphagidae']].sum(axis=1, min_count=3)
B['lbirds'] = np.log10(B.birds + 1); B['lhum'] = np.log10(B.Trochilidae + 1)
M = M.join(A.merge(B, on='area', how='left').groupby('taxon')[['lbirds', 'lhum', 'birds']].mean())
M['lat10'] = M.abslat / 10; M['src'] = M.fl_colour_src.fillna('').str.split(r'[|,;]').str[0]
M['fl_bluepurple'] = ((M.fl_blue + M.fl_purple) > 0).astype(float).where(M.fl_colour.notna())
M['fl_redor'] = ((M.fl_red + M.fl_orange) > 0).astype(float).where(M.fl_colour.notna())
for c in ('white', 'yellow', 'red', 'blue', 'purple', 'pink', 'green'): M['ph_' + c] = (M.ph_colour == c).astype(float).where(M.ph_colour.notna())
M['ph_bluepurple'] = M.ph_colour.isin(['blue', 'purple']).astype(float).where(M.ph_colour.notna())
M['ph_redor'] = M.ph_colour.isin(['red', 'orange']).astype(float).where(M.ph_colour.notna())
M['woodyx'] = M.fl_woody.fillna(M.cu_woody).fillna(M.wc_woody)
rows = []
def run(d, y, xs, fes, tag, sub):
    try: r = fit_logit(d, y, xs, fes)
    except Exception as e: print('fail', tag, sub, y, e); return
    for q in r: q.update(model=tag, subset=sub); rows.append(q)
    print(tag, sub, y, r[0]['n'] if r else 0, ' '.join(f"{q['term']}={q['OR']:.2f}({q['OR_lo']:.2f},{q['OR_hi']:.2f})" for q in r), flush=True)
    pd.DataFrame(rows).to_csv('out/colour_models.tsv', sep='\t', index=False, float_format='%.4f')
CONT = ['AFRICA', 'ASIA-TEMPERATE', 'ASIA-TROPICAL', 'EUROPE', 'NORTHERN AMERICA', 'SOUTHERN AMERICA', 'AUSTRALASIA']
# (a) latitude
for layer, fes in (('fl', ['family', 'src']), ('ph', ['family'])):
    for c in ('white', 'yellow', 'bluepurple', 'pink', 'red', 'green'):
        y = f'{layer}_{c}'
        run(M, y, ['lat10'], fes, 'a1 latitude', 'all')
        run(M, y, ['lat10', 'logmap'], fes, 'a2 latitude + rain', 'all')
        run(M, y, ['lat10', 'logmap', 'elev'], fes, 'a3 latitude + rain + elevation', 'all')
        run(M, y, ['lat10', 'logmap'], [f for f in fes if f != 'family'] or [], 'a4 no family effect', 'all') if layer == 'fl' else None
        run(M[M.woodyx == 0], y, ['lat10', 'logmap'], fes, 'a2 latitude + rain', 'herbaceous')
        run(M[M.lat > 0], y, ['lat10', 'logmap'], fes, 'a2 latitude + rain', 'northern hemisphere')
        run(M[M.lat < 0], y, ['lat10', 'logmap'], fes, 'a2 latitude + rain', 'southern hemisphere')
        if c in ('white', 'yellow', 'bluepurple'):
            for ct in CONT: run(M[(M.continent == ct) & (M.n_continents == 1)], y, ['lat10', 'logmap'], fes, 'a2 latitude + rain', ct)
# shares by latitude band, flora values, standardised to the family mix of all species with a colour
bands = []
M['band'] = pd.cut(M.abslat, [0, 10, 20, 30, 40, 50, 60, 90], labels=['0-10', '10-20', '20-30', '30-40', '40-50', '50-60', '60+'], include_lowest=True)
for layer in ('fl', 'ph'):
    key = f'{layer}_white'; d = M[M[key].notna() & M.band.notna()]
    for c in ('white', 'yellow', 'bluepurple', 'pink', 'red', 'green'):
        y = f'{layer}_{c}'; fam_mean = d.groupby('family')[y].transform('mean'); tot = d[y].mean()
        for b, g in d.groupby('band', observed=True):
            bands.append(dict(layer=layer, colour=c, band=b, n=len(g), share=g[y].mean(), share_family_adjusted=tot + (g[y] - fam_mean.loc[g.index]).mean()))
pd.DataFrame(bands).to_csv('out/colour_bands.tsv', sep='\t', index=False, float_format='%.4f')
# (b) flower birds
for layer, fes in (('fl', ['family', 'src']), ('ph', ['family'])):
    for c in ('red', 'redor', 'tubular', 'white'):
        y = f'{layer}_{c}'
        if y not in M: continue
        run(M, y, ['lbirds'], fes, 'b1 flower birds', 'all')
        run(M, y, ['lbirds', 'logmap', 'mat'], fes, 'b2 flower birds + climate', 'all')
        run(M, y, ['lbirds', 'logmap', 'mat', 'lat10'], fes, 'b3 flower birds + climate + latitude', 'all')
        run(M[M.continent.isin(['NORTHERN AMERICA', 'SOUTHERN AMERICA']) & (M.n_continents == 1)], y, ['lhum', 'logmap', 'mat'], fes, 'b4 hummingbirds + climate', 'Americas')
        run(M[~M.continent.isin(['NORTHERN AMERICA', 'SOUTHERN AMERICA'])], y, ['lbirds', 'logmap', 'mat'], fes, 'b2 flower birds + climate', 'Old World and Australasia')
        run(M[M.woodyx == 0], y, ['lbirds', 'logmap', 'mat'], fes, 'b2 flower birds + climate', 'herbaceous')
# genera shared by North America and Europe / temperate Asia; species confined to one side
A['side'] = A.continent.map({'NORTHERN AMERICA': 'NA', 'EUROPE': 'EU', 'ASIA-TEMPERATE': 'EU'}).fillna('other')
side = A.groupby('taxon').side.agg(lambda s: '|'.join(sorted(set(s))))
pairs = []
for name, lo in (('all latitudes', 0), ('range centre above 30 deg', 30)):
    D = M.join(side.rename('side')); D = D[D.side.isin(['NA', 'EU']) & (D.abslat >= lo)].copy(); D['isl'] = (D.side == 'NA').astype(int)
    for y in ('fl_red', 'fl_redor', 'fl_tubular', 'fl_white', 'fl_yellow', 'fl_bluepurple', 'ph_red', 'ph_redor', 'ph_tubular', 'ph_white', 'ph_yellow', 'ph_bluepurple', 'fl_opposite'):
        for level in ('genus', 'family'):
            r = strat(D, y, level, 1, rng)
            if r: r.update(contrast='North America (1) against Europe and temperate Asia (0)', subset=name, trait=y, within=level); pairs.append(r); print(name, y, level, {k: round(v, 3) if isinstance(v, float) else v for k, v in r.items() if k in ('strata', 'n_1', 'n_0', 'mean_1', 'mean_0', 'OR', 'OR_lo', 'OR_hi', 'p_perm')}, flush=True)
pd.DataFrame(pairs).to_csv('out/colour_pairs.tsv', sep='\t', index=False, float_format='%.4f')
