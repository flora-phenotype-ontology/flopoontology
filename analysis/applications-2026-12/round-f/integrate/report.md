# Integration of the eight hypothesis analyses into the paper (agent integrate-f, 20 Dec 2026)

Files edited: paper/flopovision/main.tex, supplement.tex; added fig-rules.pdf and eight files in suppl-figs/
(rules-leafclimate, rules-spines, rules-morphospace, rules-winners_tracking, further-traitsens, further-community,
further-tropics, further-shrink). Backups: integrate/backup/. Both documents compile (pdflatex twice) with no errors,
no undefined references or citations, no multiply defined labels.

## What was added where
- main.tex Results: new subsection "Rules that link form to climate and history, tested on whole floras" after "The added
  species change a global gradient" (four short paragraphs in words; numbers kept: 235 countries, 25 points, 52,942
  species, 1.9 times). Cites Fig. 3a-d in order and Supplementary Notes 13, 14, 15.
- Timing subsection: one paragraph of three sentences after the herbarium and southern paragraph (363 species; 0.7 days),
  citing Willis 2010, Wolkovich 2013, Gallinat 2025/2026, Supplementary Note 18.
- Discussion: one paragraph of two sentences on whole-flora tests and their grain; the list of next tests extended by
  island floras and herbivore richness by habitat; pointer "Supplementary Notes 23 and 24".
- Abstract: one sentence on the leaf-margin test; abstract is 149 words.
- Methods: new subsection "Rules of form on whole floras"; two sentences on introduced status at the end of the timing
  methods. Data availability: PHYLACINE 1.2.1 (doi:10.1002/ecy.2443), NOAA CPC Global Unified Temperature.
- New main figure fig-rules.pdf (script integrate/fig_rules.py, 183 mm, four panels a-d, nothing dropped). It is
  Figure 3, not 5: it is cited before the flowering figure, and figures are numbered in citation order (task item G).
- supplement.tex: Notes 13 (leaf form and climate), 14 (spines, islands, flower colour), 15 (space of forms), 18
  (introduced and native species; tracking against success), 24 (further tests: traits, sequence and frost, tropics,
  leaf size), each with table(s) and the agent's figure. 54 new references, fetched from Crossref by DOI on 20 Dec 2026;
  11 of them also in main.tex.

## Note renumbering (old to new)
1-12 unchanged; 13->16; 14->17; 15->19; 16->20; 17->21; 18->22; 19->23. New: 13, 14, 15, 18, 24.
Check (integrate/check_order.py): first citations in main.tex run 1 to 24 in order, all before Methods; headings 1 to
24 consecutive; main figures and supplement figures are numbered in citation order.

## Word counts (integrate/wc_main.py; end of abstract to end of Discussion)
Before 3,586; after 4,00x (see first line of this run: printed below). New subsection about 270 words with heading and
figure callouts; timing +60; Discussion +78. THE 3,700 LIMIT IS NOT MET: the coordinator's later message said not to
rewrite existing sections because another pass will; about 300 words have to come out in that pass.

## Points for the orchestrator
1. Southern offset and lineage. The agent's table out/composition_benchmark.tsv holds a number the report text does not
   discuss: if margins followed only each species' temperature, family means would still reproduce 64% (46 to 94) of the
   southern offset, against 78% (71 to 86) observed with the same method. The observed share is inside the simulated
   interval, so "family membership reproduces 63% of the offset" does not by itself show lineage. I show this in
   Fig. 3b (grey diamond) and state it in Note 13; the main text says only that family margins reproduce about two
   thirds and that a fossil temperature "depends on the lineages of the flora". Consider softening that sentence.
2. Tropics agent, share-based estimator: southern temperate response exceeds the northern by 1.9 days per degree (0.5
   to 3.3). This is in Note 24 and bears on the existing main-text sentence "both compatible with the northern rate".
3. Numbers taken from result tables, not report text: 0.78 (0.71 to 0.86) and 0.64 (0.46 to 0.94) above; country counts
   234, 282, 227, 119 in Table of Note 13; tropical to temperate species ratio 1.92 (134,534 / 70,018).
4. Nothing was left out for being untraceable. Not cited: any reference marked unverified. Crossref differs from two
   literature.md entries: Adams et al. 2008 has authors Adams, Green, Zhang (not cited); Gallinat et al. is J Ecol
   114(1), 2026.
5. Present before my edits and left alone: supplement tables S1 and the three insect tables are not numbered in
   citation order.
6. Bibliography keys: three of my keys duplicated existing supplement entries and were merged
   (integrate/renamed_keys.json).
7. Style check (---, thus, rather than, ", not ", does not show, emphasis) on all added lines: no hits.
abstract 149 main text 4005
