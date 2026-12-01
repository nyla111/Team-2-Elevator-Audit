# Team 1 Audit of Team 2's Implementation (Phase 3)

This fork is Team 1's workspace for Phase 3 of the course project:

- **Phase 3.1** (due Friday, week 12): review the Group 4 SRS, test Team 2's implementation against it, and deliver a bug list.
- **Phase 3.2** (due Friday, week 14): add an adaptive feature to this software.

Upstream: [phamduyphat/Free-Fall-Elevator](https://github.com/phamduyphat/Free-Fall-Elevator). Specification: `Group No. 4 SRS.pdf` (v1.1, 19 Oct 2026). Baseline commit tested: `7e1b7a6`.

## Work allocation (tentative)

| Member | Area | Requirements |
|---|---|---|
| Nhi | QA lead: test environment, triage, final bug list; non-functional and install/docs | PERF-4 to PERF-10, CAP-1, CAP-2, AVL-1, DAT-1 to DAT-4, setup and docs |
| Nam | Mode 1 - Monitoring and passenger service | FR-1.1 to FR-1.23 |
| Bao Vy | Mode 2 - Access control and security | SEC-2.1 to SEC-2.22 |
| Thao Vy | Mode 3 - Emergency and safety; door safety | EMR-3.1 to EMR-3.11, EMR-3.13 to EMR-3.15, FR-1.15, FR-1.16 |
| Minh | Mode 4 - Fault and maintenance; rescue car and E5 service runs | MNT-4.1 to MNT-4.11, EMR-3.12, EMR-3.16, FR-1.13 |
| Mai | Mode 5 - Analytics and audit; frontend | ANA-5.1 to ANA-5.9, UI requirements, PERF-1 to PERF-3 |

Each member also reviews their SRS section for ambiguity, inconsistency, and untestable requirements (use the **SRS review finding** template).

## Workflow

1. Test your area against the SRS. Write a small script or test for each finding so it can be reproduced.
2. Open an issue with the **Bug report** template. It is labelled `unverified` automatically.
3. The QA lead reproduces it, removes duplicates, sets the final severity, and changes the label to `confirmed` or `not-a-bug`.
4. Confirmed bugs go into the Phase 3.1 bug list for Team 2 and are labelled `reported` once sent.

## Labels

| Group | Labels |
|---|---|
| Type | `bug`, `srs-review`, `task` |
| Severity | `sev-high`, `sev-medium`, `sev-low` |
| Status | `unverified`, `confirmed`, `not-a-bug`, `reported` |
| Area | `mode-1`, `mode-2`, `mode-3`, `mode-4`, `mode-5`, `nfr`, `ui`, `install-docs` |

Severity: **High** means a safety, security, or core function is broken. **Medium** means a requirement is not met but a workaround exists. **Low** means minor, cosmetic, or documentation.

## Running the system locally

1. Install PostgreSQL and run `psql -U postgres -f seed.sql`. Note: on a fresh database this script currently reports one error (see the issue list); the tables are still created.
2. `pip install -r requirements.txt pytest httpx`
3. Run the tests: `pytest` (set `DATABASE_URL` if your database is not at the default address).
4. Start the backend: `python main.py`. Start the frontend: `cd frontend && npm install && npm run dev`.

## Rules for this repository

- Do not change Team 2's code on `main` during Phase 3.1; tests and scripts for the audit go on branches (`audit/<name>`).
- Phase 3.2 feature work goes on `feat/<name>` branches and is merged into `main` when finished.
- Everything on GitHub is written in English.
- Do not commit credentials, database dumps, or large files.
