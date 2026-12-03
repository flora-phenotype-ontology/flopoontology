#!/usr/bin/env python3
"""A reviewer on the agy plan (Gemini), callable like the Claude Code client.

``tools/llm_candidate_review.py`` runs ``<command> -p --model M --tools ... --output-format json``
with the prompt on stdin and reads one JSON envelope. This script passes the prompt to
``agy-auto -p`` in plan mode (reads and searches, no edits) in the current directory and turns
agy's JSON into the envelope the runner expects.

    cd <clean checkout> && python -m tools.llm_candidate_review run --command /path/to/agy_review_agent.py \\
        --model gemini-4-argon-high --queues judge_values --out <folder> --workers 4
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time

TIMEOUT = 3000


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("-p", action="store_true")
    parser.add_argument("--model", default="gemini-4-argon-high")
    parser.add_argument("--tools", default="")
    parser.add_argument("--output-format", default="json")
    args = parser.parse_args(argv)
    prompt = sys.stdin.read()
    started = time.time()
    envelope: dict = {"is_error": False, "subtype": "success", "modelUsage": {args.model: {}}, "total_cost_usd": 0.0}
    try:
        done = subprocess.run(
            ["agy-auto", "-p", prompt, "--model", args.model, "--mode", "plan", "--output-format", "json",
             "--print-timeout", f"{TIMEOUT}s"],
            capture_output=True, text=True, timeout=TIMEOUT + 120, check=False)
        last = [line for line in done.stdout.splitlines() if line.startswith("{")]
        answer = json.loads(last[-1]) if last else {}
        if answer.get("status") != "SUCCESS":
            raise RuntimeError(answer.get("error") or (done.stdout + done.stderr)[-600:])
        envelope["result"] = answer.get("response") or ""
        envelope["num_turns"] = answer.get("num_turns")
        envelope["modelUsage"][args.model] = answer.get("usage") or {}
    except Exception as exc:  # noqa: BLE001
        envelope.update({"is_error": True, "subtype": "error", "result": f"{type(exc).__name__}: {exc}"})
    envelope["duration_ms"] = int((time.time() - started) * 1000)
    print(json.dumps(envelope, ensure_ascii=False))
    sys.exit(1 if envelope["is_error"] else 0)


if __name__ == "__main__":
    main()
