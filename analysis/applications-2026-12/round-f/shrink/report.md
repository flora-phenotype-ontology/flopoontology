# Is the form of plants changing within species with warming? (agent `shrink`, 20 Dec 2026)

**Short answer.** The sheet embeddings do carry leaf size within species (gate passed). With that instrument: no shrinking over
1902-2024 that two instruments agree on; a small, borderline shortening after warm half-years; a clearer lengthening after wet
half-years; and a within-species cline in space that has the opposite sign of the year-to-year response. All effects are
around 1% or less. Nothing here is of the size or surprise a Nature claim needs.

Files: `literature.md`, `hypotheses.md` `gate_results.tsv`, `results_B.tsv`, `results_A.tsv`, `posthoc.tsv`, `posthoc.json`, `rain_shuffle.json`, `view_B.txt`, `view_A.txt`, `fig_shrink.pdf/png`.
Run order: `cluster/s1_predict.sbatch` (IBEX job 58160850, CPU), `p1_prep.py`, `g1_gate.py`, `a1_tests.py B|A`, `a2_posthoc.py`,
`a3_rainshuffle.py`, `f1_figure.py`. Outputs on IBEX: /ibex/project/c2014/hohndor/flopo-herb/shrink-f/ (108 MB).

## Data and instruments
1,436,750 sheets with BioCLIP 2 embeddings (whole sheet + mean of 12 tiles; labels painted over). Dated 1902-2024: 1.30 M;
dated and located: 579,968 (89,610 species). The sample holds at most 30 sheets per species, so species x 2-degree cell units
are thin: 14,849 units with at least 5 sheets (106,868 sheets), 7,794 of them spanning 30 years. Climate: CRU TS 4.10,
anomalies against 1961-1990.
- **Flora head (A)**: as in the paper, trained on species' flora values; genus-held-out MLP. Species-level Spearman 0.88
  (length), 0.92 (width), 0.91 (area), as in the paper.
- **Ruler head (B)**: ridge regression of the same features on the LeafMachine3 (LM3) per-sheet median leaf length, width,
  area and length:width (8,806 sheets with at least 3 whole leaves), genera held out; then applied to all sheets.
Every sheet is scored by a head that saw no species of its genus. Slopes are percent change of the trait; intervals are 95%,
clustered by 6-degree block x year. No slope is corrected for the attenuation of the instrument (a 1% real difference shows
as about 0.56% with B and 0.35% with A).

## H0 (gate): supported
Within species, on sheets with a ruler-based LM3 value (5,348 sheets, 1,350 species with at least 3 sheets):

| prediction against LM3 | within species | within species x herbarium |
|---|---|---|
| ruler head, length | r = 0.66 (0.63, 0.69) | 0.67 (0.63, 0.71) |
| flora head, length | 0.46 (0.43, 0.50) | 0.43 (0.37, 0.50) |
| ruler head, length:width | 0.66 (0.64, 0.69) | 0.63 (0.57, 0.68) |
| flora head, length:width | 0.50 (0.46, 0.54) | 0.46 (0.40, 0.53) |
| flora head for plant height / seed length / petal length against LM3 leaf length (controls) | 0.22 / 0.15 / 0.05 | |

Width, area, length as a fraction of image height (no ruler) and sheets with at least 5 leaves give the same (0.49 to 0.68). The flora head was never shown a per-sheet measurement, so its 0.46 is independent evidence. Threshold was
0.20. Caveat: the ruler head is trained to imitate LM3 and inherits its errors (which leaves it finds; broken leaves).
The herbarium share in `gate_nuisance.json` (0.71) is inflated by groups of one or two sheets; do not quote it.

## H1 (leaves shrank over 1902-2024): rejected; the sign of the trend depends on the instrument
Primary model (species x cell and herbarium fixed effects; day of year, flower score, image source and image height as
covariates; 25,885 sheets, 3,597 species, 3,733 units):

| per decade | ruler head | flora head |
|---|---|---|
| length | +0.22% (0.06, 0.39) | -0.26% (-0.45, -0.06) |
| width | -0.37% (-0.56, -0.18) | -0.30% (-0.51, -0.09) |
| area | -0.39% (-0.72, -0.06) | -0.48% (-0.84, -0.12) |

Both exclude a decline of length of 0.5% per decade, the rejection bound. All dated sheets (762,290; species x country and
herbarium effects): length +0.44% (0.40, 0.48) with B, -0.10% (-0.14, -0.06) with A. LM3 values themselves (post hoc; 4,573
sheets, 1,537 species): 90th-percentile length +0.79% per decade (0.33, 1.25). So leaves measured on recent sheets are a
little longer, but the flora head says the opposite, and within sub-periods and within flowering or sterile sheets the B
trend is not different from 0. A trend of this size cannot be told from specimen age (older sheets have more broken leaves,
which shortens "whole" leaves), from mounting or from collecting practice.

## H2 (smaller leaves after warm growing seasons): weak support
Primary (units with at least 5 sheets; 42,658 sheets, 6,141 species; 6 months before collection):

| leaf length | ruler head | flora head |
|---|---|---|
| per C, 6 months before | -0.50% (-0.99, -0.01) | -0.69% (-1.28, -0.10) |
| per C, same months one year later (placebo) | -0.05% (-0.54, 0.44) | +0.04% (-0.51, 0.60) |
| per C, 12 months before | -0.79% (-1.41, -0.16) | -1.00% (-1.73, -0.25) |
| per C, 3 months before (B) | -0.43% (-0.86, 0.00) | |
| climate shuffled within unit, 50 draws: SD | 0.24% | 0.29% |
| all units with at least 2 sheets (180,594 sheets, 42,305 species) | -0.29% (-0.57, -0.02) | -0.19% (-0.50, 0.11) |

Same sign in North America, Latin America and Asia-Pacific (none significant alone), opposite in Africa and before 1970
(+0.57%, -0.59 to 1.74); from 1970: -0.79% (-1.37, -0.21). The predicted stronger response at dry sites appears with B
(-0.86%, -1.53 to -0.20) and not with A (-0.27%); the interaction terms include 0. In the larger set the estimate is 1.8
permutation SDs. Area (B): -1.09% per C (-2.02, -0.14). Direction as predicted, placebo clean, both instruments agree, but
the evidence is two intervals that just exclude 0 and no clean replication by period: weak.

**Rain (a covariate of the H2 model; reading it as a finding is post hoc).** Leaf length per doubling of the rain of the six
months before collection: +1.0% (0.4, 1.6) with B and +1.0% (0.2, 1.7) with A in the primary set; in all units with at least
2 sheets +1.4% (1.0, 1.8) with B and +0.9% (0.5, 1.4) with A. Year-after placebo there: +0.2% (-0.2, 0.6) and -0.05%.
Permutation within unit (40 draws): observed is 7.8 SDs with B, 3.6 with A. With B it holds in North America (+1.5%), the rest of the world (+1.2%),
dry and wet sites, from 1970, and within species x cell x herbarium (+1.0%, 0.3 to 1.7); before 1970 +0.6% (-0.3, 1.6).
With A it holds in North America and at dry sites but not in the rest of the world (+0.04%) or at wet sites (-0.3%).
In the primary set the B placebo is +0.6% (-0.0, 1.2), more than half the estimate, so the rule I set for temperature
would fail there.

## H3 (the year-to-year response differs from the spatial cline): supported, moderate; both slopes are tiny
Species and herbarium fixed effects; 262,667 sheets, 35,953 species with sheets in at least 3 cells spanning 3 C:

| leaf length per C | ruler head | flora head |
|---|---|---|
| warmer site (1961-1990 mean), same species | +0.15% (0.10, 0.19) | +0.17% (0.12, 0.22) |
| warmer year (12-month anomaly), same species | -0.14% (-0.40, 0.13) | -0.25% (-0.53, 0.02) |
| difference | 0.28% (0.01, 0.55) | 0.43% (0.15, 0.71) |
| difference within species x herbarium | 0.26% (-0.32, 0.84) | 0.79% (0.14, 1.45) |

By region the difference is positive in North America (0.43%, 0.63%; both exclude 0) and Asia-Pacific (0.78%, 1.01%; both
exclude 0), and not in Latin America or Africa. The spatial cline is positive in every variant and inside single herbaria
(+0.14%, +0.11%). Length:width shows no cline and no response (all within +-0.3%). For scale (post hoc): species means of
the ruler head rise 1.04% per C across species (0.95, 1.13; 56,279 species), seven times the within-species cline; flora
values against native-range temperature give +0.27% (-0.98, 1.53) across species and -0.38% (-0.76, 0.00) within genera,
so the "seven times" is not robust to the data layer and stays out of the main text.

## H4 (traits predict the response): undetermined
No interaction of the temperature response with woodiness, annual habit or flora leaf length is consistent across the two
instruments and outcomes; intervals are +-1.5 to 2% per C, far wider than the +-0.5% set for a rejection. Of 24 interaction terms per instrument, 5 (B) and 3 (A) exclude 0, none of them in both instruments.

## H5 (leaves became narrower): undetermined for year, rejected for temperature
Length:width per decade: +0.57% (0.43, 0.71) with B, in every region, period, flowering and sterile sheets, and in LM3 values
(+0.41%, 0.09 to 0.74); but +0.04% (-0.13, 0.22) with A, and negative with A over all dated sheets (-0.07%). No response to
temperature: B -0.06% per C (-0.47, 0.35), A -0.31% (-0.83, 0.22); no spatial cline. A trend seen by the LM3-trained
instrument only, without any link to temperature in space or time, is as well explained by leaf breakage in old specimens.
Post hoc: the B trend is steeper where the block warmed faster (+1.8% per decade per C per decade, 0.7 to 2.9), A shows
nothing (-0.4%, -1.7 to 0.9).

## Surprise and novelty
Searched (web, Crossref): see `literature.md`. Closest work: Li et al. 2019 (7 species, leaf size up with time and with
rain), Guerin et al. 2012 (one species, narrowing), Wilde et al. 2023 (two genera; the between-species leaf size-climate
relation is absent within species), Ramirez-Parada et al. 2024 (space against time for flowering dates, 1,605 species),
Bjorkman et al. 2018 (tundra traits lag the spatial prediction). New: the scale (6,000 to 42,000 species for the temporal
tests, 36,000 for the cline), the space-against-time decomposition for a morphological trait, and the validation of a
per-sheet embedding read-out against ruler measurements within species. Not surprising: "almost no change", "rain matters a little" and "the cline is weak" are what Wilde et al. and Li et al. suggest. The absence
of shrinking contradicts the "universal response" claim for plants, but an instrument that sees half of a real difference and
disagrees with its twin on the sign of a 0.3% per decade trend cannot carry that claim.

## For the main text (at most two)
1. Within species, a head trained on ruler measurements recovers leaf length from the sheet embedding (r = 0.66 within
   species, genera held out), and with it leaves are 1.4% longer per doubling of the preceding six months' rain (1.0 to 1.8;
   42,305 species, 180,594 sheets; year-after placebo +0.2%) and 0.5% shorter per C of the preceding six months (-0.99 to
   -0.01; 6,141 species). Rain: moderate, extends. Temperature: weak, extends.
2. Within species, leaves are 0.15% longer per C at warmer sites (0.10 to 0.19; 35,953 species) but not longer in warmer
   years (-0.14%, -0.40 to 0.13), and no century-long shrinking is detectable (bound: 0.5% per decade). Moderate as a bound
   and a space-time contrast; new at this scale; a negative result. I would place both in a Supplementary Note, not in the
   main text.

## What remains confounded
- Specimen age, mounting and collecting practice against year: not separable; the two instruments disagree in sign.
- The ruler head copies LM3, including its choice of leaves and its treatment of broken leaves; LM3 itself was not checked
  against hand measurements here.
- At most 30 sheets per species: units are small, located sheets are 40% of the dated ones, 28% from the United States
  and Brazil; Australia has too few located pilot sheets for the planned replication (regions used instead).
- Temperature window ends in the collection month; collectors may sample different plants (shade, wet spots, resprouts) in
  hot or dry years. The day-of-year terms and the placebo do not remove that.
- The spatial cline mixes genetic differences, plasticity, elevation and habitat; rainfall is controlled only as annual mean.
- Before 1970 the temperature estimate has the opposite sign (not significant); the result rests on sheets from 1970 on.
- H4 and all regional rows are underpowered. Categorical traits (hairs, flower colour) were not tested: no per-sheet
  ground truth with dates for a gate.
