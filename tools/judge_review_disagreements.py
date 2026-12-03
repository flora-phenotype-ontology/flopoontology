#!/usr/bin/env python3
"""Blind judging of the items on which two review rounds disagree.

``prepare`` takes two review folders of ``tools/llm_candidate_review.py`` (same batches, different
models), keeps the items whose decision or cited identifiers differ, shuffles which answer is A
and which is B, and writes judge batches (queues ``judge_values`` ...) plus a key that says who
wrote A. ``run`` is the ordinary review runner on those queues. ``score`` reads the verdicts with
the key and counts how often each round was right; ``sample`` writes items for a human check.

    python -m tools.judge_review_disagreements prepare \\
        --first curation/opus-review-2026-11-23 --second curation/deepseek-review-2026-11-27/clean \\
        --out curation/deepseek-review-2026-11-27/judge
    python -m tools.llm_candidate_review run --queues judge_values,judge_bearers,judge_patterns \\
        --model opus --out curation/deepseek-review-2026-11-27/judge --workers 8
    python -m tools.judge_review_disagreements score --out curation/deepseek-review-2026-11-27/judge
"""

from __future__ import annotations

import argparse
import collections
import csv
import json
import random
import re
from pathlib import Path

QUEUES = ("values", "bearers", "patterns")
BATCH = 12
_ID = re.compile(r"\b([A-Z]+)[_:](\d{5,})")


def _ids(answer: dict) -> list[str]:
    return sorted(set(f"{p}_{n}" for p, n in _ID.findall(f"{answer.get('target')} {answer.get('parent')}")))


def _key(item: dict) -> str:
    return str(item.get("word") or item.get("id") or "")


def prepare(first: Path, second: Path, out: Path, seed: int) -> None:
    rng = random.Random(seed)
    key_rows = []
    for queue in QUEUES:
        items = []
        for answer_file in sorted((second / "batches" / queue).glob("*.answer.json")):
            first_file = first / "batches" / queue / answer_file.name
            batch_file = first / "batches" / queue / answer_file.name.replace(".answer", "")
            if not first_file.exists() or not batch_file.exists():
                continue
            inputs = {_key(x): x for x in json.loads(batch_file.read_text(encoding="utf-8"))}
            firsts = {_key(x): x for x in json.loads(first_file.read_text(encoding="utf-8"))}
            for b in json.loads(answer_file.read_text(encoding="utf-8")):
                k = _key(b)
                a = firsts.get(k)
                if not a or k not in inputs:
                    continue
                if a.get("decision") == b.get("decision") and _ids(a) == _ids(b):
                    continue
                swap = rng.random() < 0.5
                pair = (b, a) if swap else (a, b)
                strip = lambda x: {f: v for f, v in x.items() if f not in ("word", "id", "confidence")}  # noqa: E731
                key = f"{queue}:{k}"
                items.append({"key": key, "item": inputs[k], "answer_A": strip(pair[0]), "answer_B": strip(pair[1])})
                key_rows.append({"key": key, "A": "second" if swap else "first",
                                 "first_decision": a.get("decision"), "second_decision": b.get("decision"),
                                 "kind": "decision" if a.get("decision") != b.get("decision") else "identifier"})
        rng.shuffle(items)
        folder = out / "batches" / f"judge_{queue}"
        folder.mkdir(parents=True, exist_ok=True)
        for number, start in enumerate(range(0, len(items), BATCH)):
            (folder / f"{number:04d}.json").write_text(
                json.dumps(items[start:start + BATCH], ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"judge_{queue}: {len(items)} items, {-(-len(items) // BATCH)} batches")
    (out / "key.json").write_text(json.dumps({"first": str(first), "second": str(second), "items": key_rows},
                                             ensure_ascii=False, indent=1), encoding="utf-8")


def _verdicts(out: Path) -> dict[str, dict]:
    found = {}
    for answer_file in sorted((out / "batches").glob("judge_*/*.answer.json")):
        for v in json.loads(answer_file.read_text(encoding="utf-8")):
            found[str(v.get("key"))] = v
    return found


def score(out: Path) -> None:
    key = json.loads((out / "key.json").read_text(encoding="utf-8"))
    verdicts = _verdicts(out)
    table = collections.defaultdict(collections.Counter)
    for row in key["items"]:
        v = verdicts.get(row["key"])
        if not v:
            table[row["key"].split(":")[0]]["not judged"] += 1
            continue
        verdict = str(v.get("verdict"))
        winner = {"A": row["A"], "B": "first" if row["A"] == "second" else "second"}.get(verdict, verdict)
        table[row["key"].split(":")[0]][winner] += 1
        table["all"][winner] += 1
    print(f"first = {key['first']}\nsecond = {key['second']}")
    for queue, counts in table.items():
        print(queue, dict(counts))


def sample(out: Path, size: int, seed: int) -> None:
    """A table for a human: the item, both answers (blind), an empty column for the verdict."""

    batches = {}
    for batch in sorted((out / "batches").glob("judge_*/[0-9]*.json")):
        if batch.name.count(".") == 1:
            for item in json.loads(batch.read_text(encoding="utf-8")):
                batches[item["key"]] = item
    picked = random.Random(seed).sample(sorted(batches), min(size, len(batches)))
    path = out / "human-check.tsv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(["key", "examples", "A decision", "A target", "B decision", "B target", "your verdict (A/B/both/neither)", "note"])
        for k in picked:
            item = batches[k]
            examples = item["item"].get("examples") or item["item"].get("text") or ""
            examples = "; ".join(examples[:4]) if isinstance(examples, list) else str(examples)[:300]
            writer.writerow([k, examples, item["answer_A"].get("decision"), item["answer_A"].get("target"),
                             item["answer_B"].get("decision"), item["answer_B"].get("target"), "", ""])
    print(f"{len(picked)} items in {path}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["prepare", "score", "sample"])
    parser.add_argument("--first", type=Path)
    parser.add_argument("--second", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=20261128)
    parser.add_argument("--size", type=int, default=30)
    args = parser.parse_args(argv)
    if args.action == "prepare":
        prepare(args.first, args.second, args.out, args.seed)
    elif args.action == "score":
        score(args.out)
    else:
        sample(args.out, args.size, args.seed)


if __name__ == "__main__":
    main()
