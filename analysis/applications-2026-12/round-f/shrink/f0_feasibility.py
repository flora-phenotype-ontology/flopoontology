"""Feasibility: how many pilot sheets, species and units have dates and coordinates (no outcome data)."""
import pandas as pd, numpy as np
P = pd.read_csv('/mnt/data1/leechuck/paper-e/herb/ibex/pilot-records.tsv', sep='\t', dtype=str, keep_default_na=False, quoting=3,
                usecols=['gbifID', 'species', 'genus', 'family', 'institutionCode', 'countryCode', 'stateProvince', 'decimalLatitude', 'decimalLongitude', 'year', 'month', 'day'])
for c in ('year', 'month', 'day', 'decimalLatitude', 'decimalLongitude'): P[c] = pd.to_numeric(P[c], errors='coerce')
print('records', len(P)); D = P[P.year.between(1902, 2024) & P.month.notna() & P.day.notna() & (P.species != '')]
print('dated 1902-2024', len(D), 'species', D.species.nunique())
G = D[D.decimalLatitude.notna() & D.decimalLongitude.notna() & ~((D.decimalLatitude.abs() < 1e-6) & (D.decimalLongitude.abs() < 1e-6))].copy()
print('and georeferenced', len(G), 'species', G.species.nunique())
G['cy'] = np.floor(G.decimalLatitude / 2); G['cx'] = np.floor(G.decimalLongitude / 2)
for name, K, X in (('species x 2-degree cell', ['species', 'cy', 'cx'], G), ('species x country', ['species', 'countryCode'], D[D.countryCode != '']), ('species', ['species'], D), ('species (georeferenced)', ['species'], G)):
    u = X.groupby(K).agg(n=('year', 'size'), span=('year', lambda y: y.max() - y.min()), sdy=('year', 'std'))
    for nmin in (2, 5, 10):
        k = u[u.n >= nmin]; k30 = k[k.span >= 30]
        print(f'{name}: units with >= {nmin} sheets {len(k)} ({int(k.n.sum())} sheets); spanning >= 30 years {len(k30)} ({int(k30.n.sum())} sheets); mean SD of year {k.sdy.mean():.1f}')
print(G.countryCode.value_counts().head(12).to_dict())
print(D.groupby(pd.cut(D.year, [1901, 1930, 1950, 1970, 1990, 2010, 2024])).size().to_dict())
print('institutions', D.institutionCode.nunique(), D.institutionCode.value_counts().head(10).to_dict())
