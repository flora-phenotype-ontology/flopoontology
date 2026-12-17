# Traits from scanned herbarium sheets: plan (9 December 2026)

A second trait model, for scanned herbarium sheets, trained like the photograph model: flora statements of the species (FLOPO)
as weak labels, frozen image encoder with small heads, genera held out, no hand labelling. Literature: 101 papers, 68 PDFs, in
`local-corpora/trait-vision-lit/8-herbarium/` (`summaries.md`; found by a Sonnet agent, key entries read by me).

## 1. What the literature says

1. **Nobody has done this at scale.** Trait classifiers on sheets exist for 3-5 binary traits on about 4,000 hand-labelled
   MNHN scans (Ariouat 2025, Sklab 2025, Sedrat 2026: thorns 95%, acuminate tip 70-78%, acute base 70-79%), and our own Younis
   et al. 2018: 19 leaf-trait states for 170 species from flora-derived labels, 89.6% of states right, species split at random
   (the test species were seen in training). No study holds out genera, none covers more than leaves, and no released
   encoder was trained for sheets. Zhu 2017 notes that accuracy "decreases drastically" on unseen taxa.
2. **Encoders.** BioCLIP 2 was trained on 51.8 million GBIF museum-specimen images, plants included, and is tested on
   Herbarium 2019. Frozen DINOv2 with a linear head beats the earlier trained networks on PlantCLEF herbarium data (Ong 2025).
   Frozen encoders with heads are therefore a fair start, as for photographs.
3. **Resolution.** Sheets are 4000 x 6000 pixels or more; at 224 pixels small organs are gone. Every measurement and organ
   study reports that resolution matters (Lorieul 2019, LeafMachine, Vasconcelos 2025: under 3 megapixels the results
   degrade). Working practice is tiles or crops after detection.
4. **Shortcuts.** Labels, barcodes, stamps, colour charts and paper colour identify institution and taxon. One thorn classifier
   fell from 95% to 29% on new sheets (cited in Sklab 2025). The Kaggle herbarium sets blur label text for this reason.
   Removing the background helps by 0-4 points only, so the shortcut is real but masking is not a cure by itself.
5. **Weak labels on sheets.** A sheet shows part of a plant; "organ absent on the sheet" says nothing about the species
   (Brenskelle 2019, Grady 2026). The same holds for us with photographs, where organ visibility already weights each image.
6. **Images.** GBIF lists 62.3 million preserved-specimen records of vascular plants with an image: 31.8 M CC BY, 20.5 M CC0,
   10.1 M CC BY-NC. Largest: Kew 6.2 M, MNHN 5.5 M, US 3.6 M, NY 3.3 M, MO 3.0 M.
7. **Labelled sets that others made** (we label nothing): flower and fruit presence on 163,233 sheets (Lorieul 2019, CC BY),
   47,551 sheets with bud/flower/fruit (Bateux 2024), 6,000 Acer/Prunus sheets (Brenskelle 2020), leaf length/width/area for
   32,009 leaves of 7 species (Kommineni 2021), LeafMachine2 leaf measurements, rulers of 400 sheets (Milleville 2026), the
   MNHN five-trait set (on request), sheet components (Thompson 2023, Hespi; weights released).

## 2. Why sheets, and what should come out

- Floras are written from herbarium specimens. A flora statement and a sheet describe the same kind of object (dried,
  pressed, with a ruler), which is a closer match than flora and field photograph.
- Sheets show what photographs rarely do: underground organs (roots, rhizomes, bulbs, tubers), whole leaves flat with base,
  apex, margin and venation, stipules, hairs, and true sizes through the ruler.
- Herbaria hold far more species than iNaturalist photographs (147,666 species with photographs; to be counted for sheets
  in step 0). The main product is a trait table for species that were never photographed.
- Weak for sheets: colours (lost on drying), habit of large plants, three-dimensional flower form.

Claims to test: (1) flora labels train sheet models that work on unseen genera; (2) which traits are read better from sheets
and which from photographs; (3) both together are better than either; (4) sizes in millimetres from sheets, with the ruler;
(5) trait-based identification of sheets, including species with no photographs.

## 3. Data

**Step 0, counts (no download).** One GBIF download request: preserved specimens, vascular plants, with image, licence CC0 or
CC BY (52 M records). Match names to our flora species through WCVP as for iNaturalist. Report: species with flora labels and
sheets, sheets per species, per institution, and species with sheets but no photographs.

**Pilot set.** Up to 30 sheets per flora species, at most 10 per institution per species, spread over collectors and years;
expected about 1.5 million sheets for about 60,000 species. Images at about 2,000 pixels on the long side (through IIIF size
requests where the publisher offers them, otherwise the original, resized after download); about 1 MB each, 1.5 TB. Stored on
IBEX (19 TB free in the project space) in tar shards as for iNaturalist; downloads run on the login or data-mover node with a
rate limit per publisher. One sheet per collection event (duplicates of a gathering go to the same fold).

**Later.** All sheets of all species only after the pilot shows the model works.

## 4. Model

1. **Views.** One whole-sheet view (448 px) plus tiles of the 2,000-pixel image (448 px tiles, about 12 per sheet after
   dropping non-plant tiles). Encoders frozen: BioCLIP 2 (it has seen specimens), DINOv3 ViT-L as the control without names.
2. **Non-plant content.** Label, barcode, stamp, colour chart and ruler boxes from a released sheet-component detector
   (Thompson 2023 / Hespi / LeafMachine2); these regions are blanked before embedding. The ruler box gives pixels per
   millimetre (Milleville 2026: error under 2% for 95% of rulers).
3. **Heads.** The head of the final photograph model: attention pooling over views (tiles of one sheet, then sheets of a
   species), with visibility features. Visibility on sheets: flower/fruit/bud presence from a head trained on the 163,233
   Lorieul labels, organ boxes from the Younis 2020 detector (leaf, flower, fruit, seed, stem, root), and tile position.
4. **Sizes.** As now (log size from the embedding), plus the pixel scale as input. Second route for leaf length and width:
   LeafMachine2 measurements, as a baseline and as a check.
5. **Traits.** The 53 traits of the photograph model, and new ones that sheets can show: underground organ type, leaf base,
   leaf apex, venation, stipules, hairiness of leaf and stem. These need new label columns from the FLOPO annotations.
6. **Folds.** The same genus folds as the photograph model, so the two can be compared and combined without leakage.

## 5. Controls for shortcuts

- Genera held out (labels on the sheet name the species; a held-out genus name cannot be matched to a training value).
- Labels blanked against not blanked: the difference is what the model read from text.
- Institution held out: train without the sheets of one large herbarium, test on it.
- A head that predicts the institution from the embedding, before and after blanking.
- Family-only baseline and shuffled labels, as before.

## 6. Benchmark

| Level | Reference | Traits |
|---|---|---|
| species, held-out genera | flora values that two or more floras agree on | all |
| species, independent | AusTraits, GIFT, TRY, West Africa (the sets of traitbench-v1) | habit, leaf traits, sizes, fruit, life span |
| sheet | Lorieul 2019, Bateux 2024, Brenskelle 2020 | flower, fruit, bud present |
| sheet | Kommineni 2021, LeafMachine2 test data | leaf length, width, area in mm |
| sheet | MNHN five traits (to be requested) | thorns, fruit, leaf tip, leaf base, infructescence |
| species | Younis 2018 trait states, now with genera held out | 19 leaf-trait states |
| identification | sheet to species among flora candidates; with country | all |

Baselines: family only; BioCLIP 2 with text prompts; the photograph model applied to sheets and the sheet model applied to
photographs (transfer); whole sheet at 224 px (what earlier work used); LeafMachine2 for sizes. No chat model.

Comparison with photographs on the same species and folds: per trait, sheet model, photograph model, both pooled.

## 7. Steps

| Step | What | Where | Cost |
|---|---|---|---|
| 0 | GBIF counts and name matching | ws | 1 day, no GPU |
| 1 | Download pilot sheets | IBEX login/data mover | 3-5 days, 1.5 TB |
| 2 | Component detector, blanking, tiles, embeddings (2 encoders) | IBEX small GPUs or ORIX | about 100-200 GPU-hours |
| 3 | Labels for the new traits from FLOPO | ws | 1-2 days |
| 4 | Heads, folds, benchmark, shortcut controls | ORIX | about 50 GPU-hours |
| 5 | Sheet and photograph models compared and pooled | ORIX | about 20 GPU-hours |
| 6 | Decide on all sheets (tens of millions) | | by result |

Stop rule after step 4: if blanked-label scores on unseen genera are not clearly above the family baseline for leaf traits,
the approach does not work for sheets and is written up as such.

## 8. Decisions (9 December 2026)

1. 1.5 TB on IBEX for the pilot is fine.
2. Licences: CC0, CC BY and CC BY-NC.
3. Mail to the MNHN group (Sklab, Ariouat) about the five-trait set: drafted, for the user to send.
4. Open: one paper with the photograph model, or a separate one.

## 9. Step 0 results (10 December 2026)

Counts by GBIF occurrence facets (`flopo2/herbvision/gbif_counts.py`), then a registered GBIF download of all records
(key 0011697-261203113834103, DOI 10.15468/dl.wxp2vn; 62,347,180 records, 790 datasets, 28 GB), on IBEX in
`/ibex/project/c2014/hohndor/flopo-herb/gbif/`.

| | Species |
|---|---|
| vascular plant species with an imaged sheet (three licences) | 352,855 |
| flora species (FLOPO labels) matched to a GBIF species | 117,490 |
| of these with sheets | 108,779 (68,717 with 30 or more) |
| photographed species (iNaturalist) with sheets | 138,282 of 146,223 |
| flora species with sheets but no photographs | 45,844 |
| sheet species that are not photographed | 217,030 |

Pilot list (`flopo2/herbvision/dwca_manifest.py`, `gbif/pilot.tsv`): up to 30 sheets per flora species, at most 10 per
herbarium, one per gathering: **2,333,375 sheets of 107,866 species** (49,322 species with the full 30; 35,337 with
10-29; 15,349 with 3-9; 7,857 with 1-2). Licences: 1,217,500 CC BY, 798,266 CC0, 317,609 CC BY-NC. Largest sources: Kew
266,833, MNHN 165,029, MO 150,707, US 144,327, NY 136,433; 209 image hosts. The list is larger than the 1.5 million
estimated in section 3. Not fetched: 48,075 sheets offered only as TIFF, DNG, zoom tiles or web pages.

Download: `flopo2/herbvision/fetch_sheets.py` (`tools/ibex/herb_fetch.sbatch`), one queue and 2-6 connections per image
host, images reduced to 2,000 pixels on the long side, tar shards of 2,000 sheets in `flopo-herb/images/shards`,
`images/done.tsv` with the outcome per sheet.

## 10. Download and first baselines (11 December 2026)

Download. Direct from the image servers: 819,000 sheets stored; servers holding 1.32 million listed sheets refuse or do
not answer IBEX (Paris, Missouri, New York, Meise, California Academy; Kew, Naturalis and Edinburgh after a first
part). With the user's agreement these are fetched from GBIF's public image cache (at most 1,200 pixels;
`fetch_sheets.py --gbif-cache`, folder `images-gbif`), about 78-85% of requests succeed; Paris is not in the cache
(asked for in the mail draft). No released trait model for sheets exists (literature search of 9 December), so all
baselines are computed here.

Baselines on 768,000 directly downloaded sheets of 91,671 species: one view of the whole sheet, padded to a square,
BioCLIP 2 at 224 pixels (`embed_sheets.py`, 148 sheets/s on one GPU), then one linear layer per fold for 33 categorical
traits and 22 sizes and counts, genera held out with the folds of the photograph model, species value = mean over sheets
(`sheet_baseline.py`; runs `bench-v1/runs/herb-linear-s0`, `herb-family-s0`). Family guess: mean label of the training
species of the family. Balanced accuracy, sizes as Spearman; means over traits (`scores/hb-*`).

| 58,003 species with sheets and photographs | indep. floras | AusTraits | AusTraits sizes | GIFT | GIFT sizes | TRY | TRY sizes | West Africa |
|---|---|---|---|---|---|---|---|---|
| family guess | 0.488 | 0.537 | 0.580 | 0.422 | 0.533 | 0.549 | 0.545 | 0.557 |
| whole sheet, linear heads | 0.604 | 0.638 | 0.829 | 0.489 | 0.793 | 0.672 | 0.723 | 0.573 |
| photograph heads applied to sheets | 0.688 | 0.818 | 0.848 | 0.559 | 0.810 | 0.679 | 0.736 | 0.629 |
| photograph model (trait table) | 0.780 | 0.867 | 0.855 | 0.650 | 0.831 | 0.705 | 0.769 | 0.714 |

| 33,668 species with sheets, no photographs | indep. floras | AusTraits | AusTraits sizes | GIFT | GIFT sizes | TRY | TRY sizes | West Africa |
|---|---|---|---|---|---|---|---|---|
| family guess | 0.555 | 0.699 | 0.539 | 0.462 | 0.429 | 0.562 | 0.504 | 0.692 |
| whole sheet, linear heads | 0.627 | 0.829 | 0.799 | 0.554 | 0.713 | 0.567 | 0.659 | 0.696 |
| photograph heads applied to sheets | 0.611 | 0.676 | 0.793 | 0.574 | 0.714 | 0.592 | 0.678 | 0.606 |

Photograph heads applied to sheets: the exported heads of the photograph model (`final1`, `bulk_final.py`) on the
whole-sheet embeddings, a sheet treated as a photograph with average organ visibility (`herb_photohead.sbatch`, run
`herb-photohead-s0`). They never saw a sheet and still beat the linear sheet heads where photographs exist; part of the
gap is that the linear heads have no calibration and no prior adjustment.

Label detector: Hespi sheet-component model (YOLOv8, release 0.4.0, 1,280 pixels; `detect_components.py`,
`herb_detect.sbatch`, environment `env-det`), 16.5 sheets/s on one GPU. On the first 2,000 sheets: colour chart 2,128,
stamp 1,789, barcode number 1,768, institutional label 1,667, scale 1,151, handwriting 1,088, annotation label 903;
64 sheets without any component.

Not yet: text prompts, labels blanked, tiles, DINOv3, sheets from the GBIF cache. Training tests: section 11.

## 11. Literature round 2 and first training tests on ORIX (11 December 2026)

Literature (two Sonnet agents, on request): `local-corpora/trait-vision-lit/13-herbarium-trait-methods/` (34 papers, 23
PDFs; `overview.md`, `summaries.md`) and `14-herbarium-tools-training/` (39 papers, 33 tools; `tools.md`, `overview.md`).
As reported by the agents, not yet checked line by line: no published trait head for sheets on a modern frozen encoder
and no evaluation with genera held out; LeafMachine3 (November 2026) is the tool to compare sizes with; other frozen
encoders to swap in (BioCAP, Pl@ntNet DINOv2/SimDINOv2, Kew DINOv3 sheet classifiers); methods to test: attention over
tiles (ABMIL, ACMIL), set-valued and noise-robust losses, institution-held-out split and background-only head, encoder
fusion, pooled sheets and photographs; label text is a known shortcut at high resolution (Shirai 2022 found none at 299 px).

Training tests: `flopo2/herbvision/sheet_train.py` (data on the GPU, several arms per process; `tools/orix/herb_train.sbatch`,
`herb_write.sbatch`; ORIX `flopo-vision/herb-v1/`). Round 1: whole-sheet BioCLIP 2 embeddings (224 px, labels not
blanked), 768,000 sheets, 91,671 species, 33 categorical traits (127 classes), 22 sizes and counts, genera held out.
An arm takes 20-130 s on one H200. Calibration = per trait and fold, temperature and pooling by the species' set-valued
NLL and the logit adjustment by balanced accuracy, both from the held-out predictions of the other folds.

Internal score (balanced accuracy on held-out species with one flora value, mean over traits; in brackets without
calibration): linear, sheets count once 0.536; linear + calibration 0.627 (0.533); MLP + calibration 0.666 (0.554); 16
epochs 0.669; hidden 2,048 0.668; weights by sheet 0.664, square root 0.667; bag loss (8 sheets of a species) 0.662
(0.565); photographs added to training: linear 0.658, MLP 0.671, photograph weight 0.3: 0.670, 3: 0.669.

Benchmark (means over traits; `~/tmp/herb/scores.tsv`, `score_runs.sh`), 58,003 species with sheets and photographs:

| | indep. floras | AusTraits | AusTraits sizes | GIFT | GIFT sizes | TRY | TRY sizes | West Africa |
|---|---|---|---|---|---|---|---|---|
| linear (as section 10) | 0.603 | 0.638 | 0.829 | 0.489 | 0.793 | 0.672 | 0.723 | 0.573 |
| linear + calibration | 0.710 | 0.813 | 0.828 | 0.567 | 0.792 | 0.710 | 0.723 | 0.668 |
| MLP + calibration | 0.733 | 0.824 | 0.848 | 0.579 | 0.818 | 0.722 | 0.742 | 0.683 |
| MLP, bag loss + calibration | 0.727 | 0.826 | 0.848 | 0.574 | 0.823 | 0.716 | 0.748 | 0.682 |
| MLP + photographs in training + calibration | 0.727 | 0.841 | 0.853 | 0.594 | 0.825 | 0.727 | 0.743 | 0.694 |
| photograph heads applied to sheets | 0.688 | 0.818 | 0.848 | 0.559 | 0.810 | 0.679 | 0.736 | 0.629 |
| photograph model on photographs | 0.780 | 0.867 | 0.855 | 0.650 | 0.831 | 0.705 | 0.769 | 0.714 |

33,668 species with sheets only: MLP + calibration 0.641, 0.912, 0.811, 0.590, 0.767, 0.635, 0.686, 0.705; with
photographs in training 0.661, 0.701, 0.810, 0.595, 0.774, 0.641, 0.685, 0.729 (AusTraits has few such species and
jumps between arms; calibration lowers it for the linear head, 0.836 to 0.698).

Reading: calibration is worth 9-13 points on categorical traits; head and loss variants differ by under a point; sheet
heads now beat the photograph heads applied to sheets and reach TRY at the level of the photograph model. Labels are
not blanked yet, so part of the score may be text. Next: tiles with labels blanked (detector and tile jobs running on
IBEX), attention over tiles, blanked against not blanked, institution held out, DINOv3, sheets and photographs combined
per species, LeafMachine3 for sizes.

## 12. Round 2: labels blanked, tiles, and sheets combined with photographs (12 December 2026)

Detector and tiling done for 766,000 sheets (`embed_tiles.py`, `herb_tiles.sbatch`: every detected component painted
over with the paper colour; whole sheet + 12 overlapping square tiles, BioCLIP 2 at 224 px, 25 sheets/s per V100;
ORIX `herb-v1/emb-bc2-tiles`). Arms `round2a.txt`, MLP heads with calibration unless stated. Internal score (round 1,
labels visible: 0.666): whole sheet blanked 0.655; linear 0.628; whole + mean of tiles 0.669 (linear 0.638); attention
over whole + tiles 0.665 (16 epochs 0.658, 8 heads 0.661, bag loss 0.668); blanked whole + photographs in training 0.662.

Benchmark, 58,003 species with sheets and photographs (indep. floras, AusTraits, AusTraits sizes, GIFT, GIFT sizes, TRY,
TRY sizes, West Africa):

| | indep. | AusTraits | Aus sizes | GIFT | GIFT sizes | TRY | TRY sizes | W Africa |
|---|---|---|---|---|---|---|---|---|
| whole, labels visible (round 1) | 0.733 | 0.824 | 0.848 | 0.579 | 0.818 | 0.722 | 0.742 | 0.683 |
| whole, blanked | 0.724 | 0.818 | 0.847 | 0.563 | 0.806 | 0.707 | 0.734 | 0.676 |
| whole + tile mean, blanked | 0.744 | 0.834 | 0.853 | 0.578 | 0.815 | 0.736 | 0.741 | 0.700 |
| attention over tiles, bag loss, blanked | 0.741 | 0.845 | 0.849 | 0.583 | 0.812 | 0.716 | 0.740 | 0.690 |
| photograph model on photographs | 0.780 | 0.867 | 0.855 | 0.650 | 0.831 | 0.705 | 0.769 | 0.714 |
| sheets (whole + tiles) x photographs, equal weight | 0.786 | 0.873 | 0.862 | 0.636 | 0.836 | 0.718 | 0.769 | 0.734 |
| same, photographs weight 0.7 | 0.786 | 0.875 | 0.861 | 0.645 | 0.837 | 0.715 | 0.772 | 0.731 |

Reading: blanking costs about one point (text is a small shortcut at this resolution); tiles give 1-3 points; attention
is no better than the tile mean. Combining the sheet model with the photograph model per species (`combine_runs.py`,
product of the probabilities) adds 0.6 points on the independent floras and AusTraits, 1-1.3 on TRY and 2 in West
Africa, and loses 0.5-1.4 on GIFT. The main gain from sheets is therefore coverage (species without photographs), not
accuracy where photographs exist.

Institution held out (`--test-inst`, `--inst-split`; institutions in five groups by md5 of the code; a species is
predicted only from the sheets of its fold's institution group, and with `--inst-split` those institutions are also
absent from training, which removes about a fifth of the training sheets). Internal score, same test sheets, institution
seen / unseen: whole sheet labels visible 0.649 / 0.645; whole sheet blanked 0.639 / 0.632; whole + tiles blanked
0.653 / 0.644. The loss of 0.4-0.9 points includes the smaller training set, so the look of a herbarium is not what the
heads rely on.

## 13. Comparison with other methods, and the larger sheet set (12 December 2026)

**LeafMachine3** (Weaver 2026, AGPL-3.0; installed on IBEX with its own models). It finds whole leaves on a sheet, reads
the ruler and returns leaf length, width and area in cm. Run on a sample of 3,000 species with a flora leaf length, up to
5 sheets each (`lm3_sample.py`, `herb_lm3.sbatch`; shape and colour-index steps switched off). Speed: 3.5 s per sheet on
one IBEX GPU (1,922 sheets in 113 minutes). All eight parts: 11,237 sampled sheets with at least one leaf, 175,765
leaves, 86% with a scale read from the ruler. Species value = median over all leaves of its sheets (up to 5 sheets), or
the 90th percentile, since floras describe full-grown leaves. Compared with the flora value of the same species (Spearman,
log scale; our model = `b-cat-mlp-cal`, genera held out, all sheets of the species):

| Trait | Species | LeafMachine3, median | LeafMachine3, 90th percentile | Our sheet model |
|---|---|---|---|---|
| Leaf length (tip to base) | 2,586 | 0.696 | 0.721 | 0.861 |
| Leaf width (landmarks) | 2,269 | 0.818 | 0.849 | 0.912 |
| Leaf area | 2,274 | 0.786 | 0.814 | 0.901 |

Mean absolute error in log10: LeafMachine3 0.28 / 0.24 / 0.49 with the median (leaves 0.16 shorter than the flora value)
and 0.21 / 0.19 / 0.33 with the 90th percentile (no bias left); our model 0.16 / 0.15 / 0.26. The two agree with each
other at 0.79 to 0.87, and a plain mean of both stays below our model alone (0.82 / 0.89 / 0.88). Where the scale was
guessed from the image size instead of read from a ruler, LeafMachine3 loses 3 to 6 points. Limits of the comparison:
scans of 2,000 pixels, at most 5 sheets per species for LeafMachine3 against all sheets for our model, and a flora value as
the reference for both. Parallel runs need `LM3_DEPLOYMENT_ID` set per task (one pipeline per deployment). Script:
`~/tmp/herb/lm3/compare.py` (`Q=0.9` for the percentile).

**Zero-shot text prompts** (`zero_shot.py`; BioCLIP 2 text tower, three templates per class, no training, labels blanked;
898,862 sheets). Balanced accuracy on the 58,003 species with sheets and photographs:

| Method | Indep. floras | AusTraits | GIFT | TRY | West Africa |
|---|---|---|---|---|---|
| Family guess | 0.488 | 0.537 | 0.422 | 0.549 | 0.557 |
| Zero-shot, whole sheet | 0.370 | 0.508 | 0.323 | 0.390 | 0.357 |
| Zero-shot, whole + tiles | 0.356 | 0.473 | 0.321 | 0.359 | 0.343 |
| Trained, whole + tiles (766,000 sheets) | 0.744 | 0.834 | 0.578 | 0.736 | 0.700 |
| Trained, whole + tiles (898,862 sheets) | 0.738 | 0.834 | 0.575 | 0.724 | 0.699 |

Zero-shot prompts stay below the family guess on every reference set; the prompts are generic and not tuned.

**Larger sheet set.** 67 further shards (133,000 sheets) change little: internal balanced accuracy 0.669 → 0.675, benchmark
within ±1 point (sizes +0.2, TRY categorical −1.2). More sheets of the same kind are not the lever.

**With the GBIF-cache sheets** (13 December; 1,436,862 sheets, 101,941 species, of which 40,925 have no photograph;
arm `d-cat-mlp-cal`, whole + tiles, labels blanked). Internal balanced accuracy 0.683 (0.675 with 898,862 sheets, 0.669
with 766,000). Same 58,003 species as before, three sizes of the sheet set (766,000 / 898,862 / 1,436,862):

| Reference | Categorical | Sizes |
|---|---|---|
| Independent floras | 0.744 / 0.738 / 0.749 | – |
| AusTraits | 0.834 / 0.834 / 0.838 | 0.853 / 0.855 / 0.860 |
| GIFT | 0.578 / 0.575 / 0.584 | 0.815 / 0.817 / 0.827 |
| TRY | 0.736 / 0.724 / 0.731 | 0.741 / 0.743 / 0.751 |
| West Africa | 0.700 / 0.699 / 0.707 | – |

Nearly doubling the sheets gives about half a point on categorical traits and one point on sizes, and 10,300 more species.

**DINOv3** (`embed_tiles.py --encoder dinov3`; ViT-L/16 at 256 px, same views, the embedding and PCA of the photograph
model, 1024-d): one-shard test passed; all sheets queued on IBEX V100/A100 (a GTX 1080 Ti gave 1.8 sheets/s).

## 14. Photographs against sheets, as a test without descriptions (13 December 2026)

Question: for species or traits without a flora statement, can the prediction from
photographs be tested on the prediction from sheets (or the reverse)?

First check on the species where truth is known (`~/tmp/herb/xmodal/agree.py`;
photograph model `final1dec-s0`, sheet model `herb-d-cat-mlp-cal`, top value per
species and trait, plain accuracy, 61,032 species with both kinds of image).

| Reference | pairs | photo | sheet | agree | right if agree | right if disagree (photo / sheet) |
|---|---|---|---|---|---|---|
| independent floras | 15,709 | 0.771 | 0.782 | 0.779 | 0.879 | 0.389 / 0.441 |
| AusTraits | 12,936 | 0.766 | 0.774 | 0.855 | 0.837 | 0.345 / 0.400 |
| GIFT | 57,519 | 0.776 | 0.743 | 0.792 | 0.841 | 0.528 / 0.372 |
| TRY | 27,141 | 0.712 | 0.724 | 0.858 | 0.777 | 0.319 / 0.404 |
| West Africa | 3,125 | 0.506 | 0.538 | 0.725 | 0.627 | 0.187 / 0.302 |

Species whose true value differs from the most common value of their family
(the cases where a family guess is wrong): the two models still agree in 62-79%
of pairs, and are right when they agree in 0.776 (independent floras), 0.685 (GIFT),
0.488 (TRY), 0.486 (AusTraits), 0.312 (West Africa). Both models use the same
frozen encoder and the same flora labels, so they share the family-level error.

Reading: agreement is a useful confidence mark (about 0.84-0.88 right when the two
agree, about 0.4 when they differ), and a weak test of accuracy, because the shared
error counts as agreement.

Already available for use: 1,482,144 species-trait pairs (61,032 species) have a
prediction from both models and no flora statement; the two agree in 70.5% of
them, against 72.9% where a flora statement exists.

Not yet done: species with no description at all (none were downloaded; the image
sets were chosen from described species), balanced accuracy per trait, sizes.

## 15. Predicted traits for the atlas species pages (13 December 2026)

Decision of the user: show all predictions (not only the agreed ones), marked
differently from flora statements, each with an expected accuracy.

- `flopo2/herbvision/predicted_layer.py` builds `local-corpora/trait-vision/predicted-layer/`
  (`predicted-traits.tsv.gz`, `predicted-sizes.tsv.gz`, `summary.json`) from the photograph run
  `final1-s0` and the sheet run `herb-d-cat-mlp-cal-raw` (the files without the balanced-accuracy
  shift: right in 76% and 74% of labelled pairs, against 70% and 69% with the shift).
- Only species-trait pairs without a flora statement. Left out: organ-absence traits (not
  calibrated), and traits that floras state for fewer than 3 species or 2% of the described
  species of the family (no petal number for grasses).
- Expected accuracy = share of right predictions among labelled pairs of the same trait, the same
  predicted value, the same evidence class and a similar confidence (up to 5 bins of at least 200
  pairs; genus held out). Sizes: median error factor per trait and evidence class.

| Evidence | pairs | mean expected accuracy |
|---|---|---|
| both models agree | 678,430 | 0.82 |
| both models, differ | 190,473 | 0.59 |
| sheets only | 598,422 | 0.73 |
| photographs only | 55,769 | 0.74 |

Sizes and numbers: 930,723 values (error factor mostly 1.3-1.6). 105,609 species, 8,890 genera.

- `flopo2/herbvision/predicted_web.py` writes `predicted-layer/web/predicted/` (41 MB:
  `traits.json.gz`, `g/<Genus>.json.gz`), same convention as `photomap/`.
- Species page block "Predicted from images" (dashed box, "not from a flora", italic values,
  accuracy bar, evidence chip): working copy `/mnt/data2/leechuck/flopo-predicted`, branch
  `atlas-predicted`, uncommitted changes in `web/saudi/app.js` and `styles.css`. Tested on a local
  copy against the live data (screenshot `~/tmp/herb/predweb-crop.png`).

Open before it can go live: an nginx location for `/predicted/` (as for `/photomap/`), linking
the folder into the release (`tools/atlas_release.py`), a paragraph on the About page, a download
file, merging with the `atlas-ux` branch of another session, and the deploy itself.

## 16. DINOv3 as a second encoder (13 December 2026)

All 1.44 M sheets embedded with DINOv3 ViT-L/16 on IBEX (whole sheet and 12 tiles, labels blanked,
1024-d after the PCA of the photograph work; 18 sheets/s on a V100, about 22 GPU-hours). Same head
(`--head mlp --feat cat --calib`), same folds. The combined run concatenates the two encoders for
the whole sheet and for the tiles (`--emb-extra`, `--tiles-extra`).

Held-out check (balanced accuracy / sizes r): BioCLIP 2 0.683 / 0.715; DINOv3 0.670 / 0.699;
both 0.683 / 0.722.

Benchmark, 58,003 species with sheets and photographs:

| Reference | BioCLIP 2 | DINOv3 | both |
|---|---|---|---|
| independent floras | 0.749 | 0.734 | 0.751 |
| AusTraits categorical | 0.838 | 0.829 | 0.841 |
| AusTraits sizes | 0.860 | 0.840 | 0.856 |
| GIFT categorical | 0.584 | 0.559 | 0.573 |
| GIFT sizes | 0.827 | 0.811 | 0.827 |
| TRY categorical | 0.731 | 0.712 | 0.724 |
| TRY sizes | 0.751 | 0.743 | 0.751 |
| West Africa | 0.707 | 0.699 | 0.720 |

Reading: DINOv3 alone is 1-2.5 points below BioCLIP 2 on every reference. Combining the two
changes little and not in one direction (+1.3 West Africa, -1.1 GIFT categorical, others within
0.7). BioCLIP 2 alone stays the sheet model.
