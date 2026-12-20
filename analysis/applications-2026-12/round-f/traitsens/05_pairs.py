"""H6: does the form of the flower predict the change of the interval between insect onset and flowering onset per degree? -> out/pairs.tsv
Pair tables of paper-e/insects (30-65 N). interval ~ T + T x plant trait + covariates, fixed effects per pair; errors two-way (block x year with insect species, and block x year with plant species)."""
import numpy as np, pandas as pd, tlib
I = '/mnt/data1/leechuck/paper-e/insects/'; X0 = ['yr', 'logn', 'logpn', 'logeff', 'p_logeff']; rows = []
t = pd.read_csv('data/traits.tsv', sep='\t', low_memory=False).drop_duplicates('taxon').set_index('taxon')
marks = pd.DataFrame({'tube': t.f_tubular, 'zyg': t.zygo_family.where(t.a_zygo.isna(), t.a_zygo), 'atube': t.a_corolla_tube.where(t.a_corolla == 1)})
t['special'] = np.where((marks.tube == 1) | (marks.zyg == 1) | (marks.atube == 1), 1.0, np.where(((marks.tube == 0) | (marks.zyg == 0)) & ~(marks.atube == 1), 0.0, np.nan))
t['zyg'] = marks.zyg; t['p_tubular'] = np.where(t.p_corolla_shape.isin(['tubular', 'funnel', 'salverform', 'two-lipped', 'urn']), 1.0, np.where(t.p_corolla_shape.isin(['rotate', 'bell']), 0.0, np.nan)); t['tub_all'] = t.f_tubular.fillna(t.p_tubular)
TR = [('special', 'specialised (tubular corolla, corolla tube or bilateral) against open', 'flora + family list'), ('f_tubular', 'tubular against rotate/bell corolla', 'flora'), ('zyg', 'bilateral against radial symmetry', 'family list + flora'), ('f_redbluepurple', 'red/blue/purple against white/yellow', 'flora'), ('tub_all', 'tubular against rotate/bell, flora then predicted', 'flora + predicted')]
def load(f):
    p = pd.read_parquet(I + f'pairs_{f}.parquet'); p = p[(p.lat >= 30) & (p.lat < 65)].copy()
    p['by'] = pd.factorize((np.floor(p.cy / 3).astype(int) * 1000 + np.floor(p.cx / 3).astype(int)).astype(str) + '_' + p.py.astype(str))[0]; p['gid'] = pd.factorize(p.pair)[0]; p['insect'] = pd.factorize(p.species)[0]; p['plantid'] = pd.factorize(p.plant)[0]
    for c in ['special', 'f_tubular', 'zyg', 'f_redbluepurple', 'tub_all', 'family']: p[('pl_family' if c == 'family' else c)] = p.plant.map(t[c])
    return p
G = []
b = load('bee_obs'); G += [('bees', b[b.egrp == 1]), ('bees, pairs within 30 days', b[(b.egrp == 1) & (b.mgap.abs() <= 30)]), ('hoverflies', b[b.egrp == 2]), ('hoverflies, pairs within 30 days', b[(b.egrp == 2) & (b.mgap.abs() <= 30)])]; del b
l = load('lep'); G += [('Lepidoptera at flowers', l[l.edge == 'flower visit']), ('Lepidoptera at flowers, pairs within 30 days', l[(l.edge == 'flower visit') & (l.mgap.abs() <= 30)]), ('Lepidoptera on host plants', l[l.edge == 'host plant'])]; del l
for gname, P in G:
    for tr, tname, layer in TR:
        z = P[P[tr].notna()].copy(); n1 = z[z[tr] == 1].plant.nunique(); n0 = z[z[tr] == 0].plant.nunique()
        if min(n1, n0) < 15: rows.append(dict(group=gname, contrast=tname, model='too few plants', n1=n1, n0=n0)); continue
        z['Tx'] = z.p_anom * z[tr]
        for y, yl in [('gap', 'interval (insect onset minus flowering onset)'), ('i_rel', 'insect onset'), ('p_rel', 'flowering onset')]:
            for ml, ab in [('P0 trait alone', None), ('P1 one response per insect species', 'species'), ('P2 one response per plant family', 'pl_family')]:
                if y != 'gap' and ml != 'P0 trait alone': continue
                best = None
                for cl in ('insect', 'plantid'):                                         # second cluster dimension: insect species, then plant species; keep the wider interval
                    z['sp'] = z[cl]; r = tlib.fit(z, y, ['p_anom', 'Tx'] + X0, absorb=ab, T='p_anom', want=['Tx', 'p_anom'])
                    if r and 'Tx' in r and (best is None or r['Tx']['se'] > best['Tx']['se']): best = r; bcl = cl
                e = tlib.out(tname, best, 'Tx', group=gname, outcome=yl, model=ml, layer=layer, n1=n1, n0=n0, insects=z.species.nunique(), pairs=z.pair.nunique())
                if best and 'p_anom' in best: e['ref_slope'] = best['p_anom']['est']
                if best: e['second_cluster'] = bcl
                rows.append(e)
        pd.DataFrame(rows).to_csv('out/pairs.tsv', sep='\t', index=False); print(gname, tname, 'done', flush=True)
o = pd.DataFrame(rows); pd.set_option('display.width', 280, 'display.max_colwidth', 75, 'display.max_rows', 1000)
print(o[['group', 'test', 'outcome', 'model', 'est', 'lo', 'hi', 'p', 'n1', 'n0', 'insects', 'units', 'ref_slope']].round(3).to_string(index=False))
