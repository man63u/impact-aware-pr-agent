# Performance Probe Report

## Repository

- Repository: `django`
- Source: `https://github.com/django/django.git`
- Local path: `C:\Users\17320\AppData\Local\Temp\impact-aware-pr-agent-perf\django`
- Clone performed this run: yes
- Clone elapsed time: 21.160s
- Python files discovered: 2924
- Python files parsed: 2918
- Python files skipped by read/parse tolerance: 6
- Entities discovered for sampling: 30241

## Build Call Graph Baseline

- `build_call_graph(repo_root)`: 25.541s
- Call graph edges produced: 168367

## Entity Call Graph Hot Path

- `find_call_graph_for_entity(...)` sample count: 5
- Total entity call-graph time: 131.849s
- Average entity call-graph time: 26.370s
- Observed pattern: all sampled calls are similar in cost, consistent with repeated full-repository scans

| Entity | File | Cross-file callers | Callers | Callees | Time |
| --- | --- | ---: | ---: | ---: | ---: |
| `BlockNode.super` | `django/template/loader_tags.py` | 1663 | 1664 | 5 | 26.662s |
| `QuerySet.annotate` | `django/db/models/query.py` | 1276 | 1280 | 2 | 25.693s |
| `reverse` | `django/urls/base.py` | 1273 | 1275 | 20 | 28.496s |
| `join` | `django/template/defaultfilters.py` | 1167 | 1171 | 6 | 27.629s |
| `QuerySet.order_by` | `django/db/models/query.py` | 1079 | 1084 | 4 | 23.368s |

## Reference Finder Samples

- `find_references(...)` sample count: 8
- Total reference-finder time for sample: 151.997s
- Average reference-finder time per entity: 19.000s

| Entity | File | References | Time |
| --- | --- | ---: | ---: |
| `render` | `django/shortcuts.py` | 637 | 17.882s |
| `BaseDatabaseCreation.deserialize_db_from_string` | `django/db/backends/base/creation.py` | 4 | 20.571s |
| `truncatechars` | `django/template/defaultfilters.py` | 0 | 20.881s |
| `AggregateTestCase.test_nonfield_annotation` | `tests/aggregation/tests.py` | 0 | 18.540s |
| `DeleteLockingTest.test_concurrent_delete` | `tests/delete_regress/tests.py` | 0 | 18.167s |
| `OtherModelTests.test_ordering_allows_registered_lookups` | `tests/invalid_models_tests/test_models.py` | 0 | 18.404s |
| `RouterModelArgumentTestCase.test_m2m_collection` | `tests/multiple_database/tests.py` | 0 | 18.873s |
| `SimpleTemplateResponseTest.test_repickling` | `tests/template_tests/test_response.py` | 0 | 18.679s |

## Design Estimate Check

- Design-doc assumption under review: about 10s for ~2000 Python files.
- This run measured 2924 Python files with real repository code.
- Single `build_call_graph(repo_root)` baseline: 25.541s.
- Five entity-level `find_call_graph_for_entity(...)` calls: 131.849s total, 26.370s average.
- Eight `find_references(...)` calls: 151.997s total, 19.000s average.
- Combined hot-path measured time for these samples: 283.846s.
- Conclusion: original estimate is optimistic for this measured hot path.

## Small-Sample Contrast

- Previous small-sample probe: psf/requests, 37 Python files, combined measured time 2.308s.
- This rerun uses the Django target by default so the result is based on a thousand-file-scale repository rather than the previous small sample.

## Skipped Files

- `tests/auth_tests/test_auth_backends.py: SyntaxError`
- `tests/deprecation/test_deprecate_posargs.py: SyntaxError`
- `tests/expressions/tests.py: SyntaxError`
- `tests/migrations/migrations_test_apps/with_generic_model/models.py: SyntaxError`
- `tests/template_tests/tests.py: SyntaxError`
- `tests/test_runner_apps/tagged/tests_syntax_error.py: SyntaxError`
