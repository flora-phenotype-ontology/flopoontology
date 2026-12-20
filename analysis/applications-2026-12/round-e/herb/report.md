# Herbarium sheets as a century-long, independent test of the photograph phenology (agent `herb`, 19 Dec 2026)

## Question, what is known, what is new
The paper's flowering response (3.3 days earlier per degree C) rests on iNaturalist photographs of 2008-2025. Do dated herbarium sheets of 1902-2024, a different medium, give the same number on the same species, has it changed over a century, and can flowers be detected on sheets?
Known (all seen on Crossref): herbarium dates track temperature (Davis et al. 2015, 10.3732/ajb.1500237; Willis et al. 2017, 10.1016/j.tree.2017.03.015; Jones and Daehler 2018, 10.7717/peerj.4576); 3.6 days per C for 20 European forest herbs (Willems et al. 2022, 10.1111/nph.18124); sensitivity varies within species (Park et al. 2018, 10.1098/rstb.2017.0394); herbarium and field estimates agree (Ramirez-Parada et al. 2022, 10.1111/ecog.06173); collecting is biased in season and place (Daru et al. 2018, 10.1111/nph.14855); deep learning finds fertile material on sheets (Lorieul et al. 2019, 10.1002/aps3.1233; Goëau et al. 2020, 10.1002/aps3.11368; Pearson et al. 2020, 10.1093/biosci/biaa044).
New here: one model on about 10,000 species in the north and 3,900 in Australia, three periods, a control that conditions on the collection date, and a species-by-species comparison with photographs. Two short Crossref searches found no such comparison at this scale; treat "new" as provisional.

## Data and numbers at each step
- GBIF archive doi:10.15468/dl.wxp2vn: 62,347,180 specimen records; 38.5 M with a full single date; 17.9 M dated and georeferenced.
- reproductiveCondition/lifeStage are filled for 4.98 M records (8%). Rules (`repro_rules.py`, token patterns in English, Spanish, French, Portuguese; no language model; mapping in `ibex/mapping-all.tsv`, pilot mapping in `repro_mapping.tsv`):

| class | all records | pilot sheets |
|---|---:|---:|
| flower (no fruit stated) | 1,745,900 | 71,064 |
| flower and fruit | 626,014 | 18,341 |
| fruit only | 663,997 | 22,836 |
| sterile or vegetative | 178,433 | 6,273 |
| bud only | 48,124 | 882 |
| "fertile", "mature", unclear | 337,798 | 7,793 |
| not determined | 1,311,824 | 64,876 |

  Flowering = flower stated; not flowering = fruit only or sterile; buds are kept out of the flower labels.
- Labelled, dated, georeferenced: 1,937,554 records, of which 1,417,910 flowering (74% United States, 16% Australia). 1902-2024: 1,379,318 flowering sheets, 63,002 species.
- Analysis set: species x 2-degree cells with at least 5 flowering sheets and one season (circular concentration at least 0.5): 872,979 sheets, 16,084 species, 60,704 units (N 30-65: 722,153; N 23-30: 41,060; tropics: 23,922; S 23-60: 85,801, of which 85,316 Australia). Before 1950: 137,228; 1950-1989: 319,161; from 1990: 416,590.
- Pilot sheets: 2,333,375 in the manifest, 1,436,750 with embeddings; 1,413,924 with a full date, 597,735 also georeferenced (422,631 with a score).
- Climate: CRU TS 4.10, 0.5 degree, 1901-2025 (Harris et al. 2020, 10.1038/s41597-020-0453-3); anomalies against 1961-1990.

## Methods
Detector (`cluster/e2_detector.py`, ORIX CPU): BioCLIP 2 embeddings with labels painted over, whole sheet plus 12 tiles; a shared layer (768 to 512, GELU) over the 13 views, the whole-sheet vector, the maximum and the mean over tiles joined, one linear layer to two outputs (flower, fruit); 12 epochs AdamW, class-balanced loss. Hold-out: 5 folds of genera crossed with 5 folds of institutions; a test sheet has both its genus and its herbarium unseen. 96,507 labelled sheets have embeddings (170 herbaria).
Phenology (`phenlib.py`, `e7_pheno.py`): each flowering sheet is one observation. Days from the unit's circular mean flowering day are regressed on the temperature anomaly and the log rainfall ratio of the 3 months ending in the month of that mean day, and year, with species x 2-degree-cell fixed effects. Intervals: errors clustered by 6-degree block x season year (as `sens` advised); species-clustered intervals are in `pheno_results.tsv` (`_sp` columns) and are 3 to 4 times narrower (N: -2.78 to -2.54). The outcome is the mean flowering date, so the photograph comparator is the median day (-2.82), not the onset (-3.34).
Status control (`e9_status.py`): among labelled sheets collected in the 120 days before the unit's mean flowering day, a linear probability model of "in flower" (against sterile or bud) on collection day, temperature anomaly and year, same fixed effects; shift in days per C = -b(temperature)/b(day), delta-method interval. The collection date is conditioned on, so earlier collecting trips in warm years cannot produce it.

## Results
**Detector (sheets with genus and herbarium both held out; AUC, bootstrap interval)**

| target | sheet head | photograph head (best of four) | sheets |
|---|---|---|---:|
| flower | 0.841 (0.836-0.847) | 0.747 (0.740-0.755) | 18,736 |
| fruit | 0.760 (0.752-0.766) | 0.655 (0.646-0.662) | 18,909 |
| flower only against sterile | 0.895 (0.886-0.904) | 0.777 (0.761-0.793) | 12,245 |

Whole sheet only: 0.799 / 0.721; tiles add 4 points. Genera held out but herbarium seen: 0.863 / 0.806, so the herbarium's look is worth 2 to 5 points. Within-herbarium AUC 0.841 / 0.762 (27 and 31 herbaria). At equal sensitivity and specificity: 0.76 (flower), 0.69 (fruit); at score 0.8 flower precision 0.96, recall 0.42. Of 1,436,750 scored sheets 56% pass the flower threshold (about 62% after correcting for errors) and 38% the fruit threshold (about 18% corrected: the fruit head over-calls).

**Task 2: FLOPOVision-Sheet (herb-d-cat-mlp-cal-raw, genus held out) by thirds of the species' mean detector score; balanced accuracy against flora values**

| trait (split by) | species | low third | middle | high third | high minus low | within family |
|---|---:|---:|---:|---:|---|---|
| flower colour (flower) | 40,789 | 0.210 | 0.265 | 0.361 | +0.151 (0.142, 0.160) | +0.115 (0.105, 0.123) |
| inflorescence (flower) | 25,286 | 0.420 | 0.515 | 0.561 | +0.141 (0.122, 0.160) | +0.061 (0.043, 0.079) |
| corolla shape (flower) | 8,696 | 0.322 | 0.351 | 0.333 | +0.011 (-0.011, 0.032) | -0.009 |
| fruit shape (fruit) | 30,749 | 0.409 | 0.458 | 0.530 | +0.121 (0.111, 0.131) | +0.060 (0.050, 0.070) |
| fruit type (fruit) | 20,217 | 0.411 | 0.471 | 0.511 | +0.100 (0.079, 0.121) | +0.062 (0.034, 0.088) |
| fruit colour (fruit) | 15,544 | 0.189 | 0.202 | 0.202 | +0.013 (0.004, 0.022) | +0.011 |
| leaf margin (flower; control) | 21,002 | 0.608 | 0.606 | 0.605 | -0.003 (-0.018, 0.014) | -0.007 |

Low and high thirds have 31% and 95% of sheets called flowering. Flower colour, inflorescence, fruit shape and fruit type are read better when the organ is on the sheets; corolla shape and fruit colour are not; leaf controls do not move. Habit and leaf complexity shift across all species (-0.07, -0.15) but not within family (-0.00, -0.04): lineage. On the 1,226 species of the independent agreed set flower colour rises 0.223 to 0.421 (+0.198; 0.076, 0.276).

**Tasks 3 and 4: days per degree C (negative = earlier); 95% interval, block x year clusters**

| analysis | estimate | interval | species | sheets |
|---|---:|---|---:|---:|
| Photographs 2008-2025, N 30-65, onset; median day | -3.34; -2.82 | -3.62, -3.06; -3.08, -2.57 | 5,512 | 264,711 units |
| **Sheets 1902-2024, N 30-65** | **-2.66** | -3.10, -2.22 | 10,021 | 722,152 |
| before 1950 | -2.98 | -3.81, -2.14 | 6,281 | 113,504 |
| 1950-1989 | -2.09 | -2.71, -1.47 | 8,676 | 239,223 |
| 1990 onward | -2.69 | -3.39, -1.98 | 9,053 | 351,069 |
| 1990 onward minus before 1950 (one model) | +0.03 | -1.00, 1.05 | 10,021 | 703,796 |
| change of slope per decade | -0.03 | -0.15, 0.08 | | |
| species also in the photograph model | -2.60 | -3.09, -2.12 | 3,763 | 443,411 |
| detector only (unlabelled pilot sheets; score at least 0.8: -3.53) | -3.07 | -3.75, -2.39 | 2,828 | 12,986 |
| **status at a given date, N 30-65** | **-3.48** | -4.30, -2.66 | 3,112 | 92,845 |
| status, before 1950 / 1950-89 / 1990 on | -3.52 / -3.12 / -3.28 | -5.5,-1.5 / -4.5,-1.7 / -4.6,-2.0 | 759 / 1,532 / 2,109 | |
| **Sheets, S 23-60 (Australia)** | **-2.66** | -3.51, -1.80 | 3,929 | 85,801 |
| S 30-60 only | -3.69 | -4.72, -2.67 | 2,997 | 62,682 |
| S before 1950 / 1950-89 / 1990 on | -4.85 / -3.46 / -0.95 | -8.1,-1.6 / -4.6,-2.3 / -2.5,0.6 | | 8,491 / 46,474 / 27,061 |
| **status at a given date, S 23-60** | **-3.87** | -5.52, -2.23 | 1,484 | 22,473 |
| N 23-30 | -0.94 | -2.33, 0.45 | 2,188 | 41,055 |
| tropics | -0.35 | -2.39, 1.70 | 1,843 | 23,922 |

Controls, N 30-65 (main -2.66): temperatures shuffled within units 0.00 (SD 0.04, 50 draws; status test 0.10, range -0.43 to 0.56); temperature only -2.98; first days of months dropped -2.72; concentration at least 0.8 -2.95; herbarium added to the fixed effects -2.71; decade added -2.53; one sheet per species, cell and day -2.66; window of 1 month -1.24, 2 months -2.07, ending 3 months earlier -1.14; the 3 months after flowering alone -1.72, with the before-window in the model -0.66 (before -2.49).
**Collectors' season (the main threat).** The mean day of all other sheets of the cell-year moves -1.99 days per C (-2.77, -1.21). As a covariate it lowers the slope to -2.15 (-2.47, -1.83). Sterile sheets of the same units, within 90 days of the mean flowering day, move -2.10 (-2.97, -1.24; 1,813 species); unlabelled sheets -2.34; fruit-only sheets -2.45. So the collection-day estimate cannot separate flowering from collecting: three quarters of it is shared by sheets without flowers. The status test can: at a fixed date before the peak a sheet is 1.6 points per C more often in flower (1.25, 2.00), after the peak 1.25 points less often (the end of flowering advances 2.4 days per C).
**Sheets against photographs, same species.** Mean flowering day per species x cell: 9,751 units, 3,554 species, r = 0.95, median difference 5.6 days (sheets later), 92% within 30 days. Species slopes (at least 30 sheets): 1,409 shared species, Pearson r = 0.21 (0.11, 0.31), Spearman 0.29, 0.23 after removing the mean flowering day; 470 species with both standard errors under 2.5: r = 0.43; largest |r| of 2,000 shuffled pairings 0.10. Reliability of the slopes is 0.20 (sheets) and 0.10 (photographs), so 0.2 to 0.4 is about what full agreement would give. Random-effects means on these species: sheets -3.18 (-3.36, -3.00), photographs -3.84 (-3.95, -3.73).
**Rain, days per doubling.** N 30-65: +1.90 (1.21, 2.60), photographs +1.59; cool sites (window under 10 C) +2.60 (1.54, 3.65). Not reproduced: the advance in dry regions. Sheets give +2.17 (1.32, 3.02) in N 30-65 under 500 mm (photographs -0.4), +2.26 (0.85, 3.66) in S under 800 mm (photographs -1.7), +0.92 (-1.15, 3.00) in N 23-30 (photographs -3.0).

## For the main text
1. Herbarium sheets of 1902-2024 give the same response as photographs of 2008-2025: -2.66 days per C (-3.10, -2.22; 10,021 species) against -2.82 for the photograph median, and -3.48 (-4.30, -2.66; 3,112 species) from flowering status at a fixed date, which is free of collectors' timing. Strong; extends.
2. The response did not change over the century (1990 onward minus before 1950: +0.03, -1.00 to 1.05), and Australia gives the same value (-2.66, -3.51 to -1.80; 3,929 species; status -3.87, -5.52 to -2.23). Moderate to strong; the southern estimate is new at this scale and firmer than the photograph one.
3. Species that respond strongly on sheets respond strongly in photographs (r = 0.21, 0.11 to 0.31, 1,409 species; 0.43 for 470 precise species). Moderate; new.

## For the Supplement
A note with: label rules and class counts; detector design and the AUC table; Task 2 table; the full `pheno_results.tsv` (129 rows; includes the same-units, species-fixed-effect, southern and window controls not tabled here), `pheno_status.tsv`, `pheno_status_periods.tsv`, `pheno_extra.json`, `pheno_ranking_extra.json`; figure `fig_herb_phenology.pdf/png` (`e8_figure.py`).

## Not robust or negative
- A share test with fruit-only sheets as negatives (-0.24 points per C before the peak) mixes onset and end; the status test replaces it.
- Collection day alone is not flowering-specific (sterile sheets -2.10).
- Rain advance in dry regions: opposite sign on sheets.
- N 23-30 and tropics: no detectable response.
- South from 1990: -0.95 (-2.50, 0.59); status in the south by period is unstable (-5.40 in 1950-89, +0.19 and -1.35 elsewhere). The southern result is Australia only (437 sheets from South America, 6 from South Africa).
- Detector-only before 1950: 713 sheets, -1.34 (-4.36, 1.69): too few.
- Fruit detector weak (AUC 0.76; over-calls).

## What remains confounded
Sheets and photographs share the CRU temperatures and the window definition. Labels come from 170 herbaria, mostly United States and New South Wales. "Sterile" sheets may be collected on the same trips as fertile ones. The status test uses only units with both flowering and sterile or bud sheets (3,112 of 10,021 species). The temperature after flowering keeps a coefficient of -0.66, so some within-season autocorrelation or reverse timing remains. Photograph intervals in panel b are the earlier species-clustered ones. No hand check of detector output was made.

Run order: cluster/e1_extract.sbatch, e3_reduce.sbatch (IBEX); cluster/e2_detector.sbatch (ORIX); e4_climate.py (temperature; rainfall by e4b_pre.py from the CRU site, because the local file sat on a slow disk); e2b_compare.py; e5_prep.py; e6_bench.py; e7_pheno.py; e9_status.py; e9b_status_periods.py; e8_figure.py. Cluster outputs stay in /ibex/project/c2014/hohndor/flopo-herb/phen-e/ and /mnt/data/u/hohndor/flopo-vision/herb-phen-e/.
