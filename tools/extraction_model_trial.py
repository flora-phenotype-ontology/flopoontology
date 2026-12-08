#!/usr/bin/env python3
"""Trial: do several transcription models, and their agreement, give better phenotype statements?

The flora pipeline's first step is a model transcription of each treatment into statements
(``flopo2.ingest.flora_llm``, Qwen so far). This trial runs the same prompt with other models on
a sample of treatments that Opus transcribed independently for the gold sample of 15 November
(``curation/opus-review-2026-11-15/batches/gold*``, a different prompt and no pipeline), and
measures each model, and each level of agreement between models, against Opus.

Opus is a reference, not a hand-checked truth: a statement no model shares with Opus may still be
right. ``human-check.tsv`` lists statements for a botanist to judge.

    python -m tools.extraction_model_trial pick --n 200
    python -m tools.extraction_model_trial transcribe --name qwen --model qwen3.8-27b \\
        --base-url http://127.0.0.1:8300/v1 --key-file ~/tmp/qwen.key --workers 32
    python -m tools.extraction_model_trial score
"""

from __future__ import annotations

import argparse
import collections
import csv
import glob
import json
import random
import re
from pathlib import Path

from flopo2.ingest import flora_llm
from flopo2.ingest.external import CORPORA_DIR

OUT = Path("curation/extraction-model-trial-2026-11-29")
GOLD = Path("curation/opus-review-2026-11-15/batches")
_WORD = re.compile(r"[a-z]+")
_STOP = {"of", "the", "a", "an", "and", "on", "in", "at", "with", "to", "whole", "plant", "s"}


def _segments_file(source: str) -> Path:
    for path in (CORPORA_DIR / source / f"{source}-segments.jsonl", CORPORA_DIR / source / "raw" / f"{source}-segments.jsonl"):
        if path.exists():
            return path
    raise FileNotFoundError(f"no segments file for {source}")


def pick(n: int, seed: int) -> None:
    items = []
    for answer in sorted(GOLD.glob("gold*/[0-9]*.answer.json")):
        batch = json.loads(answer.with_name(answer.name.replace(".answer", "")).read_text(encoding="utf-8"))
        flora = {b["id"]: b["flora"] for b in batch}
        for row in json.loads(answer.read_text(encoding="utf-8")):
            if row.get("id") in flora and row.get("rows") and flora[row["id"]] != "saudi-collenette":  # own pipeline
                items.append({"id": row["id"], "flora": flora[row["id"]], "rows": row["rows"]})
    rng = random.Random(seed)
    by_flora = collections.defaultdict(list)
    for item in items:
        by_flora[item["flora"]].append(item)
    picked = []
    while len(picked) < n and any(by_flora.values()):  # round robin over the floras
        for flora in sorted(by_flora):
            if by_flora[flora] and len(picked) < n:
                picked.append(by_flora[flora].pop(rng.randrange(len(by_flora[flora]))))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "sample.json").write_text(json.dumps(picked, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(picked)} treatments from {len({p['flora'] for p in picked})} floras, "
          f"{sum(len(p['rows']) for p in picked)} Opus statements")


def transcribe(name: str, model: str, base_url: str, key_file: str, workers: int, thinking: bool) -> None:
    sample = json.loads((OUT / "sample.json").read_text(encoding="utf-8"))
    by_flora = collections.defaultdict(list)
    for item in sample:
        by_flora[item["flora"]].append(item["id"])
    folder = OUT / name
    folder.mkdir(parents=True, exist_ok=True)
    for flora, ids in sorted(by_flora.items()):
        out = folder / f"{flora}.jsonl"
        done = set()
        if out.exists():
            for line in out.open(encoding="utf-8"):
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if "error" not in row:
                    done.add(row["source_id"])
        todo = [i for i in ids if i not in done]
        if todo:
            flora_llm.run_transcription(flora, segments_path=_segments_file(flora), out_path=out, base_url=base_url,
                                        model=model, key_file=key_file, workers=workers, thinking=thinking, only=todo)


def _norm(word: str) -> str:
    word = word.lower()
    for end, repl in (("ies", "y"), ("ves", "f"), ("ses", "s"), ("s", "")):
        if word.endswith(end) and len(word) > len(end) + 2:
            return word[: -len(end)] + repl
    return word


def _words(text: str) -> frozenset[str]:
    return frozenset(_norm(w) for w in _WORD.findall(str(text or "").lower()) if w not in _STOP)


def _model_statements(path: Path) -> dict[str, list[tuple]]:
    out = collections.defaultdict(list)
    if not path.exists():
        return out
    for line in path.open(encoding="utf-8"):
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        for p in record.get("phenotypes") or []:
            out[record["source_id"]].append((_words(p.get("entity_en")), _words(p.get("quality_en")),
                                             bool((p.get("qualifiers") or {}).get("negated")), p))
    return out


def _gold_statements(item: dict) -> list[tuple]:
    rows = []
    for r in item["rows"]:
        part = " ".join([r.get("place") or "", r.get("part") or "", *(r.get("part_of") or [])])
        rows.append((_words(part), _words(r.get("quality")), bool(r.get("negated")), r))
    return rows


def _same(a: tuple, b: tuple) -> bool:
    """Same statement: the quality words agree and the part words overlap (or both name only the
    whole plant, whose words are stop words)."""

    return bool(a[1]) and a[1] == b[1] and (bool(a[0] & b[0]) or not (a[0] or b[0])) and a[2] == b[2]


def score(models: list[str]) -> None:
    sample = json.loads((OUT / "sample.json").read_text(encoding="utf-8"))
    found = {m: {} for m in models}
    for m in models:
        for path in (OUT / m).glob("*.jsonl"):
            found[m].update(_model_statements(path))
    totals = {m: collections.Counter() for m in models}
    agreement = collections.defaultdict(collections.Counter)  # k models agree -> matches Opus?
    human = []
    covered = [item for item in sample if all(item["id"] in found[m] for m in models)]
    for item in covered:
        gold = _gold_statements(item)
        for m in models:
            mine = found[m][item["id"]]
            totals[m]["statements"] += len(mine)
            totals[m]["match opus"] += sum(any(_same(s, g) for g in gold) for s in mine)
            totals[m]["opus found"] += sum(any(_same(g, s) for s in mine) for g in gold)
            totals[m]["opus"] += len(gold)
        for m in models:
            for s in found[m][item["id"]]:
                k = sum(any(_same(s, t) for t in found[o][item["id"]]) for o in models)
                hit = any(_same(s, g) for g in gold)
                agreement[k][hit] += 1
                if m == models[0] and not hit and len(human) < 400:
                    human.append((item["id"], k, s[3].get("entity_en"), s[3].get("quality_en"), s[3].get("source_en")))
    lines = [f"{len(covered)} treatments transcribed by every model ({', '.join(models)})", ""]
    lines.append("model | statements | share matching Opus | share of Opus found")
    for m in models:
        t = totals[m]
        lines.append(f"{m} | {t['statements']} | {t['match opus'] / max(1, t['statements']):.0%} | {t['opus found'] / max(1, t['opus']):.0%}")
    lines += ["", "statement found by k models | statements | share matching Opus"]
    for k in sorted(agreement):
        c = agreement[k]
        lines.append(f"{k} | {c[True] + c[False]} | {c[True] / max(1, c[True] + c[False]):.0%}")
    (OUT / "score.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    random.Random(1).shuffle(human)
    with (OUT / "human-check.tsv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(["treatment", "models agreeing", "part", "quality", "source words", "right? (yes/no)", "note"])
        writer.writerows(row + ("", "") for row in human[:60])


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["pick", "transcribe", "score"])
    parser.add_argument("--n", type=int, default=200)
    parser.add_argument("--seed", type=int, default=20261129)
    parser.add_argument("--name")
    parser.add_argument("--model")
    parser.add_argument("--base-url")
    parser.add_argument("--key-file")
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument("--thinking", action="store_true")
    parser.add_argument("--models", default="deepseek,glm,qwen", help="score: the transcriptions to compare")
    args = parser.parse_args(argv)
    if args.action == "pick":
        pick(args.n, args.seed)
    elif args.action == "transcribe":
        transcribe(args.name, args.model, args.base_url, args.key_file, args.workers, args.thinking)
    else:
        score(args.models.split(","))


if __name__ == "__main__":
    main()
