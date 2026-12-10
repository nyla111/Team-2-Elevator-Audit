# Mai — Mode 5/UI bug summary

Scope: Group 4 SRS v1.1, ANA-5.1–5.9, UI-1–10. Team 2 baseline: `7e1b7a6`. This branch contains only a brief finding index and small reproduction programs. The assignment report, screenshots and evidence archive are kept locally for the course submission.

| Issue | Requirement | Observation | Severity (provisional) | Reproduction |
| --- | --- | --- | --- | --- |
| [#35](https://github.com/nyla111/Team-2-Elevator-Audit/issues/35) | ANA-5.9 | CSV `content` has request columns but omits calculated aggregate sections. | Medium | `audit/mai_csv_repro.py` |
| [#36](https://github.com/nyla111/Team-2-Elevator-Audit/issues/36) | ANA-5.2 | A PEAK filter also admits NULL-profile calls, changing a 20 s mean to 110 s in the two-row case. | Medium | `audit/mai_profile_repro.sql` (transaction rolls back) |
| [#37](https://github.com/nyla111/Team-2-Elevator-Audit/issues/37) | UI / ANA-5.2 | UI says P95 uses nearest rank; the helper uses linear interpolation. | Low | `audit/mai_p95_repro.py`; open Analytics > Measurement definition |
| [#38](https://github.com/nyla111/Team-2-Elevator-Audit/issues/38) | ANA-5.1 / UI-10 | Admin Audit Chain displays the active session token in `ADMIN_LOGIN` payload. | High | Sign in with a local simulated Admin credential, open Audit log > Audit Chain; never publish the token value. |

All four GitHub issues are pending independent QA triage and Team 2's assessment. No product code is changed by this branch. The Python suite passed 89/89 and frontend source tests 9/9 in the local setup, but UI latency PERF-1–3 was not measured and should not be marked passed.

Run the Python repros from repository root using the project's installed dependencies: `python -m audit.mai_p95_repro` and `python -m audit.mai_csv_repro`. The latter needs a seeded disposable PostgreSQL database; set `DATABASE_URL` if it differs from the README default. For the SQL repro, use `psql -U postgres -d srems -f audit/mai_profile_repro.sql`. Do not run the SQL script against production data.
