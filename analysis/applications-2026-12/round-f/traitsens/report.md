# Which traits of form predict the response of flowering to temperature? (agent `traitsens`, 20 Dec 2026)

## Design in brief
Photograph units of `paper-e/sens` (species x 2-degree cell x season year, onset = 10th percentile; 30-65 N: 264,711 units,
5,512 seasonal species). Model: onset ~ T + T x trait + rain + year + log n + log effort with species-by-cell fixed effects; the
T x trait coefficient is the difference of the response in days per degree C (negative = the first class advances more).
Errors are two-way clustered (6-degree block x season year, and species). Ladder: M0 trait alone; M1 + T x flowering date
(5 classes), T x woody, T x annual; M2 + T x normal preseason temperature and its year-to-year SD; M3 one response per family
(within families); M4 one per genus. Traits: flora values (labels, sizes, atlas statements on bulb, corm, tuber, rhizome,
corolla tube, spikelet, catkin, symmetry); predicted layer separately. Replication: continents, 23-60 S, odd/even years,
1.44 M herbarium sheets (872,973 flowering sheets in units, 16,082 species; same model on the day of the sheet), four
activity controls, shuffled-year placebo (20 draws; all means between -0.06 and 0.15). Hypotheses and decision rule were
written before any model was run (`hypotheses.md`); what was added later is marked post hoc. Bonferroni threshold for the
eleven planned contrasts: p < 0.0045. M4 is not reported where fewer than 10 genera hold both classes (the script prints
meaningless values there). Full tables: `out/main.tsv` (995 rows), `out/herb.tsv`, `out/winter.tsv`, `out/pairs.tsv`,
`out/followup.tsv`, `out/followup_sheets.tsv`, `out/coverage.tsv`.

## Verdicts (days per C; 95% interval; species in class / reference; 30-65 N unless stated)

**H1. Wind-pollinated species respond at least as strongly as animal-pollinated ones: REJECTED in direction; the difference
is small.** Photographs, family list: +0.42 (0.02 to 0.81; 120 / 5,311; M2), i.e. wind-pollinated species advance less;
M3 +0.42 (-0.17 to 1.01; 6 families hold both). North America +0.09 (-0.39 to 0.57), Europe +0.66 (0.19 to 1.14).
Graminoids +0.73 (-0.05 to 1.51; 65 species), Europe +1.61 (0.97 to 2.25), North America -0.40 (-1.57 to 0.77).
Wind-pollinated forbs +0.18 (-0.11 to 0.47). Flora-based wind form +0.16 (-0.55 to 0.86). Sheets, where wind-pollinated
species are well sampled (1,453 / 8,414): +0.60 (0.13 to 1.06) alone, +0.24 (-0.20 to 0.67) with flowering date and growth
form, +0.12 within families; wind-pollinated trees +0.01 (-1.64 to 1.67; 90 species). Photographs hold few wind-pollinated
species (the detector needs visible flowers; 3 trees). The direction of Fitter & Fitter 2002 holds, at 0.2 to 0.4 days and
not on both continents.

**H2. Specialised flowers respond less (I expected no difference): no difference found; two of four marks bounded within
0.5 days.** Red/blue/purple against white/yellow: -0.04 (-0.30 to 0.21; 366 / 1,077), within families -0.17 (-0.48 to
0.15), sheets -0.08 (-0.68 to 0.51). Bilateral against radial, family-level: -0.17 (-0.41 to 0.07; 900 / 2,377), sheets
+0.03 (-0.35 to 0.41); from flora statements only 24 / 26 species (-1.06, -2.80 to 0.68). Tubular against open corolla:
+0.22 (-0.23 to 0.66; 345 / 231), within families +0.27 (-0.25 to 0.79), predicted layer on other species +0.15 (-0.13 to
0.43; 1,154 / 952), sheets +0.69 (-0.02 to 1.40), unstable there (before 1970 -0.21, from 1970 +1.32). Corolla tube
described: -0.14 (-0.71 to 0.43). Strict tubular definition -0.47 (-1.14 to 0.20). Continents disagree in sign for corolla
form (North America +0.33, Europe -0.31, eastern Asia +2.09). No mark passes any threshold.

**H3. Geophytes respond more to the preseason and less to the cold season: REJECTED in photographs, undetermined overall.**
Bulb, corm or tuber against other non-woody, non-annual species: +0.02 (-0.36 to 0.41; 232 / 2,281), within families
+0.21 (-0.20 to 0.62); among flora-confirmed perennial herbs +0.49 (-0.26 to 1.25; 45 / 558); bulbs alone +0.06 (-0.41 to
0.52). WCVP life form (post hoc, 518 / 1,671): -0.06 (-0.41 to 0.28). Cold-season anomaly x geophyte: -0.02 (-0.24 to
0.19); no weaker winter effect. Sheets disagree: geophytes -0.56 (-1.02 to -0.09; 235 / 4,329), bulbs -0.61 (-1.14 to
-0.08), WCVP bulbous geophytes -0.60 (-1.15 to -0.05; 202 / 2,805); within families -0.39 and -0.71 with intervals
including zero. The photograph median day gives -0.34 (-0.71 to 0.03) for bulbs: the middle of the season, which sheets
measure, may move more than the onset. Rhizome against none: +0.34 (0.12 to 0.56; 684 / 1,597; p = 0.003), within families
+0.36 (0.14 to 0.58), permutation of labels within families p = 0.005; but North America +0.51, Europe +0.07, eastern Asia
-0.59 (-1.15 to -0.04), within genera +0.07 (-0.21 to 0.35), odd/even years 0.25 / 0.12, sheets +0.08 (-0.33 to 0.48):
not replicated.

**H4. Annual herbs respond less than perennial herbs: SUPPORTED in photographs by the pre-set rule, half the size in a
second source, not replicated on sheets.** Flora life span: +0.82 (0.33 to 1.30; 201 / 603; p = 0.001), within families
+0.79 (0.35 to 1.24), within genera +0.81 (0.17 to 1.46; 45 genera); North America +0.64 (0.09 to 1.20), Europe +0.99
(0.24 to 1.73); even/odd years 1.01 / 0.44; effort onset 0.77, equal numbers 0.95, median day 1.19, share-based onset
1.21 (-0.20 to 2.63); with rain x annual 0.76; permutation within families p = 0.005. Perennial herbs advance 3.35 days
per degree, annuals about 2.5. Weaker elsewhere: WCVP life form (post hoc; agrees with flora values on 98% of 1,257
species) +0.45 (-0.02 to 0.92; 788 / 2,521), within genera +0.42 (-0.04 to 0.88); species without a flora value +0.43
(-0.34 to 1.21); predicted layer +0.09 (-0.70 to 0.89; 179 / 1,104). Sheets: flora labels -0.29 (-1.09 to 0.50; 421 /
831), WCVP +0.28 (-0.18 to 0.74; 1,814 / 3,831), from 1990 +0.70 (0.04 to 1.36). The contrast depends on the window: 0.27
at one month, 0.80 at two, 0.54 at four, 0.41 at six. No layer shows annuals responding more.

**H5. Deciduous woody species respond more than evergreen ones: UNDETERMINED, direction as predicted.** Photographs -0.64
(-2.62 to 1.34; 140 / 67), within families -0.48; predicted layer -0.32 (-1.65 to 1.00). Sheets -1.43 (-2.68 to -0.18;
282 / 108), within families -1.23 (-2.43 to -0.02), before 1970 -0.96, from 1970 -1.76. Nominal on sheets only.

**H6. Flower form predicts the drift of visitors (I expected none): none found.** Difference of the change of the interval
(insect onset minus flowering onset) between plants with tubular or bilateral flowers and open flowers, one response per
insect species: bees -0.11 (-0.49 to 0.26; 683 / 1,157 plants), bees within 30 days -0.25 (-0.50 to 0.00), hoverflies
-0.02 (-0.48 to 0.44; 314 / 685), Lepidoptera at flowers -0.10 (-0.44 to 0.24; 568 / 920). Colour: -0.17, -0.11, +0.03,
all intervals inside -0.71 to 0.38. Without the insect-species term the bee estimate is -0.22 (-0.64 to 0.20). Within
plant families the intervals are several days wide.

**Known contrast for scale.** Woody against herbaceous: -0.34 (-0.86 to 0.19; 487 / 1,066) with two-way errors; sheets
-0.55 (-1.16 to 0.06). The earlier -0.67 had species-clustered errors only.

## Surprise and novelty
Searched: Crossref title queries and five web searches (listed in `literature.md`). Closest prior work: Fitter & Fitter
2002 (385 species, one locality: annuals and insect-pollinated species advance more), Calinger 2013 (141 species),
Mazer 2013 (1,031 species, family and flowering date), Konig 2018 (562 species, leaf and height traits), Stuble 2021
(experiments: non-native annuals respond twice as much), Ramirez-Parada 2024 (1,605 species, no form traits). I found no
test of floral symmetry, corolla form, colour or storage organs against the temperature response, and none of flower form
against the drift of visitors; these tests are new. Their answer is the one a physiologist expects: nothing. The only
result against a published claim is that annuals do not respond more than perennials. No trait of form predicts the
response beyond flowering date and growth form in a way that replicates on a second continent and on sheets. This theme
does not deliver a Nature-level surprise.

## For the main text
1. Marks of pollinator specialisation do not change the response of flowering to temperature: flower colour and symmetry
   differ by less than 0.5 days per degree (-0.04, -0.30 to 0.21; -0.17, -0.41 to 0.07; 1,443 and 3,277 species) on a mean
   of 3.4, and insects at tubular or bilateral flowers drift no more than at open flowers (bees -0.11, -0.49 to 0.26;
   hoverflies -0.02; butterflies and moths -0.10). **Moderate (a bounded null; corolla form is bounded only at 0.8); new.**
2. Annual herbs advance about 0.4 to 0.8 days per degree less than perennial herbs, also within genera (0.81, 0.17 to 1.46;
   flora values) and on two continents, against the earlier report that annuals respond more. **Weak to moderate
   (0.45, -0.02 to 0.92 with WCVP life form; absent on sheets with flora labels); extends an earlier result of this
   project and contradicts Fitter & Fitter 2002.**

## What remains confounded
- Traits are constant within species, so the effective sample is species: 45 to 900 per class. Differences below about
  0.5 days per degree cannot be seen for most traits, and below 1 to 2 days for leaf persistence and stated symmetry.
- Wind pollination and family-level symmetry are lineage; within-family control is impossible by construction.
- Absence of a bulb or rhizome statement is not absence of the organ; the reference class is diluted, which biases toward
  zero. WCVP life form gave the same answers.
- One fixed three-month window: annuals and late species may use other cues or windows; the annual contrast changes with
  the window.
- Sheets measure the mean day of collected flowering sheets, photographs the onset; the two disagree for bulbs and for
  annuals, and collectors' timing is not controlled here.
- The predicted layer has almost no species in common with flora values (3 species), so attenuation of predicted labels
  could not be measured; its null for annuals may be misclassification.
- Insect pairs: GloBI links are neither local nor dated; a plant-level trait across pairs is clustered by plant or insect
  species, whichever gave the wider interval.
- Outside 30-65 N every interval spans several days; nothing can be said for the south.
- Not done: seed size and fruit type against the fruiting response (already tested in `paper-e/fruit`, no difference);
  label permutation for contrasts other than annual and rhizome; DINOv3 predictions.

## Files
Scripts `01_traits.py` to `08_figure.py`, `tlib.py`, `env.sh`; figure `figs/traitsens.pdf`, `.png`, data
`figs/traitsens_data.tsv` (a: trait contrasts in photographs, within families and on sheets; b: insect-flower interval by
flower form; grey band = 0.5 days per degree). `07b_followup_sheets.py` reruns the sheet part of `07_followup.py`, which
stopped with a memory error.
