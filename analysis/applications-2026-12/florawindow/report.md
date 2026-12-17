# Flowering in photographs against the flowering months stated by the floras (16 Dec 2026)

Scripts 01_windows.py (flowering clause of the verbatim phrase -> month window; 'Fl. and fr.' phrases, year-round and windows over
6 months left out), 02_obs.py (observations 2008-2025 inside the flora's region: WGSRPD level 3 mask at 0.1 degree; 9.71 M
observations, 7,023 Flora of China species in China and Taiwan, 6,834 Flora of North America species in the USA and Canada),
03_offsets.py (flowering score >= 0.9; per species the 10th, 50th, 90th percentile of the day relative to the window; CRU TS 4.10
temperature of the 3 months ending in the window's first month, 2011-2025 minus 1961-1990, at the observations), 04_dose.py.

## Result
Species with 30 or more flowering observations and a month window: FNA 1,630, FoC 591.
- FNA: onset (10th percentile) 19 days after the window start, end 33 days before the window end; 7.0% of flowering observations
  before the window and 4.8% after it, while all observations (effort) are 10.5% before and 10.0% after. FNA windows cover the
  whole continent and contain today's flowering.
- FoC: onset 3 days after the start, end at the window end; 18.7% before, 19.5% after (effort 22.5% and 24.6%).
- Warming where the species are photographed: +1.16 C (FNA) and +1.17 C (FoC) for the pre-flowering season.
- Dose-response across species (onset against that warming, with baseline temperature, latitude, window length, observations
  and effort asymmetry; errors clustered by genus): FNA +1.1 days per C (-2.9, 5.1), within genus +0.1: none. FoC -18.6 (-28.2,
  -8.9), within genus -20.3 (-37.7, -3.0); share before the window minus share after it +8.0 points per C (3.0, 12.9); the end
  of flowering does not move (-6.0; -16.5, 4.5).
- The FoC estimate is five times the year-to-year sensitivity (-3.5 days per C), rests on 591 species with a median of 69
  observations, vanishes with 100 or more observations (-19.7; -47.9, 8.5) and with annual instead of seasonal warming (-17.6;
  -44.2, 9.0), and the raw correlation of onset and warming is -0.02: it appears only once latitude and baseline temperature are
  in the model.

## Verdict: weak
Month windows of a whole country are too coarse a baseline: in North America they contain present flowering with a wide margin,
and the Chinese signal is not robust. A usable historical baseline needs dated specimens, not flora phrases.
