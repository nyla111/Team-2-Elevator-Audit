"""Independent Phase 3.1 tests derived from Group 4 SRS v1.1.

These tests intentionally fail on the three reproduced baseline behaviors.
They exercise only the software test stub and do not imply physical safety.
"""
from __future__ import annotations

import asyncio

import pytest

from api import app
from db import DbConnectionPool
from simulation.operational import OperationalError, OperationalSimulator, operational_simulator
from tests.conftest import AsgiClient, api_test_session, bearer, login_dashboard


def test_fr116_rejects_door_open_at_invalid_floor() -> None:
    """FR-1.16, PDF p. 15: normal OPEN requires latest valid floor state."""
    sim = OperationalSimulator(load_from_db=False)
    sim.cars["E1"].current_floor = 31

    with pytest.raises(OperationalError):
        sim.passenger_door_command("E1", "OPEN")


def test_fr116_api_does_not_acknowledge_open_at_invalid_floor() -> None:
    """FR-1.16, PDF p. 15: the HTTP path must enforce the floor precondition too."""
    operational_simulator.reset()
    operational_simulator.cars["E1"].current_floor = 31
    try:
        response = asyncio.run(
            AsgiClient(app).post(
                "/api/v1/operational/doors",
                json_body={"elevator_id": "E1", "action": "OPEN"},
            )
        )
        # FR-1.16 specifies the command/state outcome, not an HTTP status code.
        assert operational_simulator.cars["E1"].door_state != "OPEN"
    finally:
        operational_simulator.reset()


def test_fr116_allows_open_at_valid_current_floor() -> None:
    """Positive control: FR-1.16 prohibits opening at invalid floors only."""
    sim = OperationalSimulator(load_from_db=False)
    sim.cars["E1"].current_floor = 10

    result = sim.passenger_door_command("E1", "OPEN")

    assert next(e for e in result["elevators"] if e["elevator_id"] == "E1")["door_state"] == "OPEN"
    assert sim.cars["E1"].door_state == "OPEN"


def test_emr314_stuck_car_does_not_start_medical_responder_run() -> None:
    """EMR-3.13/3.14, PDF pp. 25–26: stuck response supersedes medical travel."""
    sim = OperationalSimulator(load_from_db=False)
    help_incident = sim.trigger_emergency("E1", "HELP")
    stuck = sim.confirm_help_as_stuck(help_incident["incident_id"], actor="ADMIN")

    sim.trigger_emergency("E1", "MEDICAL")

    assert sim.incidents[stuck["incident_id"]].kind == "STUCK_CAR"
    assert sim.cars["E1"].medical_run is False
    assert not any(stop.kind == "MEDICAL" for stop in sim.cars["E1"].stops)


def test_emr314_api_stuck_confirmation_suppresses_medical_run() -> None:
    """API-level EMR-3.13/3.14 reproduction through the Admin confirmation path."""
    async def scenario() -> None:
        async with api_test_session() as client:
            admin_token = await login_dashboard(client, "ADMIN-CARD-0001")
            help_resp = await client.post(
                "/api/v1/operational/emergency/trigger",
                json_body={"elevator_id": "E1", "option": "HELP"},
            )
            incident_id = help_resp.json()["incident"]["incident_id"]
            stuck_resp = await client.post(
                "/api/v1/operational/incidents/confirm-stuck",
                headers=bearer(admin_token),
                json_body={"incident_id": incident_id},
            )
            assert stuck_resp.status_code == 200
            medical_resp = await client.post(
                "/api/v1/operational/emergency/trigger",
                json_body={"elevator_id": "E1", "option": "MEDICAL"},
            )
            assert medical_resp.status_code == 201
            assert operational_simulator.cars["E1"].medical_run is False
            assert not any(s.kind == "MEDICAL" for s in operational_simulator.cars["E1"].stops)

    asyncio.run(scenario())


def test_emr36_fire_blocks_active_hall_request_for_reconciliation() -> None:
    """EMR-3.3/3.6, PDF pp. 22–23 and Table 5 p. 27: fire blocks active calls."""
    sim = OperationalSimulator(load_from_db=False)
    request, _ = sim.submit_hall_call(origin_floor=10, direction="UP")
    assert request["status"] == "ASSIGNED"
    assert request["assigned_car"] is not None

    sim.building_emergency("FIRE")

    state = sim.hall_call_status(request["request_id"])
    assert state["status"] == "BLOCKED/REQUIRES_RECONCILIATION"
    assert state["assigned_car"] is None


def test_emr36_api_fire_keeps_active_hall_request_blocked() -> None:
    """API-level Table 5 fire request-state check with the real audit database."""
    async def scenario() -> None:
        async with api_test_session() as client:
            admin_token = await login_dashboard(client, "ADMIN-CARD-0001")
            hall_resp = await client.post(
                "/api/v1/operational/hall-calls",
                json_body={"origin_floor": 10, "direction": "UP", "call_type": "ORDINARY"},
            )
            assert hall_resp.json()["request"]["status"] == "ASSIGNED"
            request_id = hall_resp.json()["request"]["request_id"]
            fire_resp = await client.post(
                "/api/v1/operational/stub/building-event",
                headers=bearer(admin_token),
                json_body={"kind": "FIRE"},
            )
            assert fire_resp.status_code == 200
            status_resp = await client.get(f"/api/v1/operational/hall-calls/{request_id}")
            assert status_resp.json()["request"]["status"] == "BLOCKED/REQUIRES_RECONCILIATION"

    asyncio.run(scenario())


def test_fr115_obstruction_stays_inhibited_and_warns_after_ten_seconds() -> None:
    """FR-1.15, PDF p. 14 / VT-06, 22: test beyond (not at) ambiguous 10s boundary."""
    sim = OperationalSimulator(load_from_db=False)
    sim.door_obstruction("E1", True)
    with pytest.raises(OperationalError):
        sim.passenger_door_command("E1", "CLOSE")

    sim.advance(9)
    assert not any(i.kind == "DOOR_OBSTRUCTION" for i in sim.incidents.values())
    sim.advance(2)
    assert sum(i.kind == "DOOR_OBSTRUCTION" for i in sim.incidents.values()) == 1
    with pytest.raises(OperationalError):
        sim.passenger_door_command("E1", "CLOSE")

    sim.door_obstruction("E1", False)
    assert sim.cars["E1"].door_state == "OPEN"


def test_emr315_every_repeated_trigger_is_recorded_with_one_alert() -> None:
    """EMR-3.15, PDF p. 27: four valid triggers create one linked repeat incident."""
    sim = OperationalSimulator(load_from_db=False)
    triggers = [sim.trigger_emergency("E2", "HELP") for _ in range(4)]

    assert len(triggers) == 4
    repeats = [i for i in sim.incidents.values() if i.kind == "REPEATED_EMERGENCY"]
    assert len(repeats) == 1
    assert repeats[0].severity == "LOW"
    assert len([i for i in sim.incidents.values() if i.kind == "HELP"]) == 4


def test_emr39_stuck_incident_requires_acknowledge_and_recovery_before_service() -> None:
    """EMR-3.9/3.11, PDF pp. 23–24: authorized recovery gates return to dispatch."""
    sim = OperationalSimulator(load_from_db=False)
    help_incident = sim.trigger_emergency("E1", "HELP")
    stuck = sim.confirm_help_as_stuck(help_incident["incident_id"], actor="ADMIN")
    assert sim.cars["E1"].availability == "EMERGENCY_UNAVAILABLE"

    sim.incident_action(stuck["incident_id"], "ACKNOWLEDGE", actor="TECH-1")
    sim.incident_action(
        stuck["incident_id"], "RESOLVE", actor="TECH-1", technician_confirmation=True
    )

    assert sim.incidents[stuck["incident_id"]].status == "RESOLVED"
    assert sim.cars["E1"].availability == "IN_SERVICE"


def test_emr313_fire_resolution_does_not_clear_active_stuck_incident() -> None:
    """EMR-3.13, PDF p. 25 / VT-27: lower incident remains constraining and open."""
    sim = OperationalSimulator(load_from_db=False)
    help_incident = sim.trigger_emergency("E1", "HELP")
    stuck = sim.confirm_help_as_stuck(help_incident["incident_id"], actor="ADMIN")
    fire = sim.building_emergency("FIRE")

    sim.incident_action(fire["incident_id"], "RESOLVE", actor="ADMIN", technician_confirmation=True)

    assert sim.incidents[stuck["incident_id"]].status == "OPEN"
    assert sim.cars["E1"].availability == "EMERGENCY_UNAVAILABLE"


def test_security_decision_fails_closed_when_database_pool_is_unavailable() -> None:
    """Fail-closed cross-check: unavailable authorization store cannot dispatch a car."""
    previous_pool = DbConnectionPool._pool
    DbConnectionPool._pool = None
    operational_simulator.reset()
    try:
        response = asyncio.run(
            AsgiClient(app).post(
                "/api/v1/acs/cab/destination",
                json_body={"elevator_id": "E1", "origin_floor": 1, "requested_floor": 10},
            )
        )
        assert response.status_code == 503
        assert response.json()["allowed"] is False
        assert response.json()["reason_code"] == "DB_FAIL_CLOSED"
        assert operational_simulator.cars["E1"].stops == []
    finally:
        DbConnectionPool._pool = previous_pool
        operational_simulator.reset()


def test_admin_only_medical_override_rejects_missing_authentication() -> None:
    """EMR-3.8/3.11: no caller identity means no phone-medical incident mutation."""
    operational_simulator.reset()
    try:
        response = asyncio.run(
            AsgiClient(app).post(
                "/api/v1/operational/incidents/phone-medical",
                json_body={"floor": 10},
            )
        )
        assert response.status_code in (401, 403)
        assert operational_simulator.list_incidents() == []
    finally:
        operational_simulator.reset()
