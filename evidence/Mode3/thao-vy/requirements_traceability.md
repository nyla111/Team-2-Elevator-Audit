# Requirement traceability — Mode 3 emergency and door safety

**Baseline:** `7e1b7a6` (production code unchanged on the audit branch). **Specification:** matching SRS copies, SHA-256 `2ecea0bbab337065f10cb32be71ddf0ff3e46b4723e43d118953558149ca93bf`. PDF page references are one-based. All 89 existing tests completed against the disposable database (89 passed in the final bounded run); Independent and Phase B suites were also executed. Existing-test success is regression evidence, not proof of full requirement compliance. See the [final acceptance summary](coverage_gaps.md) and [recorded runs](baseline_results.md). The detailed mapping below reflects the original baseline review.

## Requirement matrix

Per-requirement notes record baseline observations. The final coverage table incorporates the later Phase B evidence.

### EMR-3.1 — PDF p. 21

> Emergency trigger. A passenger or technician shall be able to trigger an emergency/help event, including a medical emergency, from inside a car. The trigger shall never require a card, role, or other permission check. The in-car control shall offer two options, HELP and MEDICAL. A MEDICAL trigger starts EMR-3.14. A HELP trigger creates an incident, a dashboard alert, and an in-car message, but it does not by itself take the car out of service. The car becomes EMERGENCY/UNAVAILABLE as a stuck car only when the equipment reports a stuck event or an Admin confirms the HELP request on the dashboard (Table 5).

- **Expected behavior / acceptance:** anonymous HELP and MEDICAL inputs accepted; two distinct controls; HELP incident + dashboard alert + occupant message while car remains eligible, including repeated HELP; only equipment stuck event or authorized Admin confirmation isolates it. Medical path delegates to EMR-3.14.
- **Implementation:** `simulation/operational.py:1066-1104` (`trigger_emergency`), `1106-1121` (`confirm_help_as_stuck`); `api/incident.py:121-139`; `frontend/src/App.tsx:383-388, 438`; `frontend/src/api.ts` response types.
- **Existing tests:** `tests/test_operational_incidents.py::test_help_raises_alert_but_car_keeps_serving`, `::test_admin_confirmed_stuck_requeues_hall`; `tests/test_verification_scenarios.py::test_vt30_help_request_dispatch_eligibility_and_stuck_transition` (all passed in final baseline run).
- **Coverage gaps:** dashboard alert visibility and latency are not measured in the simulator unit tests; repeated HELP eligibility is in VT-30 but not the passing unit selection. Verify technician vs passenger in-car input route and unauthenticated API behavior.
- **Independent tests:** issue HELP without a token and assert incident, dashboard visibility within PERF-3, occupant message and unchanged eligibility; submit at least five HELP events and assert eligibility; confirm only Admin confirmation or equipment stuck event isolates; verify MEDICAL separately.
- **Potential SRS finding:** none identified for this clause; notification timing depends on PERF-3 (1 second).

### EMR-3.2 — PDF p. 21

> Emergency-state behavior. When a valid car-specific emergency is received (a MEDICAL trigger, a stuck event, or an Admin-confirmed HELP request), SREMS shall mark the car EMERGENCY/UNAVAILABLE, exclude it from new ordinary assignments, show the state, notify security, create an incident, and preserve affected request records. Only explicitly authorized emergency commands, and the responder-floor run of EMR-3.14, may be issued while this state is active.

- **Expected behavior / acceptance:** each listed trigger moves the affected car to unavailable, blocks ordinary assignment, preserves requests, surfaces incident/state and security alert; only commands explicitly allowed by policy can execute.
- **Implementation:** `simulation/operational.py:1066-1121`, `isolate` and `_release_car_hall_calls` (see `:421-486`); `api/incident.py:192-255,257-300`; `acs/fleet_accesscontrol.py:191-262,426-506`; frontend incident/fleet views at `App.tsx:780-850`.
- **Existing tests:** stuck/medical unit tests above; VT-07, VT-20, VT-30; integration role-boundary and incident tests. The 30 passing unit cases include HELP and medical but not every trigger/command combination.
- **Coverage gaps:** enumerate every command endpoint under emergency state; assert source request records and command audit entries are preserved; measure dashboard latency. DB/API and role-boundary tests passed, but this exhaustive policy matrix remains unverified.
- **Independent tests:** parameterize MEDICAL, confirmed HELP, and equipment stuck; attempt ordinary hall/car calls and each staff override as resident, Technician, and Admin; assert only permitted commands pass and request records survive.
- **Potential SRS finding:** “explicitly authorized emergency commands” depends on configured policy, but the SRS does not enumerate the complete command allowlist here. Cross-check UC-08 and policy before treating as an ambiguity.

### EMR-3.3 — PDF pp. 22–23

> Active requests during emergencies. Requests assigned to an affected car shall be marked BLOCKED/REQUIRES_RECONCILIATION or requeued to another eligible car according to the scenario policy. The system shall not silently drop them or mark them complete without evidence from the elevator interface.

- **Expected behavior / acceptance:** affected hall and car requests remain traceable; each scenario applies its Table 5 disposition (for example, stuck: hall calls requeued, car calls blocked; medical: same; fire/power: active requests blocked; door obstruction: calls remain queued); no unsupported completion.
- **Implementation:** `simulation/operational.py:421-486` (`_release_car_hall_calls`), `isolate`; `:1123-1142` building events; `:1092-1103` medical; simulator persistence in `sync_to_db`.
- **Existing tests:** `test_admin_confirmed_stuck_requeues_hall`, `test_medical_nonstop_to_responder_floor`, `test_building_fire_suspends_dispatch_no_recall_and_recovery`, `test_communication_loss_requeues_and_no_blind_retry`; VT-07/20/27/30.
- **Coverage gaps:** fire/power active hall and car request states are not asserted against Table 5. Fire active hall call was independently probed: it remained `QUEUED`, had no assigned car, and its reassignment count rose to 4; Table 5 calls for active requests to be `BLOCKED/REQUIRES_RECONCILIATION`. No car-call fire case was run.
- **Independent tests:** create assigned hall and car calls, inject each emergency mode, assert Table 5-specific state/history; resolve/reconcile and assert only valid requeue/reassignment; ensure no completion without interface arrival evidence.
- **Potential defect:** fire event requeues hall calls instead of retaining the required blocked/reconciliation state (see `defect_candidates.md`). It is not silently lost, but is inconsistent with the explicit Table 5 fire policy.

### EMR-3.4 — PDF p. 23

> Emergency event record. Each emergency incident shall contain the event type, elevator/building scope, current valid floor and direction where known, timestamp, trigger/source, state transition, notification status, related requests, and resolution history.

- **Expected behavior / acceptance:** persisted incident record contains all listed fields, with null/unknown only where location/direction is unavailable; record captures transitions, notifications, related request IDs and resolution actor/time/history.
- **Implementation:** `Incident` dataclass `simulation/operational.py:104-126`; `_create_incident` `:949-987`; serializers/listing and DB sync in same module; incident API `api/incident.py:165-190,788+`.
- **Existing tests:** `test_emr34_incident_fields_populated`; integration audit/lifecycle tests; VT-07/20/21/27/30.
- **Coverage gaps:** persisted record completeness across every source/mode and unknown direction need checking. Incident API/DB integration and restart tests passed, but do not cover every required field combination.
- **Independent tests:** inspect each record at creation, after escalation, after acknowledge/resolve/close and after process reload; validate all required fields against source event and active request IDs.
- **Potential SRS finding:** none confirmed. The phrase “state transition” could mean car-state and incident-state histories; Figure 8 emphasizes incident lifecycle. Clarify if the implementation's `history` is intended to cover both.

### EMR-3.5 — PDF p. 23; Table 5 pp. 27–28

> Emergency modes. The prototype implements fire, power failure, medical emergency, stuck car, door obstruction, communication failure, and overload, as mapped in Table 5. Overload handling is conditional on OR-09 and shall be implemented only if a reliable load-data source or test-stub mechanism is confirmed. Each mode shall have a documented trigger, state change, request handling, notification, and recovery condition. Door obstruction and overload leave the car in its current availability state, and communication failure marks state STALE/UNTRUSTED (MNT-4.8); fire, power failure, medical emergency, and stuck car place cars in EMERGENCY/UNAVAILABLE (EMR-3.2).

- **Expected behavior / acceptance:** mode-by-mode conformance to Table 5 trigger/scope/state/request/notification/recovery/resolver; overload is conditional on OR-09; obstruction/overload do not change availability; comm loss marks stale; other listed emergency modes isolate as stated.
- **Implementation:** simulator emergency methods `:1066-1215`, `_advance_locked` `:758-832`; API injected events `api/incident.py:507-640`; fleet role checks in `acs/fleet_accesscontrol.py`.
- **Existing tests:** incident unit suite, including fire, obstruction, comm loss, fault and medical; VT-06/07/08/20/22/27/30. No explicit power-failure test appears in relevant test names; overload is not represented in the simulator car/event model located in this audit.
- **Coverage gaps:** explicit power failure, all Table 5 role/recovery paths, overload conditional status and test-stub source, incident event/persistence for each mode.
- **Independent tests:** table-driven mode/state/requests/notification/recovery and resolver role checks; do not fail overload absence until OR-09 source decision is resolved.
- **Potential SRS finding:** OR-09 remains open (PDF p. 35): load source and rated-load confirmation unresolved. EMR-3.5 correctly makes overload conditional, but the project must record the decision before claiming that mode complete.

### EMR-3.6 — PDF p. 23; Table 5 pp. 27–28

> Building-wide events. For fire or building-wide power failure, the system shall apply the configured building-emergency policy to affected cars and suspend ordinary assignments. The default building-emergency policy is: all affected cars enter EMERGENCY/UNAVAILABLE, no new ordinary assignment is made, active requests are handled as in EMR-3.3, and no recall or evacuation movement is commanded. Any further behavior, such as recalling cars to a floor, shall be added to this policy as an explicit, tested rule. It shall not invent or claim a real-world evacuation/recall behavior that has not been defined and tested.

- **Expected behavior / acceptance:** fire and power failure isolate all affected cars, prevent new ordinary assignments, apply EMR-3.3/Table 5 request handling, and command no recall/movement; event is labelled simulated/test-stub when appropriate.
- **Implementation:** `building_emergency` `simulation/operational.py:1123-1142`; API `api/incident.py:507-553`; fire tests in unit and integration suites.
- **Existing tests:** `test_building_fire_suspends_dispatch_no_recall_and_recovery`; `test_open_phone_medical_does_not_freeze_fleet_after_fire_resolved`; `test_rescue_can_be_redispatched_after_fire_resolved`; VT-07/27; fire restart integration (all passed in final baseline run).
- **Coverage gaps:** power-failure API and active requests; no commanded-motion assertion with cars already moving; existing fire test asserts new request queued, not active-request disposition.
- **Independent tests:** inject fire and power failure with each request type assigned/in-flight; assert no new assignment or commanded motion, all cars unavailable, active requests match Table 5, and recovery waits for policy clearance plus authorized resolution.
- **Potential defect:** active hall requests observed queued during fire rather than blocked/reconciliation; evidence is recorded under EMR-3.3.

### EMR-3.7 — PDF p. 23

> Emergency notification. On receipt of a valid emergency, the system shall record the incident and surface an alert on the monitoring dashboard within the time in PERF-3. The affected-car interface shall show an occupant-facing message and, where supported by the prototype, an audible announcement. A public-address broadcast is optional and shall be clearly simulated if no PA interface exists.

- **Expected behavior / acceptance:** incident and dashboard security alert visible within PERF-3 (1 second under normal conditions); affected occupant sees a message; audio where supported; PA optional and simulated if present.
- **Implementation:** incident notification fields and event stream in simulator; `api/incident.py:121-139,165-190`; dashboard view `frontend/src/App.tsx:780-850`; occupant message shown from fleet status in `App.tsx:438`.
- **Existing tests:** operational incident tests and VT-07/20/30; those tests do not establish wall-clock dashboard latency.
- **Coverage gaps:** no measured alert latency or audible/accessible behavior evidence; frontend runtime cannot be built here because Node is unavailable.
- **Independent tests:** instrument event receipt to dashboard rendering under normal conditions; assert <=1 second; check passenger UI message and accessible text; confirm PA output carries a test-stub label.
- **Potential SRS finding:** PERF-3 specifies the timing threshold; no additional ambiguity noted.

### EMR-3.8 — PDF p. 23

> Emergency override. Only an Admin (Security manager or Building owner) may issue emergency overrides, and only those explicitly permitted by the configured policy. Each override shall be authenticated (UC-08), validated, audited, and associated with a reason.

- **Expected behavior / acceptance:** Admin-only permitted override; authenticate, validate policy and preconditions; persist actor/time/target/reason/outcome; reject Technician/passenger with audit and no command.
- **Implementation:** incident override endpoints `api/incident.py:257-416,417-506,507-553`; `FleetAccessControl.validate_emergency_override` `acs/fleet_accesscontrol.py:191-262`; rescue validator `:264+`; UI `App.tsx:826+`.
- **Existing tests:** `tests/test_incident_fleet_audit_integration.py` rescue/cancel/role/precondition tests; VT-13 and VT-32 (all collected tests passed in final baseline run). Independent unauthenticated medical-override check also passed.
- **Coverage gaps:** per-override reason/audit checks; denied caller must produce no simulator mutation; policy matrix for each override.
- **Independent tests:** run every override as Admin, Technician, passenger, invalid/expired credential; compare audit entry and simulator state; test policy-denied Admin operation.
- **Potential SRS finding:** “configured policy” is referenced without a complete policy table for all override types; compare with UC-08 and API payload enums.

### EMR-3.9 — PDF p. 23; Figure 8 p. 24

> Emergency resolution. Authorized staff shall be able to acknowledge, handle, and resolve an incident. An emergency car shall not return to normal dispatch until the required recovery condition is satisfied and an authorized state transition is recorded. An incident not resolved within a configurable time threshold shall be escalated by re-notifying security, and the escalation shall be recorded.

- **Expected behavior / acceptance:** lifecycle OPEN → ACKNOWLEDGED → RESOLVED → CLOSED, or FALSE_ALARM where allowed; authorization and Table 5 recovery checks enforced; incident car not dispatchable before successful recorded transition; unresolved incident escalates after configured threshold with re-notification and record.
- **Implementation:** `preview_incident_action` and `incident_action` `simulation/operational.py:1411-1550+`; `_escalate_incidents` `:1030+`; API `api/incident.py:192-255`; ACS role checks `acs/fleet_accesscontrol.py:426-506`.
- **Existing tests:** incident lifecycle, recovery and fire tests; VT-21 and VT-27; integration role boundaries and audits.
- **Coverage gaps:** no configuration interface for escalation threshold located; implementation threshold appears fixed at 60 simulated seconds. No wall-clock notification timing/re-notification integration test completed.
- **Independent tests:** configurable boundary tests at threshold−1, threshold, threshold+1; verify one escalation, new notification/audit, and no service restoration before all Table 5 conditions and resolver role hold.
- **Potential SRS finding:** threshold is described as configurable but no initial default is specified. Code's 60 seconds cannot be judged against a normative default; propose adding a default and configuration source. `srs_review.md` records this.

### EMR-3.10 — PDF p. 24

> Door safety. Door-open and door-close restrictions are specified in FR-1.15 and FR-1.16. They shall be verified by test cases and shall not be represented as hardware-certified protection.

- **Expected behavior / acceptance:** verify both FR-1.15 and FR-1.16 with software tests; UI/docs identify simulation-only interlock and do not claim hardware certification.
- **Implementation:** door logic `simulation/operational.py:1180-1215`; route `api/incident.py:141-157`; UI controls `frontend/src/App.tsx:390-395,438`.
- **Existing tests:** repository test `test_obstruction_inhibits_close_and_stops_motion_until_clear`; VT-06/22; the repository has no valid-floor door-open case. Independent tests now cover invalid floor at simulator/API level and valid floor in the simulator.
- **Coverage gaps:** FR-1.16 invalid-floor acceptance is violated; latest-state freshness and end-to-end presentation labeling remain untested.
- **Independent tests:** `test_fr116_rejects_door_open_at_invalid_floor`, `test_fr116_api_does_not_acknowledge_open_at_invalid_floor`, and `test_fr116_allows_open_at_valid_current_floor`; FR-1.15 obstruction test is separate.
- **Potential defect:** see FR-1.16.

### EMR-3.11 — PDF p. 24; Table 5 pp. 27–28

> Incident-response mapping. For each emergency mode implemented in the prototype, SREMS shall apply the trigger, scope, state change, request handling, notification, and recovery condition defined in Table 5. A mode that is not listed is not implemented. Recovery shall be performed only by the resolver role named for that mode (an Admin may always act in place of a Technician; a Technician may not act in place of an Admin) and shall be audited (EMR-3.9).

- **Expected behavior / acceptance:** all Table 5 rows conform across six dimensions; recovery actor matches table, with Admin substitution for Technician only; full audit.
- **Implementation:** mode functions in `simulation/operational.py:1066-1215`; API auth/action routes `api/incident.py:192-300,507-640`; `_ADMIN_ONLY_INCIDENT_KINDS` and validation in `acs/fleet_accesscontrol.py:29-39,426-506`.
- **Existing tests:** operational incident tests; integration technician boundaries and audit; VT-07/13/20/27/30.
- **Coverage gaps:** no exhaustive Table 5 resolver matrix. Especially verify fire/medical/door obstruction Admin-only vs stuck/communication/power Technician allowed as Table 5 specifies; verify role denial audit.
- **Independent tests:** table-driven test for every mode × resolver role, checking authorization, recovery precondition, state transition, and audit payload.
- **Potential defect:** role-matrix behavior requires end-to-end verification; no confirmed role mismatch from static mapping alone.

### EMR-3.13 — PDF p. 25

> Concurrent incidents. If several emergency modes are active, the most restrictive one applies, in this order: fire, power failure, communication failure, medical emergency, stuck car, door obstruction, overload. Lower-ranked incidents stay open and notified; only their dispatch restrictions are superseded.

- **Expected behavior / acceptance:** highest-ranked state/dispatch restriction applies; lower-ranked incident records remain open/notified; resolving the higher mode does not erase lower mode or release a car still constrained by it.
- **Implementation:** medical trigger checks active fire/power only at `simulation/operational.py:1092-1103`; building recovery checks other active building and car-specific incidents at `:1507-1518`; no common explicit priority resolver located.
- **Existing tests:** `test_open_phone_medical_does_not_freeze_fleet_after_fire_resolved`, `test_rescue_can_be_redispatched_after_fire_resolved`; VT-27 tests fire + stuck only.
- **Coverage gaps:** no matrix of all ordered pairs, particularly communication + medical, stuck + medical, and obstruction/overload layering.
- **Independent tests:** exercise every higher/lower pair; verify status, dispatch eligibility, command allowance, incident persistence/notification, and recovery after resolving in both possible orders.
- **Potential defect:** reproduced: confirmed stuck car followed by MEDICAL trigger schedules a Floor 1 `MEDICAL` stop and sets `medical_run=True`. This conflicts with EMR-3.14's stuck-car exception and priority order; see defect register.
- **Potential SRS finding:** “only their dispatch restrictions are superseded” does not define how lower incident state, in-car messaging, and recovery conditions compose. Ask SRS owners to specify state/command composition for concurrent incidents beyond the VT-27 fire + stuck example.

### EMR-3.14 — PDF p. 26; Table 5 p. 28

> Medical emergency. A passenger shall be able to trigger a medical emergency from the in-car emergency control without presenting a card or any other permission. SREMS shall treat it as a single-car emergency with the highest incident severity: the car is marked EMERGENCY/UNAVAILABLE, security is notified immediately with the car, floor, and direction, and the occupant interface shows that help has been requested. Hall calls assigned to the car are requeued, and its car calls are marked BLOCKED/REQUIRES_RECONCILIATION (EMR-3.3). Unless the car is stuck or a higher-ranked emergency applies (EMR-3.13), it shall then travel non-stop to the configured responder floor (default Floor 1) and open its doors there (FR-1.16). A stuck car follows the stuck car response in Table 5. An Admin resolves the incident (EMR-3.9). When the ill person has not yet entered a car, or the Admin is informed of the emergency by telephone, the Admin may send a rescue car (EMR-3.16). If the affected car is E5 or a rescue car, the same behavior applies, and any rescue dispatch to that car is cancelled by the system and reported to the Admin.

- **Expected behavior / acceptance:** no-card/no-permission medical trigger; highest severity, immediate alert with current car/floor/direction and occupant message; hall requeue, car-call block; nonstop responder-floor trip/open only when not stuck or superseded; Admin resolution; E5/rescue car applies same response and cancels/report rescue dispatch to it.
- **Implementation:** `trigger_emergency` `simulation/operational.py:1066-1104`; `confirm_rescue_boarding` `:1360+`; API passenger/phone/rescue flows `api/incident.py:121-139,302-416,462-505`; ACS roles `acs/fleet_accesscontrol.py`.
- **Existing tests:** `test_medical_nonstop_to_responder_floor`, `test_admin_phone_rescue_and_boarding`, `test_rescue_wait_expiry_releases_without_closing_incident`, `test_rescue_car_blocks_door_close_and_preserves_wait_on_open`; integration rescue and audit test; VT-20.
- **Coverage gaps:** stuck + medical is a reproduced mismatch; E5/rescue-car medical and cancellation/reporting behavior not found in existing test names; medical car-call reconciliation and alert latency not established; responder floor appears hard-coded to 1.
- **Independent tests:** no-card medical; assert calls, fields, alert time, nonstop travel and door opening; inject stuck/fire/power/communication first; exercise E5, active rescue, cancellation, Admin report before/after boarding and audit.
- **Potential defect:** medical run is started when the car has a confirmed stuck incident (see EMR-3.13 defect).
- **Potential SRS finding:** Table 5 says medical incident resolver Admin; EMR-3.14 repeats Admin. No ambiguity there. “Configured responder floor” names no configuration mechanism/default override behavior beyond Floor 1.

### EMR-3.15 — PDF p. 27

> Repeated emergency triggers. Every emergency trigger shall be recorded with its car and time and shall be treated as valid, including repeated triggers. If one car receives more than three triggers within 60 seconds (default, configurable), SREMS shall add one low-severity security alert that links them. Staff may close an incident as FALSE_ALARM when they resolve it (EMR-3.9). This also applies to misuse of the medical option, which an Admin can review in the incident record (EMR-3.4); in-car video is out of scope (Section 2.3).

- **Expected behavior / acceptance:** all triggers have individual car/time records; trigger 4 in rolling/default 60 seconds yields one low alert linked to trigger incidents; triggers remain valid; false-alarm closure supported, including medical misuse; Admin can review details.
- **Implementation:** `_emergency_triggers` and `trigger_emergency` `simulation/operational.py:229-240,1085-1090`; `_escalate_incidents` `:1030+`; false alarm route/action `api/incident.py:192-255`, ACS audit map `acs/fleet_accesscontrol.py:35-40`.
- **Existing tests:** `test_repeated_trigger_and_incident_escalation`; `test_vt21_repeated_emergency_triggers_and_false_alarm`.
- **Coverage gaps:** distinguish one low alert linked to all trigger records from one generic incident; boundary at exactly 60 seconds, >60, 5+ triggers, mixed HELP/MEDICAL, false-alarm role and DB links. VT-21 passed alone and in full baseline; the independent four-trigger simulator assertion passed, but those linkage/boundary details remain open.
- **Independent tests:** use fixed clock at 0/60/61 seconds; send 4+ alternating trigger types; assert every trigger persists and alert has all linked IDs; false-alarm a medical trigger and verify audited closure.
- **Potential SRS finding:** repeated alert vs “every emergency trigger” record linkage should specify whether the alert itself is an incident or a security-alert entity. Table 5 and EMR-3.4 imply linked records; implementation currently creates a `REPEATED_EMERGENCY` incident.

### FR-1.15 — PDF p. 14; VT-06 p. 37; VT-22 p. 38

> Door obstruction. While a valid obstruction event is active, the system shall inhibit/reject a normal door-close command and record the obstruction. If the obstruction persists beyond a configurable threshold (initial prototype default: 10 seconds), the system shall create a warning/incident and notify security. It shall never bypass the obstruction by forcing a close command. The door state values are CLOSED, OPEN, CLOSING, and OBSTRUCTED; OBSTRUCTED lasts from the obstruction event until it clears.

- **Expected behavior / acceptance:** active obstruction blocks normal close and is recorded; state remains OBSTRUCTED until clear; after configured threshold (> threshold; default 10 seconds), warning/incident and security notification; no forced close.
- **Implementation:** `door_obstruction` and `passenger_door_command` `simulation/operational.py:1180-1215`; `_advance_locked` threshold `:758-790`; API `api/incident.py:612-634`; frontend close disable for rescue only, ordinary obstruction feedback through API `App.tsx:390-395,438`.
- **Existing tests:** `test_obstruction_inhibits_close_and_stops_motion_until_clear`; VT-06/22. The passing unit run includes the direct simulator obstruction test.
- **Coverage gaps:** the code threshold is fixed at 10 (not configurable); event recording, security notification delivery, strict “beyond” vs “at least” boundary, repeated clear/re-trigger, and stale sensor behavior need checking.
- **Independent tests:** assert t=9 no warning, t=10 behavior against SRS “beyond” wording and VT-22's “after 10s”, t=11 warning; confirm close remains rejected until clear and no close command log; verify security alert delivery.
- **Potential defect:** implementation uses `>=10` and a fixed literal, while FR-1.15 calls the threshold configurable. Whether the exact boundary is inconsistent is entangled with VT-22 wording (“after 10 seconds”); configuration is the clearer gap.

### FR-1.16 — PDF p. 15

> Door/floor consistency. The system shall not issue a normal door-open command unless the latest valid state indicates that the car is at a valid floor. This is a software rule and not a claim of physical interlock certification.

- **Expected behavior / acceptance:** OPEN command accepted only when the latest valid position is fresh and one of served floors (B1 or 1–30 as applicable); otherwise reject and do not issue interface command. Software-only claim must be clear.
- **Implementation:** `passenger_door_command` `simulation/operational.py:1191-1215` checks connection/availability/motion but does not validate current floor; endpoint `api/incident.py:141-157`; UI `frontend/src/App.tsx:390-395`.
- **Existing tests:** repository tests have no open-command case for invalid/unknown/stale floor; existing door test covers obstruction and motion. The independent invalid-floor simulator/API reproductions fail; the direct valid-floor positive control passes.
- **Coverage gaps:** latest-state freshness, E5/unserved floor constraints, unknown state, and command-log absence when denied.
- **Independent tests:** `test_fr116_rejects_door_open_at_invalid_floor`, `test_fr116_api_does_not_acknowledge_open_at_invalid_floor`, and `test_fr116_allows_open_at_valid_current_floor`; test fresh/unknown/stale and E5/unserved values next.
- **Potential defect (reproduced):** set simulated E1 `current_floor=31` and issue normal OPEN; command succeeds and door state becomes `OPEN`. This violates FR-1.16's explicit valid-floor precondition.

## Corrected requirement mapping and coverage overview

The SRS confirms that EMR-3.1 distinguishes HELP (no isolation by itself) from MEDICAL; the earlier preliminary mapping must not treat all emergency triggers as isolation events. EMR-3.5 includes conditional overload but OR-09 remains open. EMR-3.13 gives an explicit seven-mode priority order. EMR-3.14 expressly forbids medical responder travel when the car is stuck or a higher-ranked emergency applies. FR-1.16 is independent of obstruction handling and was absent from repository door tests; the independent suite now covers invalid-floor rejection and a valid-floor positive control.

Existing relevant test names cover HELP, stuck confirmation, medical, fire, obstruction, rescue, repeat triggers, escalation, and some role/audit integration. Existing coverage does not prove timing, all Table 5 modes/roles, every concurrent-mode pair, persisted record completeness, FR-1.16, or the SRS-specific request-state behavior for each emergency. The 89 passed baseline tests are regression evidence only, not a compliance conclusion.
