# Agent `sens`: depth for the central phenology estimate (19 Dec 2026)

## Question and why a plant scientist cares
The paper's number (3.3 days per degree C, same north and south) leaves open what a specialist asks first: does the response saturate in warm years (Fu et al. 2015), do warm winters delay flowering through unmet chilling (Cook et al. 2012), where is it larger, and does warming lengthen the flowering season. Forecasts of mismatch depend on the answers.

## What is known (all DOIs seen on Crossref or Europe PMC; numbers from abstracts only)
- Fu et al. 2015, Nature, 10.1038/nature15402: leaf-unfolding sensitivity fell from 4.0 to 2.3 days per C (1980-94 to 1999-2013), ascribed partly to chilling.
- Wolkovich et al. 2021, GCB, 10.1111/gcb.15746: declining sensitivity can be an artefact of linear fits to threshold processes.
- Jochner et al. 2016, 10.1007/s00484-016-1146-7: PEP725, ten phenophases; lower sensitivity at the cool end, none evident at the warm end.
- Cook, Wolkovich & Parmesan 2012, PNAS, 10.1073/pnas.1118364109: apparent non-responders respond to autumn/winter and spring warming with opposite signs.
- Piao et al. 2015, Nat Commun, 10.1038/ncomms7911: leaf onset follows daytime more than night-time temperature.
- Wang et al. 2014, 10.1111/gcb.12509 (weaker where spring temperature varies more); Gallinat et al. 2025, 10.1111/1365-2745.70165 (USA-NPN and NEON, 140 species); Austin et al. 2024, 10.1111/nph.19994 (68 species, duration +11.5 days in a century); Rafferty & Nabity 2017, 10.1111/1365-2745.12701 (phylogenetic signal); Dinnage et al. 2025, 10.1111/2041-210x.70081 (PhenoVision); Chambers et al. 2013, 10.1371/journal.pone.0075514 (south).
Searches (web search and Crossref, 19 Dec 2026) for nonlinearity, winter against spring warming, flowering duration, and both-hemisphere photograph studies found no such test across thousands of species or outside Europe and North America. Not verified today, not cited: Davies 2013, Thackeray 2016; title only: Ettinger 2020 (10.1038/s41558-020-00917-3), Zhou 2022 (10.1016/j.agrformet.2021.108713), Mazer 2013 (10.3732/ajb.1200455).

## Data and joins
- `~/tmp/paper-d/flowering/data/obs.parquet`: 54,291,783 plant observations 2008-2025, 26,639,990 flowering (score >= 0.5).
- Units as in `d_rain.py` (`01_build.py`): 337,497 units, 9,459 species. Added per unit: median, 90th percentile, onset from exactly 10 random flowering observations, share-based onset (21% of units), and the 10th/50th/90th percentile of all plant observations of the cell in the same 365 days (effort timing).
- CRU TS 4.10 tmp, pre, tmn, tmx 1990-2025, downloaded from crudata.uea.ac.uk (cruts.2604091129.v4.10), averaged to 2-degree cells, anomalies against 1991-2020 (`02_clim.py`, `03_addclim.py`). Twelve monthly lags per unit; cold season = coldest three consecutive months of the cell, last complete block before the preseason.
- Seasonal species (concentration >= 0.5): 30-65 N 264,711 units, 5,512 species; 23-60 S 25,178 units, 2,257 species; 23-30 N 12,712 units, 1,111 species.

## Methods
Onset ~ temperature anomaly + log rain anomaly + year + log n + log effort, species x cell fixed effects (demeaning), OLS in statsmodels (`lib.py`). Every estimate was run (i) as is, (ii) with effort onset as covariate, (iii) with equal numbers, (iv) with share-based onset where units allow, (v) with climate shuffled among years within species x cell (10-20 draws). **Two kinds of interval**: errors clustered by species (as in the paper; `results/`) and by 6-degree block x season year (`results_by/`), because all species of a region share a year's weather. Intervals below are block-by-year unless marked; `results/key_table.tsv` has both for 1,797 rows.
Linearity: quadratic term and three segments on the anomaly relative to the species x cell mean. Winter: preseason and cold-season anomaly jointly, units whose cold season ended 0-5 months before the preseason (181,875 units, 4,533 species; within-unit correlation 0.09). Flowering-date classes: centre of the season, and mean onset in the other half of the years. Species slopes: one fit per species (>= 20 units); Pagel's lambda by maximum likelihood with the known sampling variance (ALLMB tree).

## Results (days per C; 95% interval; species; units)
| analysis | estimate | interval (block x year) | species | units |
|---|---|---|---|---|
| 30-65 N, reference window | -3.34 | -3.62 to -3.06 (by species -3.43 to -3.25) | 5,512 | 264,711 |
| 30-65 N, corrected window | -3.36 | -3.64 to -3.07 | 5,512 | 264,711 |
| + effort onset / equal numbers / share-based | -3.34 / -3.26 / -2.96 | share-based -3.51 to -2.41 | 5,512 / 5,512 / 1,218 | |
| placebo (20 draws) | 0.00 | range -0.07 to 0.05 | | |
| 23-60 S, reference window | -3.26 | -5.51 to -1.02 (by species -3.92 to -2.61) | 2,257 | 25,178 |
| 23-60 S, corrected window | -3.80 | -5.98 to -1.61 | 2,257 | 25,178 |
| 23-60 S, units whose onset month crosses 1 January: reference / corrected | +1.11 / -4.90 | by species -0.83 to 3.05 / -6.98 to -2.83 | 219 | 1,894 |
| North America / Europe and western Asia / eastern Asia | -3.19 / -3.50 / -2.97 | all below zero | 3,995 / 1,783 / 408 | |
| Australia / New Zealand / southern Africa / South America | -5.35 / -4.09 / -4.06 / -0.47 | last two include zero | 977 / 215 / 976 / 221 | |
| **Linearity, 30-65 N**: curvature (days per C^2) | -0.04 | -0.24 to 0.16 | 5,512 | 264,711 |
| slope in coolest / middle / warmest third of years | -3.25 / -3.71 / -3.20 | warmest minus coolest 0.05 (-0.97 to 1.07) | | |
| curvature with effort onset / equal numbers / share-based / placebo | 0.01 / -0.01 / -0.09 / 0.00 | all include zero | | |
| change of slope 2018-2025 against 2008-2017 | +0.12 | -0.73 to 0.97 | 5,512 | |
| curvature 23-30 N | +0.76 | -0.04 to 1.55 (effort onset 1.55, 0.75 to 2.35) | 1,111 | 12,712 |
| curvature 23-60 S | -1.61 | -3.75 to 0.53 | 2,257 | 25,178 |
| **Winter, north, all**: cold season / preseason | -0.40 / -3.44 | -0.55 to -0.26 / -3.71 to -3.17 | 3,908 | 175,426 |
| cold-season effect where its mean is < -10 / -10 to -5 / -5 to 0 C | -0.09 / -0.22 / -0.24 | -0.37 to 0.19 / -0.38 to -0.06 / -0.50 to 0.01 | 463 / 1,201 / 1,530 | |
| 0 to 5 / 5 to 10 / 10 to 15 C | -0.72 / -1.07 / -2.63 | -1.07 to -0.37 / -1.88 to -0.26 / -3.66 to -1.60 | 1,737 / 1,297 / 854 | |
| change of the cold-season effect per 10 C of cold-season mean | -0.53 | -0.79 to -0.26 | 3,908 | |
| woody species (flora value), five classes | -0.04, +0.11, -0.52, -0.70, -3.14 | none above zero | 66-124 each | |
| species with a significant delay after a warm cold season | 3.3% (placebo 2.8%); significant advance 14.0% | | 1,197 | |
| south, cold season / preseason | -3.45 / -2.58 | -6.87 to -0.04 / -4.24 to -0.91 | 700 | 6,449 |
| **Season, 30-65 N**: onset / peak / end / length per C before onset | -3.36 / -2.84 / -2.05 / +1.30 | length 0.89 to 1.71 (equal numbers +1.24, effort timing +1.24; placebo 0.02) | 5,512 | 264,711 |
| length, joint: C before onset / C of the 3 months to the end | +2.21 / -2.15 | 1.83 to 2.59 / -2.59 to -1.72 | 5,512 | 264,661 |
| length, 23-60 S | +0.35 | -1.80 to 2.50 | 2,257 | 25,178 |
| **Window, 30-65 N**: 1 / 2 / 3 / 4 / 6 months | -1.04 / -2.55 / -3.36 / -3.46 / -3.13 | 3 months: highest R2 | 5,512 | |
| window chosen per species, cross-fitted / same years | -2.88 / -3.58 | -3.14 to -2.61 / -3.85 to -3.32 | 5,511 | |
| **Day against night, 30-65 N**, joint: maximum / minimum | -2.29 / -1.00 | -2.83 to -1.74 / -1.61 to -0.40 | 5,512 | |
| species slopes, random-effects mean; between-species SD | -3.60; 1.14 | -3.68 to -3.53 (by species); 90% negative | 2,195 | |
| families, most / least responsive | Ericaceae -4.58, Gentianaceae -4.44, Orchidaceae -4.30 / Asteraceae -2.65, Melanthiaceae -2.62, Papaveraceae -2.99 | 31 families with >= 15 species; `families.tsv` | | |

Cells: 250 two-degree cells with >= 300 units and 30 species; median -3.28; 95% negative, 88% with an interval below zero; 2 above zero (`cells.tsv`, map).
Phylogenetic signal of the species slopes (standard error under 2; 1,038 species on the tree): Pagel's lambda 0.4 (0.3 to 0.5; likelihood ratio against zero 69.6) with the sampling variance in the model, against 0.2 (0.1 to 0.2) when it is ignored (`08b_phylo_quick.R`, grid of 0.1). This extends Rafferty & Nabity 2017; the full run with covariates (`08_phylo.R`) was stopped unfinished. To rerun `02_clim.py`, download the four CRU files into `cru/` first (deleted to save space).

## For the main text
1. **No saturation (strong; new at this scale, extends Jochner 2016, contrasts with Fu 2015).** Between 30 and 65 N the advance per degree was the same in the coolest and the warmest third of years of a species and cell (3.25 and 3.20 days; difference 0.05, -0.97 to 1.07; 5,512 species) and did not change between 2008-2017 and 2018-2025 (0.12, -0.73 to 0.97). Robust to all four activity controls and to leaving out any year.
2. **No chilling delay; winter warmth adds to the advance where winters are mild (strong in the north; new across herbs).** A degree of cold-season warming advanced onset by 0.1 days where the cold season is below -10 C and by 2.6 days (1.6 to 3.7) where it is 10 to 15 C, on top of 3.4 days per degree of the preseason; no climate class and neither herbs nor woody species showed a delay, and 3.3% of 1,197 species delayed significantly against 2.8% expected by chance. This differs from Cook et al. 2012 for first-flowering records.
3. **The season stretches with spring warmth and contracts with summer warmth (moderate; extends Austin 2024).** Onset, peak and end advanced by 3.4, 2.8 and 2.1 days per preseason degree, so the season lengthened by 1.3 days (0.9 to 1.7); a degree in the months before the end shortened it by 2.2, so uniform warming moves the season without lengthening it.

Two corrections the main text needs: (a) the southern estimate with a window that follows the season across 1 January is -3.80, not -3.26; (b) intervals clustered by species are about three times too narrow: north -3.36 (-3.64 to -3.07), south -3.80 (-5.98 to -1.61). "The same in both hemispheres" holds only within that wide southern interval.

## For the Supplement
A Supplementary Note "Shape, season and geography of the flowering response": controls (`base.tsv`), linearity (`linear.tsv`), winter by climate and growth form with monthly lags (`winter.tsv`, `seasons.tsv`, `lagprofile.tsv`, `species_winter_summary.tsv`), onset/peak/end/length (`season.tsv`), windows (`window.tsv`), map and flowering-date curve (`cells.tsv`, `byday.tsv`), moderators and day/night (`vary.tsv`), families and lambda (`families.tsv`, `phylo_quick.tsv`), error clustering, leave-one-year-out, landmasses (`robust.tsv`). Figures: `figs/sens_mechanism` (a linearity, b winter, c season), `figs/sens_variation` (a map, b flowering date).

## Not robust or negative
- Southern hemisphere: slope by period -1.5 (2020-22) and -4.9 (2023-25); South America -0.5; curvature -1.6 not significant under block-by-year errors; share-based onset -6.7. Too few years and regions for shape or mechanism.
- Subtropical north (23-30 N): saturation (slope -5.6 in the coolest, -1.9 in the warmest third; difference 3.7, 0.2 to 7.2), borderline, 15 blocks; in 2023-25 the slope was -1.4. Worth a Supplement sentence, not a claim.
- Day against night: daytime dominates in the north (confirms Piao 2015 for flowering), night-time in the south; the hemispheres disagree, and CRU minimum and maximum share stations.
- Warmth of the previous summer advances onset in mild-winter northern cells and delays it in the south; inconsistent, not interpreted (`seasons.tsv`).
- Moderators: sensitivity is weaker where the preseason is normally warm (+0.51 per SD, 0.23 to 0.79) and where it varies more (+0.36, 0.15 to 0.57; confirms Wang 2014); latitude, annual temperature and rain alone are not significant under block-by-year errors.
- Flowering date (30-65 N): -3.3, -3.4, -4.0, -3.8, -2.8 for season centres at day 90-120 to 210-240; no early-species excess, also with cross-fitted classes; after day 240 no response, but there the window is likely wrong.
- Per-species window: the cross-fitted choice lowers the estimate (-2.88); the fixed three- or four-month window stands.
- Tropics: +6.1 (2.8 to 9.3 by species; 259 species) unchanged; not interpretable.

## What remains confounded
Most units are from 2019-2025 and weather is shared within regions; block-by-year errors address this only partly. Winter anomalies carry snow and rain. Cold-season classes are also regions (mild winters = Pacific coast, Mediterranean, south-eastern USA). Season length from percentiles of photographs depends on the observer season, which itself lengthened 0.70 days per C (-0.06 to 1.47) and was a covariate. Binned points in panel a carry unclustered errors. The detector was not re-validated here.
