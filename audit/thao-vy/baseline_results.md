# Baseline and independent test results

## Baseline identity and safe target

The production source under test is baseline `7e1b7a6a55cf4fd45c0677365bd8f818dd997113`. No production files were changed. All completed database-backed test runs explicitly set `DATABASE_URL` to the disposable database `srems_audit_thao_vy` at `127.0.0.1:55432`; the verified session was role `srems_audit_thao_vy`. The test fixture resets tables, so the disposable target was confirmed before execution. No command targeted the cluster on port 5432.

The test command form for the final run was:

```sh
PYTHONPATH=.:/tmp/auditthao \
DATABASE_URL="$AUDIT_DATABASE_URL" \
/usr/bin/time -f 'ELAPSED=%e sec' timeout --signal=TERM 300s \
  .venv/bin/python -X faulthandler -m pytest -vv -s -p timeout_plugin \
  --ignore=tests/audit_thao_vy
```

`AUDIT_DATABASE_URL` must resolve only to the disposable database above. The recorded invocation supplied its literal DSN to the process; it is omitted here and in evidence summaries to keep credentials out of audit artifacts. The external watchdog hook in `/tmp/auditthao/timeout_plugin.py` imposed 15 seconds per test and dumps all-thread stacks through `faulthandler`; the outer process timeout was 300 seconds. No timeout fired.

## Collection and baseline runs

Collection command (explicit audit `DATABASE_URL`, with audit tests excluded to isolate the repository baseline):

```sh
PYTHONPATH=. DATABASE_URL="$AUDIT_DATABASE_URL" \
  .venv/bin/python -X faulthandler -m pytest --collect-only -q \
  --ignore=tests/audit_thao_vy
```

It collected **89 existing tests in 1.41 seconds**. The original 12-test independent slice preceded the final test-quality edits. The 13th original independent case, a positive control, ran separately. Phase B later added 41 Python cases and a separate browser harness. Collection log: `evidence/collection.log`.

| Run | Result | Pytest time | Shell elapsed | Notes |
|---|---:|---:|---:|---|
| Initial complete baseline | 88 passed, 1 failed | 60.81 s | 104.77 s | PERF-5 expected 105 active requests but observed 100. |
| PERF-5 isolated diagnostic | 1 passed | 1.23 s | 13.42 s | Diagnostic showed 90 hall + 15 car calls, 105 active, backlog count 5. |
| Complete baseline rerun | 89 passed | 14.57 s | 35.58 s | No watchdog event. |
| Final bounded baseline | 89 passed | 13.88 s | 27.30 s | Faulthandler and 15-second per-test watchdog enabled. |
| VT-21 isolated | 1 passed | 0.61 s | 13.62 s | Completed against audit DB with faulthandler; earlier hang on a deliberately unavailable safety DSN was environmental/test invocation behavior, not a reproduced product failure. |

Final baseline counts: **89 passed, 0 failed, 0 skipped, 0 errored, 0 timed out, 0 unexecuted**. The one initial PERF-5 discrepancy did not reproduce in isolation or either full rerun. It is recorded as transient/order-sensitive test behavior, not a confirmed product defect. The VT-21 hang likewise did not reproduce on the properly configured audit database.

## Independent tests

Command (same explicit disposable DB, 180-second outer limit, faulthandler and 15-second per-test watchdog):

```sh
PYTHONPATH=.:/tmp/auditthao \
DATABASE_URL="$AUDIT_DATABASE_URL" \
timeout --signal=TERM 180s .venv/bin/python -X faulthandler -m pytest -vv -s \
  -p timeout_plugin tests/audit_thao_vy/test_emergency_door_regressions.py
```

Result: **12 tests: 6 passed, 6 failed as expected, 0 skipped, 0 errored, 0 timed out**; pytest 5.09 seconds, shell elapsed 19.23 seconds. The six assertion failures are two independent paths (simulator and API) for each of three SRS violations; the assertions are deliberately written to fail on the observed nonconforming behavior. Six non-defect checks passed, covering obstruction, repeated triggers, lifecycle/recovery, concurrent fire/stuck recovery, fail-closed behavior, and unauthenticated medical override.

Quality-gate follow-up: the invalid-floor API assertion was changed to assert only that the door remains closed/not OPEN, because FR-1.16 does not prescribe an HTTP status code. The saved API failure log records HTTP 200 and `door_state="OPEN"` at floor 31, so the evidence still shows the same violation. The DB was unavailable at the first quality gate. Phase B later ran the adjusted assertion and reproduced the OPEN state under the verified DB configuration. A new simulator-only valid-floor positive-control test passed separately: **1 passed in 4.63 seconds**. Its log is `evidence/fr116_valid_floor_control.log`. An earlier attempt at an API positive control with the DB unavailable timed out at the external 20-second bound and is an environment limitation, not a product result; the unnecessary API positive-control test was replaced with the direct simulator control.

## Evidence and classification

- Complete logs: `evidence/collection.log`, `evidence/full_suite.log`, `evidence/full_suite_final.log`, `evidence/independent_regressions_final.log`, `evidence/perf5_diagnostic.log`, and `evidence/vt21_isolated.log`. Supplemental targeted logs are `evidence/fr116_valid_floor_control.log` and `evidence/dc3_active_request_precondition.log`; the unavailable-DB API probe is separately documented in `evidence/api_control_unavailable.log`.
- Per-test and category counts: `test_results.csv`.
- The three assertion-failure groups are reproduced software-stub defects, not environment or fixture failures. API cases used the real isolated audit DB and authenticated Admin path where required.
- Initial PERF-5 discrepancy is a non-reproduced flaky/order-sensitive observation. Earlier VT-21 waiting with an unavailable DB endpoint is not counted as a test failure.
- The earlier baseline stage used WSL without Node.js. Phase B later built and ran frontend checks as described below. Physical elevator behavior was outside scope.

## Phase B targeted execution

The baseline suite was not repeated. Phase B reconstructed the isolated 55432 database, then ran the Floor 8 case alone before the grouped acceptance checks. Every pytest invocation verified the TCP host, port, database and role and exported `DATABASE_URL` explicitly. The runner used a 50-second outer timeout, a 5-second kill grace and a 12-second faulthandler dump threshold.

| Run | Result | Evidence |
|---|---|---|
| Floor 8 isolated | 1 assertion failure, independently rerun in later groups | [Log](evidence/phase_b_stuck_medical.log) |
| Initial simulator slice | 13 passed, 15 assertion failures, 1 deselected | Historical iteration |
| First combined slice | 17 passed, 21 assertion failures | Historical iteration |
| Submission set | **42 cases, 20 passed, 22 assertion failures**, no errors, skips, or timeouts. Includes 41 new tests (20 pass, 21 fail) and the previously edited invalid-floor API assertion (fail). | [Log](evidence/phase_b_submission.log) |
| Frontend | 9 existing Node contract tests passed. TypeScript and Vite build passed on a Windows-drive scratch copy. One headless Chrome smoke run recorded browser observations separately. | [Build](evidence/phase_b_frontend.log) · [Browser](evidence/phase_b_browser.log) |

Counts use parametrized cases and are per run. The first combined run's Technician audit assertion filtered by incident ID and missed a role-denial entry recorded at the dashboard-operation level. The submission run queries the authenticated actor's audit rows too, and the test passed. The submission run took 6.43 seconds in pytest. The 22 failures are reproduced acceptance mismatches grouped in the [defect reports](bug_reports.md).
