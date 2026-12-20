#!/usr/bin/env python
"""Checks of the island contrasts: (1) range climate and growth form held fixed (linear probability within genus);
(2) DINOv3 heads; (3) per ocean / archipelago group (independent replications); (4) photograph number; (5) post hoc: islands
with and without native large vertebrate browsers; (6) error rates of the photograph head on island endemics.
Output out/island_checks.tsv, out/island_groups.tsv"""
import warnings, numpy as np, pandas as pd
from lib import strat
warnings.filterwarnings('ignore'); rng = np.random.default_rng(4)
M = pd.read_parquet('data/species2.parquet'); A = pd.read_parquet('data/areas.parquet')
P = pd.read_csv('data/photo_bc2.tsv.gz', sep='\t', low_memory=False); P = P[P.use == 1]
p = P[P.trait == 'leaf_arrangement'].drop_duplicates('taxon').set_index('taxon'); M['ph_opposite'] = p.value.map({'opposite': 1.0, 'alternate': 0.0}).reindex(M.index)
for t in ('seed_length', 'flower_diameter'):
    p = P[P.trait == t].drop_duplicates('taxon').set_index('taxon'); M['ph_' + t] = pd.to_numeric(p.value, errors='coerce').reindex(M.index)
p = P[P.trait == 'spines'].drop_duplicates('taxon').set_index('taxon'); M['ph_head'] = p['head'].reindex(M.index); del P
D3 = pd.read_csv('data/photo_d3.tsv.gz', sep='\t', low_memory=False); D3 = D3[D3.use == 1]
p = D3[D3.trait == 'spines'].drop_duplicates('taxon').set_index('taxon'); M['d3_spiny'] = (p.value == 'present').astype(float).reindex(M.index)
M['d3_spiny_p'] = p['values'].str.extract(r'present=([0-9.]+)')[0].astype(float).reindex(M.index)
p = D3[D3.trait == 'habit'].drop_duplicates('taxon').set_index('taxon'); M['d3_woody'] = p.value.map({'tree': 1.0, 'shrub': 1.0, 'herb': 0.0}).reindex(M.index)
p = D3[D3.trait == 'flower_colour'].drop_duplicates('taxon').set_index('taxon'); M['d3_whitegreen'] = p.value.isin(['white', 'green']).astype(float).reindex(M.index)
M['d3_bluepurple'] = p.value.isin(['blue', 'purple']).astype(float).reindex(M.index); del D3
M['woody'] = M.cu_woody.fillna(M.fl_woody).fillna(M.wc_woody)
M['ph_spiny_20'] = M.ph_spiny.where(M.ph_n >= 20)
M['ph_spiny_held'] = M.ph_spiny.where(M.ph_head == 'held')
area1 = A.dropna(subset=['area']).groupby('taxon').area.agg(lambda s: '|'.join(sorted(set(s))))
M['areas'] = area1.reindex(M.index)

def lpm(d, y, ctl, nboot=500):
    """y ~ isl + ctl within genus; bootstrap over genera"""
    d = d.dropna(subset=[y, 'isl'] + ctl); g = d.groupby('genus').isl.agg(['sum', 'count']); d = d[d.genus.isin(g.index[(g['sum'] > 0) & (g['sum'] < g['count'])])]
    if d.genus.nunique() < 10: return None
    Z = d[[y, 'isl'] + ctl].astype(float); Z = Z - Z.groupby(d.genus).transform('mean'); codes = pd.factorize(d.genus)[0]; k = codes.max() + 1
    X = Z[['isl'] + ctl].values; yy = Z[y].values
    XtX = np.einsum('ni,nj->nij', X, X); Xty = X * yy[:, None]
    G1 = np.zeros((k,) + XtX.shape[1:]); np.add.at(G1, codes, XtX); G2 = np.zeros((k, X.shape[1])); np.add.at(G2, codes, Xty)
    b = np.linalg.solve(G1.sum(0), G2.sum(0)); bs = []
    for _ in range(nboot):
        w = np.bincount(rng.integers(0, k, k), minlength=k).astype(float); bs.append(np.linalg.lstsq(np.tensordot(w, G1, 1), w @ G2, rcond=None)[0][0])
    return dict(genera=int(k), n_island=int(d.isl.sum()), n_mainland=int((1 - d.isl).sum()), coef_island=b[0], lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5), **{'b_' + c: b[i + 1] for i, c in enumerate(ctl)})
rows = []
YS = ['ph_spiny', 'ph_spiny_p', 'ph_spiny_hi', 'ph_spiny_20', 'ph_spiny_held', 'd3_spiny', 'd3_spiny_p', 'cw_spiny', 'ph_woody', 'd3_woody', 'wc_woody', 'ph_whitegreen', 'd3_whitegreen', 'ph_bluepurple', 'd3_bluepurple',
      'ph_redorange', 'ph_fleshy', 'ph_seed_length', 'ph_flower_diameter', 'ph_opposite', 'fl_opposite']
for cls in ('oceanic', 'fragment', 'contisl'):
    D = M[M.island.isin([cls, 'mainland'])].copy(); D['isl'] = (D.island == cls).astype(float)
    for y in YS:
        for name, ctl in (('none', []), ('rainfall, temperature', ['logmap', 'mat']), ('rainfall, temperature, latitude', ['logmap', 'mat', 'abslat']), ('rainfall, temperature, woody', ['logmap', 'mat', 'woody'])):
            if 'woody' in ctl and 'woody' in y: continue
            r = lpm(D, y, ctl)
            if r: r.update(island_class=cls, trait=y, controls=name); rows.append(r); print(cls, y, name, {k: round(v, 3) if isinstance(v, float) else v for k, v in r.items() if k in ('genera', 'n_island', 'coef_island', 'lo', 'hi')}, flush=True)
    pd.DataFrame(rows).to_csv('out/island_checks.tsv', sep='\t', index=False, float_format='%.4f')

# groups of islands (independent replications) and post hoc browser classes
GROUPS = {'Hawaii': ['HAW'], 'Macaronesia': ['CNY', 'MDR', 'AZO', 'CVI', 'SEL'], 'Mascarenes, Comoros, W Indian Ocean': ['MAU', 'REU', 'ROD', 'COM', 'ALD', 'CGS', 'MCI', 'LDV', 'MDV'],
          'Galapagos, Juan Fernandez, E Pacific': ['GAL', 'JNF', 'DSV', 'MXI', 'CPI', 'EAS'], 'Fiji, Samoa, Tonga, Vanuatu': ['FIJ', 'SAM', 'TON', 'VAN', 'SCZ', 'WAL', 'NUE'],
          'Polynesia, Micronesia (east and north)': ['MRQ', 'SCI', 'TUA', 'TUB', 'CKI', 'PIT', 'CRL', 'MRN', 'GIL', 'MRS', 'LIN', 'PHX', 'TUV', 'TOK', 'NRU', 'WAK', 'OGA', 'KZN'],
          'Atlantic (St Helena, Ascension, Tristan, Bermuda, Gulf of Guinea)': ['STH', 'ASC', 'TDC', 'BER', 'GGI'], 'Norfolk, Lord Howe, Kermadec, subantarctic': ['NFK', 'KER', 'MAQ', 'CRZ', 'KEG', 'HMD', 'MPE', 'ASP'],
          'fragment: Madagascar': ['MDG'], 'fragment: New Zealand': ['NZN', 'NZS', 'CTM', 'ATP'], 'fragment: New Caledonia': ['NWC'], 'fragment: Seychelles, Socotra': ['SEY', 'SOC'],
          'continental: Caribbean': ['CUB', 'HAI', 'DOM', 'JAM', 'PUE', 'LEE', 'WIN', 'BAH', 'CAY', 'TCI', 'TRT', 'NLA', 'VNA', 'ARU', 'SWC'],
          'continental: Malesia, Philippines, New Guinea': ['BOR', 'JAW', 'SUM', 'SUL', 'MOL', 'LSI', 'PHI', 'NWG', 'BIS', 'SOL', 'XMS'], 'continental: Japan, Taiwan, Hainan': ['JAP', 'TAI', 'CHH', 'NNS', 'KUR', 'SAK'],
          'continental: Mediterranean': ['SIC', 'SAR', 'COR', 'BAL', 'KRI', 'CYP', 'EAI'], 'continental: Sri Lanka, Andaman, Nicobar': ['SRL', 'AND', 'NCB'], 'continental: Tasmania': ['TAS'],
          # post hoc: oceanic islands with native large vertebrate browsers (giant tortoises, moa-nalo) against those without
          'post hoc: oceanic with giant tortoises or moa-nalo': ['GAL', 'MAU', 'REU', 'ROD', 'ALD', 'HAW'],
          'post hoc: oceanic without large native browsers': ['CNY', 'MDR', 'AZO', 'CVI', 'SEL', 'JNF', 'DSV', 'FIJ', 'SAM', 'TON', 'VAN', 'SCZ', 'MRQ', 'SCI', 'TUA', 'TUB', 'CKI', 'PIT', 'CRL', 'MRN', 'STH', 'ASC', 'TDC', 'BER', 'NFK', 'KER', 'COM', 'GGI', 'OGA']}
grows = []
main = M[M.island == 'mainland']
for gname, codes in GROUPS.items():
    cs = set(codes); isl = M[M.areas.map(lambda s: isinstance(s, str) and set(s.split('|')) <= cs)]
    D = pd.concat([isl.assign(isl=1), main.assign(isl=0)])
    for y, b in (('ph_spiny', 1), ('ph_spiny_hi', 1), ('d3_spiny', 1), ('cw_spiny', 1), ('ph_woody', 1), ('wc_woody', 1), ('ph_whitegreen', 1), ('ph_bluepurple', 1), ('ph_fleshy', 1), ('ph_seed_length', 0), ('ph_opposite', 1)):
        r = strat(D, y, 'genus', b, rng, nboot=500, nperm=200)
        if r: r.update(group=gname, trait=y); grows.append(r)
    pd.DataFrame(grows).to_csv('out/island_groups.tsv', sep='\t', index=False, float_format='%.4f')
    print(gname, len(isl), [(r['trait'], r['n_1'], round(r['OR'], 2) if r['OR'] == r['OR'] else round(r['diff'], 3)) for r in grows if r['group'] == gname], flush=True)
