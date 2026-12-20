"""Species table: iNaturalist taxon id -> name, family, genus, woody (curated, then flora, then WCVP life form), predicted woody (photograph head)."""
import pandas as pd, numpy as np
t = pd.read_csv('/home/leechuck/tmp/paper-d/flowering/data/obs-taxa.tsv', sep='\t').rename(columns={'species_taxon_id': 'sp'})
m = pd.read_parquet('/mnt/data1/leechuck/paper-e/macro/data/master.parquet', columns=['taxon', 'family', 'genus', 'lifeform_description', 'cu_woody', 'fl_woody', 'wc_woody', 'ph_woody', 'cu_annual', 'wc_annual', 'fl_annual'])
d = t.merge(m, on='taxon', how='left'); d['genus'] = d.genus.fillna(d.taxon.str.split().str[0])
d['woody'] = d.cu_woody.fillna(d.fl_woody).fillna(d.wc_woody); d['woody_src'] = np.where(d.cu_woody.notna(), 'curated', np.where(d.fl_woody.notna(), 'flora', np.where(d.wc_woody.notna(), 'wcvp', 'none')))
d['annual'] = d.cu_annual.fillna(d.fl_annual).fillna(d.wc_annual)
lf = d.lifeform_description.fillna('').str.lower(); d['tree'] = np.where(lf.str.contains('tree'), 1.0, np.where(lf == '', np.nan, 0.0)); d['climber'] = lf.str.contains('climb|liana').astype(float)
d.to_parquet('data/species.parquet', index=False); print(len(d), d.family.notna().mean(), d.woody_src.value_counts().to_dict(), d.woody.mean(), d.tree.mean())
