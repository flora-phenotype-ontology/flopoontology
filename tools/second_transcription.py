#!/usr/bin/env python3
"""A second transcription of every finished flora by another model, for a confidence mark.

The extraction trial (``tools/extraction_model_trial.py``, 3 Dec 2026) found that a Qwen
statement which GLM-5.3-Flash also finds matches the Opus reference in 77 % of cases, one GLM
does not find in 15 %. This tool transcribes every treatment of the finished floras
(``local-corpora/run-logs/done``) with the same prompt into ``local-corpora/<flora>/raw/<flora>-glm.jsonl``,
next to ``<flora>-qwen.jsonl``. Comparing the two is a later step.

The server is an ORIX freecycle job that can be preempted at any time, so the work goes in chunks:
before each chunk the server is asked whether it is up, and the tool exits with 75 when it is not
(``tools/orix/glm_second_run.sh`` then waits for the job to come back). Answers with an error are
asked again on the next pass.

    FLOPO_LLM_EXTRA_BODY='{"thinking_token_budget": 3000, "max_tokens": 12000}' \\
      python -m tools.second_transcription run --base-url http://127.0.0.1:8402/v1 --key-file KEY
    python -m tools.second_transcription status
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

from flopo2.ingest import flora_llm
from flopo2.ingest.external import CORPORA_DIR

NAME, MODEL = "glm", "glm-5.3-flash"
DONE = Path("local-corpora/run-logs/done")


def _segments(flora: str) -> Path | None:
    for path in (CORPORA_DIR / flora / f"{flora}-segments.jsonl", CORPORA_DIR / flora / "raw" / f"{flora}-segments.jsonl"):
        if path.exists():
            return path
    return None


def _ids(path: Path, ok_only: bool) -> set[str]:
    found = set()
    if path.exists():
        for line in path.open(encoding="utf-8"):
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not ok_only or "error" not in row:
                found.add(row["source_id"])
    return found


def floras() -> list[tuple[str, Path, Path, list[str]]]:
    """(flora, segments, output, ids still to do), smallest flora first."""

    out = []
    for flora in sorted(p.name for p in DONE.iterdir()):
        seg = _segments(flora)
        if seg is None:
            continue
        ids = list(dict.fromkeys(json.loads(line)["source_id"] for line in seg.open(encoding="utf-8")))
        target = CORPORA_DIR / flora / "raw" / f"{flora}-{NAME}.jsonl"
        done = _ids(target, ok_only=True)
        out.append((flora, seg, target, [i for i in ids if i not in done]))
    return sorted(out, key=lambda f: len(f[3]))


def _up(base_url: str, key_file: str) -> bool:
    key = Path(key_file).expanduser().read_text().strip()
    request = urllib.request.Request(base_url.rstrip("/") + "/models", headers={"Authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status == 200
    except Exception:  # noqa: BLE001
        return False


def run(base_url: str, key_file: str, workers: int, chunk: int) -> int:
    for flora, seg, target, todo in floras():
        for start in range(0, len(todo), chunk):
            if not _up(base_url, key_file):
                print(f"server is not up; stopping before {flora} {start}/{len(todo)}", file=sys.stderr)
                return 75
            flora_llm.run_transcription(flora, segments_path=seg, out_path=target, base_url=base_url, model=MODEL,
                                        key_file=key_file, workers=workers, only=todo[start:start + chunk])
    left = sum(len(f[3]) for f in floras())
    print(f"pass done; {left} treatments still without an answer", file=sys.stderr)
    return 0 if left == 0 else 76


def status() -> int:
    total = left = 0
    for flora, _seg, _target, todo in floras():
        n = len(_ids(_seg, ok_only=False))
        total += n
        left += len(todo)
        if todo:
            print(f"{flora}: {n - len(todo)}/{n}")
    print(f"ALL: {total - left}/{total} transcribed by {MODEL}, {left} left")
    return 0 if left == 0 else 1


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["run", "status"])
    parser.add_argument("--base-url")
    parser.add_argument("--key-file")
    parser.add_argument("--workers", type=int, default=128)
    parser.add_argument("--chunk", type=int, default=2000)
    args = parser.parse_args(argv)
    sys.exit(run(args.base_url, args.key_file, args.workers, args.chunk) if args.action == "run" else status())


if __name__ == "__main__":
    main()
