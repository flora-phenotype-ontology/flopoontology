"""Pollinator profile (GloBI) joined to threat (Bachman 2024 labels) and naturalisation (WCVP, GloNAF)."""
import pandas as pd, numpy as np
P = "PAPER_D/"
f = pd.read_csv(P + "pollinators/features.tsv.gz", sep="\t", usecols=lambda c: c in {"taxon","family","genus","tip","n_records","n_studies","log_studies","log_records","s_bee","s_other_hymenoptera","s_flyany","s_lep","s_beetle","s_birdany","s_bat","s_vert","s_hummingbird"})
r = pd.read_csv(P + "pollinators/records.tsv.gz", sep="\t")
f = f.merge(r.groupby("plant").n_pollinator_taxa.sum().rename("n_taxa"), left_on="taxon", right_index=True, how="left")
G = ["s_bee","s_other_hymenoptera","s_flyany","s_lep","s_beetle","s_birdany","s_bat"]
f["ngroups"] = (f[G] > 0).sum(axis=1)
f["vert"] = (f.s_vert > 0).astype(int)
f["bee_only"] = ((f.s_bee > 0) & (f.ngroups == 1)).astype(int)
f["log_taxa"] = np.log10(f.n_taxa.clip(lower=1))
t = pd.read_csv(P + "threat/model_table.tsv.gz", sep="\t", usecols=lambda c: c in {"taxon_name","y","log_countries","abslat","island_only","mat","logmap","C_woody","C_annual","F_woody","P_woody","n_photo"})
f = f.merge(t.rename(columns={"taxon_name": "taxon", "y": "threatened"}), on="taxon", how="left")
i = pd.read_csv(P + "invasion/response.tsv", sep="\t", usecols=["taxon","n_native","n_introduced","n_intro_cont","naturalised","life"])
g = pd.read_csv(P + "invasion/glonaf_response.tsv", sep="\t")
f = f.merge(i, on="taxon", how="left").merge(g, on="taxon", how="left")
f["log_native"] = np.log10(f.n_native.clip(lower=1))
f["glonaf"] = (f.glonaf_regions > 0).astype(float).where(f.glonaf_regions.notna())
f.to_csv("table.tsv", sep="\t", index=False)
print(len(f), "species;", f.threatened.notna().sum(), "assessed,", int(f.threatened.sum()), "threatened;", f.naturalised.notna().sum(), "with WCVP range,", int(f.naturalised.sum()), "naturalised;", int(f.glonaf.sum()), "GloNAF")
print(f[["ngroups","vert","bee_only"]].describe().loc[["mean"]]); print(t.columns.tolist())
