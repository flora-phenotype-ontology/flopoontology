# What limits FLOPOVision, where it fails, and how its errors are biased (agent `vision`, 19 Dec 2026)

## Question
The paper reports mean balanced accuracies (0.78 independent floras, 0.87 AusTraits, 0.65 GIFT) for traits read from
photographs and herbarium sheets in genera the heads never saw. A user who fills a regression with these values needs to know
three things the means do not say: what sets the ceiling, whether the gaps the predictions are meant to fill (tropics, regions
without a flora) are served worse, and whether the errors pull towards the lineage, which would shrink every within-clade
effect. Known: models pick up shortcuts (Geirhos 2020, doi:10.1038/s42256-020-00257-z); accuracy measured where reference
data are dense overstates accuracy elsewhere (Meyer & Pebesma 2021, doi:10.1111/2041-210X.13650; 2022,
doi:10.1038/s41467-022-29838-9); trait data are sparsest in the tropics (Cornwell 2019, doi:10.1111/ecog.04481); the one
earlier photograph-to-trait study reports correlations only (Schiller 2021, doi:10.1038/s41598-021-95616-0). New here: a
per-trait split of accuracy into lineage and image, shrinkage factors for use in regressions, and a calibration test of the
released "expected accuracy" by region. No novelty search was run.

## Data
Existing prediction files only. Photograph model `bulk1dec-s0` (BioCLIP 2, all photographs, 146,223 species),
DINOv3 `bulk1d3dec-s0`, sheet model `herb-d-cat-mlp-cal` (101,941 species), organ-gated `gate1dec-s0`, pilot-photograph run
`final1dec-s0`. References: flora labels v6 with the genus held out (401,734 species-trait pairs, 61,748 species, 26 traits;
306,845 pairs with one allowed value), independent floras (16,141 pairs), AusTraits (62,328), GIFT (138,246), TRY (39,062),
West Africa (3,643). My scorer reproduces the published means (0.780 / 0.868 / 0.704 / 0.714; GIFT 0.638 against 0.649, one
trait fewer). Covariates: WCVP June 2026 (life form, climate, native botanical countries), order from the GBIF backbone.
"Flora coverage" of a species = mean, over its native botanical countries, of the share of native species with a label from
a regional flora (not WFO or POWO): Colombia 9%, Western Australia 5%, China South-Central 83%.

## Methods
Balanced accuracy as in `bench.py`; intervals from 200-300 resamples of species (genera for pair tests and slopes).
Lineage baseline: most common value of the family among labelled species of the other genera. Correctness model: logistic
regression of right/wrong on seven factor groups with trait effects, standard errors clustered by genus; a factor's share =
log-likelihood lost when it is dropped, over the total gain beyond trait effects. Pair test: pairs of species with different
single values, right when the log-odds favour each species' own value, at three levels (same genus; same family, different
genera; different families), one vote per genus or family and trait. Shrinkage: slope of predicted on reference log10 size,
overall and after removing family or genus means; a second reference as instrument removes the error of the first.
Scripts `00`-`10`.

## Results

**1. What limits accuracy** (306,845 pairs, 60,625 species; accuracy 0.666; AUC 0.681 traits only, 0.737 full)

| Factor | Odds ratio per SD (95%) | Share of explained |
|---|---|---|
| Value is the usual one of the family | 1.84 (1.76-1.92) | 56% |
| Trait varies within the genus | 0.77 (0.75-0.79) | 15% |
| Class frequency (log) | 0.68 (0.65-0.70); alone 0.1% | 21% (sign set by the rare-class shift) |
| Photographs (log10) | 1.16 (1.14-1.17) | 5% |
| Organ in view (flower, fruit traits) | 1.15 (1.13-1.17) | 4% |
| Label noise (sources, reliability) | 1.05-1.09 | 2% |
| Organ size | 0.98 (0.97-1.00) | 0.1% |

Accuracy is 0.74 when the species has its family's usual value and 0.55 when not; 0.80 in genera uniform for the trait, 0.44
where over half the congeners differ. Learning curve: balanced accuracy 0.627 with one photograph, 0.673 with 5-8, 0.716 with
33-64, 0.756 with more than 512. Controlled (same species, pilot sample of about 60 against all photographs): +0.8 points
(0.6 to 1.1) for a median of 2,401 and +1.0 (0.7 to 1.4) for 14,034. The curve is flat beyond about 60.

**2. Where the models fail** (photograph model, flora labels, balanced accuracy within group)

| Group | Balanced accuracy (95%) | Species |
|---|---|---|
| Not tropical / tropical | 0.720 (0.716-0.723) / 0.699 (0.694-0.703) | 33,741 / 24,174 |
| Flora coverage >50% / 15-50% / <15% | 0.733 / 0.713 / 0.661 (0.655-0.671) | 29,149 / 17,994 / 14,446 |
| North America / Africa / South America | 0.695 / 0.684 / 0.647 (0.641-0.652) | 12,881 / 15,310 / 15,877 |
| Dicots / monocots / ferns | 0.741 / 0.627 / 0.587 (0.568-0.613) | 45,929 / 13,112 / 2,171 |
| Range: 10+ countries / one | 0.746 / 0.673 | 17,407 / 13,484 |
| 1,000+ photographs / 1-2 | 0.758 / 0.633 | 9,957 / 4,000 |

Lowest orders: Arecales 0.47, Zingiberales 0.48, Poales 0.57; succulents 0.58. Independent floras: tropical 0.721 against 0.764. GIFT: 0.617 against 0.639 (interval of the
difference includes zero), but plain accuracy 0.735 against 0.822. Species without any flora: AusTraits 0.813 against 0.868
for training species; GIFT 0.641 against 0.649; by flora coverage on GIFT 0.643 / 0.645 / 0.642 (no difference). Sheets: tropical 0.687 against
0.705; coverage <15% 0.647 against 0.719.

**3. Bias towards the lineage**

| Measure | Photo | DINOv3 | Sheet |
|---|---|---|---|
| Pairs right, same genus | 0.745 (0.738-0.752) | 0.724 | 0.721 |
| Same family, different genera | 0.778 (0.769-0.788) | 0.768 | 0.744 |
| Different families | 0.890 (0.887-0.892) | 0.875 | 0.881 |

Family-majority guess against the model (mean of 26 traits, flora labels): chance 0.323, family 0.484, model 0.719; the
image adds 0.235 (0.232-0.238), and lineage is 41% of the above-chance accuracy (39% independent floras, 35% AusTraits, 64%
TRY). Per trait the lineage share runs from 3% (spines) and 7% (life span) to 85% (stem shape) and 97% (fruit type, where
the image adds 0.017, interval -0.002 to +0.031, and congeners are ordered at 0.556). On independent floras the family guess
beats the model for fruit type (0.80 against 0.68). Binary traits: the usual value of the family is recalled at 0.84, the
unusual at 0.70 (0.69-0.70); the posterior output over-predicts the usual value by 2.9 points (multi-class 3.3), the
released decision output under-predicts it by 2.5. Within a family, Youden's J is 0.53 (0.70 on independent floras): a
difference in the frequency of a binary trait between two groups of one family is seen at 53-70% of its size.

Sizes (photograph model; slope of predicted on reference, log10):

| Trait | All species | Within family | Within genus | Error-corrected, all / within family |
|---|---|---|---|---|
| Height | 0.76 (0.75-0.77) | 0.63 | 0.41 | 0.80-0.83 / 0.72-0.76 |
| Leaf length | 0.64 (0.62-0.67) | 0.51 | 0.38 | 0.75-0.78 / 0.60-0.71 |
| Leaf width | 0.71 | 0.60 | 0.48 | 0.76-0.85 / 0.68-0.75 |
| Fruit length | 0.59 | 0.43 | 0.25 | 0.62 / 0.48-0.51 |
| Seed length | 0.62 | 0.45 | 0.26 | 0.67-0.74 / 0.46-0.57 |
| Flower diameter | 0.46 | 0.38 | 0.33 | not available |

A regression with a predicted size as the response returns about 0.8 of the true slope for height across all species
(multiply by 1.2-1.25) and about 0.74 within families (multiply by 1.3-1.4); for fruit and seed size within families about
half. As a predictor the slope of reference on prediction is 1.10-1.30, so coefficients are inflated by 10-30%. Worked case:
height against absolute latitude on 38,428 species with both values, -0.199 per 10 degrees with flora values and -0.183 with
predictions, ratio 0.92 (0.89-0.94); within families 0.87 (0.84-0.89). The loss is smaller than the shrinkage factor,
because part of the prediction error follows the environment.

**4. Calibration.** Stated confidence, photograph model: under-confident on flora labels (confidence 0.649, accuracy 0.699;
gap +0.050), independent floras (+0.058) and AusTraits (+0.067); on GIFT level outside the tropics (0.000) and
over-confident in them (-0.046; South America -0.045). Expected accuracy of the predicted layer, on 63,249 pairs without a
flora statement that have a curated value: expected 0.881, observed 0.826 (gap -0.055, -0.058 to -0.053); tropical -0.065,
other -0.034; South America -0.087, Africa -0.013; agree 0.923 expected and 0.873 observed, differ 0.654 and 0.571, sheets
only 0.868 and 0.805, photographs only 0.880 and 0.883. By reference: AusTraits -0.025, TRY -0.035, GIFT -0.070, West
Africa +0.020. Ranking holds: observed 0.43, 0.50, 0.58, 0.65, 0.75, 0.93 for expected 0.41, 0.55, 0.66, 0.76, 0.85, 0.97.

**5. Photograph against sheet** (58,304 species with both)

| Trait group | Photo | Sheet | Sheet minus photo (95%) |
|---|---|---|---|
| Colour | 0.572 | 0.380 | -0.192 (-0.199 to -0.186) |
| Leaf traits | 0.648 | 0.687 | +0.039 (+0.037 to +0.041) |
| Whole plant | 0.799 | 0.823 | +0.023 |
| Stem (hair, shape, spines) | 0.753 | 0.732 | -0.021 |
| Species with 1-9 photographs | 0.603 | 0.651 | +0.048 (+0.044 to +0.052) |
| Succulents | 0.656 | 0.594 | -0.062 |

Flower colour 0.596 photo against 0.383 sheet; spines 0.80 against 0.59 (independent floras); leaf arrangement +0.059, leaf complexity +0.033, leaf apex +0.032 for sheets. Sizes: sheets better for
leaf length (Spearman 0.889 against 0.868), leaf width, leaflets and vein number (+0.076); photographs better for flower
diameter (0.791 against 0.763) and height. Among the 61,973 pairs where one model is right, sheets win less often for
colour (odds ratio 0.23), stems (0.58) and with more photographs (0.82 per SD), more often with more sheets (1.20); organ
size has no effect (1.00, 0.97-1.03). Agreement: 70% of pairs; right in 0.80 if they agree, 0.47 if not (independent
floras 0.88 and 0.39-0.43). Adding agreement and sheet confidence to photograph confidence raises the AUC for "is the
photograph value right" from 0.740 to 0.779 (independent floras 0.830 to 0.882), on genera not used to fit.

**6. Organ visibility:** `supp-note-organ-visibility.md`.

## For the main text
1. Lineage accounts for 41% of the above-chance accuracy and the image for 59%; congeners are ordered at 0.745, families at
   0.890; fruit type and stem shape are almost wholly lineage. Strong; extends the paper's congeneric test. Panel
   `figs/panel-lineage-image`.
2. Predictions are shrunk towards the lineage: height slope 0.76 overall, 0.63 within families, 0.41 within genera;
   regressions on predicted sizes need a factor of 1.2-1.4. Strong; new here; it qualifies the paper's own
   latitude analysis.
3. Accuracy is 2 points lower in the tropics and 7 points lower for species from regions with under 15% flora coverage, and
   the released expected accuracy is 5.5 points too high (6.5 tropical, 8.7 South America). Moderate (references differ);
   negative; must be stated. Panel `figs/panel-where`.

## For the Supplement
The organ-visibility note (written), every table in `results/`, and `figs/supp-calibration-shrinkage`.

## Not robust or negative
- Organ size explains nothing; class rarity explains nothing on its own.
- The tropical deficit is clear on flora labels and independent floras, not significant in balanced accuracy on GIFT, and
  absent on AusTraits (tropical 0.845 against 0.826).
- Flora coverage has no effect when scored on GIFT.
- More photographs beyond about 60 add one point.
- A hard organ gate changes species-level accuracy by -0.7 to +1.3 points.
- The whole correctness model explains little (McFadden gain 5.8% beyond trait effects).
- Within-group accuracies are all below the pooled value (pooling lets group differences help): compare groups with each other.

## Confounded
Flora labels are both training signal and largest test set (genus held out, but the same reading errors recur); the factor
"usual value of the family" also absorbs label error, since wrong labels are more often unusual. Low-coverage regions also
have fewer photographs (median 32 against 107), other clades and other floras (WFO-only labels: accuracy 0.64 against 0.68).
Shrinkage slopes mix model shrinkage with reference error; the instrumented values correct one reference only and assume
independent errors of the two references. GIFT values partly derive from the same floras. Photograph and sheet models share
the encoder and labels, so agreement over-states independent confirmation. The field-test phenology head saw the test genera.
