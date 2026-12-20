# Leaf form and climate on the regional floras of the world (agent `leafclimate`, 20 Dec 2026)

## Data

Species: 120,965 woody and 92,616 herbaceous dicot species (WCVP; monocots, gymnosperms, ferns excluded by family). Leaf
margin from floras for 12,346 woody (6,188 trees) and 11,813 herb species; from the photograph head (BioCLIP 2, genus held
out) for 48,909 and 45,432; AusTraits 7.0.0 for 9,199 matched Australian species (93% agreement with flora values, 848
species). Untoothed share P scored as in leaf-margin analysis (entire or lobed without teeth = 1, both states = 0.5).
Units: 335 WCVP botanical countries with WorldClim 2.1 climate (area-weighted mean and SD of the 10-arc-minute cells);
units with 30 or more scored species. **Resolution: a botanical country, median about 10^5 km2; species climate is the mean
over native countries. Slopes per degree are attenuated against site data by an unknown amount.**

Feasibility finding that governs everything (`out/feas_*.tsv`): floras state the margin for 14-45% of the woody dicots they
describe, and silence mostly means entire: the photograph head calls 59% of stated and 84% of unstated species untoothed
(within families +0.09). Estimators, fixed before any trait-climate relation was computed (addendum in `hypotheses.md`):
**F** flora values only (level biased low); **C** flora values plus photograph head for unstated species, corrected for the
head's two error rates (true-positive 0.93, false-positive 0.26); **PH** photograph head alone; **A** AusTraits. C overshoots:
in New South Wales, where AusTraits covers 82% of woody dicots, P is 0.84 (A), 0.94 (C), 0.75 (F). The level of P is
therefore known only to about +-0.1; slopes and offsets agree across estimators unless stated. Intervals: bootstrap over
countries (regional tests) or families (species tests), 1,000-2,000 resamples.

## Verdicts

**H1. The rule holds across regional floras: supported; "one slope": rejected.** Woody dicots, F: slope 0.0146 per degree
(0.0131, 0.0163), r = 0.78, 284 countries, 12,346 species; C: 0.0171 (0.0155, 0.0190), r = 0.75, 317 countries. Trees: F
0.0243 (0.0214, 0.0272), r = 0.87, 235 countries; C 0.0288 (0.0257, 0.0315), r = 0.86, 295 countries; with countries whose
internal SD of MAT is below 2 C, 0.030 (F) and 0.036 (C), against 0.033 implied by Wolfe's calibration. Rainfall adds nothing
(coefficient -0.02, -0.07 to 0.03, trees F). With seven continental groups in the model the common slope falls to 0.0069 (all
woody, F) and 0.015 (trees, F); slopes within groups run from 0.005 (Africa) to 0.021 (North America) for trees (F)
(`out/check_slopes_by_region.tsv`). Confirms Li et al. 2016 (trees, not all woody plants) at world scale.

**H2. Southern offset: supported; cause: mostly lineage composition, and climate is not independent of it.** Among
extratropical countries, southern tree floras have a higher untoothed share at equal MAT by 0.25 (0.21, 0.29; F, 11 southern
of 124 units), 0.28 (0.23, 0.34; C, 22 of 171), 0.29 (PH); permutation of the south label P < 0.0002 (5,000 permutations).
Each landmass alone against the northern units: Africa 0.26 / 0.20, South America 0.21 / 0.25, Australasia 0.38 (C; F has too
few species there). AusTraits: the seven Australian states have P = 0.77-0.84 for woody dicots and 0.73-0.95 for trees with
no trend from Tasmania (10 C) to the Northern Territory (25 C). At the within-extratropics slope the offset equals 12-17 C,
far more than the 3-5 C of site calibrations; whole floras include the sclerophyll shrublands and woodlands that site
calibrations avoid. Prediction (a), "climate does not explain it", is rejected: with cold-month minimum, seasonality and
rainfall the offset halves (0.11, 0.07 to 0.16, F; 0.14, 0.06 to 0.23, C). Prediction (b) is supported: giving every species
the mean margin of its family, estimated only from species of other continents, reproduces 63% (50, 72; F) and 67% (62, 73;
flora + AusTraits) of the tree offset; genus means reproduce all of it (0.98, 0.94 to 1.03). The species-level version with
flora values is uninformative (1,031 southern species; offset 0.01, -0.08 to 0.09).

**H3. Within genera the rule is weaker: undetermined by the criterion I set; the adaptive component is real.** Woody
dicots, flora values: slope of untoothed on species MAT 0.0217 (0.0138, 0.0303) across species, 0.0109 within families,
0.0073 (0.0025, 0.0120) within genera (11,356 species, 1,092 genera); ratio genus/overall 0.33 (0.13, 0.59). I required a
ratio below 1/3 with the upper bound below 1/2; the bound is 0.59. Trees: 0.43 (0.26, 0.68). The same ratio for control
relations is 0.38 (leaf area on rainfall) and 0.33 (height on MAT), so the drop within genera is what coarse ranges do to any
trait and says nothing special about margins. Occurrence-based MAT (iNaturalist points, 2,146 species): within-genus slope
0.0023 (-0.0037, 0.0098), ratio 0.12 (-0.27, 0.50). Phylogenetic logistic regression (9,673 species): 0.092 log-odds per
degree against 0.108 without the tree. Photograph head on 42,148 species without flora value: within genus 0.0020 (0.0006,
0.0039), ratio 0.21.

*Post hoc (composition test applied to the global slope, with a benchmark).* Same scored species, leave-one-out family
means: family membership reproduces 75% (71, 79) of the regional slope for woody dicots and 64% (62, 67) for trees; with
family means learned only on other continents 69% (63, 75) and 57% (52, 61); genus 85% and 81%. Family means permuted among
families give 0% (-0.5 to 0.5). Benchmark by simulation: if margin depended only on each species' own temperature, the
share would be 38% (34, 44) for woody dicots and 42% (37, 49) for trees, because families differ in where they live; under
pure lineage sorting 100%. The observed shares lie between: both processes act; the within-family remainder for trees is
0.0087 per degree (0.0074, 0.0100), the within-genus remainder 0.0047 (0.0040, 0.0054). The photograph head gives higher
shares (0.81-0.95), as predictions carry lineage; not used.

**H4. Herbs do not follow the rule: supported.** Regional slope for herb dicots: F -0.0001 (-0.0008, 0.0006), r = -0.02, 301
countries, 11,813 species; C 0.0023 (0.0014, 0.0033); PH 0.0000. Herb/woody ratio on the same countries 0.00 (-0.05, 0.04; F)
and 0.14 (0.10, 0.19; C). Species level -0.0035 (-0.0088, 0.0042); photograph head, 37,429 species without flora value,
-0.0008; AusTraits herbs 0.006 (-0.004, 0.021); phylogenetic logistic slope -0.029 (SE 0.003; such SEs are optimistic). By
continent the herb slope is within +-0.004 of zero in every group with F. No sign reversal of note. Bailey and Sinnott's
1916 exclusion of herbs holds worldwide; the single-site hint in Peppe et al. 2011 that herbs might serve is not borne out.

**H5. A whole-flora calibration shifts palaeotemperatures by more than 1 C: undetermined.** The answer changes sign with the
estimator. Trees, countries with MAT SD below 3 C, MAT at P = 0.5: F 19.6 C (19.2, 20.1), which is 3.2 C above Wolfe; C 15.1 C
(14.7, 15.6), 1.3 C below; northern extratropics with C: MAT = 1.5 + 29.1 P (slope 26.4, 33.0), within 1 C of Wolfe's
1.14 + 30.6 P at all three P. So the slope of Wolfe's calibration is recovered from regional floras, but the intercept cannot
be fixed better than about +-3 C because unstated margins are not missing at random. All woody dicots instead of trees move
the calibration by up to 3 C (estimator C). Second part (regions differ by more than 3 C at P = 0.5): yes in both estimators (C:
North America 16.8, Europe 16.1, temperate Asia 14.9, Africa 11.8, South America 12.0 C; F: 22.5, 25.5, n/a, 18.7, 20.6), but
P = 0.5 is an extrapolation for the tropical groups.

**H6. Leaf size, not margin, carries most climate information within family and growth form: supported for rainfall,
undetermined for temperature.** Woody dicots with both traits (8,710 species), within family: variance of log rainfall
explained 14.3% by leaf area against 0.3% by margin (difference 14.0, 9.2 to 18.7); of MAT 4.3% against 1.2% (difference 3.1,
-1.5 to 6.7). Acuminate apex is second for rainfall (4.5%, 19,725 species). All five flora traits jointly: 5.5% of MAT, 12.7%
of rainfall (2,887 species). In herbs every trait is below 1.2% for MAT.

**H7. Sign reversals between regions: none found.** Seven rules in seven regions, within families, Holm-corrected
(`out/H7_rules_by_region.tsv`): no rule has opposite signs with both intervals excluding zero. Leaf area with rainfall is
positive in five groups (world 1.03 log10 units per tenfold rainfall; 0.84, 1.19; 48,229 species). Leaf area with MAT: +0.014
(0.005, 0.024) per degree in wet ranges, -0.002 (-0.011, 0.010) in dry ranges, as Wright et al. 2017. Acuminate apex ("drip
tip") with rainfall: +0.44 per tenfold rainfall (0.37, 0.52), positive on four continents (Africa, tropical Asia, North and
South America) - so not only in the tropics, against my prediction. Hairy and leathery leaves with dryness: positive worldwide,
significant in North America (both) and Africa (hairs). Compound leaves: flora values overstate presence (unusable); curated
values are 88% Australian.

## Surprise and novelty

Searched (20 Dec 2026): web and Crossref for global species-level tests of the margin rule, regional calibration offsets,
herbs, compound leaves and drip tips (queries in `literature.md`). Closest prior work: Li et al. 2016 (10,480 Chinese woody
dicots; trees yes, shrubs weak; phylogenetic signal), Adams et al. 2008 (North American range maps), Little et al. 2010 (17
sites; phylogeny weakens the proxy), Hinojosa et al. 2010 (South America, historical signal), Greenwood et al. 2004 and Steart
et al. 2010 (southern offsets of 3-8 C), Peppe et al. 2011 (92 sites; hemisphere offset unexplained). None of the results
overturns a textbook rule. What is new is scale and a number for an open dispute: the southern offset replicated separately
on three landmasses at whole-flora scale, and two thirds of it reproduced from family membership learned on other continents.
The direction will not surprise a specialist; the size (a quarter of tree species) and the cross-continent prediction are
new. Not found is not proof of absence.

## For the main text (at most two)

1. Across 235 botanical countries the share of dicot tree species with untoothed leaves rises by 2.4 points per degree of
   mean annual temperature (2.1 to 2.7; r = 0.87; 6,188 species with flora values), while among 11,813 herb species it does
   not change (-0.01 points per degree; -0.08 to 0.06). **Strong; confirms** (first test on all continents; herbs untested
   at this scale).
2. At equal temperature, tree floras south of 23.5 S hold 25 points more untoothed species than northern ones (21 to 29), on
   each of three landmasses; family membership with margins learned on other continents reproduces about two thirds of the
   gap (63%; 50 to 72), and winter cold with seasonality about half. **Moderate; extends** (settles direction of an open
   dispute, lineage against environment, but the two overlap and the southern units are 11 to 22).

## What remains confounded

- Reporting: floras state toothed margins more readily than entire ones; the level of P, and so any absolute
  palaeotemperature calibration, is uncertain by about 0.1 in P (3 C). Slopes and offsets were checked in three estimators.
- The photograph head's false-positive rate rises from 0.21 in cold to 0.35 in hot ranges (`out/error_rates.tsv`), which
  inflates C and PH slopes; F is free of this.
- Resolution: botanical countries mix elevations; species climate is a country mean. Within-genus and within-region slopes
  are attenuated; the control traits show the same attenuation.
- Regional floras are not fossil assemblages: they pool habitats, and "woody dicots" include dry shrublands. Differences
  from site calibrations are differences of sampling unit as well as of flora.
- Lineage and climate are not separable by design: southern lineages sort along winter cold. The composition share is
  bounded below by the 38-42% that pure adaptation would produce.
- Flora values in the southern extratropics are few (12 countries; none in Australasia without AusTraits).
- Leaf habit (evergreen or deciduous), the main proposed cause of the offset, was not tested: flora values exist for 5,288
  species only.
- Family-bootstrap intervals for species-level slopes are wide; phyloglm standard errors are too small.

## Files

Scripts `01_country.py` to `13_figure.py` (run in order with `~/tmp/paper-d/flowering/venv/bin/python`);
tables in `out/`; figure `fig_leafclimate.pdf` / `.png` (183 mm: trees, two estimators; herbs; southern offset).
