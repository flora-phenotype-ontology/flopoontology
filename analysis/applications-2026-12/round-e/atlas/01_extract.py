#!/usr/bin/env python3
"""Read the annotated corpus of one flora (read-only) and write three slim tables.

ext/<flora>.rec.tsv.gz   one row per assertion: record digest (as in the release tables), source_id,
                         language, statement row, model-agreement mark, gate status, signature kind,
                         frequency / value qualifiers, stage flag, operator
ext/<flora>.desc.tsv.gz  one row per description: source_id, taxon, rank, family, language, characters,
                         assertions by gate status, pending statements
ext/<flora>.pend.tsv.gz  pending statements: reason, transcribed part, transcribed quality, count

Usage: PYTHONDONTWRITEBYTECODE=1 ~/.cache/flopo-venv/bin/python 01_extract.py FLORA [ANNOTATED_JSONL]
"""
import collections, csv, gzip, hashlib, json, re, sys
from pathlib import Path

R = Path("/mnt/data2/leechuck/flopoontology")
sys.path.insert(0, str(R))
from flopo2.owl.assertions import canonical_part_restrictions, qualitative_relation_semantics  # noqa: E402

OUT = Path(__file__).parent / "ext"
_ROW = re.compile(r"phenotype_row=(\d+)")


def digest(statement_id, index, a):
    s = {"statement": statement_id, "index": index, "po": a.get("po_id"), "pato": a.get("pato_id"),
         "values": a.get("value_terms", []), "operator": a.get("value_operator", "atomic"),
         "low": a.get("value_low"), "high": a.get("value_high"), "unit": a.get("unit"),
         "negated": a.get("negated", False), "seasons": a.get("season_contexts", [])}
    if a.get("value_low") is not None and not bool(a.get("value_low_inclusive", True)):
        s["low_exclusive"] = True
    if a.get("value_high") is not None and not bool(a.get("value_high_inclusive", True)):
        s["high_exclusive"] = True
    if a.get("negated", False):
        s["negation_scope"] = a.get("negation_scope", "absence") or "absence"
    if a.get("developmental_stage_contexts", []) or []:
        s["developmental_stages"] = a.get("developmental_stage_contexts", [])
        s["developmental_stage_operator"] = a.get("developmental_stage_operator", "atomic") or "atomic"
    if a.get("part_restrictions", []) or []:
        s["part_restrictions"] = canonical_part_restrictions(a)
    if a.get("qualitative_value_relation"):
        s["qualitative_value_relation"] = qualitative_relation_semantics(a)
    return hashlib.sha256(json.dumps(s, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()[:28]


def main():
    name = sys.argv[1]
    path = Path(sys.argv[2]) if len(sys.argv) > 2 else R / "local-corpora" / name / "derived" / f"{name}-annotated.jsonl"
    agr = {}
    seen = set()
    ap = R / "local-corpora" / name / "derived" / f"{name}-model-agreement.tsv"
    if ap.exists():
        with ap.open() as f:
            next(f)
            for line in f:
                sid, row, v = line.rstrip("\n").split("\t")
                agr[(sid, int(row))] = v == "both"
                seen.add(sid)
    pend = collections.Counter()
    with gzip.open(OUT / f"{name}.rec.tsv.gz", "wt", encoding="utf-8", newline="") as fr, \
            gzip.open(OUT / f"{name}.desc.tsv.gz", "wt", encoding="utf-8", newline="") as fd:
        wr = csv.writer(fr, delimiter="\t", quoting=csv.QUOTE_NONE, escapechar="\\", lineterminator="\n")
        wd = csv.writer(fd, delimiter="\t", quoting=csv.QUOTE_NONE, escapechar="\\", lineterminator="\n")
        wr.writerow(["record", "flora", "source_id", "language", "row", "mark", "gate", "sig", "frequency",
                     "value_qualifier", "degree", "stage", "operator", "normalization", "n_values"])
        wd.writerow(["flora", "source_id", "taxon", "rank", "family", "language", "chars", "accepted", "review",
                     "blocked", "pending", "statements"])
        for line in path.open(encoding="utf-8"):
            d = json.loads(line)
            sid = d.get("source_id", "")
            lang = d.get("language", "")
            gates = collections.Counter()
            A = d.get("assertions") or []
            marks = []
            for i, a in enumerate(A):
                m = _ROW.search(" ".join(a.get("mapping_provenance") or []))
                row = int(m.group(1)) if m else -1
                v = agr.get((sid, row)) if m else None
                marks.append((row, v))
            # rows split off by the annotator: mark of an assertion whose source words contain theirs
            texts = [str(a.get("source_text") or "") for a in A]
            for i, a in enumerate(A):
                row, v = marks[i]
                how = "both" if v else "qwen_only" if v is False else ""
                if v is None and sid in seen and texts[i]:
                    par = [marks[j][1] for j in range(len(A)) if j != i and marks[j][1] is not None and texts[i] in texts[j]]
                    if par:
                        how = "both" if any(par) else "qwen_only"
                g = a.get("gate") or {}
                gates[g.get("status", "")] += 1
                sig = str(g.get("flopo_signature") or "").split("|")[0]
                try:
                    dg = digest(a.get("source_statement_id"), i, a)
                except ValueError:      # an assertion the build also rejects (malformed relation): no record
                    dg = "invalid"
                wr.writerow([dg, name, sid, lang, row, how, g.get("status", ""), sig,
                             a.get("frequency_qualifier", ""), a.get("value_qualifier", ""), a.get("degree_qualifier", ""),
                             1 if a.get("developmental_stage_contexts") else 0, a.get("value_operator", ""),
                             a.get("normalization_status", ""), len(a.get("value_terms") or [])])
            U = d.get("unresolved_spans") or []
            for u in U:
                pend[(u.get("reason", ""), (u.get("transcribed_entity") or "").strip().lower(),
                      (u.get("transcribed_quality") or "").strip().lower())] += 1
            wd.writerow([name, sid, (d.get("taxon") or "").replace("\t", " "), d.get("taxon_rank", ""), d.get("taxon_family", ""), lang,
                         len(d.get("text") or ""), gates["accepted"], gates["review"], gates["blocked"], len(U),
                         len(d.get("source_statements") or [])])
    with gzip.open(OUT / f"{name}.pend.tsv.gz", "wt", encoding="utf-8", newline="") as fp:
        w = csv.writer(fp, delimiter="\t", quoting=csv.QUOTE_NONE, escapechar="\\", lineterminator="\n")
        w.writerow(["reason", "part", "quality", "n"])
        for (r, e, q), n in pend.most_common():
            w.writerow([r, e.replace("\t", " ").replace("\n", " "), q.replace("\t", " ").replace("\n", " "), n])
    print(name, "done", sum(pend.values()), "pending", flush=True)


main()
