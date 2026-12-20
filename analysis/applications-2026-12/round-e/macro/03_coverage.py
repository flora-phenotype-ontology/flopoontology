#!/usr/bin/env python
"""Coverage per trait and layer by continent, region, latitude band, life form, range size, family; the composition of the
curated samples; dark species. -> out/coverage_*.tsv, out/dark_*.tsv, out/composition_height.tsv"""
from lib import *
M = load(); T = SIZES + CATS
M['trop'] = np.where(M.tropshare.isna(), 'no range', np.where(M.tropshare == 1, 'wholly tropical', np.where(M.tropshare == 0, 'wholly extratropical', 'both')))
def cov(by):
    out = []
    for key, d in M.groupby(by, dropna=False):
        r = dict(zip(by, key if isinstance(key, tuple) else (key,))); r['species'] = len(d)
        for t in T:
            cu = d['cu_' + t].notna() if 'cu_' + t in d else pd.Series(False, index=d.index); fl = d['fl_' + t].notna(); pr = d['pl_' + t].notna() | d['ph_' + t].notna()
            r[t + '_curated'] = cu.mean(); r[t + '_cur+flora'] = (cu | fl).mean(); r[t + '_all'] = (cu | fl | pr).mean()
        out.append(r)
    return pd.DataFrame(out)
for name, by in (('global', ['all']), ('continent', ['continent']), ('region', ['region']), ('band', ['band']), ('lifeform', ['lfclass']), ('range', ['rangeclass']), ('tropical', ['trop']),
                 ('trop_lifeform', ['trop', 'lfclass']), ('family', ['family'])):
    c = cov(by); c = c[c.species >= (200 if name == 'family' else 1)]
    c.to_csv(f'out/coverage_{name}.tsv', sep='\t', index=False, float_format='%.4f')
g = pd.read_csv('out/coverage_global.tsv', sep='\t').iloc[0]
print('global coverage (share of %d WCVP species)' % g.species)
for t in T: print(f'  {t:16s} curated {g[t+"_curated"]:.3f}  +flora {g[t+"_cur+flora"]:.3f}  all {g[t+"_all"]:.3f}')
# composition of the curated height sample against all species, by WCVP life form, within tropical / extratropical species
U = M[M.abslat.notna()]
rows = []
for zone, d in (('range mean latitude < 23.44', U[U.abslat < 23.44]), ('>= 23.44', U[U.abslat >= 23.44])):
    kn = d[d.lfclass != 'unknown']
    for lf, dd in kn.groupby('lfclass'):
        r = dict(zone=zone, lifeform=lf, species=len(dd), share_of_all=len(dd) / len(kn))
        for lay, m in (('curated', kn.cu_height.notna()), ('cur+flora', kn.cu_height.notna() | kn.fl_height.notna()), ('all', kn.cu_height.notna() | kn.fl_height.notna() | kn.pl_height.notna() | kn.ph_height.notna())):
            r['share_of_' + lay + '_height_sample'] = (m & (kn.lfclass == lf)).sum() / m.sum(); r['coverage_' + lay] = m[kn.lfclass == lf].mean()
        rows.append(r)
pd.DataFrame(rows).to_csv('out/composition_height.tsv', sep='\t', index=False, float_format='%.4f')
print(pd.DataFrame(rows).round(3).to_string())
# woody share of sampled vs all species by band, using the WCVP life form as the common yardstick
rows = []
for b, d in U[U.wc_woody.notna()].groupby('band'):
    r = dict(band=b, species=len(d), woody_all=d.wc_woody.mean())
    for t in ('height', 'leaf_area', 'seed_length'):
        for lay, m in (('curated', d['cu_' + t].notna()), ('cur+flora', d['cu_' + t].notna() | d['fl_' + t].notna()), ('all', d['cu_' + t].notna() | d['fl_' + t].notna() | d['pl_' + t].notna() | d['ph_' + t].notna())):
            r[f'woody_{t}_{lay}'] = d.wc_woody[m].mean(); r[f'n_{t}_{lay}'] = int(m.sum())
    rows.append(r)
pd.DataFrame(rows).to_csv('out/woody_share_of_samples.tsv', sep='\t', index=False, float_format='%.4f'); print(pd.DataFrame(rows).round(3).to_string())
# dark species: no record of any trait in any layer
M['dark'] = ~(M.any_cu | M.any_fl | M.any_pl | M.any_ph)
M['dark_size'] = ~np.any([M[l + '_' + t].notna() for t in SIZES for l in ('cu', 'fl', 'pl', 'ph') if l + '_' + t in M], axis=0)
print('dark (no trait record in any layer):', int(M.dark.sum()), 'of', len(M), '; no size value in any layer:', int(M.dark_size.sum()))
print('layers any-trait:', {k: int(M[k].sum()) for k in ('any_cu', 'any_fl', 'any_pl', 'any_ph')}, 'curated only', int((M.any_cu & ~(M.any_fl | M.any_pl | M.any_ph)).sum()))
for by in ('continent', 'region', 'family', 'lfclass', 'rangeclass', 'trop', 'band'):
    x = M.groupby(by, dropna=False).agg(species=('dark', 'size'), dark=('dark', 'sum'), dark_share=('dark', 'mean'), no_size=('dark_size', 'sum'), no_size_share=('dark_size', 'mean')).sort_values('dark', ascending=False)
    x['share_of_all_dark'] = x.dark / M.dark.sum()
    x.to_csv(f'out/dark_{by}.tsv', sep='\t', float_format='%.4f'); print(x.head(12).round(3).to_string())
# congeners of dark species
lit = M[~M.dark]; gs = lit.groupby('genus')
C = M.cu_height.fillna(M.fl_height).fillna(M.pl_height).fillna(M.ph_height); W = M.cu_woody.fillna(M.fl_woody).fillna(M.pl_woody).fillna(M.ph_woody)
gh = C.groupby(M.genus).mean(); gw = W.groupby(M.genus).mean(); gn = gs.size()
D = M[M.dark]
res = dict(dark=len(D), with_lit_congener=float(D.genus.isin(gn.index).mean()), with_congener_height=float(D.genus.map(gh).notna().mean()),
           dark_congener_height_log10=float(D.genus.map(gh).mean()), lit_species_height_log10=float(C.mean()),
           lit_species_genus_mean_height_log10=float(M[C.notna()].genus.map(gh).mean()),
           dark_congener_woody=float(D.genus.map(gw).mean()), lit_woody=float(W.mean()),
           dark_wcvp_woody=float(D.wc_woody.mean()), all_wcvp_woody=float(M.wc_woody.mean()), dark_wcvp_annual=float(D.wc_annual.mean()), all_wcvp_annual=float(M.wc_annual.mean()),
           dark_lifeform_known=float((D.lfclass != 'unknown').mean()), dark_median_areas=float(D.n_areas.median()), all_median_areas=float(M.n_areas.median()),
           dark_single_area=float((D.n_areas <= 1).mean()), all_single_area=float((M.n_areas <= 1).mean()), dark_wholly_tropical=float((D.tropshare == 1).mean()), all_wholly_tropical=float((M.tropshare == 1).mean()))
import json; json.dump(res, open('out/dark_summary.json', 'w'), indent=1); print(json.dumps(res, indent=1))
