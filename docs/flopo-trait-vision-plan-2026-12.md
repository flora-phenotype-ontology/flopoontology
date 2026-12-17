# Trait recognition from photographs: improvement plan (7 December 2026)

Source of the proposals: `paper/trait-vision/reviews/2026-12-07-agy-model-improvements.md` (agy, Gemini 4 Neon). State of the
model: `docs/flopo-trait-vision-results.md`. Budget: up to 2,000 GPU-hours on ORIX (4 GPUs at a time, GPU use at least 75%).

Fixed rules: no hand labels; the species of a photograph is unknown at test time (no species classifier or lookup); no chat
model in the architecture; BioCLIP 2 stays frozen; nothing from the "already failed" list is repeated.

## Phase 0. Benchmark first (CPU only, before any training)

One frozen benchmark, `traitbench-v1`, built by one script (`flopo2/traitvision/bench.py`) that takes a folder of predictions
and writes one JSON and one table. Every later run is scored by it and by nothing else.

Splits

| split | use | content |
|---|---|---|
| development | every choice and tuning | the five genus folds used so far (comparable with all earlier numbers) |
| family held out | reported, not tuned on | five folds over families |
| locked | scored once, at the end | data no earlier run was selected on: TRY 7 measurements, the rare-species photographs (species with at most 200 observations, outside the 33,000 pilot species), species first observed after the BioCLIP 2 training cut-off |

Reference sets

| set | traits | repair needed first |
|---|---|---|
| A. two independent floras agree | 26 categorical | leave out WFO and POWO when counting agreement (`agreed-indep.tsv`); add a set-valued test for species with several values |
| B. AusTraits v7 | growth form, life history, compoundness, phyllotaxis, spines (both classes), sizes | none |
| C. TRY 7 (request 54720), measured datasets only | 6 sizes, 5 categorical | fix `compare.binomial` (genera ending in x) and the max-only rows; replace the 10% rule by a named list of datasets left out (our sources, flora compilations) |
| D. iNaturalist observers | 7 traits | pair each score with the flora look-up ceiling |
| E. GIFT, sources not ours | habit, life span, substrate, height | Unicode space in the PLANTS reference; WCSP/POWO-derived references out; palms and island colour tables reported apart; spines with both classes |
| F. West Africa (Bonnet), Caribbean, palms | matrices | none |
| G. presence/absence | spines, petals, stipules, petiole, bracts, pappus, leaves | new: explicit flora absences against explicit presences, same family where possible |
| H. identification | all traits | equal sampling of species; by number of observations (1-5 … >10,000); with and without place |
| I. shortcut controls | annual, epiphytic, berry, opposite | within-species slopes on climate and land cover (`within.py`) |

Measures: balanced accuracy and hit-in-set; Spearman and log error for sizes and counts; first / first ten and mean reciprocal
rank; calibration (expected calibration error, Brier score); precision and negative predictive value against coverage;
bootstrap intervals over species. Three seeds per arm.

Step 0 ends with the current model (`baseline-v6`) scored on the benchmark. That table is the reference line.
Also checked in this phase: the two bug reports of agy not yet verified (prior divided twice in `identify`; WFO share of the agreed set).

## Phase 1. Training and scoring repairs on the stored embeddings (about 50 GPU-hours with seeds and ablations)

Each step is one arm against the step before; it stays if it wins on the development split beyond the seed spread.

1. No class weights; temperature per trait; rare-class shift after training (Menon et al. 2021); weight of multi-valued
   species repaired; prior divided once in identification.
2. Photographs weighted by organ visibility (attention over the species bag; inputs: PhenoVision, Pl@ntNet organ, detector
   boxes, all stored); full bags instead of 64 photographs; sizes with a predicted uncertainty; petal, sepal, style and carpel
   numbers as ordered classes.
3. Identification: trait weights depend on which organs the observation shows; sizes scored jointly; fine classes tied to
   their parent class; neighbouring countries count partly.
4. Organ close-ups and whole photograph combined for all organ traits (stored crop embeddings).
5. Labels: rebuilt from the release of 2 December (`labels-v6`), two-model agreement as a weight, the qualifier and
   wrong-part fixes of the Opus audit, the texts cut at 3,200 characters read again, explicit absences as traits.

## Phase 2. Absences (about 30 GPU-hours)

Heads for the seven organs of set G; visibility score per photograph; observations combined into a species probability with
three outcomes (present, absent, unresolved when the organ was not seen in at least three observations); prevalence corrected
on unlabelled species; stipules reported as "absent at maturity" unless young shoots are seen. Checked on AusTraits, Bonnet and
the observers' spine and compoundness fields. Output: a table of species, probability, number of useful observations.

## Phase 3. New features from the images (about 400 GPU-hours)

6. Background: whole photograph and close-up must agree; fixed traits must not change with climate or land cover within a
   species. Measured by set I.
7. BioCLIP 2 patch features (4 × 4 grid, last four layers) for the 1.56 million photographs, trait-specific attention heads.
8. DINOv3 patch features as the model that never saw a species name: a control, and a second input.
9. My addition: each photograph also as four half-size tiles at full resolution (small organs are lost at 224 pixels).
   Detector-free, five embeddings per photograph.

## Phase 4. Scale (about 600 GPU-hours, only if Phases 1-3 hold)

The learning curve still rises with the number of species. Train the final heads on all flora-described species with
photographs: bring the stored embeddings of the 117 million photographs from IBEX to ORIX (about 180 GB), add the patch or
tile features of step 7-9 for the 8.1 million rare-species photographs if the images are still on IBEX. Then: final scoring
on the locked split, predictions and absences for all photographed species, the trait table for the biological questions.

## Budget

| phase | GPU-hours |
|---|---|
| 1. repairs, 3 seeds, ablations | 50 |
| 2. absences | 30 |
| 3. new image features | 400 |
| 4. scale and final runs | 600 |
| reserve (reruns, failed jobs, one idea that comes up) | 920 |

## Rules for running

- Jobs through `~/tmp/flopo-trait-vision/qsub.sh`; the account's limit of 16 submitted jobs is shared with other sessions,
  whose jobs are never touched. GPU use is checked in the first minutes of each job.
- Every run writes its predictions; the benchmark script scores them. Results go to
  `docs/flopo-trait-vision-training-tests.md` as sections 32 onwards, failures included.
- A step that does not win is dropped and recorded; the plan does not depend on any single step.

## Status, 8 December 2026

Done: Phase 0 (benchmark), Phase 1 (steps 1, 2, 5 kept; heteroscedastic sizes and ordinal counts dropped), Phase 2 (spines usable;
other organs lack explicit absences), Phase 3 (all new image features dropped; background penalty dropped), Phase 4 (65,227
species), locked subsets (post-cutoff, rare). Final model and numbers: `docs/flopo-trait-vision-training-tests.md` section 32.
GPU use about 145 hours. Second round (sections 33 and 34): identification with place for the final model done (33.8% first of
1,553 candidates; 7.0% of all 75,786 described species); DINOv3 stays 3-4 points behind BioCLIP 2 on traits at every size and
resolution (ViT-L, ViT-H+, ViT-7B; 256 and 448 pixels); a LoRA adapter on ViT-L gives no clear gain on unseen genera.
Open: a background method other than the variance
penalty; more explicit absences (petals, stipules, leaves); trait table of the final model for the biological questions.
