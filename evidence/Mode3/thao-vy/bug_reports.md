# Phase 3.1 defect reports

Baseline `7e1b7a6a55cf4fd45c0677365bd8f818dd997113`, Group 4 SRS v1.1. Page numbers are one-based PDF pages. Evidence comes from the simulator, API with disposable PostgreSQL, and one browser sample. Severities are provisional under [the audit plan](../../docs/AUDIT.md).

## GitHub disposition

The origin issue tracker returned 14 open issues and zero closed issues on 8 Dec 2026. The review included all issue bodies and the available auditor updates on #1, #10, #11 and #14. No exact duplicate was found for the 12 reports below. [Issue tracker](https://github.com/nyla111/Team-2-Elevator-Audit/issues?q=is%3Aissue)

- [#7](https://github.com/nyla111/Team-2-Elevator-Audit/issues/7) tracks movement with OPEN after an obstruction **clears**. Cross-link D04, which covers state being overwritten **while obstruction stays active**. The saved D04 probes did not repeat the #7 motion sequence. D01 covers a different normal-OPEN path and floor precondition.
- [#13](https://github.com/nyla111/Team-2-Elevator-Audit/issues/13) tracks client-supplied ACS origin validation. Cross-link only if useful for context on floor validation. D01 and D11 inject internal state and exercise a door command and incident record respectively.
- Nhi's [update on #1](https://github.com/nyla111/Team-2-Elevator-Audit/issues/1) confirms separate findings on [simulation timing #10](https://github.com/nyla111/Team-2-Elevator-Audit/issues/10), [seed setup #11](https://github.com/nyla111/Team-2-Elevator-Audit/issues/11) and [documentation #14](https://github.com/nyla111/Team-2-Elevator-Audit/issues/14). The transient PERF-5 result adds no issue. Auditor work outside the origin issue tracker was not part of this comparison.
- Consolidate draft 6 (building recovery) and draft 8 (obstruction resolution) into D06. Both flow through generic incident resolution without enforcing the Table 5 predicate for that mode. Drafts 1–5 and 7 map to D01–D05 and D07. Drafts 9–13 map to D08–D12.

## Reproduction commands

From the repository root, use the guarded [pytest command](evidence/README.md#run-a-selected-python-case) with the quoted node ID given in each report. Test teardown resets the database. Use the [browser instructions](evidence/README.md#browser-smoke) for D10. The commands were checked against saved output and current test definitions during finalization.

## D01 · Normal OPEN accepts an invalid or unserved current floor

**High** · Mode 3 · FR-1.16 p. 15, EMR-3.10 p. 24.

Inject E1/Floor 31, then issue normal OPEN through the API. The SRS requires a latest valid state at a valid floor before issuing OPEN. The API returned 200 and OPEN. The simulator also opened E5 at unserved B1. Disconnected E1 rejected OPEN and a valid-floor direct control opened successfully. The normal OPEN gate omits a served-floor check. These probes inject state directly. [Door gate](../../simulation/operational.py#L1191) · [Submission log](evidence/phase_b_submission.log) · [Earlier simulator/API log](evidence/independent_regressions_final.log) · [Valid-floor control](evidence/fr116_valid_floor_control.log)

- `tests/audit_thao_vy/test_emergency_door_regressions.py::test_fr116_api_does_not_acknowledge_open_at_invalid_floor`
- `tests/audit_thao_vy/test_phase_b_emergency.py::test_p0_normal_open_requires_served_current_floor[E5--1-False]`

## D02 · A confirmed stuck car executes a medical responder run

**High** · Mode 3 · EMR-3.14 and Figure 10 p. 26, Table 5 pp. 27–28, EMR-3.13 p. 25.

At E1/Floor 8, submit HELP, confirm it as STUCK_CAR via the Admin API, then submit MEDICAL. The MEDICAL event must be recorded and E1 must stay put under the explicit stuck-car exception. The API accepted MEDICAL, then the simulator acknowledged a responder command, moved from 8 to 1, recorded arrival, and opened while both incidents were open. The scheduling gate checks connection, building incidents and active fault but omits confirmed stuck. The recorded recovery control blocked direct return and kept the car ineligible until both incidents were resolved. [Scheduling](../../simulation/operational.py#L1092) · [Isolated run](evidence/phase_b_stuck_medical.log) · [Submission log](evidence/phase_b_submission.log)

- `tests/audit_thao_vy/test_phase_b_emergency.py::test_p0_stuck_medical_off_floor_through_admin_api`

## D03 · Fire and power failure requeue active hall and freight work

**Medium** · Mode 3 · EMR-3.3 pp. 22–23, EMR-3.6 p. 23, Table 5 p. 27.

Start with assigned work and inject FIRE or POWER_FAILURE. Table 5 requires active work to remain BLOCKED/REQUIRES_RECONCILIATION. The common isolation path put assigned hall and freight calls back in QUEUED. Requests stayed visible, in-transit car calls were correctly blocked, and the simulator halted ordinary dispatch and movement in the observed interval. The FIRE hall state also reproduced through the API. [Isolation](../../simulation/operational.py#L568) · [Assigned-state evidence](evidence/dc3_active_request_precondition.log) · [API log](evidence/independent_regressions_final.log) · [Submission log](evidence/phase_b_submission.log)

- `tests/audit_thao_vy/test_emergency_door_regressions.py::test_emr36_api_fire_keeps_active_hall_request_blocked`
- `tests/audit_thao_vy/test_phase_b_emergency.py::test_p0_building_emergency_keeps_active_work_blocked_and_stops_dispatch` (FIRE and POWER_FAILURE)

## D04 · Door state stops showing OBSTRUCTED while the sensor is active

**High** · Mode 3 · FR-1.15 p. 14, EMR-3.10/3.11 p. 24, Table 5 p. 27.

With obstruction active, issue normal OPEN or let normal dwell/rescue dwell expire or cancel rescue. The door state should remain OBSTRUCTED until clear. Those paths write OPEN or CLOSED without preserving the active obstruction state. Explicit CLOSE was rejected and no acknowledged CLOSE was recorded in these probes. High is proposed for the safety-state inconsistency. [Dwell](../../simulation/operational.py#L775) · [Normal door command](../../simulation/operational.py#L1191) · [Rescue cancellation](../../simulation/operational.py#L1364) · [Submission log](evidence/phase_b_submission.log)

- `tests/audit_thao_vy/test_phase_b_emergency.py::test_p0_obstruction_state_survives_door_and_rescue_paths` (four cases)

## D05 · Repeated active obstruction reports delay the warning

**High** · Mode 3 · FR-1.15 p. 14, EMR-3.11 p. 24, Table 5 p. 27.

Report active at t=0 and again at t=6 with no clear, then advance to t=11. A continuous obstruction should warn once it has exceeded the 10 s default. No warning existed at t=11 because a repeated active report resets the start tick and alert latch. A single report and a clear followed by a new episode both produce warnings. High is proposed for suppressing a required safety notification. [Sensor handler](../../simulation/operational.py#L1180) · [Submission log](evidence/phase_b_submission.log)

- `tests/audit_thao_vy/test_phase_b_emergency.py::test_p0_repeated_active_observation_does_not_reset_obstruction_timer`
Control: `tests/audit_thao_vy/test_phase_b_emergency.py::test_obstruction_clear_and_retrigger_warns_for_new_episode`

## D06 · Incident resolution skips mode-specific recovery checks

**High** · Mode 3 · EMR-3.9 p. 23, EMR-3.11 p. 24, Table 5 p. 27, MNT-4.9 p. 29.

Resolve FIRE with generic recovery confirmation, both before and after acknowledgement, with no policy-clear event. Resolve acknowledged POWER_FAILURE without restoration, a fresh snapshot or reconciliation. Both modes released all five simulator cars back to dispatch. The acknowledged FIRE API case returned 200 and showed all five available. For an acknowledged DOOR_OBSTRUCTION, generic confirmation also set RESOLVED while obstruction remained active. Table 5 requires acknowledgement and policy clear for FIRE, restoration plus fresh state and reconciliation for POWER_FAILURE, and a clear sensor for obstruction closure. The shared resolution flow uses generic confirmation and availability checks without enforcing these mode predicates. High reflects the premature restoration of building-wide dispatch. The obstruction-only symptom was initially Medium. [Resolution flow](../../simulation/operational.py#L1423) · [Submission log](evidence/phase_b_submission.log)

- `tests/audit_thao_vy/test_phase_b_emergency.py::test_p0_building_recovery_requires_mode_specific_evidence` (three cases)
- `tests/audit_thao_vy/test_phase_b_emergency.py::test_p1_acknowledged_fire_api_confirmation_alone_does_not_restore_dispatch`
- `tests/audit_thao_vy/test_phase_b_emergency.py::test_p1_obstruction_cannot_be_resolved_until_it_clears` (simulator Admin actor)

## D07 · Connection reconciliation fails across overlapping fire and feed loss

**High** · Mode 3 · EMR-3.11 p. 24, EMR-3.13 p. 25, Table 5 p. 27, MNT-4.8/4.9 pp. 28–29.

Lose the E1 feed, inject FIRE, resolve FIRE via the stub, then reconcile E1. The disconnected car still has an open communication incident but can no longer reconcile: FIRE overwrote the STALE label used as the reconciliation gate. In a separate probe, start a trip, inject FIRE, lose the feed and attempt reconciliation with FIRE active. The operation rejects return to service after changing the blocked trip to FAILED without an observed outcome. Track both failure paths in the reconciliation issue. Recovery should retain the lower incident and its outstanding work, honor active FIRE, and avoid changing unresolved outcomes when reconciliation fails. The evidence is per-car and does not depend on how the SRS defines shared-interface loss. [Isolation](../../simulation/operational.py#L601) · [Reconciliation](../../simulation/operational.py#L1245) · [Submission log](evidence/phase_b_submission.log)

- `tests/audit_thao_vy/test_phase_b_emergency.py::test_p0_connection_loss_remains_reconcilable_after_higher_state_was_resolved`
- `tests/audit_thao_vy/test_phase_b_emergency.py::test_p0_reconcile_rejected_by_active_fire_preserves_unknown_request`

## D08 · Closed false alarms are escalated as unresolved

**Medium** · Mode 3 · EMR-3.9 p. 23, Figure 8 p. 24, EMR-3.15 p. 27, VT-21 p. 38.

Submit HELP, acknowledge and close as FALSE_ALARM, then advance past the effective threshold. Figure 8 reserves escalation for OPEN and ACKNOWLEDGED incidents. The simulator emits INCIDENT_ESCALATION after closure. The reload variant appends another ESCALATED entry after FALSE_ALARM. The escalation filter omits the terminal FALSE_ALARM status used by the implementation. [Escalation filter](../../simulation/operational.py#L1056) · [Submission log](evidence/phase_b_submission.log)

- `tests/audit_thao_vy/test_phase_b_emergency.py::test_p1_false_alarm_is_terminal_and_does_not_escalate`
- `tests/audit_thao_vy/test_phase_b_emergency.py::test_p2_closed_incident_does_not_escalate_after_reload`

## D09 · Repeat emergency alert omits links to trigger records

**Medium** · Mode 3 · EMR-3.15 p. 27, VT-21 p. 38.

Submit HELP, MEDICAL, HELP and HELP on one car at successive seconds. The SRS requires one low-severity alert linking the four accepted, time-stamped records. All records and one LOW alert exist, but the alert has no individual trigger links. The repeat counter stores ticks without trigger IDs. [Repeat counter](../../simulation/operational.py#L1085) · [Submission log](evidence/phase_b_submission.log)

- `tests/audit_thao_vy/test_phase_b_emergency.py::test_p1_repeat_alert_links_all_four_trigger_records`

## D10 · Cabin panel omits an asynchronous medical assistance notice

**Medium** · UI / Mode 3 · EMR-3.7 p. 23, EMR-3.14 p. 26, VT-07 and VT-20 p. 37.

Open the incident dashboard and E1 cabin panel in separate Chrome tabs. Send a cardless MEDICAL event through the API with the cabin panel open. The dashboard shows the incident and the fleet feed supplies the occupant message. The cabin displays emergency state without rendering the message required by EMR-3.7. It renders the local action announcement and leaves the fleet message unused in the cabin panel. The harness logs the missing notice as `viewRendersMessage: false`. [Cabin panel](../../frontend/src/App.tsx#L438) · [Browser result](evidence/phase_b_browser.log) · [Harness](../../tests/audit_thao_vy/phase_b_browser_smoke.cjs)

## D11 · Incident presents an out-of-range floor as current context

**Medium** · Mode 3 · EMR-3.4 p. 23.

Inject internal E1/Floor 31 and trigger HELP. HELP should be accepted and an unavailable valid position should remain unknown in the incident. The OPEN record presents Floor 31 as current context because incident creation copies the raw floor. Acceptance of an invalid external message was outside this probe. [Incident creation](../../simulation/operational.py#L1073) · [Submission log](evidence/phase_b_submission.log)

- `tests/audit_thao_vy/test_phase_b_emergency.py::test_p1_incident_must_not_report_invalid_floor_as_valid_context`

## D12 · HELP confirmation omits requests acquired before the stuck transition

**Medium** · Mode 3 · EMR-3.4 p. 23, EMR-3.11 p. 24, Figure 7 p. 22 and Table 5 p. 27.

Trigger HELP with no active calls, assign a hall call to the still-eligible car, then confirm the original HELP as stuck. The transition should link the affected request and requeue it under the stuck policy. The call leaves E1, but the incident's related-request list stays empty. Confirmation keeps the request list from the original HELP instead of capturing work affected by isolation. [Stuck confirmation](../../simulation/operational.py#L1106) · [Submission log](evidence/phase_b_submission.log)

- `tests/audit_thao_vy/test_phase_b_emergency.py::test_p2_help_confirmation_links_requests_acquired_since_original_press`
