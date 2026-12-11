# Phase 3.1 independent QA verification

Independent AI-assisted QA review by Claude, separate from the original auditor. Final review, 11 Dec 2026. Human QA lead sign-off is pending.

| Item | Value |
|---|---|
| Repository / branch | `nyla111/Team-2-Elevator-Audit`, `audit/thao-vy` |
| Audit commit used for review | `1f600f87fc1299ccda5c4bff0592c9ce8a0d875d` |
| Production baseline | `7e1b7a6a55cf4fd45c0677365bd8f818dd997113` |
| Production code identity | `git diff --quiet 7e1b7a6 HEAD -- simulation api acs analytics frontend db.py main.py seed.sql requirements.txt tests/conftest.py`: no differences. No production code was modified. |
| SRS | `Group No. 4 SRS.pdf` v1.1, SHA-256 `2ecea0bb…93bf`. Figure 8 (p. 24) was checked against the rendered page. |
| Team 2 assessment | `COMP2030-_-Elevator-Controller-SRS-1-Group-2.docx` ("Phase 3.1 Issues Findings for Team 2 Assessment"), read in full |
| Scope | Issue #7, bug reports #16–#27 (D01–D12), SRS findings #28–#34 |

The review evaluated Team 2's agreement separately from verification evidence.

## Verdict key and evidence types

Verdicts:

- **VERIFIED**: the SRS clearly requires the behavior, and the baseline violates it.
- **PARTIALLY VERIFIED**: the behavior was reproduced with injected state. The review established no supported interface path to that precondition.
- **NOT VERIFIED / NOT A BUG**: none in this review.

Evidence types, kept distinct throughout:

| Code | Meaning |
|---|---|
| **X-sim** | Test executed in this review against the simulator, with no database |
| **X-db** | Test executed in this review through the API against the isolated database on 55432 |
| **X-http** | Test executed through the HTTP route with injected simulator state and an unreachable DSN |
| **S** | Static source verification |
| **B** | Browser evidence from the original audit, **not re-executed** here |

## Final verdict counts

| Category | Count | Findings |
|---|---|---|
| Verified by independent execution | **10** | #7, D02, D03, D04, D05, D06, D07, D08, D09, D12 |
| Verified by static review plus previous browser evidence (not executed here) | **1** | D10 |
| Partially verified (executed with injected state) | **2** | D01, D11 |
| Not verified / not a bug | **0** | none |

## Summary

| Issue | Finding | Verdict | Evidence | Proposed → **recommended** severity | Team 2 | Submission labels |
|---|---|---|---|---|---|---|
| #7 | Car moves with door OPEN after obstruction clears | VERIFIED | X-sim (original + realistic), S | High → **High** | Agree, High | `bug` `mode-3` `sev-high` `unverified` `reported` |
| #16 | D01 Normal OPEN at invalid/unserved floor | PARTIALLY VERIFIED | X-sim, X-http, S | High → **Medium** (E5/B1 Medium, Floor 31 Low) | Agree, High | `bug` `mode-3` `sev-medium` `unverified` `reported` |
| #17 | D02 Stuck car runs medical responder trip | VERIFIED | X-sim, X-db, S | High → **High** | Agree, High | `bug` `mode-3` `sev-high` `unverified` `reported` |
| #18 | D03 FIRE/POWER requeue active hall/freight work | VERIFIED | X-sim, X-db, S | Medium → **Medium** | Agree, Medium | `bug` `mode-3` `sev-medium` `unverified` `reported` |
| #19 | D04 OBSTRUCTED overwritten while sensor active | VERIFIED | X-sim (4 paths), S | High → **High** | Agree, High | `bug` `mode-3` `sev-high` `unverified` `reported` |
| #20 | D05 Repeated active report resets warning timer | VERIFIED | X-sim, S | High → **Medium** | Agree, High | `bug` `mode-3` `sev-medium` `unverified` `reported` |
| #21 | D06 Resolution skips mode-specific recovery | VERIFIED | X-sim, X-db, S | High → **High** | Agree, High | `bug` `mode-3` `sev-high` `unverified` `reported` |
| #22 | D07 Reconciliation across FIRE + feed loss | VERIFIED | X-sim, S | High → **Medium** (both sub-defects) | Agree, High | `bug` `mode-3` `sev-medium` `unverified` `reported` |
| #23 | D08 FALSE_ALARM incidents escalate | VERIFIED | X-sim, X-db (reload), S | Medium → **Medium** | Agree, Medium | `bug` `mode-3` `sev-medium` `unverified` `reported` |
| #24 | D09 Repeat alert lacks trigger links | VERIFIED | X-sim, S | Medium → **Medium** | Agree, Medium | `bug` `mode-3` `sev-medium` `unverified` `reported` |
| #25 | D10 Cabin panel omits occupant notice | VERIFIED (static) | S, B | Medium → **Medium** | Agree, Medium | `bug` `mode-3` `ui` `sev-medium` `unverified` `reported` |
| #26 | D11 Incident shows out-of-range floor | PARTIALLY VERIFIED | X-sim, S | Medium → **Low** | Agree, Medium | `bug` `mode-3` `sev-low` `unverified` `reported` |
| #27 | D12 Stuck confirmation omits newer requests | VERIFIED | X-sim, S | Medium → **Low** | Agree, Medium | `bug` `mode-3` `sev-low` `unverified` `reported` |

Severity changes: **five**. D01, D05 and D07 go from High to Medium; D11 and D12 go from Medium to Low. D08 stays Medium (see its section). The scale is the one in `docs/AUDIT.md`, which Team 2's document repeats:

- **High:** safety, security or core function broken.
- **Medium:** requirement not met, workaround exists.
- **Low:** minor, cosmetic or docs.

The submission uses the recommended severity labels and records `reported` for the 13 bugs assessed by Team 2. Retain `unverified` pending the human QA lead decision under [the audit workflow](../../docs/AUDIT.md).

## Comparison with the Team 2 assessment document

- **Coverage:** the document lists #7 as BUG-1 (High) and D01–D12 under "Additional findings", each with our proposed severity. Team 2 marked **Agree** on all 13. The "Argument or evidence" field is empty for every one of them.
- **What the agreement is worth:** because no arguments were given, it adds no independent evidence. It does not support the original severities over the QA recommendations above.
- **Severity divergence:** The AI-assisted review recommends lower severities on D01, D05, D07, D11 and D12. Team 2 agreed at the original proposed severities.
- **Overlap with MINH-03:** Team 2's only substantive note in the document is under the separate Mode 4 finding MINH-03 ("An unresolved command receives a terminal outcome"): "Overlaps with D07, and affects car_calls not elevator_commands, which stay UNKNOWN". The D07(b) probe observes car calls becoming `FAILED`. The unchanged `UNKNOWN` command status is from Team 2’s assessment note. Cross-link #22 and MINH-03, and count the terminal-outcome defect only once in the final bug list.
- **No other overlaps:** BUG-9, BUG-10 and MINH-04 (Mode 4) touch reconciliation and recovery but describe different symptoms. They were not assessed (out of scope).
- **#7 locations:** the document's BUG-1 entry cites `simulation/operational.py:1180-1189` for the clear handler and `789-802` for the movement step. Both match the baseline.

## Environment and isolation

### Disposable cluster (recreated for this review)

- **Precheck:** nothing was listening on 55432. The system cluster `18/main` on 5432 was online and was **never connected to or changed**.
- **Created:** a user-owned PostgreSQL 18 cluster in the session scratchpad.

  ```
  initdb -D <scratch>/pg/data -U auditsu --pwfile=<private> --auth-local=scram-sha-256 --auth-host=scram-sha-256 -E UTF8
  pg_ctl -D <scratch>/pg/data -l <scratch>/pg/server.log -w -t 20 \
    -o "-p 55432 -k <scratch>/pg/sock -c listen_addresses=127.0.0.1" start
  ```

  `ss -ltn` confirmed the listener was on `127.0.0.1:55432` only.
- **Database and role:** both named `srems_audit_thao_vy`. Passwords were randomly generated, stored with mode 0600 in the scratchpad, and not recorded here. The role is `rolsuper=f`, `rolcreatedb=f`, `rolcreaterole=f`.
- **Seed:** a temporary copy of `seed.sql` with these changes:
  - role and database renamed to the audit names;
  - the `CREATE DATABASE srems` and `\connect srems` lines (26–32) removed;
  - the two `ALTER … created_at` statements for `trips` and `car_downtime_intervals` (columns that don't exist; this is Team 2's BUG-5) removed.

  It was applied with `ON_ERROR_STOP=1` without errors. Twelve public tables were created. The original `seed.sql` is unchanged.
- **Troubleshooting:** none was needed.

### Commands and observed outcomes

Every run used an outer `timeout`, `-X faulthandler` and `faulthandler_timeout=12`.

**Run A: X-sim reproductions** (`evidence/qa_simulator_runs.log`). 27 cases: **22 failed as expected, 5 controls passed**, in 14.06 s. `--noconftest` keeps the table-reset fixture unregistered, and `DATABASE_URL=disabled` is a sentinel.

```bash
P=tests/audit_thao_vy/test_phase_b_emergency.py; R=tests/audit_thao_vy/test_emergency_door_regressions.py
PYTHONPATH=. DATABASE_URL=disabled PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 timeout --signal=TERM --kill-after=5 60s \
  .venv/bin/python -X faulthandler -m pytest --noconftest -p no:cacheprovider -o faulthandler_timeout=12 -rA -q --tb=line \
  tests/audit_thao_vy/test_issue_7_obstruction_clear.py \
  "$P::test_p0_normal_open_requires_served_current_floor" "$R::test_fr116_rejects_door_open_at_invalid_floor" "$R::test_fr116_allows_open_at_valid_current_floor" \
  "$R::test_emr314_stuck_car_does_not_start_medical_responder_run" \
  "$P::test_p0_building_emergency_keeps_active_work_blocked_and_stops_dispatch" "$R::test_emr36_fire_blocks_active_hall_request_for_reconciliation" \
  "$P::test_p0_obstruction_state_survives_door_and_rescue_paths" \
  "$P::test_p0_repeated_active_observation_does_not_reset_obstruction_timer" "$P::test_obstruction_clear_and_retrigger_warns_for_new_episode" \
  "$P::test_p0_building_recovery_requires_mode_specific_evidence" "$P::test_p1_obstruction_cannot_be_resolved_until_it_clears" \
  "$P::test_p0_connection_loss_remains_reconcilable_after_higher_state_was_resolved" "$P::test_p0_reconcile_rejected_by_active_fire_preserves_unknown_request" \
  "$P::test_p1_false_alarm_is_terminal_and_does_not_escalate" "$P::test_p1_unresolved_incident_records_security_renotification" \
  "$P::test_p1_repeat_alert_links_all_four_trigger_records" \
  "$P::test_p1_incident_must_not_report_invalid_floor_as_valid_context" \
  "$P::test_p2_help_confirmation_links_requests_acquired_since_original_press"
```

Controls that passed: stale car rejects OPEN (`[E1-8-True]`); a valid floor allows OPEN; clear-then-retrigger warns; unresolved-incident escalation works `[False/True]`.

**Run B: X-http, D01 through the HTTP route** (`evidence/qa_d01_api.log`): **1 failed** (`assert 'OPEN' != 'OPEN'`), 6.18 s. The DSN was unreachable, and a valid request takes no DB path.

```bash
PYTHONPATH=. DATABASE_URL=postgresql://invalid@127.0.0.1:1/none PGCONNECT_TIMEOUT=2 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
  timeout --signal=TERM --kill-after=5 40s .venv/bin/python -X faulthandler -m pytest --noconftest -p no:cacheprovider \
  -o faulthandler_timeout=12 -rA -q --tb=line \
  "tests/audit_thao_vy/test_emergency_door_regressions.py::test_fr116_api_does_not_acknowledge_open_at_invalid_floor"
```

**Run C: X-db, the four outstanding database-backed tests** (`evidence/qa_db_backed.log`): **4 failed as expected**, 5.20 s. The identity guard printed `Audit DB verified: srems_audit_thao_vy|127.0.0.1|55432|srems_audit_thao_vy`. The DSN was held only in the subshell environment, and the log contains no credentials.

```bash
(
  set -e
  export DATABASE_URL="${AUDIT_DATABASE_URL:?Supply the private disposable audit DSN}"
  export PGCONNECT_TIMEOUT=4
  identity=$(psql -X "$DATABASE_URL" -Atc 'select current_database(),host(inet_server_addr()),inet_server_port(),current_user')
  test "$identity" = 'srems_audit_thao_vy|127.0.0.1|55432|srems_audit_thao_vy'
  PYTHONPATH=. timeout --signal=TERM --kill-after=5 90s \
    .venv/bin/python -X faulthandler -m pytest -p no:cacheprovider -o faulthandler_timeout=12 -ra -vv -s --tb=short \
    "tests/audit_thao_vy/test_phase_b_emergency.py::test_p0_stuck_medical_off_floor_through_admin_api" \
    "tests/audit_thao_vy/test_emergency_door_regressions.py::test_emr36_api_fire_keeps_active_hall_request_blocked" \
    "tests/audit_thao_vy/test_phase_b_emergency.py::test_p1_acknowledged_fire_api_confirmation_alone_does_not_restore_dispatch" \
    "tests/audit_thao_vy/test_phase_b_emergency.py::test_p2_closed_incident_does_not_escalate_after_reload"
)
```

| Finding | Observed |
|---|---|
| D02 | `medical_acks ['ACKNOWLEDGED']`; trajectory 8 → 1 with doors CLOSED, then OPEN at 1; `executed_trips [(8, 1)]` |
| D03 | `assert 'QUEUED' == 'BLOCKED/REQUIRES_RECONCILIATION'` |
| D06 | `Fire resolve HTTP 200; available=[('E1', True) … ('E5', True)]` |
| D08 | `assert 2 == 1`; history `['OPEN','ESCALATED','ACKNOWLEDGED','FALSE_ALARM','ESCALATED']` |

The session fixture's table reset ran only against the verified audit database.

**Run D: realistic #7 reproduction** (`tests/audit_thao_vy/test_issue_7_realistic_at_floor.py`, `evidence/issue_7_realistic_at_floor.log`): **1 failed as expected**, 2.23 s.

```bash
PYTHONPATH=. DATABASE_URL=disabled PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 timeout --signal=TERM --kill-after=5 30s \
  .venv/bin/python -X faulthandler -m pytest --noconftest -p no:cacheprovider -o faulthandler_timeout=12 -rA -vv -s --tb=short \
  tests/audit_thao_vy/test_issue_7_realistic_at_floor.py
```

Observed: stopped at floor 3 with doors OPEN and stop 10 pending. With the obstruction active for 4 s the door went CLOSED; on clear it went OPEN. The next 3 s were `[(4,'UP','OPEN'), (5,'UP','OPEN'), (6,'UP','OPEN')]`.

**Run E: challenge probes** (`evidence/qa_challenge_probes.py`, `evidence/qa_challenge_probes.log`): no DB, and no assertions (observations only).

```bash
PYTHONPATH=. DATABASE_URL=disabled timeout --signal=TERM --kill-after=5 30s .venv/bin/python -X faulthandler audit/thao-vy/evidence/qa_challenge_probes.py
```

The log also contains the D08 record check (`notification_status` RESOLVED → ESCALATED after closure).

## Per-finding review

### #7: Car keeps moving with doors OPEN after an obstruction clears: **VERIFIED**, High

- **SRS:** FR-1.15 (p. 14): OBSTRUCTED "lasts from the obstruction event until it clears". Also FR-1.16 and EMR-3.10.
- **Code:** `door_obstruction()` (`operational.py:1186`) writes OPEN on clear regardless of the prior state. The movement step (`:789–802`) checks only `obstruction_started`, never `door_state`.
- **Evidence:** X-sim. The original sequence fails (`moved from floor 4 to 6 with the door OPEN`). Run D reproduces it from a **valid** at-floor precondition, which removes the "unrealistic mid-travel obstruction" objection.
- **Severity:** High. Moving with the door OPEN breaks a core safety invariant.

### #16 / D01: Normal OPEN at an invalid or unserved floor: **PARTIALLY VERIFIED**, High → Medium

- **SRS:** FR-1.16 forbids normal OPEN unless the latest valid state shows a valid floor. Table 1, FR-1.10 and FR-1.13 say E5 does not serve B1. VT-28 requires messages giving floor 31 to be rejected at ingestion.
- **Code:** `passenger_door_command()` (`:1191`) never calls `_valid_floor()` (`:274`), even though that helper already encodes the E5/B1 rule.
- **Evidence:** X-sim: `[E5--1-False]` opens and `test_fr116_rejects…` does not raise. Run B: the HTTP route also opens at floor 31. Controls pass.
- **Floor 31 → Low.** The value is out of range for every car. The review found no supported path that produces it:
  - `/stub/state` takes no floor;
  - the DB `CHECK` constraints reject it;
  - VT-28 requires ingestion to drop it.

  The missing gate is latent defense-in-depth.
- **E5 at B1 → Medium.** B1 is a real building floor, so a generic floor-range check at ingestion (VT-28) would accept a B1 position for E5. The door gate omits the per-car check required by FR-1.16. This run injected the state and established no normal dispatch or interface path to it:
  - dispatch never sends E5 to B1;
  - `trips` `CHECK` constraints allow −1 for any car, so a corrupt persisted trip restored by `load_from_db` (`:2039`) is a possible source by code inspection. That path was not exercised.

  The Medium recommendation reflects the per-car validity issue and the lack of a demonstrated supported path.
- **Issue severity:** Medium, the higher of the two sub-cases. Retitle or annotate the issue so it separates the two cases. Cross-link #26 (same unvalidated `current_floor`).

### #17 / D02: A confirmed stuck car runs a medical responder trip: **VERIFIED**, High

- **SRS:** EMR-3.14 (p. 26) and Table 5: travel happens "unless the car is stuck". This trigger order is explicit.
- **Code:** `trigger_emergency()` (`:1098`) schedules `MEDICAL_RUN` without checking for an open STUCK_CAR. `_advance_locked` moves any car with `medical_run` set.
- **Evidence:** X-sim and **X-db** (Run C, through the Admin confirm-stuck API): the car moves from 8 to 1 and opens.
- **Severity:** High. The system commands motion of a car that staff have confirmed stuck.

### #18 / D03: FIRE/POWER_FAILURE requeue active hall and freight work: **VERIFIED**, Medium

- **SRS:** EMR-3.3 defers to the scenario policy. For FIRE and POWER_FAILURE, Table 5 and EMR-3.6 set it as "Active requests: BLOCKED/REQUIRES_RECONCILIATION".
- **Code:** `_release_car_hall_calls()` (`:568`) moves hall stops to QUEUED; car calls are correctly blocked.
- **Evidence:** X-sim (both modes) and **X-db** (Run C: `QUEUED`). Run E: after FIRE is resolved, the pre-fire hall call is reassigned automatically, with no reconciliation.
- **Severity:** Medium. Dispatch halts during the event, but the reconciliation step the SRS requires is skipped.

### #19 / D04: OBSTRUCTED overwritten while the sensor is active: **VERIFIED**, High

- **SRS:** FR-1.15: the state stays OBSTRUCTED until clear, and the system must never force a close.
- **Code:** each of these writes over OBSTRUCTED while the sensor is active:
  - dwell expiry (`:784`) writes CLOSED before the interlock check;
  - the OPEN command (`:1211`) writes OPEN;
  - `cancel_rescue` (`:1377`) writes CLOSED.
- **Evidence:** X-sim, all four paths. Run E: `normal_open` also turns CLOSED 2 s later with no CLOSE command recorded.
- **Severity:** High for the simulator paths that write CLOSED while the obstruction is active. The saved probes record a conflicting door state and no acknowledged CLOSE command. The OPEN-label path alone would be Low. D04 is also the first step of the realistic #7 sequence.

### #20 / D05: Repeated active report resets the warning timer: **VERIFIED**, High → Medium

- **SRS:** FR-1.15 ("persists beyond") and VT-22.
- **Code:** each active report resets `obstruction_started` and `obstruction_alerted` (`:1184–1185`).
- **Evidence:** X-sim. Run E: a sensor that re-reports every 5 s produces **zero** warnings in 60 s.
- **Severity:** Medium. Door-close inhibition and the OBSTRUCTED display stay intact; only the security notification is lost. Raise it to High if the equipment interface is confirmed to republish level state periodically.

### #21 / D06: Resolution skips mode-specific recovery predicates: **VERIFIED**, High

- **SRS:** Table 5 recovery conditions:
  - FIRE: policy cleared and incident acknowledged;
  - POWER_FAILURE: power restored, fresh snapshot, reconciliation;
  - obstruction: obstruction cleared.

  Figure 8 draws RESOLVE only from ACKNOWLEDGED.
- **Code:** `incident_action("RESOLVE")` (`:1475`) needs only `technician_confirmation` and returns all recoverable cars to service. The API adds only role checks.
- **Evidence:**
  - X-sim, three cases: every car eligible after FIRE (unacknowledged or acknowledged) and after POWER_FAILURE; the obstruction incident is RESOLVED while the sensor is active.
  - **X-db** (Run C): acknowledged FIRE, HTTP 200, all five cars available.
  - Run E: an obstruction incident can be resolved straight from OPEN.
- **Caveat:** the acknowledged-FIRE sub-case depends on reading "policy cleared" as a separate input, which the prototype does not have. The other sub-cases are unambiguous.
- **Severity:** High. Building-wide dispatch is restored without the required recovery evidence.

### #22 / D07: Reconciliation fails across overlapping FIRE and feed loss: **VERIFIED**, High → Medium

The two sub-defects are assessed separately.

**(a) Car isolation and recovery path: Medium.**
- **Code:** FIRE's `isolate(EMERGENCY_UNAVAILABLE)` overwrites `STALE`, and reconciliation requires `STALE` (`:1245`).
- **Evidence:** X-sim; Run E. After FIRE resolves, reconcile, resolving the COMMUNICATION_LOSS incident, and return-to-service are all rejected. Only re-injecting a comm-loss stub event recovers the car, and that is impossible with real equipment.
- **Assessment:** the car stayed out of service in the observed sequence. MNT-4.9 and EMR-3.13 still require a recovery path. Re-injecting a stub event was the only workaround demonstrated.

**(b) Incorrect terminal request outcome: Medium.**
- **Code:** `reconcile_connection()` sets `connected=True` and marks blocked car calls `FAILED` *before* the `isolate(IN_SERVICE)` call that rejects under active FIRE.
- **Evidence:** X-sim; Run E: before `('STALE', False, 'BLOCKED/…')`, after the rejection `('STALE', True, 'FAILED')`.
- **Assessment:**
  - A passenger request gets an irreversible terminal outcome with no evidence and no reason recorded. That conflicts with EMR-3.3 ("not silently drop"), MNT-4.8 and MNT-4.9.
  - The car is left inconsistent: STALE yet connected.
  - This is a data-integrity defect, not a dispatch-safety one, hence Medium.
  - It **overlaps Team 2's MINH-03**. Track the terminal-outcome fix once.

**Issue severity:** Medium. List both fixes in #22.

### #23 / D08: FALSE_ALARM incidents escalate: **VERIFIED**, Medium

- **SRS:** Figure 8 (rendered): escalation applies to "OPEN or ACKNOWLEDGED", and FALSE_ALARM is a transition to CLOSED.
- **Code:** `_escalate_incidents()` (`:1056`) excludes only RESOLVED and CLOSED.
- **The false-alarm escalation itself, without any reload (X-sim; Run E):** any HELP or MEDICAL closed as FALSE_ALARM before the 60 s threshold triggers a security re-notification (`INCIDENT_ESCALATION`). The closed record's `notification_status` is rewritten from `RESOLVED` to `ESCALATED`, and `ESCALATED` is appended after `FALSE_ALARM` in its history.
- **Assessment:**
  - This applies to the common case: misuse and repeat-press incidents closed promptly (EMR-3.15).
  - Security gets a spurious re-notification, and the audit record misstates the incident's notification outcome.
  - Requirement not met, workaround exists (staff can ignore the notice) → **Medium**. The interim Low under-weighted the record corruption.
- **Reload defect (X-db, Run C), a separate cause:** in memory, an incident escalates at most once because of `Incident.escalated`. `sync_to_db`/`load_from_db` do not save or restore that flag (it appears only at `:151`, `:829` and `:1056–1060`). So after a reload the already-escalated, closed incident escalates a second time. The reload test fails only because both defects are present.
- **Recommendation:** keep the reload persistence gap as a note in #23 or as a separate low-priority finding. Do not use it as the main evidence for D08.

### #24 / D09: Repeat-trigger alert has no trigger links: **VERIFIED**, Medium

- **SRS:** EMR-3.15 ("one low-severity security alert that links them"); VT-21 makes it a pass criterion. EMR-3.15 has "Should" priority.
- **Code:** the repeat counter (`:1085–1087`) stores ticks only; the `REPEATED_EMERGENCY` incident has no links.
- **Evidence:** X-sim.
- **Severity:** Medium. An acceptance criterion is unmet; the workaround is manual correlation by car and time.

### #25 / D10: Cabin panel omits the occupant-facing notice: **VERIFIED (static)**, Medium

- **SRS:** EMR-3.7: the affected-car interface shall show an occupant-facing message. Table 5 requires an in-car occupant message for FIRE, POWER_FAILURE, stuck car and MEDICAL.
- **Code (S):**
  - `message_to_occupants` is read only by `FleetCards` (`frontend/src/App.tsx:129`).
  - The cabin panel (`:438`) renders only its local `announcement` state, which only its own button actions set (`:357`).
  - So emergencies raised elsewhere never reach the cabin view: an API-raised MEDICAL, FIRE, POWER_FAILURE, or the responder-floor arrival message.
- **Browser (B):** `phase_b_browser.log` from the original audit records `viewRendersMessage: false`. It was **not re-executed**: Node and Chrome are unavailable in this WSL session.
- **Severity:** Medium. Widen the issue to cover building-wide occupant messages.

### #26 / D11: Incident reports an out-of-range floor: **PARTIALLY VERIFIED**, Medium → Low

- **SRS:** EMR-3.4: "current valid floor and direction where known".
- **Code:** `trigger_emergency()` copies the raw `current_floor` into the incident.
- **Evidence:** X-sim (`floor` is 31).
- **Challenge:** the probe injects the same floor-31 state as D01. The review established no supported path to that state.
- **Severity:** Low, latent. Same root cause as #16.

### #27 / D12: Stuck confirmation omits requests acquired after HELP: **VERIFIED**, Medium → Low

- **SRS:** EMR-3.4 lists related requests among the record fields. EMR-3.1 says HELP alone does not take the car out of service, so a hall call assigned between HELP and confirmation is a realistic sequence.
- **Code:** `confirm_help_as_stuck()` (`:1106`) keeps only the HELP's original related requests.
- **Evidence:** X-sim; Run E. The request is correctly reassigned to E2, but `related_requests` is `[]`.
- **Severity:** Low. Request handling is correct; only the record cross-reference is missing.

## SRS findings (#28–#34)

The final review used the SRS text and rendered Figure 8.

| Issue | Finding | Verdict | Notes | Labels |
|---|---|---|---|---|
| #28 | SRS-1 Escalation threshold default | **VALID** | No default, clock or timer anchor in EMR-3.9 or VT-27. Unlike obstruction (OR-08) and call abuse (OR-17), no open issue covers it. | `srs-review` `mode-3` `unverified` |
| #29 | SRS-2 Medical/stuck composition | **VALID** | EMR-3.13 ranks medical above stuck, while EMR-3.14 suppresses travel for a stuck car. Only the "stuck first" order is explicit, which is the order D02 tests. | `srs-review` `mode-3` `unverified` |
| #30 | SRS-3 Obstruction boundary | **VALID, minor** | "Beyond" and "exceeds" against "after 10 seconds" is a real ambiguity at one tick. The finding's "favors strictly greater" is the auditor's reading. | `srs-review` `mode-3` `unverified` |
| #31 | SRS-4 OR-09 load source | **VALID, restates a known open item** | The SRS already lists this as OR-09. Useful only as tracking. | `srs-review` `mode-3` `unverified` |
| #32 | SRS-5 OR-16 responder floor | **PARTIALLY VALID** | Most items are already in OR-16. The new content is configuration governance: owner, allowed floors, fail-closed behavior and audit. Narrow the issue to that. | `srs-review` `mode-3` `unverified` |
| #33 | SRS-6 Communication-failure scope | **VALID** | Table 5 says "All cars"; MNT-4.8 says "affected state". | `srs-review` `mode-3` `unverified` |
| #34 | SRS-7 FALSE_ALARM lifecycle | **PARTIALLY VALID** | Figure 8 already fixes ACKNOWLEDGED → CLOSED (FALSE_ALARM). The real gap is EMR-3.15's text ("when they resolve it") against the figure. The API's FALSE_ALARM status and direct closure from OPEN are implementation non-conformance. | `srs-review` `mode-3` `unverified` |

## Duplicates and overlaps

- **#16 and #26:** one root cause (unvalidated `current_floor`), two symptoms. Cross-link them and share one fix.
- **#7 and #19:** distinct root causes. D04's dwell-close is the first step of the realistic #7 path. They are already cross-linked.
- **#21 and #18:** D06's early release lets D03's QUEUED requests dispatch without reconciliation. Cross-link them.
- **#22(b) and Team 2's MINH-03:** the same terminal-outcome defect. Count it once.
- **#23:** its reload variant mixes D08 with the missing persistence of the `escalated` flag (see the D08 section).
- No exact duplicates among #7 and #16–#27.

## Review artifacts

- `audit/thao-vy/qa_verification.md` (this report)
- `tests/audit_thao_vy/test_issue_7_realistic_at_floor.py`
- `audit/thao-vy/evidence/issue_7_realistic_at_floor.log`
- `audit/thao-vy/evidence/qa_db_backed.log`
- `audit/thao-vy/evidence/qa_simulator_runs.log`
- `audit/thao-vy/evidence/qa_d01_api.log`
- `audit/thao-vy/evidence/qa_challenge_probes.py`
- `audit/thao-vy/evidence/qa_challenge_probes.log`

## Limitations

1. D10 was not executed in a browser. Its verdict rests on source inspection plus the original audit's browser log.
2. Team 2 gave no arguments for any of the 13 findings, so their agreement could not be tested point by point.
3. The disposable cluster lives in the session scratchpad and is not durable. To rerun Run C, recreate it with the steps above.
4. All runs exercise the labelled software test stub. As the SRS states, nothing here bears on physical elevator safety.
5. Side observation, not filed because it is outside scope: after the D07(a) stub workaround, E1 returned to IN_SERVICE while its first COMMUNICATION_LOSS incident was still OPEN.

## Handoff

- The human QA lead retains the confirmation decision for bugs and SRS findings. Team 2 agreement and independent AI-assisted QA verdicts are recorded separately.
- The five revised severities are recommendations for Team 2 review. The assessment accepted the original proposed severities.
- Unresolved bugs and Task #4 remain open.
