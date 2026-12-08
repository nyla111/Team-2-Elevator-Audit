# Evidence and reproduction

These files record the existing executions. The 42-case submission log is the reference for Phase B. Separate captures preserve the initial PERF-5 discrepancy, isolated controls, and browser result.

| Log | Recorded result |
|---|---|
| [Collection](collection.log) | 89 baseline tests collected. |
| [Initial baseline](full_suite.log) | 88 passed and a transient PERF-5 failure. |
| [Final baseline](full_suite_final.log) | 89 passed, 13.88 s pytest time. |
| [PERF-5 diagnostic](perf5_diagnostic.log) | Passed with 105 active requests and backlog count 5. |
| [VT-21 isolated](vt21_isolated.log) | Passed against the verified database. |
| [Independent regression run](independent_regressions_final.log) | 6 passed, 6 assertion failures across three defects. |
| [Valid-floor OPEN control](fr116_valid_floor_control.log) | 1 simulator case passed. |
| [Unavailable database attempt](api_control_unavailable.log) | Historical timeout before a pytest result. |
| [Fire precondition](dc3_active_request_precondition.log) | Targeted run summary confirms ASSIGNED before FIRE and QUEUED afterwards. |
| [Floor 8 medical/stuck run](phase_b_stuck_medical.log) | Isolated reproduction of movement, arrival and OPEN. |
| [Phase B submission](phase_b_submission.log) | 20 passed and 22 assertion failures, 6.43 s pytest time. |
| [Frontend contracts and build](phase_b_frontend.log) | Nine passed and successful TypeScript/Vite build from a Windows-drive copy. |
| [Chrome observation](phase_b_browser.log) | One 211 ms send-to-alert sample and missing in-cabin notice. |

## Run a selected Python case

Restore a disposable database with the audit identity documented in the [environment report](../environment_report.md). Set `AUDIT_DATABASE_URL` privately. The session fixture resets tables. Add a node selector from the [defect reports](../bug_reports.md) as the value of `audit_node`. Use quoted selectors, including any brackets, when selecting a parameterized case.

```bash
(
  set -e
  export DATABASE_URL="${AUDIT_DATABASE_URL:?Supply the private disposable audit DSN}"
  export PGCONNECT_TIMEOUT=4
  identity=$(psql -X "$DATABASE_URL" -Atc 'select current_database(),host(inet_server_addr()),inet_server_port(),current_user')
  test "$identity" = 'srems_audit_thao_vy|127.0.0.1|55432|srems_audit_thao_vy'
  PYTHONPATH=. timeout --signal=TERM --kill-after=5 50s \
    .venv/bin/python -X faulthandler -m pytest -o faulthandler_timeout=12 \
    -ra -vv -s --tb=short "${audit_node:?Set audit_node to the quoted test selector}"
)
```

The recorded Phase B submission used `tests/audit_thao_vy/test_phase_b_emergency.py` plus `tests/audit_thao_vy/test_emergency_door_regressions.py::test_fr116_api_does_not_acknowledge_open_at_invalid_floor` as its two selectors.

## Browser smoke

Build a Windows-drive scratch copy of `frontend/` with Node 24 and the locked dependencies (`npm ci --ignore-scripts`, `npm run build`). Use the verified disposable database and fresh incident state. Serve the compiled `dist/` at `/` on the FastAPI instance with the app's API routes. Register the static mount last and bind to `127.0.0.1:8765`. Copy `tests/audit_thao_vy/phase_b_browser_smoke.cjs` to the scratch directory, then run `node phase_b_browser_smoke.cjs` with Windows Node and Chrome installed at its default path. Run this separately from pytest to avoid concurrent database resets. The harness has a bounded timeout and writes the browser observation as JSON.
