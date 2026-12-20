#!/usr/bin/env python
"""H5, further definitions (all reported): no family effect; the global source (WFO) alone; Africa alone (the setting of
Charles-Dominique et al. 2016; post hoc); rainfall classes; descriptive shares. Output out/herb_extra.tsv, out/herb_shares.tsv"""
import warnings, numpy as np, pandas as pd
from lib import fit_logit
warnings.filterwarnings('ignore')
M = pd.read_parquet('data/species2.parquet'); A = pd.read_parquet('data/areas.parquet'); Hc = pd.read_csv('out/herbivores_by_country.tsv', sep='\t')
HV = [c for c in Hc.columns if c not in ('area', 'cells')]
M = M.join(A.merge(Hc, on='area', how='left').groupby('taxon')[HV].mean())
M['woody'] = M.fl_woody.fillna(M.cu_woody).fillna(M.wc_woody); M['lognveg'] = np.log10(M.cw_nveg.clip(lower=1))
sd = M.pn10_union.std(); print('SD of present-natural richness (species)', sd)
for c in ('pn10_union', 'cur10_union', 'pn1000_union', 'pn10_mean', 'cur10_mean'): M['z_' + c] = M[c] / sd
M['z_lost'] = M.z_pn10_union - M.z_cur10_union
rows = []
def run(d, y, xs, fes, tag):
    try: r = fit_logit(d, y, xs, fes)
    except Exception as e: print('fail', tag, y, e); return
    for q in r: q.update(model=tag); rows.append(q)
    print(tag, y, r[0]['n'] if r else 0, ' '.join(f"{q['term']}={q['OR']:.2f}({q['OR_lo']:.2f},{q['OR_hi']:.2f})" for q in r), flush=True)
    pd.DataFrame(rows).to_csv('out/herb_extra.tsv', sep='\t', index=False, float_format='%.4f')
cw = ['logmap', 'mat', 'lognveg']
run(M, 'cw_spiny', ['z_pn10_union'] + cw, ['cw_source'], 'no family effect, source effect')
run(M, 'cw_spiny', ['z_pn10_union'], ['cw_source'], 'no family effect, no climate')
run(M, 'cw_spiny', ['z_cur10_union', 'z_lost'] + cw, ['cw_source'], 'no family effect, legacy')
run(M, 'ph_spiny', ['z_pn10_union', 'logmap', 'mat'], [], 'no family effect')
run(M, 'ph_spiny', ['z_cur10_union', 'z_lost', 'logmap', 'mat'], [], 'no family effect, legacy')
W = M[M.cw_source == 'wfo']
run(W, 'cw_spiny', ['z_pn10_union'] + cw, ['family'], 'WFO source only, family effect')
run(W, 'cw_spiny', ['z_cur10_union', 'z_lost'] + cw, ['family'], 'WFO source only, family effect, legacy')
run(W, 'cw_spiny', ['z_pn10_union'] + cw, [], 'WFO source only, no family effect')
Af = M[(M.continent == 'AFRICA') & (M.n_continents == 1)]
for y, fes, ctl in (('cw_spiny', ['family', 'cw_source'], cw), ('ph_spiny', ['family'], ['logmap', 'mat'])):
    run(Af, y, ['z_cur10_union'] + ctl, fes, 'post hoc: Africa, current richness')
    run(Af[Af.woody == 1], y, ['z_cur10_union'] + ctl, fes, 'post hoc: Africa, woody, current richness')
    run(Af[Af.woody == 1], y, ['z_cur10_union'] + [c for c in ctl if c not in ('logmap', 'mat')], fes, 'post hoc: Africa, woody, current richness, no climate')
    run(Af[Af.woody == 1], y, ['z_cur10_union'] + ctl, [f for f in fes if f != 'family'], 'post hoc: Africa, woody, current richness, no family effect')
SA = M[(M.continent == 'SOUTHERN AMERICA') & (M.n_continents == 1)]
for y, fes, ctl in (('cw_spiny', ['family', 'cw_source'], cw), ('ph_spiny', ['family'], ['logmap', 'mat'])):
    run(SA, y, ['z_cur10_union', 'z_lost'] + ctl, fes, 'post hoc: South America, legacy')
    run(SA[SA.woody == 1], y, ['z_cur10_union', 'z_lost'] + ctl, fes, 'post hoc: South America, woody, legacy')
for lo, hi, nm in ((0, 2.8, 'dry (under 630 mm)'), (2.8, 3.1, 'middle'), (3.1, 9, 'wet (over 1260 mm)')):
    d = M[(M.logmap >= lo) & (M.logmap < hi)]
    run(d, 'cw_spiny', ['z_pn10_union', 'mat', 'lognveg'], ['family', 'cw_source'], 'rainfall class: ' + nm)
    run(d, 'ph_spiny', ['z_pn10_union', 'mat'], ['family'], 'rainfall class: ' + nm)
# descriptive shares: flora values, by rainfall class and tercile of present-natural richness; by continent
d = M[M.cw_spiny.notna() & M.pn10_union.notna() & M.logmap.notna()].copy()
d['rain'] = pd.cut(d.logmap, [0, 2.8, 3.1, 9], labels=['dry', 'middle', 'wet']); d['herb'] = pd.qcut(d.pn10_union, 3, labels=['low', 'mid', 'high'])
d['adj'] = d.cw_spiny - d.groupby(['family', 'cw_source']).cw_spiny.transform('mean') + d.cw_spiny.mean()
s = d.groupby(['rain', 'herb'], observed=True).agg(n=('cw_spiny', 'size'), spiny_share=('cw_spiny', 'mean'), share_family_source_adjusted=('adj', 'mean'), richness=('pn10_union', 'mean')).reset_index()
s2 = d[d.n_continents == 1].groupby('continent').agg(n=('cw_spiny', 'size'), spiny_share=('cw_spiny', 'mean'), share_family_source_adjusted=('adj', 'mean'), richness=('pn10_union', 'mean'), current=('cur10_union', 'mean')).reset_index()
s.to_csv('out/herb_shares.tsv', sep='\t', index=False, float_format='%.4f'); s2.to_csv('out/herb_shares_continent.tsv', sep='\t', index=False, float_format='%.4f')
print(s.to_string()); print(s2.to_string())
