# Thao Vy · Phase 3.1 submission

**Scope:** Mode 3 emergency and software door safety. Assigned requirements are EMR-3.1–3.11, EMR-3.13–3.15, FR-1.15 and FR-1.16. EMR-3.12, EMR-3.16, Mode 4 and PERF-3 appear only where they inform these checks.

**Baseline:** `7e1b7a6a55cf4fd45c0677365bd8f818dd997113`. [Group 4 SRS v1.1](../../Group%20No.%204%20SRS.pdf), SHA-256 `2ecea0bbab337065f10cb32be71ddf0ff3e46b4723e43d118953558149ca93bf`. References use one-based PDF pages.

| Deliverable | Result |
|---|---|
| [Defect reports](bug_reports.md) | 13 drafts consolidated to 12 reports, six High and six Medium, all provisional. Existing #7 is related and remains separate. |
| [SRS review findings](srs_review_issues.md) | Seven decisions or clarifications for the specification owners. |
| [Requirement coverage](coverage_gaps.md) | Some executed evidence for all 16 assigned requirements. No requirement has complete acceptance coverage. |
| [Requirement traceability](requirements_traceability.md) | Requirement wording, implementation paths and existing tests. |
| [Run results](baseline_results.md) and [case-level results](test_results.csv) | Saved baseline 89/89 passes. Phase B 20 passes and 22 assertion failures across 42 cases. Nine frontend contract passes, a successful Windows-drive build and one Chrome smoke sample. |
| [Evidence and reproduction](evidence/README.md) | Retained evidence, guarded Python command and browser instructions. |
| [Environment](environment_report.md) | Disposable database, tool versions and historical constraints. |

Finalization used existing test output and source inspection. The browser observation is a single 211 ms send-to-render sample, and coverage is limited to the labelled software stub. Open acceptance work includes the equipment-originated stuck input, shared-interface loss, successful mode-specific recovery, full staff role/recovery matrix, external state validation, configurable thresholds and responder floors, delivery and accessibility checks, and repeat latency sampling. The overload cases depend on the OR-09 decision. See the criterion-level coverage table for details.
