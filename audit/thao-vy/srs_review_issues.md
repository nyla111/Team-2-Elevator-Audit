# Phase 3.1 SRS review findings

Seven findings are ready for the repository’s [SRS finding template](../../.github/ISSUE_TEMPLATE/srs_finding.yml). Page references use one-based PDF numbering. SRS-2 covers concurrent-mode behavior and SRS-5 covers configuration. Both inform medical response.

## SRS-1 · EMR-3.9 escalation threshold needs a testable default

- **Section / requirement ID:** EMR-3.9, Figure 8
- **Type:** Incomplete / missing

### Description

EMR-3.9 (PDF p. 23) requires escalation when an incident is unresolved within a “configurable time threshold.” The SRS does not state the initial prototype default, time basis, or whether the timer starts at creation or acknowledgement. Figure 8 (p. 24) limits escalation to incidents that remain OPEN or ACKNOWLEDGED past the threshold. Those eligible states are already defined; default, clock and anchor remain unspecified. VT-27 (p. 38) also depends on the threshold.

### Impact on implementation or testing

Teams can implement different thresholds and obtain different results for the same incident. A deterministic threshold boundary and repeat-notification expectation cannot be derived from the SRS. Existing code's 60 simulated seconds is not a normative value.

### Suggested fix

Specify the default value and units, permitted configuration range and actor/source, timer start event, behavior at the exact boundary, and whether escalation occurs once or repeats. Align VT-27 with that rule.

---

## SRS-2 · Define medical-run behavior when a concurrent blocker arrives or clears

- **Section / requirement ID:** EMR-3.13, EMR-3.14, Table 5
- **Type:** Ambiguous

### Description

EMR-3.13 (PDF p. 25) ranks “medical emergency” above “stuck car.” EMR-3.14 (p. 26) says responder-floor travel occurs “unless the car is stuck or a higher-ranked emergency applies,” and that “A stuck car follows the stuck car response in Table 5.” Table 5 (p. 28) likewise says medical travel is omitted if the car is stuck or a higher-ranked emergency applies. The specific no-travel exception is clear for a car already stuck when medical is triggered, but the SRS does not state whether an in-progress medical run must stop if the car later becomes stuck. It also does not explain how medical remains effective for other behavior while the stuck movement restriction applies.

### Impact on implementation or testing

The expected movement result is testable for the reproduced trigger order (do not start responder-floor travel while stuck). Whether an active run is halted and how state labels, permitted commands, request disposition, notifications, and recovery compose for the combined incidents cannot be fully derived. The current audit uses the explicit EMR-3.14/Table 5 exception for the tested order and records the broader composition as unresolved.

### Suggested fix

State what happens when stuck is reported before and after medical activation, including whether an active medical run is stopped. Specify whether the stuck exception overrides only medical travel or makes stuck the effective response for the whole car; define incident visibility, allowed commands, call handling, and recovery after either incident resolves. Add both event orders to VT-27 or a dedicated verification case.

---

## SRS-3 · Align the obstruction warning boundary across the requirement and tests

- **Section / requirement ID:** FR-1.15 p. 14, Table 5 p. 27, VT-06 p. 37, VT-22 p. 38
- **Type:** Ambiguous

### Description

FR-1.15 (PDF p. 14) says “beyond” and VT-06 says “exceeds.” Table 5 and VT-22 say “after.” These clauses favor a strictly greater comparison. The current VT-22 test asserts a warning at exactly 10 seconds, which Phase B also observed. State the intended comparison explicitly so the test and the requirement agree.

### Impact on implementation or testing

An implementation using `elapsed >= threshold` and one using `elapsed > threshold` differ at one boundary tick. A test exactly at 10 seconds can therefore be judged differently unless the intended comparison is stated.

### Suggested fix

Choose and use one explicit rule in FR-1.15, Table 5 and VT-22, such as “at or after 10 seconds” (`elapsed >= threshold`) or “only when elapsed time exceeds 10 seconds” (`elapsed > threshold`). Keep the configurable threshold and default consistent.

---

## SRS-4 · OR-09 needs a recorded load-source or deferral decision

- **Section / requirement ID:** EMR-3.5, OR-09, FR-1.14, CAP-2
- **Type:** Incomplete / missing

### Description

EMR-3.5 (PDF p. 23) makes overload handling conditional on a reliable load source or labelled test stub. OR-09 (p. 35) asks the project to confirm whether equipment supplies load data, confirm rated loads, or decide on a labelled stub/deferral. The SRS retains this as an open decision. CAP-2 provides proposed ratings, and FR-1.14 calls for labelling a stub input or deferral when load data is unavailable.

### Impact on implementation or testing

The audit cannot determine whether overload handling is in scope or verify the threshold/source. Absence of overload behavior is not itself a defect while the conditional decision remains open.

### Suggested fix

Record the confirmed load source and ratings, or choose a labelled test stub with its threshold and validation, or explicitly defer overload handling. Update OR-09 and the scope/verification references accordingly.

---

## SRS-5 · OR-16 needs responder-floor configuration and medical response decisions

- **Section / requirement ID:** EMR-3.14, EMR-3.16, Table 5, OR-16
- **Type:** Incomplete / missing

### Description

EMR-3.14 (PDF p. 26) and Table 5 (p. 28) use a “configured responder floor” and specify Floor 1 as the current default, pending OR-16 confirmation. OR-16 (p. 36) explicitly asks the team to confirm the responder floor and related behavior. It does not establish the configuration owner, allowed floors, behavior when the configured floor is not served/valid, or how changes are audited. OR-16 also contains open decisions about the HELP confirmation and medical response.

### Impact on implementation or testing

Tests can check default Floor 1 but cannot establish the permitted configuration or safe behavior for invalid/unserved values. Medical response involving E5/rescue cars may depend on those decisions.

### Suggested fix

Name the configuration owner and source, valid floor set, validation and fail-closed behavior, and audit requirements. Resolve the related OR-16 questions about responder-floor hold-open behavior, other occupants, and telephone reports. Keep the rescue wait (120 s default, 600 s maximum in EMR-3.16) separate. Align verification scenarios. Phase B verified default Floor 1 on E5 and found no verified configuration path for another floor.

## SRS-6 · Clarify the scope of communication failure

- **Section / requirement ID:** EMR-3.5 p. 23, EMR-3.11 p. 24, Table 5 p. 27, MNT-4.8/4.9 pp. 28–29, VT-08 p. 37.
- **Type:** Ambiguous.
- **Description:** Table 5 specifies all cars after connection loss or timeout, while MNT-4.8 describes stale affected state. The labelled stub lets an operator disconnect a single car. Phase B exercised that mode and continued to treat shared-interface loss separately.
- **Impact:** Scope determines which cars reject new commands, what remains available during a partial outage, and which snapshots and in-flight IDs reconciliation must cover.
- **Suggested fix:** Define separate single-car feed and shared-interface cases if both exist. Specify trigger, scope, state and required recovery for each, and add scenarios for both. [Phase B evidence](evidence/phase_b_submission.log)

## SRS-7 · Align false-alarm lifecycle wording and status

- **Section / requirement ID:** EMR-3.9 p. 23, EMR-3.15 p. 27, Figure 8 p. 24, VT-21 p. 38.
- **Type:** Ambiguous.
- **Description:** Figure 8 shows acknowledgement before closure and represents the destination as CLOSED, with FALSE_ALARM on the transition. VT-21 specifies Admin false-alarm closure but leaves ordering and representation unstated. The API uses FALSE_ALARM as a terminal status and accepts direct closure.
- **Impact:** API and UI may disagree about enabled actions and filters. Phase B used acknowledged closure as the test precondition. The terminal incident's subsequent escalation is a separate reproduced defect.
- **Suggested fix:** Specify whether acknowledgement is required and whether false alarm is a status or closing outcome. Add equivalent lifecycle cases for HELP and MEDICAL without weakening recovery gates. [Phase B evidence](evidence/phase_b_submission.log)
