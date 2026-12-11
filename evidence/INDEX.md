# Team 1 - Phase 3.1 evidence archive

Code under test: phamduyphat/Free-Fall-Elevator at commit 7e1b7a6.
Audit fork: github.com/nyla111/Team-2-Elevator-Audit. Bug IDs follow Table 13 of the report.

| Folder | Contents | Bugs |
|---|---|---|
| BUG-01/ | Regression tests for the obstruction-clear case and their saved logs | BUG-01 |
| BUG-02/, BUG-03/, BUG-06/, BUG-09/ | test_mode1_nam.py (tests test_bug2_*, test_bug3_*, test_bug6_*, test_dispatch_second_on_the_way_hall_call) | BUG-02, BUG-03, BUG-06, BUG-09 |
| BUG-04/ | perf_wait_probe.py (waiting times under different timing assumptions, Table 15) | BUG-04 |
| NFR/ | Load, backlog, availability and data-retention probes with their saved output (TC-NF-04, TC-NF-11 to TC-NF-13) | BUG-32, BUG-33 and Section 2.2.1 |
| Mode3/ | Mode 3 audit notes, traceability, evidence logs, QA verification report and regression tests | BUG-01, BUG-14 to BUG-25 |
| Mode5/ | Reproduction scripts and summary for the analytics, audit and UI findings | BUG-26 to BUG-33 |
| team2-response/ | Team 2's returned assessment | All bugs |

Each script runs from the repository root of the fork at commit 7e1b7a6 with the Python requirements installed; the database probes need a local PostgreSQL 16 database created with seed.sql.
