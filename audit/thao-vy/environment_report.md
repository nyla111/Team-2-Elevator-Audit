# Repository and environment audit

## Repository identity

- Repository: `/mnt/d/Team-2-Elevator-Audit`
- Branch: `audit/thao-vy`
- Designated production baseline: `7e1b7a6a55cf4fd45c0677365bd8f818dd997113`
- Audit workspace HEAD before this work: `303aa2b4baa586db28a830212b0b968d84888a73`
- Remote: `origin https://github.com/nyla111/Team-2-Elevator-Audit.git`
- Audited code changes relative to baseline: no production-code modifications. Audit artifacts and independent tests are confined to `audit/thao-vy/` and `tests/audit_thao_vy/`.

## Specification identity

The downloaded PDF and repository PDF have identical SHA-256 `2ecea0bbab337065f10cb32be71ddf0ff3e46b4723e43d118953558149ca93bf`. Layout-preserving extraction used:

```sh
pdftotext -layout -enc UTF-8 'Group No. 4 SRS.pdf' /tmp/group4-srs.txt
```

Page boundaries were preserved as form feeds. Relevant tables and Figures 7–10 were checked against rendered pages; exact assigned requirement wording and page references are in `requirements_traceability.md`. The audit uses SRS v1.1 (19 Oct 2026), per `docs/AUDIT.md`.

## Host and language tools

- Ubuntu 26.04 LTS under WSL2, x86_64; kernel reported `6.6.87.2-microsoft-standard-WSL2`.
- Project-local `.venv`: Python 3.14.4, pytest 9.2.0, asyncpg 0.32.0, FastAPI 0.162.5, Pydantic 2.14.3. Dependencies match pinned `requirements.txt`; no pin was changed. The repo root must be on `PYTHONPATH` for pytest imports.
- `pdftotext` and `pdftoppm` are available.
- Node/npm and Docker Desktop WSL integration are unavailable in this distro. No frontend build was run.
- PostgreSQL 18 binaries are available. Initial `pg_lsclusters` showed cluster `18/main` on port 5432 down; later status observation varied. It was not modified by audit commands. Every DB setup/test command targeted explicit port 55432 and the disposable audit DB.

## Database safety inspection and setup

`tests/conftest.py` has an autouse session teardown that calls `DbConnectionPool.reset_database_tables()`, deleting rows from every SREMS table. The production default in `db.py` targets database `srems` on port 5432. It was never used for completed test runs.

The original `seed.sql` creates/uses role `srems_user`, creates fixed database `srems`, connects to it, and creates application tables. It was inspected but **not executed unchanged**. A temporary renamed copy was created at `/tmp/auditthao/seed-auditthao.sql` with mode 0600. Database/role names were rewritten to the audit names; database creation and `\\connect` directives were removed; two ALTER statements for nonexistent fresh-schema columns (`trips.created_at` and `car_downtime_intervals.created_at`) were omitted from the temporary copy only after `ON_ERROR_STOP` identified those errors. The original seed remains unchanged.

The disposable PostgreSQL cluster is user-owned, PostgreSQL 18, data directory `/tmp/auditthao/data`, socket directory `/tmp/auditthao/socket`, loopback-only host `127.0.0.1`, port `55432`. Cluster label is `auditthao`; database and dedicated application role are both `srems_audit_thao_vy`. The role is non-superuser and cannot create databases, roles, schema objects, or temporary tables; table CRUD and required sequence privileges were checked. Twelve public tables were present, including the required operational and ACS schema. The audit DB was verified over TCP as:

- `current_database = srems_audit_thao_vy`
- `inet_server_addr = 127.0.0.1/32`
- `inet_server_port = 55432`
- `current_user = srems_audit_thao_vy`

The cluster was initially stopped in the earlier test session. Sandbox execution could not bind the loopback listener; the authorized elevated retry started only the existing user-owned cluster and verified the above identity. No system cluster, database, role, or unrelated repository was changed. The server was left running after the tests. In this final quality-gate session, the ephemeral `/tmp/auditthao/data` directory was absent and `pg_lsclusters` showed the separate system cluster down; no attempt was made to recreate or modify either cluster because the full baseline did not need rerunning. This prevented rerunning the adjusted database-backed API assertion. Credentials are not recorded in this repository.

## Test environment and safety controls

Every completed full-baseline, API/integration, and independent audit run explicitly set `DATABASE_URL` to the disposable audit database. An earlier simulator-only preliminary smoke run used an explicit non-routable sentinel DSN; it did not connect to a database. Baseline and independent final runs used bounded outer execution and enabled Python faulthandler; the per-test watchdog was kept in `/tmp/auditthao/timeout_plugin.py` and dumps tracebacks at 15 seconds. Full command/results are in `baseline_results.md` and evidence logs. No session fixture in a completed run was pointed at the default database.

The final full baseline run collected/executed 89 existing tests: **89 passed, no other outcomes**, in 13.88 seconds pytest time (27.30 seconds shell elapsed). The independent audit test run had 12 tests, 6 passing and 6 expected failing assertions for three reproduced candidate defects. Node.js was unavailable in WSL during the original run. Phase B used Windows Node.js via WSL interop as detailed below.

## Phase B environment verification

- The prior ephemeral data directory was absent. Recreated an isolated PostgreSQL 18 cluster under `/tmp/elevator-phase-b/data`, bound only to `127.0.0.1:55432`. A sandbox attempt could not open the listener; the authorized local retry succeeded. No command targeted port 5432.
- Reused `.venv` and the dedicated DB/application names `srems_audit_thao_vy`. The app role was non-superuser, with 12 tables in the seeded schema. The temporary seed renamed database/role and omitted the same two nonexistent-column ALTERs. Local setup used peer mapping; app TCP connections used SCRAM and a private temporary DSN. Each test run checked the effective identity before import or teardown.
- Windows Node.js 24.14.1 ran via WSL interop. The locked dependencies were installed in a scratch copy with `--ignore-scripts`. npm/Node could read the WSL copy and run nine contract tests, but TypeScript/Vite could not resolve the UNC paths. Both builds succeeded from an ignored Windows-drive copy. Chrome used a fresh scratch profile with a bounded loopback-only FastAPI server on port 8765 and the verified audit DB.
