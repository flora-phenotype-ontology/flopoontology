# Main figures 2 to 4 (agent `figs`, 19 Dec 2026)

Files: `fig-vision`, `fig-flowering`, `fig-consumers` (each `.pdf` vector and `.png` at 300 dpi, 183 mm wide), scripts
`fig_vision.py`, `fig_flowering.py`, `fig_consumers.py` with the shared `style.py`, captions in `captions.tex`.
Run: `~/tmp/paper-d/flowering/venv/bin/python fig_<name>.py` in this folder. Every plotted number is read from a table at run
time; nothing is typed in. Font: Liberation Sans (metric twin of Arial; Arial is not installed), 7 pt, labels 6 to 6.5 pt.

Colours (Okabe-Ito, as in the overview figure): curated and ground records grey, flora values blue, photographs orange,
sheets green. New: plant timing is orange because it is read from photographs; insects purple; birds sky blue.
Sign: all sensitivities are drawn as advance (minus the table coefficient); interval changes keep the table sign.

Letters were revised after the coordinator's second message. Figure 2: a accuracy per reference, b lineage against image,
c height coverage, d latitude slope. Figure 3: a onset against temperature and map, b herbarium sheets, c linearity,
d cold season, e season and fruit. The lists below use the NEW letters.

## Source of every panel

| Panel | Table (rows) |
|---|---|
| 2a | `vision/results/sanity.tsv`: photo = subset "training species", sheet = subset "both media"; sets indep, austraits, gift, try, westafrica |
| 2c | `~/tmp/paper-d/gaps/universe_coverage.tsv` and `coverage_counts.tsv` (world: curated, union with A = flora, union with B = flora and predictions); `region_coverage.tsv` (SOUTHERN AMERICA, China: tmp_height_cur, _A, _B) |
| 2b | `vision/results/lineage-image.tsv` (set flora, model photo; 26 traits and MEAN) |
| 2d | `macro/out/patterns.tsv` (height, latitude: curated; flora only; same species curated&flora, both; curated, reweighted) |
| 3a | `sens/results_by/linear_bins.tsv` (N 30-65), `linear.tsv` ("N 30-65 | linear slope"), `sens/results/cells.tsv` (size 2, control main; 250 cells), land mask `sens/data/cru2_tmp.npy` |
| 3c | `sens/results_by/linear.tsv` (three segments; warmest minus coolest; change of slope in 2018-2025) |
| 3d | `sens/results_by/winter.tsv` (term aTwin; "N | cold-season mean X to Y C", plain, herb, woody) |
| 3e | `sens/results_by/season.tsv` (onset, peak, end on temperature before onset); `fruit/r05_paired.tsv` (N 30-65 flowering and fruiting onset); `fruit/r04_npn.tsv`, `fruit/r08_cnc.tsv` (interval, single term and two terms) |
| 3b | `herb/pheno_results.tsv` (labels, N 30-65 and S 23-60, all years and three periods; photographs median day); `herb/pheno_status.tsv` (sterile or bud, before the mean day; overall); `herb/pheno_status_periods.tsv` (status by period) |
| 4a, 4b | `insects/results_lep.tsv`, `insects/results_bee_obs.tsv` (pair; gap, i_rel, p_rel; base, bees "mean interval within 30 d"); `birds/r_pairs.tsv` (a50, "arrival step >= 0.8") |
| 4c | `insects/bms_results.tsv` (all units: 10th percentile, median day; Sweden cells: 10th percentile) |
| 4d | `birds/r_alone.tsv` ("spring dates only (day 45-200): migrant, winters south/north of 22 N", standard; q10, sq10, a50, alog, amean) |

## Where the draft text and the tables differ (nothing was changed on either side)

1. 2a, GIFT, photograph model: table 0.638 (8 traits); text 0.649. The vision report says its scorer has one trait fewer.
2. 2a, regional floras, sheet model: table 0.7477, drawn as 0.748; text 0.749.
3. 2c, world with flora values: table 114,582 of 365,809 = 31.3%; text 30%. Curated 19.2% and predictions 40.1% agree.
4. 2c, definitions: world counts species; South America and China count species once per botanical country (this is where
   26 to 61% and 21 to 84% come from). `macro/out/coverage_*.tsv` uses another definition and gives other values (South
   America 13 to 54%, China 5 to 72%, world 55% with predictions). The tables of 2c lie in `~/tmp/paper-d`, outside paper-e.
5. 4a, numbers of species: tables give 970 Lepidoptera on 1,201 host plants and 1,108 on 2,504 flower plants; text says 976
   and 1,207, 1,112 and 2,507.
6. 4d: text says 83 species winter further north; the table has 81 to 84 depending on the measure. First records south of
   22 N is -0.02 as advance (text "0.0").
7. Figure labels: the text cites `fig:phenology` a to d; the captions use `fig:flowering` and `fig:consumers`. Text
   "Fig. phenology d" for insects is now Fig. 4a. The herbarium panel is 3b.

## Choices to know

- 3c right: the table has no interval for the 2018-2025 slope itself, so the panel shows the two differences the text cites
  (0.05 and 0.12) as "decline of the advance".
- 3e right shows both the single-term estimate (0.87, 0.40 in the text) and the two-term model (1.5 to 2.3 after flowering).
- 3e left does not show season length (1.3, 2.2); 3a does not show the southern, share-based or USA-NPN estimates.
- 3b "Australia" is the table band S 23-60 (85,316 of 85,801 sheets are Australian). Status by period in Australia is unstable
  (-0.19, 5.40, 1.35 as advance; wide intervals), as the herb report says; it is shown because the table has it.
- 3a: bin means carry no interval (the sens report says their errors are unclustered); the map shows all 250 cells worldwide.
- 4b uses bee pairs within 30 days, as 4a. In 4b three insect groups lie within 0.4 days of each other and overlap.

## Not done
No check of the PDFs in the journal template; captions were not compiled with LaTeX. The matplotlib font cache in `tmp/`
(a few MB) was left in place.
