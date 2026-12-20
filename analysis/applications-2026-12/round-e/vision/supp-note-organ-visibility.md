# Supplementary Note: does a trait need its organ in view?

**Question.** A head that reads a trait from the organ should be more accurate when the organ is in the photograph; a head
that recalls the trait from the lineage should not care.

**Per observation (field test).** Observations whose observers entered a trait value on iNaturalist, predicted by heads that
never saw the genus (stored predictions `baseline-v6/field`). Organ scores come from two small heads on the same BioCLIP 2
embedding: Pl@ntNet-300K organ tags (held-out accuracy 0.79) and iNaturalist flowering/fruiting annotations; the score of an
observation is the maximum over its photographs. Recomputed on ws with the deployed heads (`09_gate.py`; the phenology head
used here was trained on all annotated observations, the original run used genus-held scores, hence 0.43 here against 0.41
in the first run). Intervals: 1,000 resamples of observations.

| Trait | Organ scored | Organ score below 0.1: accuracy (n) | 0.5 or more: accuracy (n) | Difference (95% interval) |
|---|---|---|---|---|
| Flower colour | flower | 0.43 (222) | 0.77 (11,152) | +0.34 (+0.27 to +0.40) |
| Fruit colour | fruit | lowest third of scores: 0.42 (66; 0.30 to 0.55) | highest third: 0.73 (66; 0.62 to 0.83) | +0.30 (thirds; no observation scored below 0.1) |
| Spines | stem or bark | 0.72 (50) | 0.93 (139) | +0.21 (+0.09 to +0.36) |
| Leaf margin | leaf | 0.63 (52) | 0.72 (176) | +0.08 (-0.05 to +0.22) |
| Habit | whole plant | 0.66 (1,231) | 0.72 (910) | +0.06 (+0.02 to +0.09) |
| Leaf arrangement | leaf | 0.68 (117) | 0.63 (408) | -0.05 (-0.15 to +0.05) |
| Leaf complexity | leaf | too few (4) | 0.82 (102) | not estimable |

Colour and spines are read from the organ. Leaf margin, leaf arrangement and habit are predicted almost as well without the
organ in view: for one photograph these come largely from recognising the kind of plant.

**Per species (rerun).** Species values recomputed from only the photographs that show a flower (flower traits) or a fruit
(fruit traits), 146,223 species (`gate1dec-s0`), against the main run; paired resampling of species (300).

| Trait | Species with no photograph of the organ | Predicted value changed | Balanced accuracy, all photographs | Organ in view only | Difference (95% interval) |
|---|---|---|---|---|---|
| Flower colour | 14% | 3.5% | 0.593 | 0.595 | +0.003 (+0.001 to +0.005) |
| Corolla shape | 14% | 5.6% | 0.532 | 0.535 | +0.004 (-0.001 to +0.009) |
| Inflorescence | 14% | 7.3% | 0.601 | 0.596 | -0.006 (-0.010 to -0.002) |
| Flower position | 14% | 5.5% | 0.831 | 0.824 | -0.007 (-0.010 to -0.003) |
| Fruit colour | 43% | 17.9% | 0.376 | 0.389 | +0.013 (+0.007 to +0.019) |
| Fruit shape | 43% | 14.3% | 0.582 | 0.583 | +0.001 (-0.006 to +0.006) |
| Fruit type | 43% | 13.1% | 0.648 | 0.648 | 0.000 (-0.007 to +0.008) |

Scored on flora labels (genus held out; 6,954 to 35,536 species per trait). On the smaller reference sets the changes run
from -0.029 (fruit colour, independent floras, interval -0.079 to +0.013) to +0.048 (flower colour, West Africa, +0.010 to
+0.088) and +0.039 (fruit colour, GIFT, +0.013 to +0.070); table `results/gate-species-level.tsv`.

**Reading.** At species level the attention weights already favour photographs that show the organ, so a hard gate changes
little. What remains is a ceiling set by the photographs: on average 10% of a species' photographs show a fruit and 43% of
species have none. In the correctness model (Supplementary Table: factors), the share of photographs with the organ in view
raises the odds of a right flower or fruit value by 1.15 per standard deviation (1.13 to 1.17); accuracy is 0.46 for species
with no such photograph and 0.65 where more than 60% show the organ.

Files: `results/gate-field-test.tsv`, `results/gate-species-level.tsv`, `results/gate-inview-share.tsv`.
