"""Match the 932 GBIF bird species to AVONET (Tobias et al. 2022; eBird, then BirdLife, then BirdTree taxonomy) and to the species of the
meta-analysis of Usui et al. 2017 (migration distance short/long). Writes bird_traits.tsv."""
import pandas as pd
sp = [x.strip() for x in open('/home/leechuck/tmp/paper-d/foodchain/gbif/birds.txt') if x.strip()]; av = {}
for s, c in [('AVONET2_eBird', '2'), ('AVONET1_BirdLife', '1'), ('AVONET3_BirdTree', '3')]:
    d = pd.read_csv(f'ext/avonet/{s}.tsv', sep='\t')
    for nm, fam, o, mig, tn, tl in zip(d['Species' + c], d['Family' + c], d['Order' + c], d['Migration'], d['Trophic.Niche'], d['Trophic.Level']):
        av.setdefault(nm.replace('_', ' '), dict(family=fam, order=o, migration=mig, niche=tn, trophic=tl, avonet=s))
SYN = {'Phylloscopus sibillatrix': 'Phylloscopus sibilatrix', 'Setophaga aestiva': 'Setophaga petechia'}; rows = []
for x in sp:
    r = av.get(SYN.get(x, x))
    if r is None:  # same epithet stem in another genus is not attempted: unmatched stay unmatched
        rows.append(dict(species=x)); continue
    rows.append(dict(species=x, **r))
t = pd.DataFrame(rows); u = pd.read_csv('ext/usui/usui.csv', encoding='latin-1'); u['Species'] = u.Species.str.strip()
md = u.groupby('Species').Migration_distance.agg(lambda v: v.mode().iat[0]).rename('usui_distance'); t = t.merge(md, left_on='species', right_index=True, how='left')
t.to_csv('bird_traits.tsv', sep='\t', index=False); print(len(t), 'species;', t.migration.notna().sum(), 'in AVONET;', t.usui_distance.notna().sum(), 'in Usui'); print(t.migration.value_counts(dropna=False)); print(t.avonet.value_counts()); print(t[t.migration.isna()].species.tolist()[:40])
