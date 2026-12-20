"""Butterfly traits: European and Maghreb database v1.2 (Middleton-Welling et al. 2020, doi:10.1038/s41597-020-00697-7) and LepTraits 1.0 consensus
(Shirey et al. 2022, doi:10.1038/s41597-022-01473-5) -> lep_traits.tsv (one row per species name)."""
import sys; sys.path.insert(0, '/mnt/data1/leechuck/paper-e/insects/pylib')
import pandas as pd, numpy as np
x = pd.read_excel('traits/eu/European_&_Maghreb_Butterfly_Trait_data_v1.2.xlsx', sheet_name='State table', header=1)
x['species'] = x['Taxa name'].str.replace('_', ' ').str.strip()
def stage(r):
    s = ''.join(k for k, c in zip('ELPA', ['OvS_egg_E', 'OvS_larva_L', 'OvS_pupa_P', 'OvS_adult_A']) if r[c] == 1); return s or 'none'
e = pd.DataFrame({'species': x.species, 'eu_family': x.Family, 'eu_overwinter': x.apply(stage, axis=1)})
v = x[['Vol_biennial_0.5', 'Vol_univoltine_1', 'Vol_uni+partial2_1.5', 'Vol_bivoltine_2', 'Vol_multivoltine_3']].fillna(0).values; e['eu_volt_max'] = np.where(v.sum(1) > 0, (v * np.array([0.5, 1, 1.5, 2, 3])).max(1), np.nan)
e['eu_volt_min'] = np.where(v.sum(1) > 0, np.where(v > 0, np.array([0.5, 1, 1.5, 2, 3]), 9).min(1), np.nan)
h = x[['HPS_monophage', 'HPS_oligophag (within one genus)', 'HPS_oligophag (within one family )', 'HPS_polyphag']].fillna(0).values; e['eu_hostspec'] = np.where(h.sum(1) == 0, None, np.array(['species', 'genus', 'family', 'polyphagous'], dtype=object)[h.argmax(1) * 0 + (h * np.arange(1, 5)).max(1).astype(int) - 1])
fm = x[[c for c in x.columns if c.startswith('FMo_')]].fillna(0).values; e['eu_flight_months'] = fm.sum(1)
l = pd.read_csv('traits/leptraits_consensus.csv'); l = l.rename(columns={'Species': 'species', 'DiapauseStage': 'lt_diapause', 'Voltinism': 'lt_voltinism', 'NumberOfHostplantFamilies': 'lt_hostfam', 'Family': 'lt_family'})[['species', 'lt_family', 'lt_diapause', 'lt_voltinism', 'lt_hostfam']].drop_duplicates('species')
t = e.drop_duplicates('species').merge(l, on='species', how='outer'); t.to_csv('lep_traits.tsv', sep='\t', index=False)
print(len(e), 'EU species', len(l), 'LepTraits species'); print(e.eu_overwinter.value_counts().to_string()); print(e.eu_hostspec.value_counts(dropna=False).to_string()); print(e.eu_volt_max.value_counts(dropna=False).to_string())
print(e[e.species.isin(['Vanessa cardui', 'Vanessa atalanta', 'Colias croceus', 'Gonepteryx rhamni', 'Aglais io', 'Anthocharis cardamines', 'Lampides boeticus', 'Pontia daplidice'])].to_string())
