"""Apply the ovary-position fixes of 2026-11-30 to annotation records made before them.

    python -m flopo2.verify.apply_ovary_position local-corpora/*/derived/*-annotated.jsonl          # count only
    python -m flopo2.verify.apply_ovary_position --write-suffix .ovary <files>                     # write copies

1. "ovary 1/2 inferior", "less than 1/2 superior": half-inferior (flopo2.annotation.ovary_position).
2. A sub- word the transcription gave in English but the source prints in its own language
   ("ovaire subinfère" read as subinferior) was left without its qualifier: value_qualifier becomes
   approximately, with the source's sub- word as the cue (the annotator does this since 2026-11-30).
"""

from __future__ import annotations

import argparse
import collections
import json
import re
from pathlib import Path

from flopo2.annotation import ovary_position

SUB = re.compile(r"\bsub-?\w+", re.IGNORECASE)


def fix_sub(assertion: dict, text: str) -> bool:
    if assertion.get("po_id") != ovary_position.OVARY or (assertion.get("value_qualifier") or "exact") != "exact":
        return False
    if not any("('sub-' pattern)" in p for p in assertion.get("mapping_provenance") or []):
        return False
    if assertion.get("modality_start") is not None:
        return False
    start, end = assertion.get("source_start"), assertion.get("source_end")
    if start is None or end is None or not text:
        return False
    found = SUB.search(text, start, end)
    if not found:
        return False
    assertion.update(value_qualifier="approximately", modality_text=found.group(0), modality_start=found.start(),
                     modality_end=found.end())
    if assertion.get("phenotype_class_iri"):
        from flopo2.owl.annotation_class import annotation_class_iri

        assertion["phenotype_class_iri"] = annotation_class_iri(assertion)
    return True


def run(paths: list[Path], suffix: str | None) -> dict:
    counts: collections.Counter = collections.Counter()
    examples: list = []
    for path in paths:
        out = open(str(path) + suffix, "w", encoding="utf-8") if suffix else None
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                record = json.loads(line)
                text = record.get("text") or record.get("segment_text") or ""
                for assertion in record.get("assertions", []):
                    if ovary_position.apply(assertion):
                        counts["half-inferior"] += 1
                        examples.append([path.parts[-3], "half-inferior", assertion["source_text"]])
                    if fix_sub(assertion, text):
                        counts["sub- approximately"] += 1
                        examples.append([path.parts[-3], "approximately", assertion["source_text"]])
                if out:
                    out.write(json.dumps(record, ensure_ascii=False) + "\n")
        if out:
            out.close()
    return {"counts": dict(counts), "examples": examples}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--write-suffix", help="write each file with this suffix added; omit to count only")
    args = parser.parse_args()
    result = run(args.files, args.write_suffix)
    print(json.dumps(result["counts"], indent=1))
    for row in result["examples"][:60]:
        print(*row, sep="\t")


if __name__ == "__main__":
    main()
