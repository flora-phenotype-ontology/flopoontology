"""Question 2: winter (chilling season) against preseason warming. -> results/winter.tsv, results/lagprofile.tsv"""
import numpy as np, pandas as pd, lib
rng = np.random.default_rng(3); g = lib.load(); g = g[g.conc >= .5].copy(); rows = []; prof = []
tax = pd.read_csv('/home/leechuck/tmp/paper-d/flowering/data/obs-taxa.tsv', sep='\t'); st = pd.read_csv('/mnt/data2/leechuck/flopoontology/local-corpora/trait-vision/applications/species-traits.tsv', sep='\t', usecols=['taxon', 'family', 'growth', 'annual'], quotechar='\x07')
tax = tax.merge(st, on='taxon', how='left').drop_duplicates('species_taxon_id'); print(st.growth.value_counts(dropna=False).head(8))
g = g.merge(tax.rename(columns={'species_taxon_id': 'sp'})[['sp', 'family', 'growth', 'annual']], on='sp', how='left')
g['T_l35'] = g[['aT3', 'aT4', 'aT5']].mean(1); g['hemi'] = np.where(g.lat >= 0, 'N', 'S')
W = g[(g.wgap >= 0) & (g.wgap <= 5) & (g.lat.abs() >= 23) & (g.lat < 65)].dropna(subset=['aTwin']).copy()       # the cold season ended at most 5 months before the preseason
print('units with a winter before the preseason', len(W), W.sp.nunique(), 'of', len(g[(g.lat.abs() >= 23)]))
print('within-unit correlation winter-preseason anomaly', np.corrcoef(W.anomT - W.groupby('gid').anomT.transform('mean'), W.aTwin - W.groupby('gid').aTwin.transform('mean'))[0, 1])
TB = [(-40, -10), (-10, -5), (-5, 0), (0, 5), (5, 10), (10, 15), (15, 40)]
def both(z, tag, y='q10', add=[], nplac=0):
    r = lib.fit(z, y, ['anomT', 'aTwin'] + lib.BASE + add); out = [lib.row(tag, r, 'aTwin'), lib.row(tag, r, 'anomT')]
    if nplac and r:
        pl = [lib.fit(lib.shuffle_years(z, ['anomT', 'aTwin', 'anomP'], rng), y, ['anomT', 'aTwin'] + lib.BASE)['aTwin'] for _ in range(nplac)]
        out.append(dict(test=tag + f' | placebo ({nplac} draws; mean, min, max)', term='aTwin', est=np.mean(pl), lo=np.min(pl), hi=np.max(pl), species=r['species'], units=r['units']))
    return out
for hem in ['N', 'S', 'both']:
    H = W if hem == 'both' else W[W.hemi == hem]
    rows += both(H, f'{hem} | all winters', nplac=20)
    for lo, hi in TB:
        z = H[(H.Twin >= lo) & (H.Twin < hi)]; tag = f'{hem} | cold-season mean {lo} to {hi} C'
        rows += both(z, tag, nplac=10 if hem != 'both' else 0); rows += both(z, tag + ' | + effort onset', add=['eff_q10']); rows += both(z, tag + ' | equal numbers', y='s10_q10'); rows += both(z, tag + ' | share-based onset', y='share50')
        rows += both(z[z.wgap <= 1], tag + ' | spring flowering (winter ends 0-1 months before the preseason)'); rows += both(z[z.wgap >= 2], tag + ' | later flowering (2-5 months)')
        for gl, m in [('woody (flora value)', z.growth.isin(['tree', 'shrub', 'woody'])), ('herb (flora value)', z.growth.isin(['herb'])), ('annual herb', (z.annual == 1)), ('perennial herb', z.growth.isin(['herb']) & (z.annual == 0))]:
            rows += both(z[m], tag + ' | ' + gl)
        # second definition: months 3 to 5 before the onset month
        r = lib.fit(z, 'q10', ['anomT', 'T_l35'] + lib.BASE); rows.append(lib.row(tag + ' | months 3-5 before the onset month instead of the cold season', r, 'T_l35'))
    # interaction with the winter temperature of the cell (per 10 C)
    H = H.assign(w_x=H.aTwin * (H.Twin - 5) / 10, s_x=H.anomT * (H.Twin - 5) / 10)
    r = lib.fit(H, 'q10', ['anomT', 'aTwin', 'w_x', 's_x'] + lib.BASE)
    for t in ['aTwin', 'w_x', 'anomT', 's_x']: rows.append(lib.row(f'{hem} | interaction model (cell cold-season mean centred at 5 C, per 10 C)', r, t))
# distributed-lag profile: all 12 months before and including the onset month, by winter climate of the cell
L = [f'aT{k}' for k in range(12)]
for hem in ['N', 'S']:
    for lo, hi in [(-40, -5), (-5, 5), (5, 10), (10, 40)]:
        z = g[(np.where(g.lat >= 0, 'N', 'S') == hem) & (g.lat.abs() >= 23) & (g.lat < 65) & (g.Twin >= lo) & (g.Twin < hi)]
        for lab, y, add in [('main', 'q10', []), ('effort onset', 'q10', ['eff_q10']), ('equal numbers', 's10_q10', [])]:
            r = lib.fit(z, y, L + lib.BASE + add)
            if r:
                for k in range(12): prof.append(dict(hemi=hem, twin=f'{lo} to {hi}', control=lab, lag=k, est=r[f'aT{k}'], lo=r[f'aT{k}_lo'], hi=r[f'aT{k}_hi'], species=r['species'], units=r['units']))
o = pd.DataFrame(rows); o.to_csv(lib.OUT + 'winter.tsv', sep='\t', index=False); pd.DataFrame(prof).to_csv(lib.OUT + 'lagprofile.tsv', sep='\t', index=False)
pd.set_option('display.width', 250, 'display.max_colwidth', 120, 'display.max_rows', 2000); print(o.round(2).to_string(index=False))
