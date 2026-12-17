# Application analyses of December 2026

Scripts and result tables of the analyses in the last Results sections of the FLOPOVision manuscript and its Supplementary
Note 4: flowering and fruiting against temperature and rainfall (`climq/d_rain.py`, `foodchain/f_fruit.py`), butterflies, moths,
birds and bats against their food plants (`foodchain/s2_*.py`, `foodchain/s3_birds.py`, GBIF requests in `foodchain/req*.json`),
consumers per plant from GloBI (`foodchain/g_consumers.py`, `h_tests.py`), flower visitors against naturalisation and threat
(`polrisk/`, with the native-range rerun `03_native.py`), flora months (`florawindow/`), and the further climate tests
(`climq/`). Each folder has a `report.md` with every estimate.

The scripts were run from a working folder outside the repository. `PAPER_D/` in a path stands for that folder (its
subfolders are the folders here plus the inputs named in the reports), `REPO/` for the root of this repository and `RLIB` for
an R library with ape, phylolm and survival. Inputs: the iNaturalist observation table with flowering and fruiting scores,
the trait layers of the atlas release, WCVP, CRU TS 4.10, GloBI (snapshot of 10 December 2026) and the GBIF downloads cited
in the reports.
