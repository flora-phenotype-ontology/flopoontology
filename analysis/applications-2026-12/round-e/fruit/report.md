# Does fruiting respond half as fast as flowering? (agent `fruit`, 19 Dec 2026)

## Verdict in four lines
- The sign holds on two independent ground data sets; the size "half" does not. Per degree of warming in the three months before flowering, first fruit advances 0.65 to 0.87 times as fast as first flowers, and the interval from first flower to first fruit lengthens by 0.4 to 1.4 days.
- The published pair (1.68 against 3.34) compares different species and temperature windows. On the same units the photographs give 2.19 against 3.33.
- New and stronger: the interval has two opposed parts. Early flowering lengthens it; warmth after flowering shortens it. For ripe fruit a degree in all months advances fruit more than flowers. This reconciles our result with Lang et al. 2025.
- Intervals below are 95%, errors clustered by 6-degree block x year (species-clustered: table columns `_splo`, `_sphi`; 1.5 to 3 times narrower).

## Question and what is known
Fruit dates set food for frugivores. Known: reproductive phases advance with warming (Menzel 2006, 10.1111/j.1365-2486.2006.01193.x; Collins 2021, 10.1038/s41467-021-23841-2; Sherry 2007, 10.1073/pnas.0605642104). Paired flowering and fruiting dates exist for 6 woody species in Europe (Ma 2022, 10.1111/gcb.16357: both advance, interval diverges among species) and 102 woody species in China (Ji 2026, 10.1038/s43247-026-03374-6; title and abstract page seen on Crossref only). Herbarium fruiting dates respond weakly (Gallinat 2018, 10.1002/ajb2.1005: 55 species). Lang 2025 (10.1038/s41559-024-02597-0) reports that later plant phases advance more per decade. Autumn is under-studied (Gallinat 2015, 10.1016/j.tree.2015.01.004); the response of senescence reverses after the solstice (Zohner 2023, 10.1126/science.adf5098). Searches (Crossref, Europe PMC; OpenAlex over quota): fruiting sensitivity against flowering; flowering-to-fruiting interval and warming; fruit development period; fruiting from herbaria, iNaturalist, citizen science. I found no per-degree estimate of the flower-to-fruit interval for more than about 100 species. Post 2008 (10.1890/06-2138.1) and Mulder 2017 (10.1111/gcb.13386) concern sequences and lags of flowering, not fruit (abstracts only).

## Data
- Photographs: 54,291,783 observations 2008-2025 (`obs_small.parquet`, from `~/tmp/paper-d/flowering/data/obs.parquet`). Units: species x 2-degree cell x season, 10 or more positive observations, 5 or more seasons. Flowering (score >= 0.5): 338,338 units, 9,484 species; fruiting (>= 0.55): 123,452, 4,115. Paired units (both phases, same species, cell, season): 42,337, 2,028 species; 30-65 N: 33,635 units, 1,350 species.
- USA-NPN (open API, fetched today, `01_npn_fetch_fruit.py`): 166,557 fruit records of 988 species ("Fruits" = any fruit, 95,147; "Ripe fruits", 71,410), joined to the 114,084 open-flower records within the same individual and year; first "yes" with a "no" at most 14 days before. 9,889 site-years, 433 species (first fruit); 7,483, 395 (ripe).
- Chronicles of Nature Calendar ("Reserves"; Ovaskainen 2020, 10.1038/s41597-020-0376-z; Zenodo 10.5281/zenodo.3607556 v1.0.5, CC BY): nature reserves of the former USSR, 1960-2018, 355,201 plant records, 808 species. Pairs with onset of blooming: unripe fruit 11,713 site-years (224 species), ripe fruit 22,449 (412), seed dispersal 9,845 (250).
- PEP725 needs registration; not used. - Climate: CRU TS 4.10, 2-degree means, anomalies against 1991-2020.

## Methods
Onset = 10th percentile of day (season centred on the circular mean day of the species in the cell). Model: onset ~ T + log rain ratio + year + log n + log effort, species x cell fixed effects (ground data: species x site, T + year), OLS, statsmodels (`flib.py`). `T before flowering` = 3 months ending in the month of the mean flowering onset; `T after` = months after the flowering month up to the month of mean fruit onset; `T before fruiting` = 3 months ending in the fruit month. The season year is counted without wrapping at 1 January (`r03_reproduce.tsv` shows this and the earlier window). Interval = fruit onset - flower onset in the same unit; "both" = sum of the two temperature coefficients.

## Results (30-65 N unless stated; days per degree C)

| Analysis | Flowering | Fruiting | Interval | Species / units |
|---|---|---|---|---|
| As published: all units of each phase, own window | -3.33 (-3.61, -3.04) | -1.70 (-2.30, -1.11) | - | 5,701 / 2,451 |
| Photographs, same units, T before flowering | -3.33 (-3.88, -2.77) | -2.19 (-2.79, -1.60) | +1.11 (0.48, 1.74) | 1,350 / 33,635 |
| same, fruiting days concentrated (>= 0.5) | -3.28 (-3.84, -2.72) | -2.53 (-3.10, -1.96) | +0.74 (0.21, 1.26) | 930 / 22,906 |
| same, share-based onsets (share 0.25) | -3.76 (-4.33, -3.20) | -2.73 (-4.26, -1.20) | +1.03 (-0.59, 2.65) | 367 / 5,685 |
| USA-NPN first fruit | -3.86 (-4.48, -3.23) | -2.99 (-3.90, -2.08) | +0.87 (0.28, 1.46) | 433 / 9,889 |
| USA-NPN ripe fruit | -3.89 (-4.67, -3.12) | -2.47 (-3.58, -1.37) | +1.42 (0.59, 2.25) | 395 / 7,483 |
| Reserves unripe fruit | -2.56 (-2.89, -2.24) | -2.11 (-2.73, -1.49) | +0.45 (0.04, 0.86) | 224 / 11,713 |
| Reserves ripe fruit | -3.00 (-3.24, -2.77) | -2.60 (-3.06, -2.15) | +0.40 (0.05, 0.75) | 412 / 22,449 |
| Reserves seed dispersal | -2.51 (-2.82, -2.20) | -1.64 (-2.36, -0.91) | +0.87 (0.29, 1.46) | 250 / 9,845 |

Decomposition of the interval (interval ~ T before flowering + T after):

| Source | 1 C before flowering | 1 C after flowering | Both |
|---|---|---|---|
| Photographs, any fruit | +1.17 (0.57, 1.77) | -0.31 (-0.69, 0.07) | +0.86 (0.06, 1.65) |
| USA-NPN first fruit | +0.93 (0.35, 1.50) | -0.72 (-1.30, -0.13) | +0.21 (-0.69, 1.11) |
| USA-NPN ripe fruit | +1.61 (0.83, 2.39) | -2.25 (-3.42, -1.08) | -0.64 (-2.12, 0.85) |
| Reserves ripe fruit | +0.47 (0.20, 0.73) | -1.49 (-1.76, -1.23) | -1.03 (-1.41, -0.64) |
| Reserves seed dispersal | +0.78 (0.34, 1.23) | -1.43 (-1.93, -0.93) | -0.65 (-1.43, 0.14) |

Ripe-fruit date under a degree in both windows: Reserves -4.38 (-4.89, -3.87) against flowering -3.36 (-3.69, -3.03); USA-NPN -4.48 (-6.33, -2.63) against -3.85 (-5.07, -2.63). Placebo (T after flowering on flowering): +0.05 (USA-NPN), -0.37 (Reserves).

Artefact checks (`r06_atten.tsv`, `r06b_same_units.tsv`):
- Window: fruiting on T before fruiting gives -1.82 (-2.59, -1.06) in photographs but -4.44 (USA-NPN first fruit) and -3.86 (Reserves ripe). Photographs under-estimate the response to the fruit's own window.
- Threshold: on all units the slope rises from -1.55 (0.35) to -2.59 (0.90), but on identical units it does not (0.90: -2.59 against -2.03 at 0.55; 0.85: -2.08 against -1.95). The rise is a change of species. Paired interval at 0.65 to 0.90: +1.05 to +1.84.
- Persistent fruit: species with concentrated fruiting days give -2.46 (-2.97, -1.95; 1,684 species).
- Noisier onset: flowering from as few observations as fruiting has: -3.14 against -3.33; recall cut to 0.73: -3.29. Cost at most 0.2.
- Contamination: mixing all non-flowering photographs of the same species into flowering (27% of detections) gives -2.68 (-3.03, -2.34); recall 0.45 with 38.5% off-phase gives -2.39. A weak detector can therefore cost 0.6 to 0.9 days per degree. An upper bound for fruit.
- Effort: effort onset as covariate: flowering -3.04, fruiting -1.23 (-1.76, -0.69). Share-based fruit onset: -2.14 (share 0.5), -3.26 (0.25), -2.88 (0.15). Shuffled years: 0.00 (range -0.36 to 0.29).
- Fruit onset is noisy: within-unit SD 27.5 days against 12.7; in 25% of pairs fruit onset precedes flowering onset (old fruit or false positives).

Sequence on common units (1,058 species; `r05_sequence.tsv`): bud onset -2.59, flowering onset -3.18, median -2.75, end -2.14, fruiting onset -2.20, median -1.67, end -0.61 (-1.79, 0.56).

Season (`r09_season.tsv`): flowering onset responds -4.07 in May, -2.78 in July, -0.69 (-1.75, 0.37) in August, +1.40 (-0.70, 3.51) in September-October. Fruit onset in June-July: -2.9 to -3.0; September-October: +2.55 (0.76, 4.34; 365 species), a delay. Fruit minus flower at the same calendar date: +1.45 (0.84, 2.06); with day length and its sign: +1.53; concentrated fruit only: +0.83 (0.38, 1.28).

Who (`r09_who.tsv`; interval, flora values): woody +2.36 (1.29, 3.44; 321 species), herbs +0.81 (0.08, 1.54; 324); difference 0.74 (-0.40, 1.88). Perennial +1.35, annual +0.38; difference -1.09 (-2.15, -0.03). Seeds over 3.5 mm +1.69 (0.51, 2.88), smaller +0.2 to +0.4; per SD 0.31 (-0.30, 0.91). Fleshy minus dry 0.24 (-1.09, 1.57).

Other zones, interval: 23-30 N +0.80 (-0.58, 2.18; 404 species); 23-60 S +1.87 (-0.88, 4.63; 395).

Consequence (`r09_trend.tsv`): pre-flowering months warmed 1.28 C from 1980 to 2025 at the paired units; at +1.11 days per degree the photograph interval grew by 1.4 days (0.6 to 2.2); Europe 2.8 (1.0 to 4.6), eastern North America 1.3 (0.2 to 2.4), western 0.4 (-0.6 to 1.4). GloBI: 274 bird and 70 mammal species feed on the 40 and 26 fleshy-fruited species with paired units.

## Lang et al. 2025 against our result
- Their quantity: trend in days per decade, 1981-2020, about 500,000 site x species series from networks (PEP725, USA-NPN, Chronicles, China, Japan, Korea) and 542 papers; phases pooled over different species and sites; crops included ("Harvest", "Grape harvest", "Veraison" are in their "Fruit ripening"; Supplementary Data 3). Ours: days per degree before flowering, same species, cell and year, wild plants, 2008-2025.
- Their own Supplementary Table 1 separates "Fruiting" (first or unripe fruit, the phase a photograph shows) from "Fruit ripening". Series of 20 years or more: flowering -3.91, fruiting -1.12 (-1.88, -0.52), ripening -3.85 days per decade (time-series method); Sen slope -3.33, -1.00, -3.33; species means -1.91, -1.09, -1.73; grid means -2.58, -2.56, -2.00. So their first-fruit phase advances less than flowering in three of four methods; "later phases advance more" rests on ripening and senescence.
- Test on ground data: per degree before flowering, fruit is slower in every set (table 1). Per decade in Reserves, fruit is not slower: flowering -0.88, ripe fruit -1.05 (-1.71, -0.40); dispersal -1.99 against -0.17. The difference is the quantity: summers warmed too, and warmth after flowering shortens ripening (table 2).
- Plainly: "half as fast" does not survive the ground check as a number; "slower per degree of spring warming" does.

## For the main text
1. Per degree of warming before flowering, first fruit advanced 2.19 days (1.60 to 2.79) against 3.33 (2.77 to 3.88) for first flowers on the same 1,350 species, and ground observers saw the same lag (USA-NPN 2.99 against 3.86, 433 species; reserves 2.60 against 3.00, 412 species). Strong (three sources); extends (scale; per-degree paired estimate is new).
2. The interval from flower to ripe fruit lengthens by 0.5 to 1.6 days per degree before flowering and shortens by 1.5 to 2.3 days per degree after it, so that uniform warming advances ripe fruit more than flowers. Strong on ground data (photographs see only the first part); extends Ma 2022 (6 species) to hundreds.
3. Replace "half" and "about 1.7 days": the interval lengthens by about 1 day per degree (photographs +1.11; ground +0.4 to +1.4).

## For the Supplement
Note "Fruiting": both tables, artefact checks, sequence, season, strata, Lang comparison; `fig_fruit.pdf` (a: flowering against fruiting, six data sets; b: interval decomposition). Tables `r03`-`r09`, `fig_fruit_data.tsv`.

## Not robust or negative
- "Half as fast" (ratio 0.50): ratios are 0.66 (photographs), 0.63 to 0.77 (USA-NPN), 0.65 to 0.87 (reserves).
- Autumn-fruiting species holding their date: interval +0.35 (-2.15, 2.86; 187 species); no support. Mean interval length does not predict the lengthening (+0.05 per 30 days; -0.44 to 0.53).
- Fleshy against dry, fruit types, seed size, families, woody against herb: no difference with an interval excluding zero except annuals (smaller lengthening). Predicted growth form disagrees with flora values (woody -0.03 against +2.36).
- Day length does not explain the fruit-flower difference.
- Southern zone, subtropics, USA-NPN decade trends: too few units or years.
- USA-NPN units with all three phases: first fruit -3.88 against flowering -4.12 (365 species), no lag for first fruit there.

## Confounded
The photograph fruit phase is "any fruit"; old fruit and false positives enter the onset, and effort moves it 12 times more than flowering onset (log effort coefficient -10.9 against -0.9). Monthly temperature cannot resolve intervals under a month. The ground sets differ from the photographs in period, region and species. T before and T after flowering are correlated within years (same warm seasons).
