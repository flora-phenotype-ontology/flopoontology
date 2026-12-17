# Climate-change questions from the literature digest, tested 16-17 Dec 2026

Digest and papers: R/local-corpora/trait-vision-lit/13-climate-change/ (summaries.md; 135 references verified on Crossref, 43 files).
Scripts and tables here (a_, b1-b4_, c1-c2_, d_, clines/e_); earlier same-day tests in ../polrisk and ../florawindow. Climate: CRU TS 4.10
1901-2025 (../florawindow/climate). Numbers are estimates with 95% intervals.

| Q (digest) | test | result | verdict |
|---|---|---|---|
| Q4 | onset on temperature and rain of the 3 preceding months, season centred per species x cell (d_rain.py) | N 30-65: -3.34 d/C (-3.43,-3.25), 5,512 species. S 23-60: -3.26 (-3.92,-2.61), 2,257 species (the earlier +2.1 came from seasons cut at 1 January). N 23-30: -3.46 (-4.01,-2.91). Rain, per doubling: N 30-65 +1.6 d (1.4,1.8); N 23-30 -3.0 (-4.3,-1.7); S 23-60 under 800 mm -1.7 (-2.7,-0.6), 800 mm or more +0.2. Tropics: 259 seasonal species in 45 cells, +6.1 d/C (2.9,9.3), rain -2.2 (-5.4,1.0): too few | moderate-strong: same temperature response in both hemispheres; rain advances flowering in dry and subtropical regions |
| Q3 | species slope across space against across years (a_sensitivity.py) | means -3.28 and -3.62 d/C, 1,993 species; r 0.14 (0.05 for precise species); reliability of species slopes 0.36; early flowerers respond more (+0.09 SD per SD) | modest: the mean transfers, the species ranking does not |
| Q1 | species sensitivity against threat, range, naturalisation | 15 threatened species with a slope; predicted threat (Bachman) -0.05 logit per SD of advance (-0.09,-0.01); naturalised OR 0.89 (0.80,0.98) | weak |
| Q7 | sensitivity against pollinator generalisation (GloBI) | -0.075 SD per SD (-0.13,-0.02); within genus -0.05 (ns) | weak |
| Q8 | threat against warming of the native range (b2, b3) | species level OR 1.37 per SD (1.33,1.40), +6.1 points within family; region level (115 regions, single-region endemics) +2.9 points (-1.2,7.0), with continent +1.7 (-3.6,7.0); AUC gain +0.0015 | not supported: region-level confound |
| Q6 | plant form of small-ranged species in the top quartile of warming / year-to-year SD (b4) | 19 trait combinations unique to the 4,300 exposed species against 45 (34-58) for random sets and 20 (12-28) for random small-ranged sets; exposed small-ranged species less often fleshy-fruited (-13.9 points), succulent (-8.6), spiny (-7.0), woody (-7.5) | negative |
| Q5 | flowering in the introduced against the native range, species fixed effects, same climate, effort control (c2) | 1,257 species, 47,963 species x cell units: onset +1.7 d (0.5,2.8), median +0.3, duration -2.6 d (-3.8,-1.5); all observations differ too (+2.4 d) | weak; no earlier or longer flowering after introduction |
| Q2 | photographs against flora months (../florawindow) | FNA none; FoC -18.6 d/C not robust | weak |
| Q10 | same species in two regional floras (clines/) | sizes agree r 0.86-0.97; difference against climate difference within +-1% per C for 7 traits (3,214 species leaf length) | negative: floras state the species, not the region |
| pollinators | generalisation against naturalisation and threat (../polrisk) | naturalised OR 1.25 per SD (1.20,1.30), within genus 1.22; threat none | moderate with native-range caveat |

Not run: Q9 (trait disequilibrium of floras; no dated trait baseline), insect phenology for mismatch (Q7 second half).
