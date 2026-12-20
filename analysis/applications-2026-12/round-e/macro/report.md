# Do curated trait databases misstate global patterns of plant form? (agent `macro`, 19 Dec 2026)

## Question and what is known

Global gradients of plant form were estimated from compilations that hold a minority of species. If the species they hold
are not a random draw, the gradients are properties of the sample. Known: Moles et al. 2009 (height, 7,084 species x site
records; 29-fold drop from <15 deg to 60-75 deg N; doi:10.1111/j.1365-2745.2009.01526.x); Moles et al. 2007 (seed mass,
320-fold decline equator to 60 deg; doi:10.1111/j.1466-8238.2006.00259.x); Wright et al. 2017 (leaf size larger in wet, hot
sites, 7,670 species; doi:10.1126/science.aal4760); Poppenwimer et al. 2023 (annuals 6% of 235,000 species, favoured where hot
and dry; doi:10.1038/s41586-023-06644-x); Diaz et al. 2016 (three quarters of variation in six traits on two axes;
doi:10.1038/nature16489); FitzJohn et al. 2014 (45-48% of species woody after correcting a sample that was 59% woody;
doi:10.1111/1365-2745.12260); Chen et al. 2017 (fleshy fruit 19% to 49% toward the tropics, Australia only;
doi:10.1111/ecog.02010). Sampling bias itself is known: Sandel et al. 2015 inferred it in TRY from measurement intensity
(doi:10.1111/jvs.12292); Cornwell et al. 2019 mapped the gaps (doi:10.1111/ecog.04481); Maitner et al. 2023 the geographic
shortfall (doi:10.1111/nph.18999; title page seen, abstract not). All DOIs were checked on Crossref; abstracts read on
Crossref or Europe PMC. I found no published global estimate of spinescence or compound leaves against climate (Crossref
searches "global distribution spinescence plants climate", "global latitudinal gradient compound leaves climate"), and no
paper that re-estimates these gradients after tripling species coverage (searches "sampling bias trait databases latitudinal
gradient plant height", "taxonomic geographic bias plant trait data macroecological patterns", "gap filling trait data bias
global spectrum"). Novelty is "not found", not "proven absent".

New here: direct values for the missing species, so the gradients can be re-estimated, and a reweighting test that needs no
predictions.

## Data and joins

Universe: 365,809 accepted WCVP species (June 2026); 362,368 have a native range with climate. Latitude, mean annual
temperature (MAT) and log10 rainfall (MAP) are means over native botanical countries (WorldClim 2.1 country means, as in
`macro.py`). Layers per species and trait (`01_build.py`, `out/layer_counts.tsv`): curated = GIFT 3 + AusTraits 7.0.0 + TRY 7
measured (height 70,147; seed length 12,103; seed mass 27,185; leaf area 21,703, of which direct area about 6,000 and the
rest 0.7 x length x width; woody 239,240; annual 101,806; fleshy fruit 6,370); flora values (height 66,564; leaf area
66,193; seed length 22,302; fruit length 39,865); predicted layer and photograph head (BioCLIP 2, genus held out; 144,435
species); DINOv3 head as a check; WCVP life form (276,513 species) as an outside yardstick for woody and annual. "All
layers" takes curated, then flora, then predicted layer, then photograph head. Note: this gives height for 55% of species,
more than the 40% in the paper, because the photograph head is used for every photographed species.

## Methods

Species-level least squares of each trait (log10 size, or 0/1) on absolute latitude (per 10 deg), on MAT + log10 MAP, and
the contrast >=45 deg against <15 deg. Intervals: 300 bootstrap resamples of genera, shared across sample sets so that
differences have intervals (`02_patterns.py`, `lib.py`). Sets: curated; curated+flora; all layers; flora values only; the
same species from two sources (curated and flora; flora and photograph). Reweighting: each sampled species is weighted to
stand for all WCVP species of its region (52 WCVP regions) x family x range-size class (1, 2-3, 4-9, 10+ countries), backing
off to continent x family x range, continent x family, continent x range, continent where fewer than 2 sampled species are in
the cell. Six other schemes in `07_weight_sensitivity.py`. Within-genus estimates use genus fixed effects. Prediction error:
`04_shrinkage.py`. Trait space: `05_spectrum.py`. Coverage and dark species: `03_coverage.py`. Python 3.13, numpy, pandas, scipy.

## Results

Slope per 10 deg latitude (95% interval; species). Full table with climate models, contrasts, means: `out/patterns.tsv`,
differences `out/pattern_diffs.tsv`.

| Pattern | Curated | Curated, reweighted | Flora values only | All layers | Same species: curated / flora |
|---|---|---|---|---|---|
| Height | -0.331 (-0.349, -0.313); 69,804 | -0.227 (-0.248, -0.202) | -0.210 (-0.230, -0.187); 66,388 | -0.207 (-0.225, -0.190); 201,340 | -0.300 / -0.293; 22,078 |
| Seed length | -0.161 (-0.182, -0.140); 12,046 | -0.132 (-0.157, -0.104) | -0.128 (-0.147, -0.110); 22,275 | -0.089 (-0.098, -0.080); 173,308 | -0.195 / -0.194; 1,344 |
| Seed mass | -0.321 (-0.365, -0.274); 27,128 | -0.171 (-0.290, -0.071) | none | none | none |
| Fruit length | -0.154 (-0.186, -0.118); 15,470 | -0.131 (-0.153, -0.100) | -0.101 (-0.116, -0.083); 39,787 | -0.101 (-0.110, -0.090); 187,069 | -0.129 / -0.121; 2,254 |
| Leaf area | -0.201 (-0.240, -0.166); 21,473 | -0.260 (-0.328, -0.190) | -0.222 (-0.248, -0.198); 66,000 | -0.250 (-0.271, -0.228); 193,300 | -0.193 / -0.184; 3,664 |
| Woody share | -0.082 (-0.101, -0.063); 237,246 | -0.090 | -0.088; 49,559 | -0.085; 268,203 | -0.093 / -0.090; WCVP -0.100 |
| Annual share | +0.027 (0.022, 0.032); 100,961 | +0.022 | -0.032 (flora sample biased) | +0.021; 211,092 | WCVP +0.016 (0.009, 0.024) |
| Fleshy-fruit share | -0.108 (-0.131, -0.078); 6,264 | -0.134 (-0.176, -0.098) | -0.061 (-0.082, -0.038); 26,416 | -0.070; 181,759 | -0.076 / -0.072; 1,342 |

1. **Height: robust.** Flora-only minus curated +0.121 (0.101, 0.141); all layers minus curated +0.123 (0.110, 0.138).
   Reweighting the curated species alone moves the slope by +0.104 (0.081, 0.127), to -0.227, close to the flora-only and
   all-layer estimates; so about 60-85% of the change is composition by region, family and range size, shown without any
   new value. All seven weighting schemes give -0.19 to -0.25 (`out/weight_sensitivity.tsv`). The same 22,078 species give
   -0.300 from curated and -0.293 from flora values: source error is 0.007. The tropical to high-latitude contrast falls from
   13-fold (curated) to 5.2-fold (flora only or all layers) and 4.0-fold (all layers reweighted); Moles reported 29-fold from
   site data. Height against rainfall halves: 1.17 (1.07, 1.26) log10 units per tenfold rainfall from curated, 0.77 (0.70,
   0.86) flora only, 0.58 all layers, 0.65 curated reweighted. Geometric mean height: 1.73 m curated, 1.24 m flora only,
   1.18 m all layers.
2. **Mechanism.** By WCVP life form, trees are 30.5% of tropical species but 62.8% of tropical species with a curated
   height; epiphytes 18.9% against 2.6%; outside the tropics perennial herbs are 36% of species and 21% of the sample
   (`out/composition_height.tsv`, `fig_sample`). At 0-10 deg, 90% of species with a curated height are woody against 52% of
   all species (`out/woody_share_of_samples.tsv`). Curated height covers 12% of wholly tropical species, 23% of wholly
   extratropical, 13% of single-country species, 54% of species in 10 or more countries. Within genera the layers agree
   (difference 0.015).
3. **Seed and fruit size: same direction, weaker, not robust to weighting.** Flora-only minus curated: seed length +0.033
   (0.011, 0.058), fruit length +0.053 (0.019, 0.089). Reweighted curated seed mass is -0.171 with the main scheme but -0.426
   with capped cells and -0.343 with trimmed weights (effective sample 917 to 1,535 species), so the halving of the seed-mass
   gradient is not established.
4. **Leaf area: no overstatement.** Curated is if anything shallower against latitude (flora minus curated -0.021, -0.054
   to 0.022). The rainfall coefficient falls from 1.55 (1.32, 1.75) to 1.36 flora only (difference -0.19, -0.44 to 0.08, not
   significant) and 1.05 reweighted; curated leaf area is known for 64% of Australasian species against 1-8% elsewhere.
5. **Woody and annual shares: no bias (negative control).** Where curated coverage is 65% (woody) the slopes of all sets lie
   within 0.02 of the WCVP yardstick. Annual share: curated 7.6%, reweighted 7.1%, WCVP 5.6%, Poppenwimer 6%; rainfall
   coefficient -0.17 curated, -0.14 WCVP. Their result stands.
6. **Trait spectrum (height, leaf area, seed length).** The size axis is stable: first axis 63% of variance in curated
   (9,356 species), 72% flora only (11,901), 72% all layers (173,399); its direction differs by 3-5 deg. Height-seed
   correlation rises from 0.48 to 0.66 (flora) and leaf-seed from 0.31 to 0.51. Occupied space does not grow: 0.4% of flora
   species lie outside the curated hull, and at equal numbers the flora hull is 0.88 of the curated one. With predictions
   the space shrinks (SD 0.82 of flora), an artefact of shrinkage. The leaf-economics axis cannot be tested.
7. **Prediction error (`out/shrinkage.tsv`).** Photograph predictions regress on flora values with slope 0.76 for height
   (0.75, 0.77; 39,557 species), 0.70 leaf area, 0.62 seed length, 0.59 fruit length, 0.46 flower diameter; SD ratios 0.83
   to 0.60. At fixed flora value the prediction still falls with latitude: -0.037 (-0.043, -0.031) height, -0.069 leaf area,
   -0.050 seed length per 10 deg. The two errors nearly cancel in the height slope (flora -0.200, photograph -0.184 on the
   same species). Every claim above holds with flora values only.
8. **Coverage and dark species.** Height: 19.2% curated, 31.3% with flora, 55.4% all; leaf area 5.9 / 23.0 / 53.2%; seed
   length 3.3 / 9.0 / 47.7%; fleshy fruit 1.7 / 8.6 / 50.0% (`out/coverage_*.tsv`). 79,531 species (21.7%) have no trait
   record in any layer and 158,583 no size value. Of the dark species 81% occur in one botanical country (57% of all
   species), 52% are wholly tropical; most are in tropical Asia (20,810; Malesia 8,232, Papuasia 4,064), temperate Asia
   (17,268) and South America (15,370). Europe has 12,026, of which Hieracium 4,046, Taraxacum 1,282, Ranunculus 943 and
   Rubus 585 are apomictic microspecies. 98.7% have a described congener; their congeners are 20% shorter (0.94 m against
   1.18 m geometric mean) and less often woody (36% against 46%).

## For the main text

1. Curated databases overstate the latitudinal gradient of plant height by about one half: -0.33 log10 units per 10 deg from
   curated values against -0.21 from flora values alone (difference 0.121, 0.101 to 0.141; 69,804 and 66,388 species), and
   reweighting the curated species to the regions, families and range sizes of all 362,368 species recovers -0.23 without
   any new value. Strong; extends the present sentence (now free of predictions and with a mechanism).
2. The cause is which life forms are measured: trees are 31% of tropical species but 63% of tropical species with a curated
   height, epiphytes 19% against 3%. Strong; new as a number.
3. The bias is specific: seed and fruit size shift in the same direction but weakly (seed length 0.033, 0.011 to 0.058),
   leaf area, woody share and annual share do not. Moderate; new as a boundary.

## For the Supplement

Rewrite Supplementary Note 2 as "which global patterns depend on the species sampled": the table above with all sets, the
weighting sensitivity, same-species comparisons, shrinkage and leak per trait, the life-form composition table, coverage by
continent and range size, the dark-species table, the spectrum table. Figure `fig_macro` (183 mm), `fig_sample` (89 mm).

## Not robust or negative

- Seed-mass gradient after reweighting: sign of change depends on the weighting scheme.
- Fleshy fruit: flora-only is shallower than curated (+0.047, 0.021 to 0.073) but reweighting moves the other way; curated
  has 6,264 species.
- Spines and compound leaves: flora values over-state presence (72% spiny, 85% compound among species with a statement,
  because floras mention the marked state); no share or gradient from them is usable. Annual share from flora values alone
  (22%) has the same problem.
- Trait space does not expand with new species; "all layers" space is distorted by shrinkage.
- All-layer estimates for seed, fruit and leaf size are shallower partly through shrinkage (slopes 0.6-0.7); only the
  flora-only columns count.

## What remains confounded

- Latitude and climate are means over botanical countries, not occurrence points; Moles used species x site records, so
  the published folds are not directly comparable.
- The flora layer has its own geography (strong in China, Africa, North America; weak in Europe and Malesia); reweighted
  flora estimates have effective samples of only about 3,000 species, as do reweighted curated ones.
- Reweighting corrects only for region, family and range size; within those cells measured species are still taller
  (the factor 0.73), so reweighted curated estimates are a lower bound on the correction.
- No phylogenetic model was fitted here (the earlier agent's gave -0.147 against -0.113).
