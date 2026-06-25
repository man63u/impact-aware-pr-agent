"""Fail CI when benchmark results contain non-allowed failures."""

from __future__ import annotations

import json
import sys
from pathlib import Path


DEFAULT_RESULTS_PATH = Path("benchmark/results/latest.json")


def main(argv: list[str]) -> int:
    results_path = Path(argv[1]) if len(argv) > 1 else DEFAULT_RESULTS_PATH

    try:
        payload = json.loads(results_path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        print(f"Benchmark results not found: {results_path}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"Benchmark results are not valid JSON: {results_path}: {exc}", file=sys.stderr)
        return 2

    summary = payload.get("summary", {})
    failed = int(summary.get("failed", 0))
    allowed_failures = int(summary.get("allowed_failures", 0))
    blocking_failures = failed - allowed_failures

    print(
        "Benchmark summary: "
        f"total={summary.get('total', 0)} "
        f"passed={summary.get('passed', 0)} "
        f"failed={failed} "
        f"allowed_failures={allowed_failures}"
    )

    if blocking_failures > 0:
        print(f"Benchmark gate failed: {blocking_failures} non-allowed failure(s).", file=sys.stderr)
        return 1

    print("Benchmark gate passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
