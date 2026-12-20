# Birds at flowers: does arrival keep up with flowering? (agent `birds`, 19 Dec 2026)

## Question, and what is known
Flowers of temperate plants open about 3 days earlier per degree C. Birds that feed at those flowers, above all migrant hummingbirds, time their arrival largely by day length far away. If arrival does not follow, the weeks between arrival and first flowers shift, which matters for the birds' food and for bird-pollinated plants.

Known (all four seen on PubMed/Crossref):
- Thackeray et al. 2016, Nature 535:241, doi:10.1038/nature18608: 10,003 UK series; secondary consumers are less temperature-sensitive than plants. No species-level pairs of feeding partners.
- Mayor et al. 2017, Sci Rep 7:1902, doi:10.1038/s41598-017-02045-z: 48 North American passerines; the interval between satellite green-up and eBird arrival grew by over half a day per year. Green-up, not flowering; no feeding links.
- Youngflesh et al. 2021, Nat Ecol Evol 5:987, doi:10.1038/s41559-021-01442-y: 56 species, eastern North America; arrival follows green-up only coarsely, least in long-distance migrants.
- McKinney et al. 2012, Ecology 93:1987, doi:10.1890/12-0255.1: one hummingbird (Broad-tailed), two sites; the interval between first birds and first flowers shortened at the northern site.
- Also: Hurlbert & Liang 2012, PLoS ONE 7:e31662, doi:10.1371/journal.pone.0031662 (eBird arrival, 18 species, 0.8 days earlier per degree C); Usui et al. 2017, J Anim Ecol 86:250, doi:10.1111/1365-2656.12612 (meta-analysis; data doi:10.5061/dryad.mb4nd); Courter et al. 2013, The Auk, doi:10.1525/auk.2012.12058 (Ruby-throated arrival; title seen on Crossref only, content unverified); Tobias et al. 2022, Ecol Lett 25:581, doi:10.1111/ele.13898 (AVONET).

New here: flowering onset of the plant species the birds are recorded at (not green-up), from photographs, in the same cell and year as arrival, for 9-11 hummingbird species and about 55 other birds across North America and Europe, in days per degree. Novelty search: Crossref and web queries "hummingbird flowering phenology mismatch", "phenological mismatch migratory birds flowering plants nectar"; I found no multi-species, continental comparison of hummingbird arrival with the flowering of visited plants. The search was short; treat "new" as "extends".

## Data and joins
- Birds: GBIF download doi:10.15468/dl.wj3xta (932 species with GloBI plant links, counts per species x 2-degree cell x day, |lat| >= 22, 2008-2025; 123.0 M rows). New effort download doi:10.15468/dl.vpx8eb: all bird records per cell and day (1.77 billion records, 6,661 cells).
- Flowering onsets: `climq/d_groups.parquet` (10th percentile of flowering photographs per species x cell x year). Temperature window recomputed with the corrected year (3,810 of 272,749 northern units change; pooled plant slope unchanged, -3.44).
- Links: GloBI snapshot 2026-12-10, re-extracted with coordinates and study (`b1_edges.py`): 13,795 bird-flower records, 5,508 pairs, 588 birds, 2,010 plants; 52% of records come from iNaturalist observation fields.
- Bird traits: AVONET (921 of 932 matched). Migrants (AVONET 3) split by the share of their records north of 22 N that fall in December-February: under 3% = winters south of 22 N ("long", 63 species between 30 and 65 N), else "short" (86). Against Usui's labels: 33 of 37 long agree, 36 of 37 short.
- Pairs 30-65 N: 46,322 unit-years, 99 birds, 350 plants. Main set (birds with a clear arrival step): 64 birds, 231 plants, 24,428 unit-years, 247 cells. 96% of unit-years are 2017-2025; 62% eastern North America, 34% western, 3% Europe. Hummingbirds are 60% of unit-years; Ruby-throated alone 47%.

## Methods
Bird timing per species x cell x season-year (`b2_units.py`), days relative to the species' circular centre in the cell: (1) 10th percentile of records (earlier analysis); (2) 10th percentile of the 7-day share of all bird records that are of the species; (3) arrival step: first day the 7-day share stays 5 days above half the step between the levels before and after the steepest multi-year rise; (4) logistic curve fitted to daily records among all bird records within 45 days of that rise (after Hurlbert & Liang); (5) mean day of the share in that window. Measures 2-5 are the observer controls; the observer onset of the cell is a further covariate.

Model (`b5_pairs.py`): y ~ temperature anomaly (CRU TS 4.10, month of mean flowering onset and the two before, against 1991-2020) + year + log records of bird and plant + log effort of both, with bird x plant x cell fixed effects; y = bird date, plant onset, or their linear difference (interval; positive = flowering advances more than arrival). Main intervals: errors clustered by 6-degree block x year; species-clustered in brackets where given. statsmodels OLS on demeaned data. Birds alone (`b4_alone.py`): same with species x cell fixed effects and the bird's own 3-month window.

## Results (days per degree C; 95% interval, block x year)

| Analysis | Interval | Bird | Plant | Birds / plants / unit-years |
|---|---|---|---|---|
| Arrival step, main set | 3.06 (1.62, 4.50) [species: 2.38, 3.73] | -0.38 (-0.58, -0.17) | -3.43 (-4.85, -2.02) | 64 / 231 / 24,428 |
| Logistic | 3.11 (1.64, 4.58) | -0.29 (-0.53, -0.05) | -3.40 | 62 / 231 / 24,058 |
| 10th percentile of share | 3.30 (1.75, 4.85) | -0.08 (-0.58, 0.41) | -3.38 | 67 / 233 / 24,952 |
| Mean day near arrival | 3.24 (1.82, 4.66) | -0.15 (-0.25, -0.05) | -3.39 | 67 / 233 / 24,908 |
| First records, earlier definition (conc >= 0.5) | 3.21 (1.97, 4.45) | -0.20 (-0.49, 0.09) | -3.41 | 68 / 246 / 25,833 |
| Hummingbirds only, arrival step | 2.71 (2.17, 3.25) | -0.51 (-0.82, -0.20) | -3.22 (-3.66, -2.78) | 9 / 182 / 14,687 |
| Other birds only | 3.38 (0.68, 6.08) | -0.28 (-0.57, 0.01) | -3.66 | 55 / 71 / 9,741 |
| Winters south of 22 N | 3.14 (2.14, 4.13) | -0.23 (-0.50, 0.04) | -3.37 | 26 / 172 / 16,206 |
| Winters north of 22 N | 2.76 (-0.14, 5.66) | -0.44 (-0.88, 0.00) | -3.20 | 24 / 53 / 5,195 |
| Interaction recorded 2+ times | 3.14 (1.80, 4.48) | -0.49 | -3.63 | 44 / 129 / 14,313 |
| Cell in the region of the GloBI record | 2.99 (1.48, 4.51) | -0.36 | -3.36 | 62 / 221 / 23,110 |
| Same region and 2+ records | 3.15 (1.75, 4.56) | -0.46 | -3.62 | 43 / 126 / 13,598 |
| Recorded as "pollinates" | 3.20 (2.11, 4.29) | -1.00 | -4.20 | 6 / 25 / 2,476 |
| One row per bird x cell x year | 3.57 (1.94, 5.20) | -0.56 | -4.13 | 64 / - / 7,872 |
| Onsets within 60 days of each other | 3.90 (3.19, 4.62) | -0.37 | -4.27 | 49 / 165 / 11,372 |
| Observer onset as covariate | 3.06 (1.62, 4.50) | -0.37 | -3.43 | 64 / 231 / 24,428 |
| Bird's own temperature window | - | -0.28 (-0.55, -0.01) | - | 64 |
| Bird years shuffled (placebo) | 3.55 (2.14, 4.96) | 0.11 (0.02, 0.21) | -3.43 | 64 |
| **Same birds, 5 random unlinked plants per cell** | **2.61 (1.69, 3.53)** | -0.49 | -3.10 | 64 / 714 / 31,267 |
| E North America / W North America / Europe | 2.82 (2.33, 3.31) / 4.09 (0.67, 7.51) / 3.05 (2.02, 4.08) | -0.14 / -0.05 / -1.16 | -2.95 / -4.13 / -4.20 | 30 / 43 / 9 birds |
| Latitude 30-40 / 40-50 / 50-65 | 3.77 / 2.56 / 2.16 | -0.04 / -0.64 / -1.29 | -3.81 / -3.19 / -3.45 | 56 / 28 / 13 birds |

Year-to-year bird dates do not follow plant dates: 0.01 days per day (0.00, 0.01).

**Q1, birds alone, spring arrival, own window** (four measures: first records / share percentile / arrival step / logistic):
- winter north of 22 N (83 species): -0.70 / -0.81 / -1.15 / -0.90, all intervals exclude 0 (arrival step -1.22 to -1.08);
- winter south of 22 N (63 species): 0.02 / -0.12 / -0.45 / 0.00; only the arrival step differs from 0 (-0.52 to -0.39);
- partial migrants (47): -1.24 to -1.60; hummingbirds (10): -0.04 / -0.20 / -0.30 / -0.05.
The prediction holds: long-distance migrants track least, by every measure.

**Q3, validation.** Species slopes against the mean published slope per species in Usui et al. (104-109 shared species): Spearman 0.35-0.39 (all P < 0.001); 71-89% share the negative sign. Ours are smaller: mean -0.57 to -0.99 against -1.23 published (median -0.95); short against long: ours -0.87 to -1.35 against -0.04 to -0.40, published -1.4 against -0.7. Published values are mostly first-arrival dates at single sites over longer periods. Agreement in rank and direction, not in size.

**Q4.** The plant window warmed 1.34 C from 1980 to 2025 over the pair cells, so the interval shifted about 4.1 days (2.2 to 6.0): eastern North America 3.9 (3.2 to 4.5; 1.38 C), western 4.7 (0.8 to 8.7; 1.15 C), Europe 6.3 (4.2 to 8.4; 2.07 C, 9 birds). The regional differences come from warming, not from different slopes. Direct test (interval per degree of the cell's own 2008-2025 trend): 2.1 (-0.2, 4.4) arrival step, 2.6 (0.4, 4.7) first records: same direction, not decisive.

**Q5.** The plants are not bird specialists: 97-100% of the 350 paired plants also have insect visitors in GloBI (reference: 75% of 5,690 plants), 92% bees. Flora values: red or orange 32% against 16%; tubular, funnel or salverform 68% against 55% (85 plants with a flora value; photographs 30% against 24%). The interval is the same for red (3.51) and other (2.72), tubular (2.48) and other (3.48) flowers; all intervals overlap.

**Q6, fruit.** Linear interval, partners within 45 days. Any feeding record (188-200 birds, about 365 plants): fruiting -1.6 to -2.0, birds -0.5, interval 1.1 (-0.2, 2.3) with first records and 1.5 (0.5, 2.4) with the arrival step. Without the window: 1.5 (0.6, 2.5) and 2.0 (1.2, 2.8). Autumn and winter visitors within 45 days: 0.8 (-1.0, 2.5). Explicit fruit or seed records (106 birds, 53 plants): 0.7 (-1.0, 2.4). The circular estimate still disagrees with the difference of its parts (for example -3.8 against +1.5); the linear one is the fix.

## For the main text
1. Between 30 and 65 N, the arrival of 64 bird species advanced 0.4 days per degree C (0.2 to 0.6) while the flowering onset of 231 plant species they visit advanced 3.4 days (2.0 to 4.9) in the same cell and year, so flowering gained 3.1 days per degree (1.6 to 4.5); five arrival measures give 3.1 to 3.3. **Moderate; extends** Mayor 2017 and Youngflesh 2021 from green-up to flowering of named plants.
2. For migrant hummingbirds (9 species, 182 plants; three quarters of the data are Ruby-throated) the figure is 2.7 days per degree (2.2 to 3.3). **Moderate; extends** McKinney 2012 from one species and two sites to a continent.
3. Migrants wintering south of 22 N did not follow local spring temperature (0.0 to -0.45 days per degree, 63 species); those wintering further north advanced 0.7 to 1.15 days (83 species). **Strong; confirms** Usui 2017 and Youngflesh 2021.

Wording to correct: birds arrive first in 74% of pairs (median 48 days before the plant's flowering onset), so warming shortens the birds' lead by about 3 days per degree; flowering does not yet precede arrival. And the earlier "0.12 against 3.2" becomes "0.2-0.4 against 3.4".

## For the Supplement
A Supplementary Note "Bird arrival and the flowering of visited plants": `r_pairs.tsv` (11 measures x 22 strata), `r_controls.tsv`, `r_edges.tsv`, `r_plants.tsv`, `r_plants_describe.tsv`, `r_regions.tsv`, `r_cells.tsv`, `r_alone.tsv`, `r_species.tsv`, `r_usui.tsv`, `r_fruit.tsv`, `r_south.tsv`; panels `fig_a_arrival_vs_flowering`, `fig_b_interval_controls` (`b7_fig.py`).

## Not robust or negative
- **The feeding link adds nothing.** The same birds paired with random unlinked plants of the cell give 2.6 (1.7 to 3.5). The result is "flowering moves, arrival does not", not a property of feeding partners.
- Species-clustered intervals were about half as wide as block x year intervals.
- Seasonal-peak thresholds (first attempt: t50, t25, tlog) put "arrival" of hummingbirds in late summer, when numbers peak; kept in the tables, not used.
- Migration classes do not differ in the interval, because the plant term dominates; the short-distance interval includes 0.
- Southern temperate zone: 14 honeyeater, sunbird and white-eye species, 466 unit-years, 3.1 (-5.0, 11.2). Unusable.
- Fruit: weaker and dependent on the link definition; nothing for autumn migrants.
- No pairs before 2013; the warming-rate test is weak.

## Still confounded
- Plant and bird dates come from different observers (iNaturalist, eBird); a plant-side observer artefact would pass into the interval. The bird side is controlled five ways, the plant side only by effort covariates here (see agent `sens`).
- Year-to-year sensitivity is used as a stand-in for the long-term response.
- Temperature is that of the breeding cell; migrants respond to conditions en route.
- Half of the links are casual iNaturalist records; many non-hummingbird "flower visitors" are warblers, orioles and sparrows that take nectar or insects at flowers occasionally.
- Europe rests on 9 birds and 8 plants.
