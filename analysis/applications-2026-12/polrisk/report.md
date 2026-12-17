# Pollinator profile against extinction risk and naturalisation (16 Dec 2026)

Scripts 01_build.py, 02_models.R; table.tsv, results.tsv. Inputs: GloBI species table of ../pollinators (16,933 species),
threat labels of ../threat (Bachman et al. 2024 file; 3,276 of the species assessed, 408 threatened), naturalisation of ../invasion
(WCVP introduced in any botanical country: 5,422; GloNAF: 5,571).

Predictors: vertebrate visitor recorded; bee-only; generalisation = residual of the number of visitor groups (7 groups) or of
log visitor taxa on log records and log studies, per SD. Controls: log studies, log records, native range size, |latitude|
(threat: also island-only). Models: glm, conditional logit within family and within genus, phyloglm (ALLMB, 8,000 tips at most).

## Naturalisation: generalists spread
Odds ratio per SD of visitor groups given effort: 1.25 (1.20-1.30) glm, 1.22 (1.16-1.29) within genus, 1.25 (1.21-1.30) phyloglm;
GloNAF 1.30 / 1.25 / 1.32. With woodiness in the model 1.23. Species with at least 3 studies (5,132): 1.21, 1.10 within family,
1.09 (0.99-1.19) within genus, 1.20 phyloglm; GloNAF 1.30 / 1.15 / 1.21 / 1.29. Visitor taxa given effort: 1.15-1.21.
Bee-only species: 0.71-0.94 (GloNAF 0.77-0.85). Vertebrate visitors: no consistent effect (0.81 to 1.42 by model).
Confound not removed: records are not restricted to the native range, so a species gains visitor groups where it is introduced.
Effort alone: OR 5.3 per tenfold studies. Known direction (Baker's law; generalist pollination and naturalisation); new is the size
of the sample.

## Extinction risk: no robust relation
385 threatened species in the models. Vertebrate visitors 1.18 (0.90-1.56) glm, 0.88 phyloglm. Visitor groups 1.05, 1.08, 1.04,
1.19. Visitor taxa given effort 0.87 (0.76-1.00), 0.86, 0.89, 0.90 (0.80-1.00 phyloglm): fewer recorded visitor taxa in threatened
species, at the edge of significance and weaker with woodiness (0.88, p 0.06). Study effort itself unrelated to threat (1.15, p 0.64).
Threatened species are rarely studied for pollinators (12% of the assessed ones here against 48.5% of all assessed species).

## Verdict
Naturalisation: moderate, with the native-range caveat. Threat: weak; the sample of threatened species with pollinator records is small.

## Native-range rerun (17 Dec 2026, 03_native.py)
Records with coordinates, assigned to botanical countries; visitor groups recounted from records inside the WCVP native range.
Generalisation and naturalisation: OR 1.02 per SD (0.97-1.06; 11,081 species), within genus 0.98 (0.93-1.04); GloNAF 1.05 / 1.01.
With all records that have coordinates: 1.12 (GloNAF; 1.07-1.16). The effect of the first analysis (1.25) therefore came from
visitors recorded where the species is introduced. Verdict: not supported; kept out of the main text.
