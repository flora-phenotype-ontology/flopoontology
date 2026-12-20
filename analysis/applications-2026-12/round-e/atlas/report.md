# FLOPO Trait Atlas: error anatomy, flora ranges against measurements, and what the ontology form buys

Agent `atlas`, round E, 19 Dec 2026. Atlas release 20261217-1607 (6,170,783 records; 6,118,701 not blocked).
Scripts, tables, logs: this folder (`README.txt`). No extraction rerun, no language model.

## Question and what is known

Three questions of a user of flora-derived traits: when the atlas and a curated database disagree, who is wrong; what
a flora range means for a plant in the field; how far floras agree with each other.

- Known: flora leaf sizes agree with field means in 39 common species of the Flora of China (Yang et al. 2024,
  doi:10.30848/PJB2024-2(5); seen on Crossref and the journal page). Leaf area can be estimated from length and width
  (Schrader et al. 2021, doi:10.1093/aob/mcab078). Herbarium leaf sizes overlap TRY values in seven species
  (Kommineni et al. 2021, doi:10.3897/BDJ.9.e69806).
- Search for earlier tests of flora ranges against individual measurements: two web searches and one Crossref query.
  Nothing above 39 species; "first test on thousands of species" is plausible but rests on a short search.
- The GIFT, TRY and AusTraits references of the paper were not re-checked.

## Data and joins

| Step | Number |
|---|---|
| Records joined to the model-agreement mark (record identifier recomputed from the corpora, 40 floras) | 100% for 38 floras; none for Collenette, a third for NCVC (own pipelines) |
| Statements of the eight compared categorical traits (species rank, not negated, not blocked) | 211,265 |
| Size statements (seven traits) | 501,319 |
| Statement x database comparisons (GIFT 3, TRY 7 without 35 flora-derived datasets, AusTraits 7.0.0) | 295,877 (120,211 statements, 56,115 species) |
| TRY "Single" measurements joined to a flora range with both bounds | 165,063 (six traits) |
| Atlas species matched to accepted WCVP species | 120,919 of 358,113 |

Species are matched on the lower-case binomial, as in the paper. Independent floras: World Flora Online, POWO-Kew, the
additional eFloras, Plazi and PhytoKeys left out; the two exports of the Flora of Tropical East Africa counted as one;
13 pairs of floras dropped because more than 20% of their shared ranges are identical to the digit.

## Methods

- **Disagreements (task 1).** Unit: one statement against one database. It agrees when one of its values is a database
  value. Each disagreeing statement gets one class by the first rule that applies (`08_disagree.py`, function `explain`):
  the same flora also states the database value; another flora states it; the statement is qualified; a boundary of a
  definition (tree against shrub with an atlas height of 2-10 m; herb against shrub where the atlas also says subshrub or
  woody base, or height at most 1 m; climber where the atlas also gives a self-supporting habit; biennial; fruit types of
  one group; semi-evergreen wording); otherwise unexplained. Mark effect: logistic regression of disagreement on the mark,
  with trait-by-database, flora and "several values" as covariates, standard errors clustered by species (statsmodels).
- **Ranges (task 2).** Flora range of a species = smallest lower to largest upper bound over all floras, typical values
  only; statements tied to a stage or part state left out. Variants: with bracketed extremes; species with one statement
  only. Measurements: TRY records of kind "Single", error risk at most 4, no duplicates. Intervals: bootstrap over species,
  1,000 samples.
- **Floras against floras (task 3).** Per species and trait, each pair of floras: value sets share a value; ranges
  overlap; ratio of maxima. Chance by shuffling species within a pair of floras.
- **Ontology (task 4).** Class hierarchy as the public SPARQL endpoint serves it (38,346 subclass edges); a string match
  looks for the query word in the label of the stated quality.
- **Coverage, pending statements (tasks 5, 6).** WCVP June 2026 through IPNI identifiers; pending statements from the corpora.

## Results

### 1. Where the atlas disagrees with the databases

| | GIFT | TRY | AusTraits |
|---|---|---|---|
| Statements compared | 168,624 | 104,245 | 23,008 |
| Disagree | 9.3% | 4.8% | 6.8% |
| ...same flora also states the database value | 36% | 37% | 49% |
| ...another flora states it | 10% | 13% | 23% |
| ...boundary of a definition | 34% | 25% | 9% |
| ...qualified statement or word on another part | 1% | 1% | 4% |
| ...unexplained | 18% | 24% | 15% |

Over the three databases, 19% of 22,269 disagreements are unexplained: 1.4% of all comparisons, the upper bound for
extraction errors plus database errors.

- **Tree against shrub is a height boundary.** Of 1,644 such conflicts with an atlas height, 1,386 (84%) lie at 2-10 m.
  Atlas "trees" that a database calls shrubs have a median height of 7 m; agreeing trees 20 m.
- **The model-agreement mark holds against external data.**

| Outcome | Both models | One model | Estimate (95% interval) |
|---|---|---|---|
| Disagreement, all comparisons | 6.7% of 248,117 | 11.8% of 42,161 | odds ratio 1.85 (1.76-1.95) |
| Same, adjusted for trait, database, flora | | | odds ratio 2.12 (2.01-2.25); 55,621 species |
| Unexplained contradiction, adjusted | 1.8% | 1.9% | odds ratio 1.19 (1.05-1.35) |
| Size beyond a factor of 2 of GIFT maximum | 16.6% of 33,838 | 16.3% of 2,917 | no difference |
| Size beyond a factor of 10 (GIFT; TRY) | 2.3%; 1.7% | 3.6%; 5.7% | higher for one model |

- **Other strata** (`tables/dis_by_*.tsv`). "Review" 15.2%, "accepted" 6.9%. English 7.1%, translated from Chinese
  4.5%, French 10.9%, Spanish 12.7%. Floras 3.0% (Malesiana) to 11% (Afrique Centrale, Gabon). Families (148): median
  6.6%, Pinaceae 1.5% to Gesneriaceae 20%. Several values 4.1%, one value 8.0%. "Sometimes" 36%, "rarely" 27%.
  Patterns: alternatives 4.0%, part and quality 8.0%, continuum 9.9%.
- **Error pockets found.** Statements that come from the repair step and not from the first transcription: 58% beyond a
  factor of 2 of the GIFT size (310 statements; 17% elsewhere). 47 height statements above 120 m are elevations. In GIFT
  seed length, 11.5% of statements differ by a factor of 10 (0% against TRY, 0.2% against AusTraits): the slip is in GIFT
  or its units, and explains the low correlation in the paper's table.

### 2. Single field measurements against the flora range (TRY)

| Trait | Species | Measurements | Inside (95% interval) | Below | Above | Inside, one statement only |
|---|---|---|---|---|---|---|
| Plant height | 6,066 | 112,492 | 59% (57-62) | 31% | 10% | 44% |
| Leaf length | 1,348 | 25,665 | 70% (67-74) | 17% | 13% | 55% |
| Leaf width | 1,257 | 19,472 | 67% (64-70) | 15% | 18% | 49% |
| Seed length | 131 | 2,775 | 46% (27-70) | 33% | 21% | 36% |
| Fruit length | 260 | 3,973 | 40% (32-49) | 39% | 21% | 36% |
| Fruit width | 88 | 686 | 41% (29-52) | 42% | 17% | 41% |

- Bracketed extremes add two points; replicated measurements only (five or more per species and dataset) change nothing.
- 83% of leaf lengths lie within 25% of the bounds. The species mean lies inside for 72% (leaf length), 66% (height).
- The width of a flora range says little about measured variation: Spearman 0.10-0.21 between the flora range factor
  and the measured 5th-95th percentile factor (448 species for leaf length, 1,327 for height). The flora range of leaf
  length is wider than the measured spread in 65% of species (median factor 3.4 against 2.4).
- Petal length: no measurements in either database. AusTraits raw field data: 29 species, not used.

### 3. Floras against floras

| Trait | Species pairs | Agree (95% interval) | Note |
|---|---|---|---|
| Leaf length, ranges overlap | 10,800 | 95% (95-96) | maxima within a factor of 2: 91% |
| Leaf width | 8,280 | 91% (91-92) | 90% |
| Plant height | 12,123 | 88% (87-88) | 83%; same region 90%, different regions 83% |
| Petal length | 2,833 | 84% (83-86) | 96% |
| Fruit length | 4,231 | 83% (82-84) | 92% |
| Seed length | 1,971 | 78% (76-80) | 95% |
| Habit, a shared value | 13,802 | 93% (92-93) | kappa 0.86 |
| Life span | 5,147 | 95% (95-96) | kappa 0.88 |
| Leaf arrangement | 805 | 93% (91-95) | kappa 0.82 |
| Substrate | 163 | 87% (81-91) | kappa 0.63 |

- Every part and kind of quality: a shared value for habit in 85% of pairs, position 64%, shape 55%, colour 53%,
  surface 52%; lowest leaf colour 36%, style shape 39% (`tables/cross_generic.tsv`).
- Pairs where both statements were found by both models still disagree: 5.6% of categorical pairs (94.4%, 93.9-94.9;
  10,241 pairs) and 9.1% of size maxima beyond a factor of 2 (25,437 pairs). This is the floor that floras set.

### 4. What the ontology form answers

| Query | Taxa through the hierarchy | String match | String recall |
|---|---|---|---|
| Leaf with any kind of hair | 53,250 | "hairy" 9,627; "pubescent" 27,205 | 18%; 51% |
| Abaxial leaf surface with hairs | 5,372 | 516 | 10% |
| Leaf margin with any teeth | 21,831 | "serrat" 9,216 | 42% |
| Leaf lobed | 6,735 | 4,513 | 67% |
| Flower part yellow | 26,769 | 28,768, of which 1,999 other classes (yellowish green) | 100%, precision 93% |
| Leaf pinnate | 6,174 | 7,793, of which 1,619 "pinnately veined" or "lobed" | 100%, precision 79% |

- Parts stated absent: 11,438 records, 9,186 taxa. A rule finds 1,824 taxa where the same flora states a part absent and
  describes it (979 with a measurement or count). HermiT's 109 (paper) is the strict subset; I did not rerun it.
- Ranges: 76,965 taxa have a leaf length range; 4,606 lie wholly within 2-5 cm, while a matrix of maxima returns 20,149.
- Qualifiers: 46,484 statements "rarely" or "sometimes"; 112,975 tied to a part state. Of 2,978 taxa with hairy young
  leaves, 1,639 also have "leaves glabrous": consistent only because the state is kept.
- Gap: "villous" and "glabrescent" are not below "hairy"; the hairy-leaf query misses 3,433 taxa.

### 5. Coverage and bias

- 33.8% of accepted species. By continent: Northern America 55%, temperate Asia 51%, Africa 48%, Southern America 38%,
  tropical Asia 26%, Europe 17%, Pacific 14%, Australasia 7%.
- Single-country endemics 21%, species of more than ten countries 84%. Epiphytes 25%, trees 39%, annuals 46%.
  Orchidaceae 17%, Dipterocarpaceae 5%, Bromeliaceae 65%.
- Parts: leaf in 94% of taxa, flower 83%, fruit 60%, seed 27%, root 13%. Sizes are 29% of statements, shapes 26%.
- 55% of taxa have leaf, flower and fruit. Brazil and Southern Africa 4.3 of 7 core parts, East Tropical Africa 5.9.
  Median 32 annotations per description; Spanish 15, English 33, French 46.

### 6. Pending statements

- Corpora hold 1,442,952 (the release 1.2 million; copies are left out there). No quality term 25%, missing part 22%,
  stage 20%, alternatives or continuum 17%.
- The 50 most frequent missing terms recover 16% of all pending statements (36% of the term gaps); 1,000 terms 30%.
- Parts close fast: 18 words cover half (scale, rachis, segment, wing, cell). Qualities do not: 429 words for half,
  8,227 for 80%; 62,702 distinct words, 26% of statements with compounds (ovate-lanceolate, 5-merous).

## For the main text

1. Four of five disagreements with curated databases are not extraction errors: a flora also states the database value
   (49%) or the values differ at a boundary of a definition (30%); unexplained contradictions are 1.4% of 295,877
   comparisons. Strong; new.
2. A statement found by one model disagrees with the databases twice as often as one found by both (odds ratio 2.12,
   2.01-2.25; 55,621 species). Strong; extends the 200-description trial. It does not hold for sizes within a factor of 2.
3. A flora range holds 70% of single field measurements of leaf length (67-74; 1,348 species) and 59% of plant height
   (57-62; 6,066 species), and its width does not track measured variation (Spearman 0.10-0.21). Moderate; new at this scale.

## For the Supplement

Six notes with their tables in `tables/`: error anatomy (`dis_*`; panel `fig/disagreement_panels`), flora ranges and
measurements (`ranges_*`; panel `fig/ranges_panel`), agreement between floras (`cross_*`), queries (`onto_*`), coverage
(`cov_*`, `desc_by_*`), pending statements (`pending_*`).

## Not robust or negative

- The mark does not separate good from bad size statements within a factor of 2, and barely separates unexplained
  contradictions (odds ratio 1.19).
- Seed and fruit ranges: wide intervals.
- Regional variation is visible only for height (same region 90%, different regions 83% overlap); not for fruit or seed.
- The top 50 missing terms recover little (16%); the list also holds transcription slips ("apex", "type"; units as parts in 11%).
- The first regression (trait-by-database interaction) was singular; the reported one uses one combined factor.

## What remains confounded

- TRY "Single" heights include young plants (31% below the range); TRY leaf length may include the petiole or measure
  leaflets. TRY datasets beyond the 35 removed may still copy floras. GIFT is not independent of the floras.
- Binomial matching ignores synonyms.
- "Same flora also states the database value" counts a disagreement as explained, yet one of the two statements may be
  an extraction error.
- The mark depends on the matcher: fruit sizes are mostly "one model" because the two models word them differently.
- Same-region floras may share authors and sources.
- A string match on the source sentence would do better than one on the quality label.
