# Agent `winners`: does the flowering response to temperature predict which species gain and which lose? (20 Dec 2026)

## Question
Willis et al. 2008 (Concord) reported that species whose flowering does not follow temperature declined; Willis et al. 2010,
Wolkovich et al. 2013 and Gallinat et al. 2025 that non-native species follow temperature more closely. These rest on one
to five sites or one region, 36 to 347 species. The catalogue allows the test on 5,512 species in 503 two-degree cells
between 30 and 65 N, with replication on three northern landmasses and in the south.

## Data and method (details in `hypotheses.md`, written before the first model run; scripts `01_prep.py`, `lib2.py`, `02_models.py`)
- Units of `paper-e/sens` (species x 2-degree cell x season year, onset = 10th percentile of flowering photographs,
  seasonal species, corrected window): 264,711 units, 5,512 species, 30-65 N.
- Status of a species in a cell from WCVP (botanical country of each of 54.3 million photographs; 38.7 million native,
  7.6 million introduced, 7.9 million in a country WCVP does not list, dropped): 198,437 native units (4,922 species),
  44,604 introduced units (646 species; 363 species have both), 21,670 units without status. All but 3 introduced species
  are in GloNAF 2.02, so "naturalised" and "introduced" are the same set here and the planned dose test was impossible.
- Naturalised elsewhere: GloNAF 2.02 regions (1,921 of the 4,922 native-unit species). Red List category: Bachman et al.
  2024 table (23 threatened, 21 near threatened, 586 least concern among native-unit species).
- Occupancy trend 2022-2025 against 2015-2019, cells with 200 or more plant photographs in both periods: (a) change of the
  log-odds that a plant photograph shows the species, Mantel-Haenszel over cells (SD among species 0.34); (b) log ratio of
  occupied cells after thinning each cell to equal photograph numbers (SD 0.16). The two correlate at rho 0.44.
- Thermal position of a cell in the species' range: 0 = 5th, 1 = 95th percentile of mean annual temperature over all
  cells with 5 or more photographs of the species (3,743 species with a span of 4 C or more).
- Models. M0: species x cell effects, rain, year, n, effort. M1: species x cell and cell x year effects, so that only
  species sharing a cell and a year are compared; weather and observer activity of the cell-year drop out. M2: M1 plus
  separate slopes for six flowering-date classes and for every family. M3: slopes for every genus (congeners). For H1 and
  H6: M1 plus one slope per species, so a species is compared with itself. Group differences are interactions with the
  temperature anomaly; negative = the first group advances more. Fixed effects and slopes are removed by sparse least
  squares; intervals are 95%, clustered two-way by species and by 6-degree block x year. Primary model: M2 (H2-H5), M1 with
  species slopes (H1, H6). Relevant difference fixed beforehand: 0.5 days per C.
- Reference: mean response -3.41 days per C (-3.71 to -3.11) in native units, -3.36 (-3.72 to -2.99) in introduced units.

## Results (days per C; 95% interval)
| hypothesis | primary estimate | other models and checks | replication | verdict |
|---|---|---|---|---|
| H1 same species, introduced minus native range (363 species) | -0.01 (-0.51 to 0.49) | with date-class slopes -0.03; M0 with continent and climate terms -0.27 (-0.73 to 0.20); equal numbers +0.15; 20+ photographs -0.31 (-0.89 to 0.28); both hemispheres +0.04 | Europe -0.18 (-0.96 to 0.61); North America +0.07 (wide); halves -0.22, +0.26 | not supported: no difference; the interval misses my +-0.5 margin by 0.01 |
| H2 introduced minus native species, same cell and year (646 against 4,922) | +0.01 (-0.29 to 0.31) | M0 +0.14; M1 +0.07; congeners (M3) +0.01 (-0.35 to 0.36); equal numbers +0.14; 20+ photographs -0.11; both hemispheres +0.06 (-0.25 to 0.37) | North America +0.03 (-0.36 to 0.42); Europe +0.13 (-0.42 to 0.69); eastern Asia -0.69 (-2.30 to 0.92); south -0.48 (-2.73 to 1.76); halves -0.13, +0.20; to 2021 +0.49 (0.03 to 0.95), from 2022 -0.39 (-0.80 to 0.02) | rejected: no difference |
| H3 native species naturalised elsewhere minus the others, at home (1,921 against 3,001) | +0.21 (-0.07 to 0.49); per log region +0.08 (-0.01 to 0.18) | M1 +0.19; congeners +0.29 (-0.02 to 0.60); equal numbers +0.31 (0.06 to 0.57); permutation within family P = 0.04 (binary), 0.01 (log) | North America +0.36 (0.07 to 0.64); Europe +0.29 (-0.18 to 0.76); halves +0.12, +0.25 | rejected: the sign is opposite (successful species respond slightly less) |
| H4 threatened minus least concern (23 species, 211 units) | -0.04 (-2.98 to 2.91) | near threatened -1.04 (-2.41 to 0.34); permutation P = 0.94 and 0.11 | none possible | undetermined: too few species |
| H5 per SD of occupancy trend | (a) -0.29 (-0.52 to -0.05); (b) -0.10 (-0.27 to 0.07) | (a) M1 -0.21, congeners -0.17 (-0.42 to 0.07); trend from cells without a timing unit -0.20 (-0.37 to -0.03); native cells -0.26; permutation P = 0.002 (a), 0.03 (b) | (a) North America -0.33 (-0.67 to 0.01); Europe -0.19 (-0.37 to -0.01); halves -0.46, -0.11; south +0.07 (wide) | undetermined by the pre-set rule: sign as predicted in both definitions, interval excludes zero in one; 3 to 9% of the mean response, below the relevant size |
| H6 warm edge minus cold edge of the species' thermal range (3,743 species) | -0.72 (-1.56 to 0.12) | with date-class slopes -0.94 (-1.90 to 0.01); all units -0.54; poleward position +0.21 (-0.59 to 1.02); equal numbers -0.41 | North America -0.50; Europe -0.42; halves -1.09 (-2.13 to -0.05), -0.40 | undetermined; the predicted weaker response at the warm edge is not seen |

Placebo (climate shuffled among years within species x cell, 20 draws): means between -0.02 and +0.02 for every term
except the threatened term (+0.68, SD 1.6; `results/placebo.tsv`). The spread of the placebo (SD 0.05 to 0.14) and of the
label permutation (500 draws, species within family; `results/perm_summary.tsv`) is about half the clustered error, so
the clustered interval is the stricter criterion and decides the verdicts.

Check that the design can find a difference (post hoc): woody against herbaceous native species, same cell and year,
-0.49 (-0.76 to -0.22) with WCVP life forms and -0.61 (-1.06 to -0.16) with flora values (the earlier round: -0.67);
Ericaceae against other families -0.87 (-1.65 to -0.08). A difference of the published size (0.7) would have been found.

Post hoc, to reconcile H2 with Gallinat et al. 2025 (eastern USA, mostly woody species): among woody species of eastern
North America the difference is -0.83 (-1.60 to -0.05) in M1 and -0.57 (-1.40 to 0.26) in M2 (69 introduced species); all
woody species -0.27 (-0.91 to 0.37); herbaceous species +0.09 (-0.24 to 0.41); all species of eastern North America -0.03
(-0.42 to 0.36). The published difference is thus compatible with our data where it was measured and absent beyond it.

Post hoc controls: adding year x group to the primary model changed no estimate by more than 0.1, except near threatened
(-1.33, -2.58 to -0.08; 21 species, not interpreted). Adding anomaly x sharpness of the season and x commonness of the
species in the cell left H2, H3 and H5 unchanged (+0.04, +0.22, -0.28; `results/posthoc2.tsv`). The estimator reproduces
an explicit dummy-variable fit in statsmodels to four decimals on one block (`04_check.py`).

## Deviations from the plan
The two M0 variants of H1 and H6 crashed on a missing column and were rerun unchanged (`results/main_m0fix.tsv`). One
permutation run died for lack of memory on the shared machine and was rerun. The dose test of H2 had 3 species. H1 has 363 informative species (646 are
shown in the table file because introduced-only species are counted). The title of `hypotheses.md` carried a wrong clock
time; a note was appended there.

## Surprise and novelty
Searched (web and Crossref, 20 Dec 2026): tracking against abundance, range change and extinction; native against
non-native sensitivity; same species in two ranges; sensitivity across a range. Closest prior work: Gallinat et al. 2025
(164 flowering species, eastern USA, introduced 0.7 days per C more sensitive), Wolkovich et al. 2013 (five sites),
Calinger et al. 2013 and Miller et al. 2023 (herbarium, one region each), Geissler et al. 2023 (36 species, no difference);
for decline Willis 2008, Hulme 2011 (347 British species), Cleland 2012 (57 species in experiments), Block 2020 (18
species, no relation). I found no comparison of the same species in its native and introduced range, none of aliens and
natives within the same place and year across continents, and none with more than 347 species. New here: (i) 646
introduced and 4,922 native species compared within cell and year on three landmasses; (ii) 363 species compared with
themselves. The answer is a clear absence, which contradicts the general form of a much-repeated claim while leaving its
original regional evidence intact. The absence agrees with Ramirez-Parada et al. 2024 (response per degree is a plastic
species property), so a specialist may call it expected in hindsight; it is not what the invasion literature states.

## For the main text
1. Introduced plants do not follow temperature more closely than native plants (strong as an absence; new at this scale,
   limits Willis 2010, Wolkovich 2013, Gallinat 2025). "Between 30 and 65 N, 646 introduced species advanced flowering by
   3.4 days per degree, as did 4,922 native species; within the same cell and year the difference was 0.01 days per degree
   (-0.29 to 0.31), on each landmass and among congeners, and 363 species responded alike in their native and introduced
   ranges (-0.01, -0.51 to 0.49). Only woody species of eastern North America, where the difference was first reported,
   showed it (-0.6 to -0.8 days per degree)."
2. Following temperature does not mark the successful species (moderate as an absence; new). "Native species that have
   naturalised on other continents responded no more strongly at home than species that have not (difference +0.21 days
   per degree, -0.07 to 0.49; 1,921 against 3,001 species), and species whose share of photographs rose between 2015-2019
   and 2022-2025 responded only 0.1 to 0.3 days per degree more per standard deviation of that rise (interval excluding
   zero for one of two measures)." The
   extinction-risk half of the claim (Willis 2008) cannot be tested: 23 threatened species have timing data.

## What remains confounded
- Photographs record where observers go. Introduced plants are photographed in towns and along roads, natives in
  reserves; the cell x year effects remove the cell's weather and activity, not the urban heat within a cell. A stronger
  response of aliens could be hidden if urban plants respond less; I could not test this (no land-cover join was planned).
- WCVP status is by botanical country: a species native to part of a country counts as native in all of it.
- H3 and H5 are small and of opposite meaning (successful invaders respond slightly less at home; species gaining
  photograph share respond slightly more). Both pass the label permutation and neither reaches 0.5 days per C. The trend
  in photograph share is a trend in what observers
  photograph, not in abundance; the occupancy definition, which is less sensitive to that, is null.
- H5 and H2 by period are unstable (H2: +0.49 to 2021, -0.39 from 2022); eight or fewer years per half.
- H6: thermal position is measured from photograph cells, which truncates ranges where there are no observers; the sign
  (stronger at the warm edge, as Park 2018 and Love & Mazer 2021) is suggestive only.
- H4 needs threatened species with dense timing data, which photographs of common plants do not give.
- The detector was not re-validated; the onset measure and its limits are those of `paper-e/sens`.

Files: `results/main.tsv`, `rep.tsv`, `placebo.tsv`, `perm_*.tsv`, `posthoc.tsv`, `posthoc2.tsv`, `species_trends.tsv`;
figure `figs/winners_tracking.pdf` and `.png` (script `03_figure.py`): the group differences of H2, H1, H3 and the check.
