# Flowering outside the main season: does it rise with warm autumns and winters?

Agent `offseason`, 19 Dec 2026. Folder `/mnt/data1/leechuck/paper-e/offseason/`.

## Verdict
**The candidate does not hold as a surprising result.** Flowering outside the main season is common and real (not a detector artefact), but it does **not** rise with warm weather in general. Warm weather moves the whole season earlier, so flowers after the season do not become more frequent (ratio 0.98 per degree C, 0.96-1.01). One narrow positive effect survives most controls: in northern autumn (Sep-Nov) summer-flowering species keep flowering slightly longer in warm autumns (+3.4% of the flowering share per degree C, 95% interval 1.0 to 6.0%). It is an extension of the season, not a second flowering; it is small; winter shows nothing; the southern hemisphere is negative or null.

## Question and what is known
Anecdotes and single-flora counts report more plants in flower in warm autumns and mild winters; if general, this means resources spent before winter and a possible cost next spring.
- BSBI New Year Plant Hunt: a Met Office press release (2 Jan 2026, not peer reviewed, no DOI) reports about 2.5 more species in flower per degree C of Nov-Dec temperature, 2016-2025; it states that this mixes differences between places and between years.
- Auffret 2021, Ecosphere, 10.1002/ecs2.3683: historical floras; 68% of species cease flowering later, 80% flower longer.
- Park et al. 2025, Ecology, 10.1002/ecy.70243: 1.9 M herbarium specimens, 1,848 species; warming raises the number of species in flower early in the season and lowers it late.
- Pearson 2019, Int J Biometeorol, 10.1007/s00484-019-01679-0: autumn-flowering Asteraceae flower later with warm summers.
- Barve et al. 2020, Appl Plant Sci, 10.1002/aps3.11315: anomalous Yucca flowering Nov 2018-Jan 2019 in iNaturalist photographs; no climate test.
- García-Mozo et al. 2022, Agronomy, 10.3390/agronomy12112596: autumn flowering of Quercus in 7 of 25 years, after dry summers and warm autumns.
- Title records only (Crossref): Garbary et al. 2011, 10.15273/pnsis.v46i2.4058; Gallinat et al. 2015, 10.1016/j.tree.2015.01.004; Luterbacher et al. 2007, 10.1029/2007GL029951.
- McKenzie et al. 2025, Curr Biol, 10.1016/j.cub.2025.03.035: a second flowering peak late in the year at low latitudes in iNaturalist data; no temperature analysis.

Search: 5 web searches and about 25 Crossref queries (second/secondary/autumn/unseasonal/out-of-season flowering, New Year Plant Hunt, citizen science, iNaturalist). I found no multi-species, within-species test of out-of-season flowering against temperature at continental scale. New here: that test, with human annotations as a second measurement.

## Data
- `~/tmp/paper-d/flowering/data/obs.parquet`: 64,433,189 scored observations; 51,221,158 in 2008-2025 outside the tropics (|lat| >= 23), 92,133 species.
- Species x 2-degree cell with >= 200 observations and >= 100 flowering (score >= 0.5): 32,502 pairs, 7,034 species, 19,690,414 observations.
- Main season: shortest circular window holding 90% of the flowering observations of a pair (all years). Pairs with a window <= 180 days: 28,323 (5,982 species; median window 72 days).
- CRU TS 4.10 monthly temperature and rain on 2-degree cells, anomalies against 1991-2020.
- Human annotations: GBIF download 10.15468/dl.3a2pzw (iNaturalist research-grade, Plantae, reproductiveCondition not empty): 8,319,590 records; 5,813,786 joined to scored observations by date and coordinates (unique keys, same genus); 2,131,877 in the analysed pairs (320,537 after the season). Values: flowers, flower buds, fruits or seeds, no flowers or fruits.
- Traits: flora values (`species-traits.tsv`); native or introduced from WCVP by botanical region.

## Methods
Unit: species x cell x season-year. k = photographs with flower score >= 0.5, n = all photographs of the species, in a period outside the season; observer activity is in both.
1. **Late-half definition.** The off-season is split at its midpoint; the late half follows the season end. Temperature = mean anomaly of the months of that half (3-6 months). Units with >= 5 photographs, pairs with >= 5 years, complete periods only: 69,908 units, 10,365 pairs, 2,769 species.
2. **Calendar definition.** Autumn (Sep-Nov) and winter (Dec-Feb), southern cells shifted by six months, only for pairs whose season does not touch these months and for which they lie in the late half; temperature = anomaly of the same three months. Autumn: 22,870 units, 983 species; winter: 1,161 units, 116 species.
Model: Poisson for k with exposure n and species x cell fixed effects (conditional likelihood), covariate year; exp(b) = ratio of the flowering share per degree C; standard errors clustered by species. Also a weighted linear model (share points). Python, numpy (`lib.py`); planted effects are recovered (`test_synthetic.py`: 1.10 planted, 1.097 estimated).

## Results (ratio of the flowering share per degree C)
Main interval: errors clustered by 6-degree block x season-year (units of one region and year share weather and observers; `results/`). In brackets: clustered by species (`results_sp/`), about half as wide. Season years follow the season across 1 January (checked; a year error for southern cells in the calendar definition was found and corrected before these numbers).

| analysis | estimate, 95% interval (block x year) | [species-clustered] | species | units |
|---|---|---|---|---|
| **Positive control**: share before the season on temperature of the 3 months before the start | 1.231 (1.187-1.278) | [1.204-1.260] | 2,392 | 55,335 |
| Late half, all zones, year covariate | 0.984 (0.959-1.010) | [0.973-0.995] | 2,769 | 69,908 |
| ... plus effort, rain, spring temperature | 0.998 (0.976-1.020) | [0.986-1.009] | 2,769 | 69,908 |
| ... N 30-65 | 0.990 (0.963-1.017) | [0.978-1.002] | 2,134 | 63,059 |
| ... N 23-30 | 0.999 (0.927-1.076) | [0.956-1.043] | 304 | 2,852 |
| ... S 23-60 | 0.852 (0.793-0.915) | [0.818-0.887] | 476 | 3,997 |
| ... 1-30 days after the end | 0.986 (0.966-1.006) | [0.976-0.996] | 2,612 | 62,249 |
| ... 31-60 days | 1.028 (0.997-1.060) | [1.000-1.056] | 1,265 | 24,891 |
| ... 61-90 days | 1.036 (0.975-1.100) | [0.980-1.095] | 929 | 16,812 |
| ... 91 or more days | 1.032 (0.958-1.113) | [0.969-1.099] | 1,001 | 21,091 |
| ... main-season temperature in the same model (N 30-65, year effects) | 0.864; late-period temperature then 0.998 (0.980-1.016) | [0.853-0.875; 0.986-1.009] | 2,134 | 63,059 |
| ... score >= 0.3 / 0.7 / 0.9, same units | 0.985 (0.964-1.006) / 0.979 (0.954-1.006) / 0.968 (0.943-0.993) | | 2,769 | 69,908 |
| ... 80% window; score 0.9 with its own window | 0.983 (0.966-1.000); 0.962 (0.939-0.986) | | 4,062; 3,166 | 113,254; 85,618 |
| ... equal numbers (5 photographs per unit) | 0.973 (0.954-0.991) | [0.962-0.983] | 2,769 | 69,908 |
| ... shuffled years (200 draws, percentiles) | 1.000 (0.993-1.009) | | 2,769 | 69,908 |
| ... human labels only (>= 3 annotated, >= 4 years) | 0.969 (0.925-1.016) | [0.943-0.996] | 945 | 14,953 |
| **Autumn, N 30-65, autumn temperature** | **1.034 (1.010-1.060)** | [1.021-1.048] | 891 | 22,021 |
| ... zone x year effects | 1.037 (1.003-1.071) | [1.021-1.053] | 891 | 22,021 |
| ... with summer temperature (summer itself 0.953, 0.918-0.990) | 1.037 (1.014-1.060) | [1.023-1.050] | 891 | 22,021 |
| ... score >= 0.3 / 0.9 | 1.032 / 1.025 | [1.021-1.044 / 1.009-1.043] | 891 | 22,021 |
| ... photographs without any human annotation | 1.036 (1.008-1.065) | [1.022-1.051] | 820 | 19,263 |
| ... human labels only, N 30-65 | 1.082 (0.996-1.176) | [0.979-1.196] | 87 | 1,327 |
| ... human labels only, all zones, >= 3 annotated, >= 4 years | 1.067 (1.022-1.113) | [1.010-1.126] | 243 | 3,405 |
| ... equal numbers; shuffled years (all zones) | 1.020 (1.004-1.037); 1.000 (0.992-1.009) | | 1,013 | 23,117 |
| ... this autumn with next autumn (lead) in the model, year effects | 1.026 (0.992-1.061); lead 1.004 (0.977-1.033) | | 726 | 15,425 |
| ... season ended < 60 days before September (extension) | 1.032 (1.009-1.055) | [1.019-1.045] | 762 | 18,696 |
| ... season ended >= 60 days before (second flowering) | 1.25 (1.02-1.54); at score 0.9: 1.17 (0.90-1.52) | [0.99-1.59] | 187 | 3,325 |
| Autumn, S 23-60 | 0.930 (0.854-1.012); year effects 0.990 (0.916-1.069) | [0.841-1.028] | 88 | 602 |
| Winter, N 30-65 | 0.961 (0.914-1.011) | [0.900-1.027] | 74 | 850 |
| Winter, all zones | 0.966 (0.921-1.013) | [0.913-1.022] | 120 | 1,225 |

In share points, the autumn effect is +0.68 points per degree C (0.14-1.22) on a base of 20% of photographs.

**Who** (autumn, N 30-65, block x year intervals). Herbs 1.041 (1.012-1.071, 274 species), woody 1.017 (0.958-1.080, 132), perennial 1.049 (1.017-1.081, 394), annual 1.020 (0.997-1.043, 31), native 1.035 (1.004-1.066, 744), introduced 1.028 (1.004-1.052, 142). No group differs clearly from another. By normal autumn temperature: 5-10 C 1.039 (1.002-1.078), 10-15 C 1.050 (1.022-1.080), 15 C or more 0.961 (0.925-0.999): the extension is confined to regions with cool autumns. Late-half definition by season: spring species 0.931 (0.880-0.985; their late half is summer), summer species 1.010 (0.986-1.035). Families (late half, 25 tested): none convincingly above 1; see `results/models.tsv`.

**Trend 2008-2025.** The late-half share falls 4.0% per year (ratio 0.960, 0.952-0.969), unchanged with temperature in the model (0.961, 0.952-0.970); autumn 0.983 per year (0.976-0.990); winter 1.019 (0.997-1.043). Human labels fall as well (about -5% per year). I read this as a change in who photographs and what (more non-flowering plants photographed outside the season), not as phenology. No trend claim is possible.

**Detector error (human annotations, `results/annot_errors.tsv`).** After the season: recall 0.88, false-positive rate 0.033 (0.008 on "no flowers or fruits", 0.042 on fruit only, 0.25 on bud only); more than 60 days after the end 0.008. The false-positive rate does not move with temperature: +0.03 points per degree C (-0.12 to 0.18; 194,797 annotated non-flowering photographs, 2,155 species); recall -0.25 (-0.65 to 0.16). Neither the null nor the autumn effect is produced by false positives.

**Size today (2021-2025, corrected for recall and false positives).** 23% of photographs in the late half show flowers (mostly the tail within 30 days of the end); more than 60 days after the end 5.4% (660,022 photographs). 6.0% of all flowering photographs fall in the late half and 3.8% in the early half. Of 1,457 species with >= 50 photographs more than 60 days after the end, 37% have more flowering photographs than false positives explain (Poisson P < 0.01).

**Cost (N 30-65, `results/cost.tsv`).** Per 10 share points more flowering after the season, the next season starts -0.04 days (-0.11 to 0.03; 2,199 species, 56,018 units) and its flowering share is +0.17 points (0.11-0.24). No cost detectable. The spring sensitivity in the same model is -3.52 days per degree C, as in the main analysis.

## For the main text
1. Possible one sentence (moderate; extends): "Flowering share before the season rose 23% per degree C of spring warmth (19-28%; 2,392 species), whereas after the season it did not rise with warmth (ratio 0.98, 0.96-1.01; 2,769 species): warm years move the season, they do not lengthen it at the end." This strengthens the headline with a share-based estimator.
2. Optional (weak to moderate; new at this scale): in northern autumn, summer-flowering species keep flowering longer, +3.4% per degree C (1.0-6.0%; 891 species); no effect in winter (ratio 0.96, 0.91-1.01; 74 species).
Nothing here is a headline.

## For the Supplement
A Supplementary Note "Flowering outside the main season" with: the definitions; `results/models.tsv`, `calendar.tsv`, `calendar_extra.tsv`, `annot_errors.tsv`, `annot_models.tsv`, `levels.tsv`, `cost.tsv`; figure `fig/offseason.pdf` (a, b: flowering share around season start and end in the warmest and coldest third of years; c: ratios with controls). The annotation table is useful beyond this topic: 5.8 M human-labelled observations joined to scores, with error rates in and out of season (in season the false-positive rate is 0.26, driven by buds and fruits).

## Not robust or negative
- No general rise of out-of-season flowering with warmth; the late-half estimate is at or below 1 in every variant and its interval includes 1.
- Second flowering (gap of 60 days or more): 1.25 (1.02-1.54; by species 0.99-1.59), 187 species, base share 1.3%, close to the false-positive rate of 0.8%; at score 0.9 it is 1.17 (0.90-1.52). Suggestive, not established.
- Winter: null, but only 120 species; a real effect of up to about 5% per degree C in either direction cannot be excluded.
- Southern hemisphere: late half 0.85 (0.79-0.92); autumn 0.93 (0.85-1.01), 0.99 with year effects; few species and blocks; unexplained.
- The late-half definition fails a lead test (next year's temperature 1.030, 1.000-1.060, with year effects), so its small negative value should not be interpreted. The autumn definition passes it (lead 1.004), though with the lead in the model this autumn's own estimate is 1.026 (0.992-1.061), on 726 species.
- Human labels 91 or more days after the end: 1.54 (1.12-2.12); one of about 25 annotation tests, detector 1.03 (0.96-1.11) on far more data; treated as chance.
- Trend: negative, observer-driven.
- Cost: none.

## Confounded
- The share is P(flower | photographed). Observers prefer flowering plants, and this preference may change with weather; the in-season share is nearly flat with temperature (0.994, 0.992-0.996), which argues against a large effect, but it is not excluded outside the season.
- Cultivated plants: research grade excludes those marked captive; garden escapes and unmarked plantings remain. Introduced and native species respond alike.
- The season window is defined from counts of flowering photographs, which follow observer seasonality.
- Temperature anomalies are regional, so year effects (rain, snow, events) share them; zone x year effects are included for autumn only.
- The detector was trained on annotations of the same kind (genus held out), so error rates on annotated photographs may be optimistic; the result on unannotated photographs is the same.
- Not done: tmn/frost days, drought as trigger of second flowering, comparison with BSBI raw counts (not open as a table).

## Scripts
`01_extract.py`, `02_units.py`, `03_pairmeta.py`, `04_models.py`, `05_annot_join.py`, `06_annot_models.py`, `07_calendar.py`, `07b_calendar_extra.py`, `08_cost_levels.py`, `09_profile.py`, `10_figure.py`, `lib.py`, `test_synthetic.py`. `run_all.sh` reruns steps 4-10 with both kinds of errors (`CL=by`, main, into `results/`; `CL=sp` into `results_sp/`). Python: `~/tmp/paper-d/flowering/venv/bin/python`.
