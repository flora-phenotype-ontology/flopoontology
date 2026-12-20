# Agent `tropics`: what times flowering in the tropics? (20 Dec 2026)

**Bottom line.** No result here would surprise a specialist enough for Nature. Two findings are usable: the advance of
flowering with warmth, present in every band from 22 to 66 degrees in both hemispheres, is not detectable inside the tropics;
and woody and herbaceous species keep different calendars against the rain. Three hypotheses were rejected, one is undetermined. The tropical sample is small and lopsided: Mexico, Hawaii and Ecuador hold most of it; Africa is nearly absent.

## Data, definitions, limits
- 54.3 million observations 2008-2025, 2-degree cells; tropics = cell centres within 22 degrees of the equator: 3.59 million
  observations, 72,565 species. Climate: CRU TS 4.10 (cloud cover downloaded here); NOAA Oceanic Nino Index. Growth form: curated, then flora, then WCVP life form; predicted values as a
  second run.
- **Share** (registered): flowering / all photographs of the species, cell and month. Units with >= 60 photographs, >= 20
  flowering, >= 10 months covered: 2,764 tropical species-cells, 1,193 species, 135 cells.
- **Problem found at feasibility**: in 44% of these units the mean share exceeds 0.8 (the species is photographed almost only
  in flower), so the share cannot vary; median excess seasonality is 0.02 in the tropics against 0.54 north of 30 N.
- **Rate** (post hoc second definition): flowering photographs of the species per plant photograph of all species in the
  cell and month: 7,228 tropical units, 2,547 species, 181 cells. **Negative control** (post hoc): the same index for the
  non-flowering photographs of the species; "net" = flowering minus non-flowering.
- Year-to-year units (species x cell x calendar month x year, >= 5 photographs, >= 3 years): 23,135 tropical units, 1,197
  species, 59 six-degree blocks, 94% from the Americas with Hawaii; central Mexico 34%, Hawaii 21%, Ecuador 9%.
  Weighted linear models with species x cell x month effects and continent x year effects; errors by block x year.
- Cross-sectional errors by 6-degree block; pair tests by species; family (and species) fixed effects.

## Verdicts
**H1. Flowering phase follows the local rain phase between cells of a species: rejected as predicted; mechanism
undetermined.** Share definition: 9 pairs, 6 species, not testable. Rate definition, same-hemisphere pairs with rain
phases 1-5 months apart: flowering shifts by 0.11 months per month of rain offset (-0.05 to 0.27; 118 species, 990 pairs;
permutation of rain phases among a species' cells p = 0.053; leave one block out 0.07 to 0.19). Herbs 0.02 (-0.17 to 0.21;
76 species), woody 0.33 (0.06 to 0.60; 41 species): the opposite order to the prediction (difference 0.32, -0.01 to 0.64). Post hoc: this is not a sun clock. Flowering of two cells of a species is
aligned when their rain phases agree (mean cosine of the difference 0.73, 0.70 to 0.76; 630 species), also across the equator
(0.70, 0.59 to 0.80; 67 species; 0.28, -0.03 to 0.53, for cells at least 4 degrees apart), unrelated when rain differs by 3-6 months in one hemisphere (-0.05,
-0.21 to 0.11; 62 species) and opposed across the equator with opposed rain (-0.43, -0.50 to -0.34; 129 species). For 58
species whose cells differ in rain phase, flowering is tighter on the rain calendar than on the solar one (resultant 0.73
against 0.63; difference 0.10, 0.03 to 0.17). The species that span rain regimes are pantropical weeds and garden plants (Catharanthus roseus, Mimosa pudica, Delonix regia), so the test says little about wild floras.

**H2. Flowering stays seasonal at the equator: rejected; the textbook gradient holds, weakly.** Within species, at fixed
rainfall seasonality, seasonality rises with latitude inside the tropics: share index +0.011 per 10 degrees (0.001 to 0.021;
512 species, 2,083 units; below the registered size threshold of 0.05), rate index +0.053 (0.039 to 0.067; 1,095 species,
5,773 units), net index +0.075 (0.043 to 0.106; 291 species); the non-flowering control has no gradient (-0.021, -0.049 to
0.006). Rainfall seasonality raises it within species (+0.16 per unit, 0.09 to 0.23). Growth forms and the Americas agree; Asia-Australia is not significant (+0.04, -0.01 to 0.09). Within 5
degrees of the equator in cells with rainfall seasonality below 0.2 (188 units, 157 species, 8 blocks), flowering
photographs are no more seasonal than non-flowering ones (excess 0.112 against 0.119; net -0.008, -0.04 to 0.06). By
share, 19% of 356 such units are seasonal at the 5% level, four times chance but with a median excess of 0.007. The photographed species are not the canopy trees of Borchert's claim.

**H3. Rain raises flowering where it is dry and lowers it where it is wet: rejected; the sign in wet cells is the
opposite.** Effect of rain of the three preceding months on the flowering share, per unit of log rain: below 1,000 mm
+0.002 (-0.005 to 0.009; 520 species); 1,000-2,000 mm +0.004 (-0.003 to 0.011; 671); above 2,000 mm +0.033 (0.012 to 0.054;
336 species, 22 blocks), that is 2.3 percentage points per doubling of rain. Interaction with annual rain +0.007 per
doubling (0.001 to 0.014). Placebos: rain of the three following months -0.009 (-0.034 to 0.016); shuffled years 0.000.
Wet cells of the Americas +0.034 (0.008 to 0.059) and of Asia-Australia +0.040 (-0.002 to 0.083) agree. Not robust: without
continent x year effects +0.019 (-0.002 to 0.039); 2008-2022 alone +0.006. Cloud cover has no effect at fixed rain.

**H4. El Nino raises flowering in the wet tropics of Asia and the Americas: undetermined.** Share per degree of the Oceanic
Nino Index (six preceding months): wet Malesia -0.026 (-0.039 to -0.014 by block x year; 52 species, 515 units; permutation
of years p = 0.052; 4 of 17 cyclic shifts as large), against the prediction; wet Neotropics +0.003 (-0.003 to 0.008; 277
species; p = 0.39). One strong El Nino (2023-24) in the record. Malesian Dipterocarpaceae (461 photographs,
127 species): 11.0% flowering (18 of 163) when the index of the preceding 12 months averaged >= 0.5 against 5.7% (17 of
298); odds ratio 2.05, Fisher p = 0.044; 6 of 31 in 2019, a reported general-flowering year.

**H5. Warmth does not advance flowering in the tropics: supported in the pooled tropics; not replicated in
Asia-Australia.** Estimator: share anomaly regressed on temperature anomaly x slope of the species' seasonal share curve
(from the other years); needs no observer control.
| region | days per degree C (negative = earlier) | species | units |
|---|---|---|---|
| 30-65 N (positive control; main text -3.4) | -3.12 (-3.45 to -2.80); shuffled years -0.04 | 9,501 | 1,170,641 |
| 23-30 N | -3.66 (-4.64 to -2.67) | 3,021 | 127,507 |
| 23-30 S / 30-60 S | -5.27 (-6.99 to -3.56) / -5.35 (-6.75 to -3.94) | 1,126 / 4,268 | 19,549 / 116,646 |
| every band 22-66 with >= 2,000 units, both hemispheres | -2.8 to -6.9, all intervals below zero | | |
| **tropics** | **-0.50 (-2.53 to 1.53)**; shuffled years +0.13 | 1,025 | 21,200 |
| 16-22 N / 0-10 N and S | -0.08 (-2.51 to 2.34) / +1.04 (-3.58 to 5.65) | 665 / 299 | 15,047 / 4,392 |
Difference tropics minus 23-30: +2.96 (0.72 to 5.20); minus 30-65 N: +2.94 (0.71 to 5.18). Leave one block out: -1.51 to
-0.18. Minimum temperature +0.37 (-1.40 to 2.13); woody -1.41, herbs +1.36 (both include zero). Rain shifts timing by +1.8
days per doubling at 30-65 N (0.8 to 2.8) and -2.3 at 23-30 N (-4.1 to -0.4), the signs of the main text, and by +0.2 (-1.6
to 2.0) in the tropics. Extratropical units resampled to tropical data quality give -2.4 (23-30 N) and -2.6 (30-65 N), so
noise explains 0.5 to 1.3 days of the gap, and single draws range from -7.6 to +1.5. **Replication fails**: tropical
Asia-Australia -11.5 (-21.8 to -1.2; 110 species), South America +4.7 (1.0 to 8.4; 259 species), Mexico, Central America, the Caribbean and
Hawaii -0.8 (-3.3 to 1.7; 731 species); within the Americas the step between 8-22 N and 22-30 N is +2.0 (-0.6 to 4.6). 2008-2021:
-3.4 (-7.9 to 1.1).

**H6. Woody and herbaceous species keep different calendars against the rain: supported.** Cells with rainfall seasonality
>= 0.4, rate phase: herbs peak 1.3 months after the rain peak (0.9 to 2.0), woody species are spread around the year
(resultant 0.10); circular difference 4.5 months (3.4 to 5.9; 1,367 species, 47 blocks), within family 1.9 (0.4 to 3.5; 19
families). Post hoc as a share: 63.5% of herbaceous but 43.2% of woody species-cells peak within three months of the rain
peak; difference -20 points (-24 to -17), within family -20 (-23 to -17), within genus -7 (-13 to -1); Americas -18, Asia-Australia -27, Africa -22; predicted growth form -22 (-27 to -18). Share phase (229 species): same direction, interval includes zero.

**Ground validation.** Six open series (Zenodo, no login): Wet Tropics of Queensland (10.5281/zenodo.21812672), Cerrado at
Itirapina (10.5281/zenodo.15530152), Ngogo-Kibale (10.5061/dryad.gf1vhhmk8), Bwindi (10.5061/dryad.m0cfxpp7z), Pakke
(10.5281/zenodo.18336409), Lambir Hills (10.5281/zenodo.13892251). Of 372 ground species, 14 had >= 15 flowering
photographs within two cells of the site (Lambir: none). Peak month from
photographs differs from the ground peak by 1.3 months on average (0.7 to 2.0; chance 3.0; names permuted 1.9, p = 0.02); 9
of 14 within one month. Seasonality indices: rho 0.32 (not significant).

## Surprise and novelty
Searched: web (nine queries) and Crossref (about 70). Closest prior work: Wright & Calderon 2018 (19 species, one site); Ordonez 2025 (86
species, herbarium); Graves 2026 (19-33 herbarium species, the only tropical "days per degree", 4.5 to 6.9); Calle 2009 (two
genera, sun clock); Ouedraogo 2020 (8 species). No analysis of cues across more than about a hundred tropical species was
found, so everything here is new in scale. In content: H6 quantifies a rule known since the 1960s; H2 confirms the textbook;
H5 is expected by most ecologists but had not been shown with one estimator across the tropical margin, and it contradicts
the large sensitivities of Graves 2026; H3 (more flowering after wet months in wet forest) runs against the drought and
light hypotheses but is fragile.

## For the main text
1. "The advance with warmth holds in every well-sampled latitude band from 22 to 66 degrees in both hemispheres (2.8 to
   6.9 days per degree) and is absent within the tropics (0.5 days, from 2.5 days earlier to 1.5 days later; 1,025 species); the
   difference from the 23-30 degree belts is 3.0 days (0.7 to 5.2)." Moderate to weak (tropical sample: Mexico, Hawaii,
   Ecuador; Asia-Australia disagrees); new at this scale.
2. "In seasonally dry tropical cells, 64% of herbaceous but 43% of woody species peak in flower within three months of the
   rain peak (difference 20 points, 17 to 24; 1,367 species; the same within families and on three continents)." Moderate
   to strong; extends known natural history.
For the Supplement: the share-based estimator reproduces the central number without any observer control (-3.12, -3.45
to -2.80; 9,501 species) and gives a larger southern response (difference -1.9, -3.3 to -0.5), which bears on the claim
"the same in both hemispheres"; not my theme, flagged for the orchestrator.

## What remains confounded
- Who is photographed: observers choose plants in flower, so shares saturate; the rate measure carries detection
  seasonality (non-flowering photographs are seasonal too, with phases within 1.5 months of flowering ones).
- Geography: Africa has 35 share units; the year-to-year sample is 94% American, 21% Hawaiian (largely introduced flora);
  "tropics" in H5 is mostly central Mexico at 16-22 N.
- Cultivated and irrigated plants are not separated (H1).
- CRU at 2 degrees blurs coasts and mountains; the first-harmonic rain phase is poor in bimodal climates (H3, H4).
- H5 power: temperature anomalies have half the spread in the tropics (SD 0.49 C against 0.9 C); an advance of up to 2.5
  days per degree is not excluded.
- The flower detector was not re-validated on tropical taxa.

## Files
In `/mnt/data1/leechuck/paper-f/tropics/`: `literature.md`, `hypotheses.md` (post hoc addendum), scripts `01`-`13`, tables in
`results/`, figure `figs/fig_tropics.pdf` and `.png` (a: H5 by latitude; b: H6).
