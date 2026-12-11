"""Phase B acceptance probes against the SRS software test stub."""
from __future__ import annotations

import asyncio

import pytest

from simulation.operational import OperationalError, OperationalSimulator, operational_simulator
from tests.conftest import api_test_session, bearer, login_dashboard


@pytest.fixture
def sim() -> OperationalSimulator:
    return OperationalSimulator(auto_advance=False, load_from_db=False)


def _confirm_stuck(sim: OperationalSimulator, elevator_id: str = "E1") -> str:
    help_press = sim.trigger_emergency(elevator_id, "HELP")
    return sim.confirm_help_as_stuck(help_press["incident_id"], actor="ADMIN")["incident_id"]


def _assert_stuck_medical_response(sim: OperationalSimulator, stuck_id: str, medical_id: str) -> None:
    car = sim.cars["E1"]
    assert car.current_floor == 8 and car.door_state == "CLOSED"
    now = {
        "medical_run": car.medical_run,
        "medical_stops": [stop.floor for stop in car.stops if stop.kind == "MEDICAL"],
        "medical_acks": [
            record["status"] for record in sim.commands
            if record["command_type"] == "MEDICAL_RUN" and medical_id in record["detail"]
        ],
    }
    trajectory = []
    for _ in range(7):
        sim.advance(1)
        trajectory.append((car.current_floor, car.door_state))
    actual = {
        **now,
        "trajectory": trajectory,
        "executed_trips": [
            (trip["origin_floor"], trip["destination_floor"])
            for trip in sim.trips if trip["elevator_id"] == "E1"
        ],
        "arrivals": sum(event["event_type"] == "MEDICAL_ARRIVAL" for event in sim.events),
    }
    assert sim.incidents[stuck_id].status == "OPEN"
    assert sim.incidents[medical_id].status == "OPEN"
    assert not sim._eligible(car)
    # Recovery is checked separately from the forbidden trip, including each open incident.
    with pytest.raises(OperationalError):
        sim.isolate("E1", "IN_SERVICE")
    sim.incident_action(stuck_id, "ACKNOWLEDGE", actor="TECH")
    sim.incident_action(stuck_id, "RESOLVE", actor="TECH", technician_confirmation=True)
    assert not sim._eligible(car)
    sim.incident_action(medical_id, "ACKNOWLEDGE", actor="ADMIN")
    sim.incident_action(medical_id, "RESOLVE", actor="ADMIN", technician_confirmation=True)
    assert sim._eligible(car)
    print(f"stuck-medical observations: {actual}; stayed isolated after stuck resolution; eligible after both resolved")
    assert actual == {
        "medical_run": False,
        "medical_stops": [],
        "medical_acks": [],
        "trajectory": [(8, "CLOSED")] * 7,
        "executed_trips": [],
        "arrivals": 0,
    }


def test_p0_stuck_medical_off_floor_through_admin_api(monkeypatch: pytest.MonkeyPatch) -> None:
    """EMR-3.14/Figure 10: accept MEDICAL but prohibit the responder run when stuck."""
    monkeypatch.setattr(operational_simulator, "_auto_advance", False)

    async def scenario() -> None:
        async with api_test_session() as client:
            admin = bearer(await login_dashboard(client, "ADMIN-CARD-0001"))
            operational_simulator.cars["E1"].current_floor = 8
            help_press = await client.post(
                "/api/v1/operational/emergency/trigger", json_body={"elevator_id": "E1", "option": "HELP"}
            )
            assert help_press.status_code == 201, help_press.text
            stuck_id = help_press.json()["incident"]["incident_id"]
            confirmed = await client.post(
                "/api/v1/operational/incidents/confirm-stuck", headers=admin,
                json_body={"incident_id": stuck_id},
            )
            assert confirmed.status_code == 200, confirmed.text
            assert confirmed.json()["incident"]["kind"] == "STUCK_CAR"
            medical = await client.post(
                "/api/v1/operational/emergency/trigger", json_body={"elevator_id": "E1", "option": "MEDICAL"}
            )
            assert medical.status_code == 201, medical.text
            _assert_stuck_medical_response(operational_simulator, stuck_id, medical.json()["incident"]["incident_id"])

    asyncio.run(scenario())


@pytest.mark.parametrize("path", ["normal_open", "normal_dwell", "rescue_expiry", "rescue_cancel"])
def test_p0_obstruction_state_survives_door_and_rescue_paths(sim: OperationalSimulator, path: str) -> None:
    """FR-1.15/EMR-3.10: active obstruction stays visible until explicit clear."""
    car_id = "E1"
    if path == "normal_dwell":
        sim.passenger_door_command(car_id, "OPEN")
    elif path.startswith("rescue_"):
        phone = sim.phone_medical_incident(1)
        rescue = sim.dispatch_rescue(phone["incident_id"], wait_seconds=2, confirmed_empty=True)
        car_id = rescue["rescue_car_id"]
        sim.advance(1)
        assert sim.cars[car_id].door_state == "OPEN"
    car = sim.cars[car_id]
    sim.door_obstruction(car_id, True)
    assert car.door_state == "OBSTRUCTED"
    with pytest.raises(OperationalError):
        sim.passenger_door_command(car_id, "CLOSE")
    first_new_command = len(sim.commands)
    if path == "normal_open":
        try:
            sim.passenger_door_command(car_id, "OPEN")
        except OperationalError:
            pass
    elif path == "rescue_cancel":
        sim.cancel_rescue(phone["incident_id"])
    else:
        sim.advance(2)
    assert car.obstruction_started is not None
    assert not any(
        c["command_type"] == "DOOR_COMMAND" and c["status"] == "ACKNOWLEDGED"
        and "action=CLOSE" in c["detail"] for c in sim.commands[first_new_command:]
    )
    assert car.door_state == "OBSTRUCTED"


def test_p0_repeated_active_observation_does_not_reset_obstruction_timer(sim: OperationalSimulator) -> None:
    """FR-1.15: 11 seconds continuously active requires warning despite a repeated active report."""
    sim.door_obstruction("E1", True)
    sim.advance(6)
    sim.door_obstruction("E1", True)
    sim.advance(5)
    assert any(i.kind == "DOOR_OBSTRUCTION" for i in sim.incidents.values())


def test_obstruction_clear_and_retrigger_warns_for_new_episode(sim: OperationalSimulator) -> None:
    for count in (1, 2):
        sim.door_obstruction("E1", True)
        sim.advance(11)
        assert sum(i.kind == "DOOR_OBSTRUCTION" for i in sim.incidents.values()) == count
        sim.door_obstruction("E1", False)
        assert sim.cars["E1"].door_state != "OBSTRUCTED"


@pytest.mark.parametrize("car_id,floor,stale", [("E5", -1, False), ("E1", 8, True)])
def test_p0_normal_open_requires_served_current_floor(sim: OperationalSimulator, car_id: str, floor: int, stale: bool) -> None:
    """FR-1.16 with Table 1/FR-1.17: E5 cannot serve B1 and stale position cannot authorize OPEN."""
    sim.cars[car_id].current_floor = floor
    if stale:
        sim.communication_loss(car_id)
    before = len(sim.commands)
    try:
        sim.passenger_door_command(car_id, "OPEN")
    except OperationalError:
        pass
    assert sim.cars[car_id].door_state == "CLOSED"
    assert not any(c["status"] == "ACKNOWLEDGED" for c in sim.commands[before:])


@pytest.mark.parametrize("kind", ["FIRE", "POWER_FAILURE"])
def test_p0_building_emergency_keeps_active_work_blocked_and_stops_dispatch(sim: OperationalSimulator, kind: str) -> None:
    """EMR-3.3/3.6 and Table 5: preserve active requests; no recall or new dispatch."""
    hall, _ = sim.submit_hall_call(origin_floor=10, direction="UP")
    car_call = sim.submit_car_call("E2", 12)
    freight, _ = sim.submit_hall_call(origin_floor=14, call_type="FREIGHT")
    sim.advance(1)
    assert sim.hall_call_status(hall["request_id"])["status"] == "APPROACHING"
    assert sim.hall_call_status(freight["request_id"])["assigned_car"] == "E5"
    assert sim.car_calls[car_call["request_id"]].status == "IN_TRANSIT"
    original_floors = {car.elevator_id: car.current_floor for car in sim.cars.values()}
    start = len(sim.commands)
    incident = sim.building_emergency(kind)
    new_hall, _ = sim.submit_hall_call(origin_floor=25, direction="UP")
    sim.advance(3)
    assert all(car.availability == "EMERGENCY_UNAVAILABLE" and not sim._eligible(car) for car in sim.cars.values())
    assert original_floors == {car.elevator_id: car.current_floor for car in sim.cars.values()}
    assert new_hall["assigned_car"] is None
    assert not any(c["command_type"] in {"RECALL", "EVACUATION", "MEDICAL_RUN"} for c in sim.commands[start:])
    request_ids = {hall["request_id"], freight["request_id"], car_call["request_id"]}
    assert set(incident["related_requests"]).issuperset(request_ids)
    assert sim.hall_call_status(hall["request_id"])["accepted_at"] == hall["accepted_at"]
    assert {
        "ordinary": sim.hall_call_status(hall["request_id"])["status"],
        "freight": sim.hall_call_status(freight["request_id"])["status"],
        "car": sim.car_calls[car_call["request_id"]].status,
    } == dict.fromkeys(("ordinary", "freight", "car"), "BLOCKED/REQUIRES_RECONCILIATION")


@pytest.mark.parametrize("kind,acknowledge", [("FIRE", False), ("FIRE", True), ("POWER_FAILURE", True)])
def test_p0_building_recovery_requires_mode_specific_evidence(sim: OperationalSimulator, kind: str, acknowledge: bool) -> None:
    """Table 5: FIRE needs policy clear and ACK; power needs restoration, snapshot and reconciliation."""
    incident_id = sim.building_emergency(kind)["incident_id"]
    if acknowledge:
        sim.incident_action(incident_id, "ACKNOWLEDGE", actor="ADMIN")
    try:
        sim.incident_action(incident_id, "RESOLVE", actor="ADMIN", technician_confirmation=True)
    except OperationalError:
        pass
    print(f"{kind}, acknowledged={acknowledge}: {sim.incidents[incident_id].status}, "
          f"eligible={[c.elevator_id for c in sim.cars.values() if sim._eligible(c)]}")
    assert all(not sim._eligible(car) for car in sim.cars.values())


@pytest.mark.parametrize("before_medical", [True, False])
@pytest.mark.parametrize("blocker", ["FIRE", "POWER_FAILURE", "COMMUNICATION_LOSS"])
def test_p0_higher_mode_inhibits_responder_in_both_event_orders(
    sim: OperationalSimulator, before_medical: bool, blocker: str
) -> None:
    """EMR-3.13: active higher restrictions block new dispatch and preserve both incidents."""
    car = sim.cars["E1"]
    car.current_floor = 8
    apply_blocker = (
        (lambda: sim.communication_loss("E1")) if blocker == "COMMUNICATION_LOSS"
        else (lambda: sim.building_emergency(blocker))
    )
    if before_medical:
        high = apply_blocker()
        command_index = len(sim.commands)
        medical = sim.trigger_emergency("E1", "MEDICAL")
    else:
        medical = sim.trigger_emergency("E1", "MEDICAL")
        sim.advance(1)
        assert car.current_floor == 7
        high = apply_blocker()
        command_index = len(sim.commands)
    floor_under_blocker = car.current_floor
    sim.advance(4)
    assert car.current_floor == floor_under_blocker
    assert not sim._eligible(car)
    assert not any(
        c["command_type"] == "MEDICAL_RUN" and c["status"] == "ACKNOWLEDGED"
        for c in sim.commands[command_index:]
    )
    for incident in (high, medical):
        record = sim.incidents[incident["incident_id"]]
        assert record.status == "OPEN"
        assert record.notification_status == "NOTIFIED"


def test_p0_failed_connection_reconcile_does_not_change_request_outcomes(sim: OperationalSimulator) -> None:
    """MNT-4.9/EMR-3.13: failed recovery must retain unresolved request/command outcomes."""
    call = sim.submit_car_call("E1", 9)
    sim.communication_loss("E1")
    assert sim.car_calls[call["request_id"]].status == "BLOCKED/REQUIRES_RECONCILIATION"
    assert any(c["status"] == "UNKNOWN" for c in sim.commands)
    sim.trigger_emergency("E1", "MEDICAL")
    # Observe the physically disconnected state even if the incident changes its availability label.
    assert not sim.cars["E1"].connected
    with pytest.raises(OperationalError):
        sim.passenger_door_command("E1", "OPEN")
    with pytest.raises(OperationalError):
        sim.reconcile_connection("E1", actor="TECHNICIAN")
    assert sim.car_calls[call["request_id"]].status == "BLOCKED/REQUIRES_RECONCILIATION"


def test_p0_connection_loss_remains_reconcilable_after_higher_state_was_resolved(sim: OperationalSimulator) -> None:
    """Table 5/MNT-4.9: connection recovery must remain available after overlap."""
    lost = sim.communication_loss("E1")
    fire = sim.building_emergency("FIRE")
    sim.incident_action(fire["incident_id"], "ACKNOWLEDGE", actor="ADMIN")
    # This baseline folds the clear step into the resolution call. The missing gate is tested separately.
    sim.incident_action(fire["incident_id"], "RESOLVE", actor="ADMIN", technician_confirmation=True)
    assert not sim._eligible(sim.cars["E1"])
    assert sim.incidents[lost["incident_id"]].status == "OPEN"
    # The labelled stub's reconciliation operation supplies a fresh snapshot.
    sim.can_reconcile_connection("E1")


def test_p1_obstruction_cannot_be_resolved_until_it_clears(sim: OperationalSimulator) -> None:
    sim.door_obstruction("E1", True)
    sim.advance(11)
    warning = next(i for i in sim.incidents.values() if i.kind == "DOOR_OBSTRUCTION")
    sim.incident_action(warning.incident_id, "ACKNOWLEDGE", actor="ADMIN")
    try:
        sim.incident_action(warning.incident_id, "RESOLVE", actor="ADMIN", technician_confirmation=True)
    except OperationalError:
        pass
    assert warning.status == "ACKNOWLEDGED"


def test_p1_false_alarm_is_terminal_and_does_not_escalate(sim: OperationalSimulator) -> None:
    incident_id = sim.trigger_emergency("E1", "HELP")["incident_id"]
    sim.incident_action(incident_id, "ACKNOWLEDGE", actor="ADMIN")
    sim.incident_action(incident_id, "FALSE_ALARM", actor="ADMIN")
    first_new_event = len(sim.events)
    sim.advance(120)
    assert not any(
        event["event_type"] == "INCIDENT_ESCALATION" and incident_id in event["detail"]
        for event in sim.events[first_new_event:]
    )


@pytest.mark.parametrize("acknowledged", [False, True])
def test_p1_unresolved_incident_records_security_renotification(sim: OperationalSimulator, acknowledged: bool) -> None:
    """EMR-3.9: use baseline's effective threshold as a fixture, not an SRS default."""
    incident_id = sim.trigger_emergency("E1", "HELP")["incident_id"]
    if acknowledged:
        sim.incident_action(incident_id, "ACKNOWLEDGE", actor="ADMIN")
    sim.advance(59)
    assert not any(e["event_type"] == "INCIDENT_ESCALATION" for e in sim.events)
    sim.advance(2)
    assert any(e["event_type"] == "INCIDENT_ESCALATION" and incident_id in e["detail"] for e in sim.events)
    assert "ESCALATED" in sim.incidents[incident_id].history


@pytest.mark.parametrize("elapsed,repeat_expected", [(59, True), (61, False)])
def test_p1_repeat_alert_window_is_per_car_and_fourth_trigger_counts(
    sim: OperationalSimulator, elapsed: int, repeat_expected: bool
) -> None:
    for option in ("HELP", "MEDICAL", "HELP"):
        sim.trigger_emergency("E1", option)
    sim.trigger_emergency("E2", "HELP")
    assert not any(i.kind == "REPEATED_EMERGENCY" for i in sim.incidents.values())
    sim.advance(elapsed)
    sim.trigger_emergency("E1", "HELP")
    alerts = [i for i in sim.incidents.values() if i.kind == "REPEATED_EMERGENCY"]
    assert bool(alerts) == repeat_expected
    if repeat_expected:
        assert [(i.elevator_id, i.severity) for i in alerts] == [("E1", "LOW")]


def test_p1_repeat_alert_links_all_four_trigger_records(sim: OperationalSimulator) -> None:
    import json
    from dataclasses import asdict

    trigger_ids = []
    for option in ("HELP", "MEDICAL", "HELP", "HELP"):
        trigger = sim.trigger_emergency("E1", option)
        assert trigger["elevator_id"] == "E1" and trigger["created_at"] == sim._now()
        trigger_ids.append(trigger["incident_id"])
        sim.advance(1)
    alert = next(i for i in sim.incidents.values() if i.kind == "REPEATED_EMERGENCY")
    assert alert.severity == "LOW"
    assert len(set(trigger_ids)) == 4
    related_events = [e for e in sim.events if alert.incident_id in e["detail"]]
    linkage_evidence = json.dumps([asdict(alert), related_events], default=str)
    assert all(trigger_id in linkage_evidence for trigger_id in trigger_ids)


def test_p1_staff_scope_and_override_decision_match_audit(monkeypatch: pytest.MonkeyPatch) -> None:
    """EMR-3.8/3.11: real sessions, stuck confirmation, Technician denial and Admin audit."""
    from db import DbConnectionPool
    from tests.conftest import seed_user_row

    monkeypatch.setattr(operational_simulator, "_auto_advance", False)

    async def scenario() -> None:
        async with api_test_session() as client:
            admin = bearer(await login_dashboard(client, "ADMIN-CARD-0001"))
            user_id = await seed_user_row(full_name="Phase B technician", role="TECHNICIAN")
            issued = await client.post("/api/v1/acs/credentials/manage", headers=admin, json_body={
                "action": "ISSUE", "target_user_id": user_id, "target_credential_id": "TECH-PHASE-B",
            })
            assert issued.status_code == 200, issued.text
            tech = bearer(await login_dashboard(client, "TECH-PHASE-B"))
            help_press = await client.post(
                "/api/v1/operational/emergency/trigger", json_body={"elevator_id": "E1", "option": "HELP"}
            )
            assert help_press.status_code == 201, help_press.text
            incident_id = help_press.json()["incident"]["incident_id"]
            confirming = {"incident_id": incident_id, "reason": "Confirmed stuck by staff"}
            path = "/api/v1/operational/incidents/confirm-stuck"
            for headers, code in (({}, 401), (tech, 403)):
                rejected = await client.post(path, json_body=confirming, headers=headers)
                assert rejected.status_code == code, rejected.text
                assert operational_simulator.incidents[incident_id].kind == "HELP"
            confirmed = await client.post(path, json_body=confirming, headers=admin)
            assert confirmed.status_code == 200, confirmed.text
            assert operational_simulator.incidents[incident_id].kind == "STUCK_CAR"
            action_url = "/api/v1/operational/incidents/action"
            ack = await client.post(action_url, headers=tech, json_body={
                "incident_id": incident_id, "action": "ACKNOWLEDGE",
            })
            assert ack.status_code == 200, ack.text
            resolve = await client.post(action_url, headers=tech, json_body={
                "incident_id": incident_id, "action": "RESOLVE", "recovery_confirmed": True,
            })
            assert resolve.status_code == 200, resolve.text
            assert operational_simulator.cars["E1"].availability == "IN_SERVICE"
            async with DbConnectionPool.acquire() as conn:
                records = await conn.fetch(
                    """
                    SELECT action_type, actor_id, event_payload::text AS payload
                    FROM audit_log_chain
                    WHERE target_id = $1 OR event_payload::text LIKE $2 OR actor_id = $3
                    """, incident_id, f"%{incident_id}%", "TECH-PHASE-B",
                )
            assert any(
                row["actor_id"] == "ADMIN-CARD-0001" and "Confirmed stuck by staff" in row["payload"]
                for row in records
            )
            assert any(row["actor_id"] == "TECH-PHASE-B" and row["action_type"] == "INCIDENT_RESOLVED" for row in records)
            tech_actions = [row["action_type"] for row in records if row["actor_id"] == "TECH-PHASE-B"]
            assert any("REJECTED" in action for action in tech_actions), tech_actions

    asyncio.run(scenario())


@pytest.mark.parametrize("option", ["HELP", "MEDICAL"])
def test_p1_cardless_emergency_visible_in_frontend_feeds(option: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """EMR-3.1/3.2/3.4/3.7: verify the feeds used by dashboard and cabin; no browser-latency claim."""
    monkeypatch.setattr(operational_simulator, "_auto_advance", False)

    async def scenario() -> None:
        async with api_test_session() as client:
            admin = bearer(await login_dashboard(client, "ADMIN-CARD-0001"))
            car = operational_simulator.cars["E1"]
            car.current_floor, car.direction = 8, "DOWN"
            trigger = await client.post(
                "/api/v1/operational/emergency/trigger", json_body={"elevator_id": "E1", "option": option},
            )
            assert trigger.status_code == 201, trigger.text
            record = trigger.json()["incident"]
            fleet = (await client.get("/api/v1/fleet/status")).json()
            incidents = (await client.get("/api/v1/operational/incidents", headers=admin)).json()["items"]
            summary = (await client.get("/api/v1/operational/summary")).json()
            row = next(c for c in fleet["elevators"] if c["elevator_id"] == "E1")
            matching = next(i for i in incidents if i["incident_id"] == record["incident_id"])
            assert fleet["source"] == "labelled-test-stub"
            assert matching["notification_status"] == "NOTIFIED" and summary["active_incidents"] == 1
            assert (matching["floor"], matching["direction"], matching["kind"]) == (8, "DOWN", option)
            assert row["message_to_occupants"]
            assert row["available"] == (option == "HELP")
            if option == "MEDICAL":
                assert matching["severity"] == "CRITICAL"
                assert row["state"] == "EMERGENCY_UNAVAILABLE"

    asyncio.run(scenario())


def test_p2_e5_medical_replaces_service_trip_with_default_responder_run(sim: OperationalSimulator) -> None:
    """EMR-3.14: E5 medical follows the same response and retains the interrupted car call."""
    sim.cars["E5"].current_floor = 8
    service = sim.start_service_run(12)
    sim.advance(1)
    assert sim.cars["E5"].current_floor == 9
    med = sim.trigger_emergency("E5", "MEDICAL")
    assert med["severity"] == "CRITICAL"
    assert service["request_id"] in med["related_requests"]
    assert sim.car_calls[service["request_id"]].status == "BLOCKED/REQUIRES_RECONCILIATION"
    for floor in range(8, 0, -1):
        sim.advance(1)
        assert sim.cars["E5"].current_floor == floor
        if floor > 1:
            assert sim.cars["E5"].door_state == "CLOSED"
    assert sim.cars["E5"].door_state == "OPEN"
    assert not sim._eligible(sim.cars["E5"])


def test_p2_medical_on_rescue_car_cancels_existing_dispatch(sim: OperationalSimulator) -> None:
    """EMR-3.14: in-car MEDICAL cancels that car's rescue assignment and preserves the original incident."""
    phone = sim.phone_medical_incident(12)
    rescue = sim.dispatch_rescue(phone["incident_id"], confirmed_empty=True)
    car_id = rescue["rescue_car_id"]
    sim.advance(4)
    assert sim.cars[car_id].rescue_active
    medical = sim.trigger_emergency(car_id, "MEDICAL")
    earlier = sim.incidents[phone["incident_id"]]
    assert earlier.status == "OPEN" and earlier.rescue_car_id is None
    assert "RESCUE_CANCELLED" in earlier.history
    assert not sim.cars[car_id].rescue_active
    assert medical["elevator_id"] == car_id and sim.cars[car_id].stops[0].floor == 1
    assert sim.cars[car_id].stops[0].kind == "MEDICAL"


def test_p2_closed_incident_does_not_escalate_after_reload() -> None:
    """EMR-3.4/3.9: reloading a persisted, already escalated incident retains its history."""
    from db import DbConnectionPool

    async def scenario() -> None:
        async with api_test_session():
            original = OperationalSimulator(auto_advance=False, load_from_db=False)
            incident_id = original.trigger_emergency("E1", "HELP")["incident_id"]
            original.advance(61)
            assert original.incidents[incident_id].history.count("ESCALATED") == 1
            restored = OperationalSimulator(auto_advance=False, load_from_db=False)
            async with DbConnectionPool.acquire() as conn:
                await original.sync_to_db(conn)
                assert await restored.load_from_db(conn)
            assert restored.incidents[incident_id].history.count("ESCALATED") == 1
            # No assumption about recurring reminders. Check EMR-3.9 only once incident is closed.
            if restored.incidents[incident_id].status == "OPEN":
                restored.incident_action(incident_id, "ACKNOWLEDGE", actor="ADMIN")
            restored.incident_action(incident_id, "FALSE_ALARM", actor="ADMIN")
            restored.advance(62)
            assert restored.incidents[incident_id].history.count("ESCALATED") == 1

    asyncio.run(scenario())


def test_p0_reconcile_rejected_by_active_fire_preserves_unknown_request(sim: OperationalSimulator) -> None:
    """MNT-4.9: block dispatch under FIRE without guessing a blocked trip's outcome."""
    request = sim.submit_car_call("E1", 9)
    sim.advance(1)
    sim.building_emergency("FIRE")
    sim.communication_loss("E1")
    car = sim.cars["E1"]
    assert car.availability == "STALE" and not car.connected
    stored = sim.car_calls[request["request_id"]]
    assert stored.status == "BLOCKED/REQUIRES_RECONCILIATION"
    with pytest.raises(OperationalError):
        sim.reconcile_connection("E1", actor="TECHNICIAN")
    assert not sim._eligible(car)
    assert stored.status == "BLOCKED/REQUIRES_RECONCILIATION"


def test_p1_acknowledged_fire_api_confirmation_alone_does_not_restore_dispatch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """EMR-3.9/Table 5: API must require a cleared fire policy before returning cars."""
    monkeypatch.setattr(operational_simulator, "_auto_advance", False)

    async def scenario() -> None:
        async with api_test_session() as client:
            admin = bearer(await login_dashboard(client, "ADMIN-CARD-0001"))
            fire = await client.post(
                "/api/v1/operational/stub/building-event", headers=admin, json_body={"kind": "FIRE"},
            )
            assert fire.status_code == 200, fire.text
            incident_id = fire.json()["incident"]["incident_id"]
            action_url = "/api/v1/operational/incidents/action"
            ack = await client.post(
                action_url, headers=admin, json_body={"incident_id": incident_id, "action": "ACKNOWLEDGE"},
            )
            assert ack.status_code == 200, ack.text
            result = await client.post(action_url, headers=admin, json_body={
                "incident_id": incident_id, "action": "RESOLVE", "recovery_confirmed": True,
            })
            fleet = (await client.get("/api/v1/fleet/status")).json()["elevators"]
            print(f"Fire resolve HTTP {result.status_code}; available={[(c['elevator_id'], c['available']) for c in fleet]}")
            assert all(not car["available"] for car in fleet)

    asyncio.run(scenario())


def test_p1_obstruction_timer_brackets_default_and_records_equality(sim: OperationalSimulator) -> None:
    """VT-06/VT-22: assert each side of 10 seconds and characterize equality."""
    sim.door_obstruction("E1", True)
    assert any(e["event_type"] == "OBSTRUCTION" for e in sim.events)
    sim.advance(9)
    assert not any(i.kind == "DOOR_OBSTRUCTION" for i in sim.incidents.values())
    sim.advance(1)
    print(f"warning_at_exactly_10={any(i.kind == 'DOOR_OBSTRUCTION' for i in sim.incidents.values())}")
    sim.advance(1)
    assert sum(i.kind == "DOOR_OBSTRUCTION" for i in sim.incidents.values()) == 1


def test_p1_fifth_press_does_not_duplicate_alert_or_remove_help_car(sim: OperationalSimulator) -> None:
    for _ in range(5):
        sim.trigger_emergency("E1", "HELP")
        sim.advance(1)
    assert sum(i.kind == "HELP" for i in sim.incidents.values()) == 5
    assert sum(i.kind == "REPEATED_EMERGENCY" for i in sim.incidents.values()) == 1
    assert sim._eligible(sim.cars["E1"])


def test_p1_incident_must_not_report_invalid_floor_as_valid_context(sim: OperationalSimulator) -> None:
    """EMR-3.4: the trigger remains valid even if its floor context is not known."""
    sim.cars["E1"].current_floor = 31
    incident = sim.trigger_emergency("E1", "HELP")
    assert incident["status"] == "OPEN"
    assert incident["floor"] is None


def test_p2_help_confirmation_links_requests_acquired_since_original_press(sim: OperationalSimulator) -> None:
    """EMR-3.4/Figure 7: the stuck transition must record the work it actually affects."""
    help_press = sim.trigger_emergency("E1", "HELP")
    assigned, _ = sim.submit_hall_call(origin_floor=10, direction="UP")
    assert assigned["assigned_car"] == "E1"
    stuck = sim.confirm_help_as_stuck(help_press["incident_id"], actor="ADMIN")
    assert stuck["kind"] == "STUCK_CAR"
    assert sim.hall_call_status(assigned["request_id"])["assigned_car"] != "E1"
    assert assigned["request_id"] in stuck["related_requests"]
