# Round E (19 December 2026): depth analyses for the FLOPOVision paper

One folder per analysis, each with `report.md` (question, data, method, results, controls), the scripts and the result tables.
Working data (observation tables, GBIF downloads, embeddings) are not in the repository; each report names its inputs and the
GBIF download DOIs. All timing estimates use 95% intervals with errors clustered by 6-degree block and year.

| Folder | Supplementary Note | Topic |
|---|---|---|
| atlas | 3, 4 | disagreements with curated databases; flora ranges against measurements; hierarchy queries; coverage |
| vision | 5, 6 | lineage against image contribution, shrinkage, accuracy by region, calibration; organ visibility |
| macro | 11 | global gradients of plant form and the species that databases hold |
| sens | 13 | flowering response: controls, linearity, cold season, season length, gradients, ground comparison |
| herb | 9, 14 | herbarium sheets: flower detector, century-long response; sheet accuracy by organ share |
| fruit | 15 | fruiting and the flower-to-fruit interval, with USA-NPN and nature-reserve records |
| offseason | 16 | flowering outside the main season; check of the flowering detector |
| insects | 17 | Lepidoptera, bees and hoverflies against flowering; specifications; transect counts |
| birds | 18 | arrival of migrants against flowering |
| figs | | scripts of main figures 2 to 4 |
