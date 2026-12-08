#!/usr/bin/env python3
"""Two-model confidence: does GLM-5.3-Flash also find each statement of the Qwen transcription?

Every finished flora has the Qwen transcription the annotations come from
(``raw/<flora>-qwen.jsonl``) and a second one by GLM (``raw/<flora>-glm.jsonl``,
``tools/second_transcription.py``). A statement is the same in both when its quality words are
equal, its part words overlap and its negation agrees (the matcher of
``tools/extraction_model_trial.py``). In the trial, a Qwen statement that GLM also finds matched the
Opus reference in 77 % of cases, one GLM does not find in 15 %.

Outputs, per flora, in ``derived/``:
  <flora>-model-agreement.tsv   source_id, row (index in the Qwen phenotypes, as in
                                mapping_provenance "phenotype_row=N"), agreement: both | qwen_only
                                (treatments GLM did not answer are left out)
                                The annotator appends rows it splits off a statement; their
                                assertions take the agreement of the statement whose source words
                                contain theirs (in the counts, not in this table).
  <flora>-glm-only.jsonl        GLM statements Qwen does not have, for review
and ``local-corpora/run-logs/model-agreement.json`` with counts per flora, also over the
annotations: how many accepted assertions rest on a statement both models found.

    python -m tools.model_agreement [FLORA ...]
"""

from __future__ import annotations

import argparse
import collections
import csv
import json
import re
from pathlib import Path

from tools.extraction_model_trial import _same, _words

CORPORA = Path("local-corpora")
DONE = CORPORA / "run-logs" / "done"
_ROW = re.compile(r"phenotype_row=(\d+)")


def _latest(path: Path) -> dict[str, dict]:
    """The last answer without an error per treatment, as flora_annotate reads it."""

    latest = {}
    if path.exists():
        for line in path.open(encoding="utf-8"):
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "error" not in row and row.get("source_id"):
                latest[row["source_id"]] = row
    return latest


def _key(p: dict) -> tuple:
    return (_words(p.get("entity_en")), _words(p.get("quality_en")), bool((p.get("qualifiers") or {}).get("negated")))


def flora(name: str) -> dict:
    raw = CORPORA / name / "raw"
    derived = CORPORA / name / "derived"
    qwen, glm = _latest(raw / f"{name}-qwen.jsonl"), _latest(raw / f"{name}-glm.jsonl")
    counts = collections.Counter()
    agreement: dict[tuple[str, int], str] = {}
    with (derived / f"{name}-glm-only.jsonl").open("w", encoding="utf-8") as only:
        for source_id, q in qwen.items():
            g = glm.get(source_id)
            qrows = q.get("phenotypes") or []
            if g is None:
                counts["statements_not_compared"] += len(qrows)
                continue
            gkeys = [_key(p) for p in g.get("phenotypes") or []]
            qkeys = [_key(p) for p in qrows]
            for i, k in enumerate(qkeys):
                agreement[(source_id, i)] = "both" if any(_same(k, x) for x in gkeys) else "qwen_only"
                counts["statements_" + agreement[(source_id, i)]] += 1
            for p, k in zip(g.get("phenotypes") or [], gkeys):
                if not any(_same(k, x) for x in qkeys):
                    counts["statements_glm_only"] += 1
                    only.write(json.dumps({"source_id": source_id, "taxon": q.get("taxon"), **p}, ensure_ascii=False) + "\n")
    with (derived / f"{name}-model-agreement.tsv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(["source_id", "row", "agreement"])
        for (source_id, i), value in sorted(agreement.items()):
            writer.writerow([source_id, i, value])
    # The annotations: accepted assertions by the agreement of the statement they come from.
    annotated = derived / f"{name}-annotated.jsonl"
    if annotated.exists():
        for line in annotated.open(encoding="utf-8"):
            record = json.loads(line)
            for a in record.get("assertions") or []:
                if (a.get("gate") or {}).get("status") != "accepted":
                    continue
                m = _ROW.search(" ".join(a.get("mapping_provenance") or []))
                value = agreement.get((record["source_id"], int(m.group(1)))) if m else None
                if m and value is None and record["source_id"] in glm:
                    # a row the annotator split off a statement and appended: the statement whose
                    # source words contain the assertion's
                    text = str(a.get("source_text") or "")
                    rows = (qwen.get(record["source_id"]) or {}).get("phenotypes") or []
                    parents = [i for i, p in enumerate(rows) if text and text in str(p.get("source_en") or "")]
                    if parents:
                        value = "both" if any(agreement.get((record["source_id"], i)) == "both" for i in parents) else "qwen_only"
                        counts["assertions_by_source_text"] += 1
                counts["assertions_" + (value or ("not_compared" if m else "no_statement_row"))] += 1
                # check the row index: the assertion's words should come from that Qwen statement
                if m and (record["source_id"], int(m.group(1))) in agreement and counts["alignment_checked"] < 2000:
                    q = (qwen.get(record["source_id"]) or {}).get("phenotypes") or []
                    i = int(m.group(1))
                    counts["alignment_checked"] += 1
                    if i < len(q) and str(a.get("source_text") or "") in str(q[i].get("source_en") or ""):
                        counts["alignment_ok"] += 1
    return dict(counts)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("floras", nargs="*")
    args = parser.parse_args(argv)
    names = args.floras or sorted(p.name for p in DONE.iterdir() if (CORPORA / p.name / "raw" / f"{p.name}-glm.jsonl").exists())
    report_path = CORPORA / "run-logs" / "model-agreement.json"
    report = json.loads(report_path.read_text()) if report_path.exists() else {}
    for name in names:
        report[name] = flora(name)
        c = report[name]
        stated = c.get("statements_both", 0) + c.get("statements_qwen_only", 0)
        accepted = c.get("assertions_both", 0) + c.get("assertions_qwen_only", 0)
        print(f"{name}: statements both {c.get('statements_both', 0)}/{stated}, GLM only {c.get('statements_glm_only', 0)}; "
              f"accepted assertions both {c.get('assertions_both', 0)}/{accepted}; "
              f"alignment {c.get('alignment_ok', 0)}/{c.get('alignment_checked', 0)}", flush=True)
        report_path.write_text(json.dumps(report, indent=1, sort_keys=True), encoding="utf-8")


if __name__ == "__main__":
    main()
