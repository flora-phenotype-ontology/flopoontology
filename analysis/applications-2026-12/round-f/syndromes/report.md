# Global biogeography of flowers and defences (agent `syndromes`, 20 Dec 2026)

Six hypotheses were written down before the outcome tables existed (`hypotheses.md`); literature in `literature.md`.
No strong new syndrome was found. One textbook relation fails in flora values (spines and large herbivores), one is
confirmed at the largest scale so far (insular woodiness), and the island tests that would have been new cannot be decided:
the floras describe only 70 to 143 endemics of oceanic islands, and the photograph models, which cover 2,186, make
different errors on island and mainland species.

## Data and methods
Universe: 364,703 accepted WCVP species with a native range; 6,654 are confined to oceanic islands, 14,790 to old
fragments (Madagascar, New Zealand, New Caledonia, Seychelles, Socotra), 45,362 to continental islands, 266,411 to
mainland (`01_build.py`). Layers, never pooled: flora values (labels v6: flower colour 57,517 species, habit 49,601, seed
length 22,280); "stated spinescence", my closed-world reading of the 1.94 million species-level flora statements: a species
is spinescent if any source gives a thorn, prickle or spiny organ, among the 62,121 species with at least five vegetative
statements (3,231 spinescent, 5.2%), always with the flora source as stratum or fixed effect and the number of statements
as covariate; curated values (GIFT, AusTraits, TRY); WCVP life form; photograph predictions (142,090 species; DINOv3 as
check). Island contrasts: Mantel-Haenszel odds ratio of island endemics against mainland species of the same genus,
bootstrap over genera, permutation within genera (`03`, `07`). Herbivores: PHYLACINE 1.2.1 ranges of the 470 terrestrial
mammals of 10 kg or more with at least 90% plant diet (180 extinct in prehistory), current and present-natural, counted
per botanical country (`02`), averaged over a species' native countries; logistic models with family and source fixed
effects, errors clustered by 52 WCVP regions (`04`, `08`); 1,000 permutations of country values within continents (`04c`).
Flower birds: species of hummingbirds, sunbirds and honeyeaters with 10 or more GBIF observation records per botanical
country (GBIF search API, 20 Dec 2026; a proxy; `05`). Colour models as for herbivores (`06`, `06c`, `06d`).

## Results per hypothesis

**H2 (control). Insular woodiness: supported; confirms.** Within genera, oceanic-island endemics are woody more often:
odds ratio 5.5 (95% interval 3.9 to 8.1) from WCVP life form (3,309 island endemics, 671 genera; 66% against 38% woody),
5.8 (3.9 to 9.1) from curated values (2,522; 578 genera), 4.0 (2.1 to 34) from flora values (112 species) and 4.0 (3.1 to
5.1) from photographs. With rainfall and temperature of the range fixed the difference stays (+6.2 points, 4.1 to 8.7).
Seven of eight island groups show it (Hawaii 8.0, Macaronesia 20.6; not the small Atlantic islands). Fragments 2.3 (1.4 to
3.7); continental islands 1.06 (0.77 to 1.44). The contrast design therefore detects a known effect.

**H1. Loss of spines on oceanic islands: undetermined.** Stated spinescence: 8.6% of 70 island endemics against 7.8% of
2,286 mainland congeners in 38 genus-by-source strata; odds ratio 0.78 (0 to 1.17); with range climate fixed, -4.2 points
(-11.0 to -0.4; 50 species). The interval allows both no loss and a loss by half. Photographs give a clear loss: 15.3%
against 23.4% predicted spinescent, odds ratio 0.46 (0.36 to 0.58; 2,186 endemics, 609 genera; permutation P = 0.001),
0.19 (0.09 to 0.36) at high confidence, in all eight island groups (0.27 to 0.71), with climate and growth form fixed, and
with DINOv3 (-4.7 points, -6.5 to -2.9). It weakens as predicted: fragments 0.78 (0.61 to 0.97; New Caledonia 0.29, New
Zealand 0.78, Madagascar 0.91), continental islands 0.96 (0.85 to 1.08), where stated values agree (1.16, 0.61 to 1.89;
1,864 endemics, 605 genera). The placebo (opposite leaves) is null (0.92, 0.70 to 1.18). I do not accept the photograph
result: among species with a stated absence of spines the model called 4.9% of 61 oceanic endemics spinescent against
18.5% of 3,748 mainland species (curated values; P = 0.004; flora statements 10.6% of 47 against 20.3%), and it found 8
of 17 stated-spinescent island endemics against 66 to 72% on the mainland. The model under-calls spines on island
species at fixed truth by about as much as the effect.

**H3. Island flowers white or green, small: undetermined.** Flora values hold 59 oceanic endemics in 34 genera: white or
green 0.82 (0.31 to 2.5), blue or purple 1.14 (0.34 to 2.6), size -0.007 log10 (-0.137 to 0.073). Photographs: white or
green 1.29 (1.11 to 1.53), blue or purple 0.59 (0.43 to 0.81), red or orange 1.18 (0.91 to 1.49), diameter -0.006 log10
(-0.016 to 0.003); but the model finds white or green flowers in 87% of island endemics that have them against 60% on the
mainland (48 species), which alone produces the white excess. Continental islands (flora values, 1,805 endemics, 483
genera): blue or purple 0.51 (0.35 to 0.81), red or orange 1.44 (1.03 to 1.75); the placebo fails there (opposite leaves
2.99, 1.44 to 6.31), so this is a contrast between floras and latitudes. Symmetry was not tested (too few statements).

**H4. Larger seeds, more fleshy fruits: seeds undetermined; fleshy fruit weakly supported.** Seed length, flora and
curated values: +0.015 log10 (-0.062 to 0.079; 51 island endemics, 36 genera). Photographs: +0.028 (0.016 to 0.040), about
7% longer, from predictions that shrink differences to 0.62. Continental-island endemics have shorter seeds (-0.036,
-0.061 to -0.013; 867 species, 240 genera), against the prediction. Fleshy fruits within families: curated 2.9 (0.83 to
7.8; 636 island endemics), photographs within genera 2.0 (1.6 to 2.6), flora values 17.8 (2.4 to 149; 51 species).

**H5. Spines follow large herbivores, extinct faunas more than living ones: rejected in flora values; other layers
confounded.** Stated spinescence, 52,942 species, family and source fixed: odds ratio per 14 herbivore species (1 s.d.)
0.89 (0.79 to 1.00) for present-natural richness, 0.93 (0.82 to 1.05) for current richness, 0.86 (0.74 to 1.01) for the
richness lost at fixed current richness. Old World 0.94 (0.84 to 1.05), New World and Australasia 0.88 (0.72 to 1.08),
woody species 0.86, megaherbivores 0.92, without family effects 1.04 (0.89 to 1.21), the global source alone 0.87, mean
richness per raster cell 0.94. Africa alone, woody species, current richness (post hoc; the setting of Charles-Dominique
et al.): 0.98 (0.82 to 1.17; 3,901 species). No estimate lies outside its permutation null (P = 0.12 to 0.35). In the same
model, halving the rainfall of the range raises the odds by 1.45 (1.27 to 1.67) and each degree of temperature by 1.06
(1.03 to 1.08); per country, the surplus of spinescent species correlates with temperature at 0.42 and with herbivores at
-0.14. For present-natural richness an increase larger than 21% per 14 species is excluded in every flora-value model. Curated values
(6,868 species, two thirds Australian) give 2.68 (1.69 to 4.26) for current richness, permutation P = 0.06; GIFT records
mostly presences and AusTraits both states, so this compares databases. Photographs give 1.08 (0.98 to 1.19) and 1.20
(1.06 to 1.36) for lost richness, permutation P = 0.51, mainland species alone 0.97; the model's false-positive rate at
stated absence runs from 13% (tropical Asia) to 25% (South America), and 4% in the Pacific (curated values), so its geography is not usable.

**H6a. White and yellow flowers increase with latitude: rejected; blue and purple increase (repeats an earlier project
result).** Within families, rainfall fixed, per 10 degrees: white 1.00 (0.94 to 1.06) from flora values and 1.02 (0.94 to
1.11) from photographs; yellow 1.01 (0.96 to 1.06) and 1.02; blue or purple 1.14 (1.08 to 1.21; 55,551 species) and 1.19
(1.11 to 1.29; 133,131); red 0.88 (0.81 to 0.94). Family-adjusted share of blue or purple: 19% at 0 to 10 degrees, 29% at
40 to 50. It is positive on five continents in flora values (1.09 to 1.51; interval above 1 on three) but only in the northern hemisphere (1.17; southern
1.00; photographs 1.24 and 0.89), and beyond the permutation null (P = 0.001 and 0.018). Per km of mean elevation white
falls (0.77, 0.73 to 0.81) and blue or purple rises (1.23, 1.15 to 1.31). Only 767 species with a flora colour have range
centres above 50 degrees, so the arctic, where fly pollination dominates, is not tested.

**H6b. Red and tubular flowers follow flower birds: weakly supported for red or orange, not for tubular.** Per tenfold
more bird species, climate fixed: red or orange 1.33 (1.05 to 1.67) from flora values and 1.42 (1.15 to 1.77) from
photographs; permutation P = 0.13 and 0.04; with latitude added 1.20 (0.91 to 1.58) and 1.26 (1.09 to 1.47). Red alone
1.22 (0.96 to 1.56) and 1.26 (0.96 to 1.67). Tubular 1.05 (0.79 to 1.41) and 1.13 (0.90 to 1.41). Within the Americas
hummingbird richness shows nothing in flora values (red or orange 1.10, 0.71 to 1.71). Within shared genera (photographs;
post hoc split) red is twice as frequent in North America as in Europe (3.6% against 1.7%; 2.1, 1.25 to 3.7) but, above 30
degrees, less frequent than in temperate Asia (2.3% against 4.2%; 0.59, 0.39 to 0.86; flora values 0.59).

## Surprise and novelty
Searched: web searches on each theme (listed in `literature.md`) and Crossref for every reference. Closest prior work:
Souza Ferreira et al. 2026 (2,686 mimosoid legumes: extinct herbivores add to models of spinescence, climate and soil
weigh more); Charles-Dominique et al. 2016 (1,852 African woody species); Meredith et al. 2019 (no island difference in
spinescence, floras without lineage control); Zizka et al. 2022 (insular woodiness); Hetherington-Rauth & Johnson 2020
(556 Pacific species, flowers). New here: spinescence against herbivores across all families (20 times more species);
the within-genus island contrasts at 2,000 to 3,300 endemics. Not new: woodiness; blue and purple in cold ranges
(earlier draft `paper/trait-vision`); red with birds (Note 12 used visit records).

## For the main text
1. Across 52,942 species, the share of spinescent species within families does not rise with the number of large
   herbivore species in the native range, living, extinct or lost (odds ratio 0.89 per 14 species, 0.79 to 1.00), while
   halving the rainfall raises the odds by 1.45 (1.27 to 1.67). Moderate; extends (first whole-flora test; a negative at
   the grain of botanical countries).
2. Within genera, endemics of oceanic islands are woody 5.5 times as often by odds as mainland congeners (3.9 to 8.1;
   3,309 endemics, 671 genera). Strong; confirms.
Not for the main text: any island result on spines, colour or seeds.

## What remains confounded
- Herbivore richness is counted per botanical country, not per habitat; savanna and forest share a country. A null at
  this grain does not contradict site-level studies. Stated spinescence misses spines that floras leave out (5% of species).
- Flora sources are regional, so source effects remove part of the geography; the global source alone agrees.
- Photograph predictions of spines differ in error rate by region and island class. For the paper: geographic contrasts of
  a predicted trait need error rates measured on both sides.
- Island tests need island floras. Transcribing the floras of Hawaii, New Zealand and New Caledonia would decide H1.
- Bird richness from GBIF records includes vagrants and escapes (Norway 7 hummingbird species) and follows the tropics.
- Model fits used 300 iterations; repeated fits differed in the second decimal.

Figure: `fig_spines.pdf` and `.png` (183 mm; `09_figure.py`). Tables in `out/`; logs `out/*.log`.
