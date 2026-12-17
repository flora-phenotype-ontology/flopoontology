# Food chain, step 1 (17 Dec 2026)

GloBI snapshot 2026-12-10, records eats / hasHost / parasiteOf / preysOn / hasDispersalVector with a plant on one side
(globi-feeding.tsv.gz, 2.30 M rows; 697,605 with an animal consumer; 488,505 with a WCVP plant species and a consumer species).
Scripts f_fruit.py, g_consumers.py, h_tests.py; tables fruit_results.tsv, edges.tsv.gz, consumers.tsv.gz, plants.tsv, trait_consumers.tsv.

- Network: 30,263 animal species on 18,338 plant species. Lepidoptera 12,118 species on 10,713 plants (49% recorded on one plant
  species, 60% on one genus); other insects 15,642 (55%, 66%); birds 1,411 on 4,137 plants (19%, 23%; median 10 plants); mammals 473.
- Fruiting onset against temperature of the 3 preceding months (season centred, species x cell fixed effects, effort): N 30-65
  -1.68 d/C (-2.01,-1.35), 2,414 species, against -3.34 for flowering onset. Fleshy fruit -2.08 (-2.82,-1.33; 354 species), dry
  -1.49 (-1.90,-1.07; 1,422); difference -0.67 (-1.45,0.11). Plants eaten by 3+ bird species -1.49 (-2.16,-0.82; 337 species);
  fleshy and bird-eaten -2.32 (-3.64,-1.00; 62). More rain delays fruiting: +2.0 d per doubling (1.6,2.5). S 23-60: +1.3 (-0.1,2.8),
  1,015 species, not usable.
- Flora traits against number of consumer species (within family; range, photographs, latitude, studies): fleshy fruit +35% bird
  species (16,56) and +24% mammal species (15,34); longer fruit +7% insects; woody -19% Lepidoptera with the study control
  (the control absorbs the larger literature on trees). Hairy and spiny leaves: no effect on insect species.

Verdict: the plant side is measured (fruit follows warming half as fast as flowers; half of the recorded Lepidoptera depend on one
plant species). The effect on consumers needs their timing (step 2: dated insect and bird observations).

# Step 2 (17 Dec 2026): butterflies and moths against their food plants
GBIF download 10.15468/dl.qjgpe4 (95,380,110 human observations of Lepidoptera, 2008-2025, 59,013 species; 17% iNaturalist; 0.3% larvae,
not separated). Scripts s2_prep.py, s2_main.py; lep_groups.parquet, pairs.parquet, s2_results.tsv.
- Adult onset against temperature of the 3 preceding months, N 30-65: -5.11 d/C (-5.24,-4.97), 3,655 species; median day -4.52.
  N 23-30 -1.76 (-3.07,-0.45), S 23-60 +0.83 (-0.69,2.35): few units.
- Pairs in the same cell and year (temperature before the plant onset): larval host plants, 976 insects x 1,207 plants, 360,258 units:
  insect -3.54 (-4.01,-3.07), plant flowering -3.76 (-3.84,-3.67), gap +0.25 d/C (-0.19,0.70). Flower visits, 1,112 x 2,507, 2.09 M units:
  gap +0.24 (-0.10,0.59). Insects on one host genus (137 species): -0.80 (-2.93,1.32). Insect flying before the plant flowers +0.56
  (-0.19,1.30), after +0.03 (-0.40,0.45).
- Verdict: strong as a bound. No measurable drift between Lepidoptera and the flowering of their food plants; plant timing is flowering,
  leaf-out is not observed; observer effort is shared by both partners of a pair.
