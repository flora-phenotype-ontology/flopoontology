# The space of plant forms: report of agent `morphospace` (20 Dec 2026)

Hypotheses predate the analysis (`hypotheses.md`); literature in `literature.md`. Only flora values and
one curated layer (AusTraits) were used; no image predictions.

## Data and methods in brief

110,409 species have a categorical flora value (109,785 match an accepted WCVP species; 636 families, 8,893 genera;
699,460 values). Main set: 22 traits (15 vegetative, 7 flower and fruit). Four traits where floras state the marked state
(compound leaves, spines, substrate, leaf position) are in a sensitivity run only. A species has a median of 6 traits,
so no analysis uses "all traits of all species": pairs of traits use the species that have both (median 7,992, up to
37,401 per pair); combinations use complete cases on fixed sets of the 4, 6 and 8 best-covered traits (14,341, 5,905 and
2,399 species). Where a flora allows several states, the main coding takes the globally most frequent one; a second coding
draws one at random; a third keeps single-state values only. All three are reported because they bracket an artefact (H4).
Lineage: permutation within family and within genus; intervals by bootstrap of genera or families. Sources were analysed
apart (Flora of China; World Flora Online texts; African and North American floras). Reliability of a flora value (two
floras, same species): kappa 0.54-0.95, median 0.72. Scripts `01`-`09`; tables in `out/`.

## Verdicts

**H1. More than two axes, one of them reproductive: rejected.** Two axes are stable (congruence between halves of the
families 0.91 and 0.88; third axis 0.67, below the 0.8 set in advance). Axis 1 is herb against woody plant or climber and
dry brown fruit against globose berry; it correlates with height (r = -0.61; R2 on height, leaf area and seed length 0.44;
7,559 species). Axis 2 is leathery evergreen against thin, hairy, cordate, deciduous leaves (R2 on sizes 0.08), a
leaf-texture axis with no flower or fruit loading (5%). So the two axes of the six-trait spectrum reappear. They hold 8.4%
of the variation between traits (9.8% after correction for reliability; 12.5% if every correlation is doubled), against
75% for the first two axes of five size traits from the same floras. No flower or fruit axis exists: flower and fruit
states predict height with R2 0.11, leaf area 0.03, seed length 0.04 in held-out families, and are no more tied to each
other. Same picture in each source (first two axes 8-12%). A count of axes above a permutation null (33) is not usable: quartile-coded size traits get the same relative
dimension from the same pipeline (0.72 against 0.73). Species: 109,186; 35,910 with 8 or more traits for scores.

**H2. Vegetative and reproductive form are separate modules: rejected as stated; the finding is that all categorical
traits combine almost freely.** Median association (bias-corrected Cramer's V) of 228 trait pairs: 0.096 across species,
0.038 within families, 0.013 within genera; corrected for reliability 0.13, 0.05, 0.02. Pairs across the two organ systems
are not much weaker than pairs within one (ratio of medians within families 0.78, 0.59 to 0.93; the prediction was at
most one third). Size traits from the same floras, cut into quartiles: 0.24, 0.11, 0.04 (10 pairs). Replication on
AusTraits (curated, 26,682 Australian species, 114 pairs, 3,803 species shared with the floras): 0.14, 0.05, 0.005.
Forbidden forms: of 3,859 state pairs with at least 20 species expected within families, 45 (1.2%) have fewer than half
(FDR 5%), 7 of 2,053 between organ systems; 33 of the 37 testable in both halves replicate (Flora of China species against
all others), and they are trivial (climber with erect posture, linear leaf with petiole, annual shrub). 89% of state pairs
lie within 0.8-1.25 of expectation. Occupied combinations: 418 of 640 possible (4 traits), 1,324 of 11,520 (6), 1,553 of
483,840 (8), which is 0.95 (0.93-0.98), 0.95 (0.93-0.97) and 0.87 (0.86-0.88) of what free combination of the same trait
frequencies gives; 0.97, 0.98, 0.91 of the within-family expectation; 1.01, 1.01, 0.96 within genus. This depends on the
traits: sets with habit, fruit type and leaf texture give 0.70 across species (0.89 within family), AusTraits sets
0.61-0.89 (0.80-0.95 within family, 0.96-0.99 within genus). Effective number of forms (entropy): categorical 0.62-0.93
of free combination across species, 0.83-0.97 within family; sizes in quartiles 0.45-0.73 and 0.65-0.82. So the shortfall
that exists is lineage; within genera, form is free combination to within 1-5%.

**H3. Unrelated families shift the same way in the same climate, but little: supported.** Family x zone units with at
least 20 species per trait (391 units, 119 families). After centring on the family, shifts of different families in the
same zone correlate at r = 0.055 (0.039-0.070), in different zones at -0.013; index 0.068 (0.052-0.091), permutation of
zones within family p = 0.001. Replicated within Flora of China alone (0.064, 0.041-0.112), World Flora Online alone
(0.125), single-source species (0.071), both halves of the families (0.062, 0.107), and between the Old and New World
(0.050, 0.030-0.076). Stronger for woody than herbaceous species (0.115 against 0.041) and for vegetative than
reproductive traits (0.108 against 0.037). In units a reader can grasp: within a family, wet tropical species are 35
points less often herbs than temperate ones, 20 points more often climbing, 17 points more often entire-margined; against
subtropical species 16 points more often acuminate (drip tips); desert species 30 points more often shrubs. All textbook.
Variance of a trait state explained (median over 94 states, 5,001-57,391 species each): family 16%, genus 45%, climate
zone 1.1%, climate zone once the family is known 0.4%, once the genus is known 0.05%. Lineage outweighs climate zone about
40 to 1.

**H4. The space is saturated: supported, with a bound.** Species described after 1950 carry new trait combinations at
0.93 (0.84-1.04) to 1.15 (1.00-1.36) times the rate expected when years are permuted within family and source (6 traits,
5,884 species, 747 after 1950); the lower figure is the random-state coding, the higher the most-frequent-state coding;
single-state values give 0.93 (0.76-1.19). The apparent excess under the main coding (and its mirror, early-described
species looking "common") is an artefact: old, widespread species are described by more floras, get more allowed states,
and the coding then gives them the common one. The same holds for single-area against widespread species (distance to the
10 nearest forms: +0.09 traits under one coding; -0.02, -0.05 to 0.01, under the other; 0.02, -0.01 to 0.05, with single-state
values). No evidence that new or narrow-ranged species lie at the edge.

**H5. Tropical richness is packed into the same space: supported.** At equal numbers of species, wet tropical species
occupy 1.11 (1.01-1.21), 0.96 (0.88-1.05) and 1.00 (0.94-1.05) times as many forms as temperate species (4, 6, 8 traits;
4,139 against 2,707 species down to 628 against 482); within Flora of China 0.97, 0.90; other sources 1.16, 1.01; one
species per genus 1.06, 1.00, 1.00; random-state coding 1.09, 0.97, 1.00. On all 22 traits and all species with a zone
(31,508 wet tropical, 22,487 temperate), mean distance between two species is 1.05 (1.02-1.08) times the temperate value
(1.02 with random coding; Flora of China alone 1.01, 0.99-1.04). Size traits (height, leaf area, fruit length; 95% hull):
1.22 (1.02-1.45) all sources, 1.01 (0.78-1.27) within Flora of China. All six zones give the same number of forms at
equal n except the subalpine zone (0.85-0.9). WCVP has 134,534 wet tropical and 70,018 temperate species: 1.9 times the
species in a space 0.96-1.11 times as large. Exception, post hoc: herbaceous species (tropical herbs 1.41, 1.19-1.66,
times the forms of temperate herbs; 477 against 1,310 species).
Post hoc: inside lineages the tropics are slightly more varied. Two wet tropical species of one genus differ in 1.13
(1.07-1.18) times as many traits as two temperate congeners (Flora of China alone 1.15, 1.07-1.25; random coding 1.08;
other sources with random coding 1.04, 1.00-1.07); same family, other genus 1.11 (1.06-1.15). The whole space is no
larger, so tropical lineages overlap more (`out/pack_within_lineage.tsv`).

## Surprise and novelty

Searched: Crossref and web for global categorical morphospaces, forbidden trait combinations, convergence across families,
form of newly described species, packing against expansion in plants (queries in `literature.md`). Closest prior work:
Diaz et al. 2016 (six continuous traits, strong constraint); E-Vojtko et al. 2022 (floral traits a separate dimension,
central European forbs); Stebbins 1951 and Lopez-Martinez et al. 2024 (floral character combinations, about 1,300
species, restricted occupancy); Lamanna et al. 2014 (trees, three traits: tropical space not larger); Chartier et al. 2021
(Ericales flowers: no tropical excess); Ringelberg et al. 2020 (convergence in one biome).

- New in kind: the contrast between size traits and categorical form at this scale. Organ shapes, surfaces, colours and
  fruit and inflorescence types combine almost independently, even across species (V about 0.1), and there are no
  forbidden pairings beyond the trivial. The spectrum's two axes exist in categorical form but carry under a tenth of it.
  A specialist would expect weak links between, say, leaf apex and fruit colour; that the whole of categorical morphology
  behaves so, including flower against fruit and leaf against stem, with a curated replicate, is not in the literature I
  found. It is a negative for "a new axis" and "forbidden forms".
- Extends: packing (Lamanna) from trees and three traits to whole-plant categorical form and all growth forms.
- New as a number: lineage against climate zone 40 to 1; cross-family convergence r = 0.055.
- Confirms: the climate shifts.
Nothing here is the several-fold packing or the missed axis named in the brief as the surprising class.

## For the main text

1. Categorical form combines almost freely: across 228 pairs of 22 traits the median association is 0.10 (0.04 within
   families) against 0.24 (0.11) for size traits from the same floras, the first two axes hold 8% of the variation
   against 75%, and 1.2% of state pairs are rarer than half their expectation, all of them trivial; a curated Australian
   layer gives 0.14 and 0.05. Moderate; new (as a measured contrast), with the noise caveat below.
2. At equal numbers of species the wet tropics hold 0.96 to 1.11 times as many forms as the temperate zone (1.01 for the
   distance between two species within one flora), although they hold 1.9 times the species; and climate zone explains
   0.4% of a trait state once the family is known, the family 16%. Moderate; extends.

## What remains confounded

- Noise. Flora values agree between floras at kappa 0.72; associations are attenuated by about that factor. Corrected
  values are given; a bound that doubles every correlation still leaves 12.5% on two axes. AusTraits agrees, but part of
  AusTraits is itself taken from flora texts.
- Trait choice. Complete-case sets are the best-covered traits, which are labile ones; with habit, fruit type and leaf
  texture the across-species occupancy falls to 0.70. The within-family and within-genus figures are stable (0.83-0.99).
- Coarse states. Eight leaf shapes or four fruit shapes cannot show constraints inside a state; continuous shape may be
  constrained where its classes are not.
- Coverage. 2,399 to 14,341 species per combination analysis, 35,910 for axis scores: not 200,000. Missing values are
  handled by complete cases, pairwise statistics and single-source runs, not modelled; a state a flora omits because it
  is the unmarked one is absent from every analysis.
- Climate zone is the WCVP label of the species, one per species, not occurrence climate; zone and flora source are
  confounded across sources (hence the single-source runs; World Flora Online texts are themselves a mix of floras).
- Family and genus effects only; no phylogeny.
- H4 depends on the state coding; the bound, not a point estimate, is the result.

## Figure

`fig_morphospace.pdf` / `.png` (183 mm; `09_figure.py`): a, association between trait pairs for form (floras, AusTraits)
and sizes, across species and within families; b, effective number of forms against free combination under three nulls;
c, forms at equal numbers of species by climate zone over species richness; d, variance of trait states explained by
genus, family, zone, and zone given family.
