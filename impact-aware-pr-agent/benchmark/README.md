# Benchmark Harness

This directory contains a small, deterministic benchmark harness for the
Impact-Aware PR Review Agent. It establishes an evaluation baseline for the
existing local-diff pipeline; it does not change analysis, routing, evidence,
or risk-scoring behavior.

## What it does

`run_benchmark.py` automatically runs every fixture case under `cases/`.
For each case, it reads the fixture repository and `change.diff`, invokes the
current review pipeline, and compares the resulting output with
`expected.json`.

The comparison covers changed entities, enabled routes, evidence sources, risk
level, and optional direct caller/callee assertions. It writes two generated
artifacts to `results/`:

- `latest.json` -- detailed machine-readable expected values, actual values,
  failures, and runtime for every case.
- `latest.md` -- a compact human-readable results table.

## Layout

```text
benchmark/
|- run_benchmark.py
|- cases/
|  `- <case_id>/
|      |- repo/          # small simulated repository
|      |- change.diff    # local unified diff to review
|      `- expected.json  # expected benchmark assertions
`- results/
   |- latest.json
   `- latest.md
```

## Cases

| Case | Scenario | Status expectation |
| --- | --- | --- |
| `001_payment_missing_test` | A changed payment source file has no related test in the fixture repo. | Contractual: pass. Verifies high-risk evidence and the legacy missing-test warning, without duplicate test-coverage evidence. |
| `002_payment_related_test_not_modified` | A changed payment source file has a related test, but the diff does not modify that test. | Contractual: pass. Verifies test-coverage evidence. |
| `003_utils_with_test_modified` | A changed utility source file and its related test are both included in the diff. | Contractual: pass. Verifies no test-coverage gap and low risk. |
| `004_docs_only` | The diff changes only documentation. | Contractual: pass. Verifies Python analysis collectors are skipped. |
| `005_duplicate_function_names` | Different files define the same function name; only one definition changes. | Allowed failure. Records the current same-name ambiguity in reference and call-graph behavior. |

The first four cases are contractual behavior and should pass. Case
`005_duplicate_function_names` is intentionally marked with `allow_failure`:
its failure is retained in the result output as a known limitation rather than
being treated as a behavior change to fix in this benchmark-only baseline.

## Current baseline

```text
5 total
4 passed
1 allowed failure
```

The allowed failure demonstrates that a caller for another same-named function
can be attributed to the changed entity. This is documented for visibility;
the benchmark does not alter the underlying analysis.

## Running the benchmark

From the project root:

```powershell
py -3.11 benchmark/run_benchmark.py
py -3.11 -m pytest
```

The benchmark command refreshes `benchmark/results/latest.json` and
`benchmark/results/latest.md`. The test command verifies the harness alongside
the existing project tests.

## Possible next steps

- Add more benchmark cases as new deterministic behaviors need coverage.
- Fix the duplicate-function-name ambiguity.
- Introduce a stable entity identity that includes module/file context.
- Add precision/recall metrics once there is enough labeled ground truth.
