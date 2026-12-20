#!/usr/bin/env python3
"""Task 5: coverage and bias of the atlas against the world flora (WCVP, June 2026).

Atlas taxa (release taxa table) are joined to WCVP on the IPNI identifier and moved to the accepted species.
Tables: cov_family.tsv, cov_country.tsv, cov_continent.tsv, cov_lifeform.tsv, cov_climate.tsv, cov_organ_by_flora.tsv,
cov_organs.tsv (share of described species with any statement about each part), cov_completeness_region.tsv.
"""
import re, numpy as np, pandas as pd, pyarrow as pa, pyarrow.parquet as pq, pyarrow.csv as pc
pa.set_cpu_count(1); pa.set_io_thread_count(1)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 200)


def rd(path, cols, delim="|"):
    t = pc.read_csv(path, read_options=pc.ReadOptions(use_threads=False), parse_options=pc.ParseOptions(delimiter=delim, quote_char=False),
                    convert_options=pc.ConvertOptions(include_columns=cols, column_types={c: pa.string() for c in cols}, strings_can_be_null=False, null_values=[]))
    return t.to_pandas()


W = rd("/mnt/data2/leechuck/flopoontology/local-corpora/wcvp/raw/wcvp_names.csv", ["plant_name_id", "ipni_id", "taxon_rank", "taxon_status", "family", "genus", "lifeform_description", "climate_description",
                              "accepted_plant_name_id", "species_hybrid", "genus_hybrid"])
acc = W[(W.taxon_status == "Accepted") & (W.taxon_rank == "Species") & (W.species_hybrid == "") & (W.genus_hybrid == "")].set_index("plant_name_id")
print("WCVP accepted species", len(acc))
rank = W.set_index("plant_name_id").taxon_rank
# accepted species of every name: accepted name, and for infraspecific accepted names the species is not resolved here (kept only if species rank)
T = pd.read_csv("/mnt/data2/leechuck/flopoontology/local-corpora/saudi-flora/releases/20261217-1607/downloads/tsv/taxa.tsv.gz", sep="\t", dtype=str, keep_default_na=False, quoting=3)
T["trait_records"] = T.trait_records.replace("", "0").astype(int)
ip = W[W.ipni_id != ""].drop_duplicates("ipni_id").set_index("ipni_id")
T["acc"] = T.ipni_id.map(ip.accepted_plant_name_id).fillna("")
T["acc_species"] = T.acc.where(T.acc.isin(acc.index), "")
print("atlas taxa", len(T), "with IPNI", (T.ipni_id != "").sum(), "accepted WCVP name", (T.acc != "").sum(), "accepted species", (T.acc_species != "").sum(),
      "distinct accepted species", T.acc_species[T.acc_species != ""].nunique())
A = T[T.acc_species != ""].groupby("acc_species").trait_records.sum()
acc["in_atlas"] = acc.index.isin(A.index); acc["records"] = A.reindex(acc.index).fillna(0)
tot = {"wcvp_species": len(acc), "atlas_species": int(acc.in_atlas.sum()), "share": acc.in_atlas.mean()}
print(tot)


def cover(key, name, minn=1):
    g = acc.groupby(key).agg(wcvp_species=("in_atlas", "size"), atlas_species=("in_atlas", "sum"), records=("records", "sum"))
    g["coverage"] = g.atlas_species / g.wcvp_species
    g["share_of_world"] = g.wcvp_species / g.wcvp_species.sum(); g["share_of_atlas"] = g.atlas_species / g.atlas_species.sum()
    g["over_representation"] = g.share_of_atlas / g.share_of_world
    g["records_per_species"] = g.records / g.atlas_species.replace(0, np.nan)
    g = g[g.wcvp_species >= minn].sort_values("wcvp_species", ascending=False)
    g.to_csv(f"tables/cov_{name}.tsv", sep="\t", float_format="%.4f"); return g


F = cover("family", "family"); print(F.head(30).to_string())
print("families: n", len(F), "with any atlas species", (F.atlas_species > 0).sum(), "; coverage quartiles among families >=100 spp", F[F.wcvp_species >= 100].coverage.describe().round(3).to_dict())
big = F[F.wcvp_species >= 500]
print("lowest coverage, families >= 500 spp:\n", big.sort_values("coverage").head(12)[["wcvp_species", "atlas_species", "coverage"]].to_string())
print("highest:\n", big.sort_values("coverage").tail(8)[["wcvp_species", "atlas_species", "coverage"]].to_string())


def life(s):
    s = s.lower()
    if not s: return "not stated"
    if "epiphyt" in s or "lithophyt" in s and "pseudobulb" in s: return "epiphyte"
    if "climb" in s or "liana" in s or "scrambl" in s: return "climber"
    if "tree" in s: return "tree"
    if "shrub" in s: return "shrub or subshrub"
    if "annual" in s or "biennial" in s: return "annual or biennial"
    if "geophyt" in s or "bulb" in s or "tuber" in s or "rhizom" in s: return "geophyte"
    if "succulent" in s: return "succulent"
    if "hydro" in s or "helophyt" in s or "aquatic" in s: return "aquatic"
    if "perennial" in s or "herb" in s or "hemicr" in s or "chamaeph" in s: return "perennial herb"
    return "other"


acc["lifeform"] = acc.lifeform_description.map(life)
print(cover("lifeform", "lifeform").to_string())
acc["climate"] = acc.climate_description.replace("", "not stated")
print(cover("climate", "climate").to_string())

D = rd("/mnt/data2/leechuck/flopoontology/local-corpora/wcvp/raw/wcvp_distribution.csv", ["plant_name_id", "continent", "region", "area_code_l3", "area", "introduced", "extinct", "location_doubtful"])
D = D[(D.introduced == "0") & (D.extinct == "0") & (D.location_doubtful == "0") & D.plant_name_id.isin(acc.index) & (D.area_code_l3 != "")]
D["in_atlas"] = D.plant_name_id.map(acc.in_atlas)
ctry = D.groupby(["continent", "region", "area_code_l3", "area"]).agg(native_species=("in_atlas", "size"), atlas_species=("in_atlas", "sum")).reset_index()
ctry["coverage"] = ctry.atlas_species / ctry.native_species
ctry.sort_values("coverage").to_csv("tables/cov_country.tsv", sep="\t", index=False, float_format="%.4f")
print(ctry[ctry.native_species >= 1000].sort_values("coverage").head(15).to_string()); print(ctry[ctry.native_species >= 1000].sort_values("coverage").tail(15).to_string())
print("countries", len(ctry), "median coverage", ctry.coverage.median(), "with coverage >= 0.5:", (ctry.coverage >= .5).sum(), "; < 0.2:", (ctry.coverage < .2).sum())
dd = D.drop_duplicates(["plant_name_id", "continent"])
cont = dd.groupby("continent").agg(native_species=("in_atlas", "size"), atlas_species=("in_atlas", "sum")); cont["coverage"] = cont.atlas_species / cont.native_species
cont.to_csv("tables/cov_continent.tsv", sep="\t", float_format="%.4f"); print(cont)
# endemism: species native to one botanical country
nc = D.groupby("plant_name_id").area_code_l3.nunique()
acc["n_countries"] = nc.reindex(acc.index).fillna(0)
acc["rangeclass"] = pd.cut(acc.n_countries, [-1, 0, 1, 3, 10, 1000], labels=["no native area", "1 country", "2-3", "4-10", "more than 10"])
print(cover("rangeclass", "range_size").to_string())

# ---- parts described: per species (atlas taxon) which organ groups have a statement
f = pq.ParquetFile("slim/all.parquet")
parts = []
for b in f.iter_batches(batch_size=1000000, columns=["taxon", "source", "organ_group", "trait_group", "status"], use_threads=False):
    d = b.to_pandas(); d = d[d.status.astype(str) != "blocked"]
    parts.append(d.groupby(["taxon", "source", "organ_group", "trait_group"], observed=True).size().rename("n").reset_index())
O = pd.concat(parts).groupby(["taxon", "source", "organ_group", "trait_group"], observed=True).n.sum().reset_index()
O["organ_group"] = O.organ_group.astype(str); O["source"] = O.source.astype(str); O["trait_group"] = O.trait_group.astype(str)
tx = O.groupby(["taxon", "organ_group"]).n.sum().unstack(fill_value=0)
ntax = len(tx)
org = pd.DataFrame({"statements": tx.sum(), "share_of_statements": tx.sum() / tx.values.sum(), "taxa_with_statement": (tx > 0).sum(), "share_of_taxa": (tx > 0).mean(),
                    "median_statements_where_described": tx.where(tx > 0).median()}).sort_values("statements", ascending=False)
org.to_csv("tables/cov_organs.tsv", sep="\t", float_format="%.4f"); print(ntax, "taxa with statements"); print(org.to_string())
tg = O.groupby("trait_group").n.sum(); print((tg / tg.sum()).round(3).to_dict())
bf = O.groupby(["source", "organ_group"]).n.sum().unstack(fill_value=0); bf = bf.div(bf.sum(1), axis=0)
bf.to_csv("tables/cov_organ_by_flora.tsv", sep="\t", float_format="%.3f")
# completeness: of leaf, flower, fruit, seed, stem, inflorescence, plant (habit): how many have a statement
CORE = ["organ-leaf", "organ-flower", "organ-fruit", "organ-seed", "organ-stem", "organ-inflorescence", "organ-plant"]
comp = (tx.reindex(columns=CORE, fill_value=0) > 0).sum(1)
T["completeness"] = T.taxon.str.rsplit("/", n=1).str[-1].map(comp)
T["leaf_flower_fruit"] = T.taxon.str.rsplit("/", n=1).str[-1].map(((tx.reindex(columns=["organ-leaf", "organ-flower", "organ-fruit"], fill_value=0) > 0).sum(1) == 3))
print("completeness distribution (0-7 core parts):", comp.value_counts(normalize=True).sort_index().round(3).to_dict(), "all of leaf, flower, fruit:", T.leaf_flower_fruit.mean())
sc = T[T.acc_species != ""].groupby("acc_species").agg(completeness=("completeness", "max"), lff=("leaf_flower_fruit", "max"), records=("trait_records", "sum"))
Dj = D[D.in_atlas].join(sc, on="plant_name_id")
cr = Dj.drop_duplicates(["plant_name_id", "region"]).groupby(["continent", "region"]).agg(atlas_species=("completeness", "size"), mean_parts_of_7=("completeness", "mean"),
                                                                                         leaf_flower_fruit=("lff", "mean"), median_records=("records", "median")).reset_index()
nat = D.drop_duplicates(["plant_name_id", "region"]).groupby("region").size().rename("native_species")
cr = cr.join(nat, on="region"); cr["coverage"] = cr.atlas_species / cr.native_species
cr.sort_values("mean_parts_of_7").to_csv("tables/cov_completeness_region.tsv", sep="\t", index=False, float_format="%.3f"); print(cr.sort_values("mean_parts_of_7").to_string())
print("correlation coverage x completeness across regions (Spearman):", cr[["coverage", "mean_parts_of_7"]].corr(method="spearman").iloc[0, 1], "n regions", len(cr))
