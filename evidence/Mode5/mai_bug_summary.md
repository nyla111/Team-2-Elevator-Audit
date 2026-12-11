# Mai — Mode 5/UI bug summary

Scope: Group 4 SRS v1.1, ANA-5.1–5.9, UI-1–10, plus the AVL-1 availability calculation in the ANA-5.5 report. Team 2 baseline: `7e1b7a6`. This branch contains only a brief finding index and small reproduction programs. The assignment report, screenshots and evidence archive are kept locally for the course submission. AVL-1 is also assigned to the team's QA lead in `docs/AUDIT.md` and needs joint triage.

| Issue | Requirement | Observation | Severity (provisional) | Reproduction |
| --- | --- | --- | --- | --- |
| [#35](https://github.com/nyla111/Team-2-Elevator-Audit/issues/35) | ANA-5.9 | CSV `content` has request columns but omits calculated aggregate sections. | Medium | `audit/mai_csv_repro.py` |
| [#36](https://github.com/nyla111/Team-2-Elevator-Audit/issues/36) | ANA-5.2 | A PEAK filter also admits NULL-profile calls, changing a 20 s mean to 110 s in the two-row case. | Medium | `audit/mai_profile_repro.sql` (transaction rolls back) |
| [#37](https://github.com/nyla111/Team-2-Elevator-Audit/issues/37) | UI / ANA-5.2 | UI says P95 uses nearest rank; the helper uses linear interpolation. | Low | `audit/mai_p95_repro.py`; open Analytics > Measurement definition |
| [#38](https://github.com/nyla111/Team-2-Elevator-Audit/issues/38) | ANA-5.1 / UI-10 | Admin Audit Chain displays the active session token in `ADMIN_LOGIN` payload. | High | Sign in with a local simulated Admin credential, open Audit log > Audit Chain; never publish the token value. |
| [#39](https://github.com/nyla111/Team-2-Elevator-Audit/issues/39) | ANA-5.5 | A 15-minute fault interval overlapping a 10-minute report window by 5 minutes is counted as 15 minutes. | Medium | `audit/mai_downtime_repro.py` |
| [#40](https://github.com/nyla111/Team-2-Elevator-Audit/issues/40) | AVL-1 / VT-26 | Heartbeats stop 9m50s before the report end, but availability remains 100%. | High | `audit/mai_downtime_repro.py` |
| [#41](https://github.com/nyla111/Team-2-Elevator-Audit/issues/41) | AVL-1 / VT-26 | A full minute of 10-second heartbeats marked `DOWN` is reported as 100% available. | High | `audit/mai_downtime_repro.py` |
| [#42](https://github.com/nyla111/Team-2-Elevator-Audit/issues/42) | ANA-5.2 / FR-1.18 | An ARRIVED hall call with a recorded 30 s wait is excluded from the wait distribution until the request is COMPLETED. | Medium | `audit/mai_arrived_wait_repro.py` |

All eight GitHub issues are pending independent QA triage and Team 2's assessment. No product code is changed by this branch. The Python suite passed 89/89 and frontend source tests 9/9 in the earlier local setup, but UI latency PERF-1–3 was not measured and should not be marked passed.

Run the Python repros from repository root using the project's installed dependencies: `python -m audit.mai_p95_repro` and `python -m audit.mai_csv_repro`. The latter needs a seeded disposable PostgreSQL database; set `DATABASE_URL` if it differs from the README default. For the SQL repro, use `psql -U postgres -d srems -f audit/mai_profile_repro.sql`. Do not run the SQL script against production data.

Run the three additional downtime/availability corner cases with `python -m audit.mai_downtime_repro` against a disposable seeded PostgreSQL database. It inserts test rows inside a transaction, checks that the selected windows are otherwise empty, and rolls back all inserted rows. Observed: #39 E1 downtime 900 s instead of 300 s; #40 0 s outage and 100% availability after the last heartbeat; #41 0 s outage and 100% availability despite all heartbeat statuses being DOWN.

Run the acceptance-to-arrival lifecycle case with `python -m audit.mai_arrived_wait_repro`. Observed: #42 a PEAK hall call with a recorded 30 s wait and `ARRIVED` status yields `mean_wait_seconds=0.0`.
