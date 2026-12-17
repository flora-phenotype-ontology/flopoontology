# Two-model confidence in the atlas: plan (11 Dec 2026)

## What we have

Every finished flora (38, 222,889 treatments) has two transcriptions: Qwen (the one the
annotations come from) and GLM-5.3-Flash (`tools/second_transcription.py`). `tools/model_agreement.py`
marks each Qwen statement `both` (GLM found it too) or `qwen_only`, in
`local-corpora/<flora>/derived/<flora>-model-agreement.tsv`, keyed by treatment and statement row,
the row that every assertion already names in `mapping_provenance` (`phenotype_row=N`).

- 4.88 M of 6.75 M accepted assertions (72 %) rest on a statement both models found.
- Trial against Opus (200 treatments): a `both` statement agrees with Opus in 76 % of cases, a
  `qwen_only` one in 18 %. Opus is a reference, not checked by hand.
- 1.6 M statements GLM found and Qwen did not are in `<flora>-glm-only.jsonl`; not annotated.

## Steps

1. **Mark on each assertion, at build time.** In `flopo2/saudi/build.py`, where each record is
   tagged (`<flora>-corpus-tagged.jsonl`), read the flora's agreement table and set
   `model_agreement` on every assertion: `both`, `qwen_only`, or nothing (NCVC and Collenette, which
   have their own pipelines; statements from the reread step; treatments without a GLM answer).
   Rows the annotator split off a statement take the mark of the statement whose source words
   contain theirs (as `model_agreement.py` counts them). The annotated corpora are not rewritten.
2. **RDF.** In `_index_assertion`, one literal per record: `fb:modelAgreement "both"` or
   `"qwen_only"`. Also in the assertion module as an annotation on the axiom, so the OWL
   download carries it.
3. **Browser.** A small mark on each record of a taxon page ("found by both models" /
   "one model only"), a filter "only statements both models found" on trait search and on the
   map, and a column in the bulk downloads. The About page says what the mark means, with the trial
   numbers and that Opus is not a hand check.
4. **Default: show everything, filter off.** Hiding `qwen_only` would drop 28 % of the records,
   and in the trial about one in five of them is still right.
5. **Build and deploy.** The mark changes every tagged corpus, so every assertion module is
   rebuilt: a full build on onto (see the atlas-build memory: about 5 h plus about 4 h of release
   checks), release about 140 GB, deployed on ws.

## Checks before the build

- silvics-na: only 66 % of its sampled assertions point back to the right statement (99 % elsewhere).
  Find why before marking it, or leave it unmarked.
- Spot check: 50 `qwen_only` and 50 `both` records from the browser, by hand or with a botanist,
  to see whether the trial's 76 % / 18 % holds outside the trial sample.

## Not in this plan

- Annotating the GLM-only statements (1.6 M; would add records, needs its own review).
- A third model for majority votes (DeepSeek: about a day on 4 H200; adds little over GLM in the trial).
