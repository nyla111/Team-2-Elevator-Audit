"""Team 1 audit - Mode 1 (Nam). Database-free probes against baseline 7e1b7a6.

Run from the repository root:
    DATABASE_URL=disabled python -m pytest --noconftest -q -s tests/audit_nam/test_mode1_nam.py
"""

import pytest

from simulation.operational import OperationalError, OperationalSimulator, Stop


@pytest.fixture
def sim():
    return OperationalSimulator(auto_advance=False, load_from_db=False)


def stops(sim, eid="E1"):
    return [(s.floor, s.kind) for s in sim.cars[eid].stops]


def ride(sim, eid, max_ticks=200):
    """Advance one tick at a time and record each floor where the doors open."""
    opened, last_door = [], sim.cars[eid].door_state
    for _ in range(max_ticks):
        sim.advance(1)
        car = sim.cars[eid]
        if car.door_state == "OPEN" and last_door != "OPEN":
            opened.append(car.current_floor)
        last_door = car.door_state
        if not car.stops and car.dwell_remaining == 0:
            break
    return opened


# ---------------- BUG-2: car calls served in press order ----------------

def test_bug2_car_calls_reverse_order(sim):
    sim.submit_car_call("E1", 25)
    sim.submit_car_call("E1", 2)
    print("\nBUG-2 stops after 25 then 2:", stops(sim))
    opened = ride(sim, "E1")
    print("BUG-2 door-open sequence:", opened)
    assert opened[:2] == [2, 25], f"car passed floor 2 and came back: {opened}"


def test_bug2_control_same_order(sim):
    sim.submit_car_call("E1", 2)
    sim.submit_car_call("E1", 25)
    assert ride(sim, "E1")[:2] == [2, 25]


# ---------------- BUG-3: empty-call detection ----------------

def _serve_hall_call(sim, floor=5):
    req, _ = sim.submit_hall_call(origin_floor=floor, direction="UP")
    sim.advance(floor + 1)
    assert sim.hall_call_status(req["request_id"])["status"] == "COMPLETED"
    return req["request_id"]


def test_bug3_no_evidence_never_flagged(sim):
    rid = _serve_hall_call(sim)
    sim.advance(60)
    st = sim.hall_call_status(rid)
    print("\nBUG-3 no evidence, 60 s later: no_boarding =", st["no_boarding"])
    assert st["no_boarding"] is True


def test_bug3_five_empty_calls_no_alert(sim):
    for _ in range(5):
        _serve_hall_call(sim)
        sim.advance(40)
    flagged = [r for r in sim.hall_call_status() if r["no_boarding"]]
    alerts = [i for i in sim.incidents.values() if i.kind == "REPEATED_EMPTY_CALLS"]
    print("\nBUG-3 five empty calls: flagged =", len(flagged), "alerts =", len(alerts))
    assert len(alerts) == 1


def test_bug3_car_call_within_30s_still_flagged(sim):
    """Stub reports boarded=False, but a passenger presses a destination 5 s later."""
    rid = _serve_hall_call(sim)
    sim.boarding_evidence(rid, False)
    sim.advance(5)
    sim.submit_car_call("E1", 12)
    sim.advance(40)
    st = sim.hall_call_status(rid)
    print("\nBUG-3 car call 5 s after arrival: no_boarding =", st["no_boarding"])
    assert st["no_boarding"] is False, "a car call within 30 s is boarding evidence (FR-1.21)"


# ---------------- BUG-6: duplicate car calls ----------------

def test_bug6_duplicate_car_calls(sim):
    a = sim.submit_car_call("E1", 10)
    b = sim.submit_car_call("E1", 10)
    print("\nBUG-6 stops:", stops(sim), "distinct ids:", a["request_id"] != b["request_id"])
    opened = ride(sim, "E1")
    print("BUG-6 door-open sequence:", opened)
    assert opened.count(10) == 1


# ---------------- New probes ----------------

def test_dispatch_second_on_the_way_hall_call(sim):
    """FR-1.4: only the first leg is checked for on-the-way pickup."""
    for eid in ("E2", "E3", "E4"):
        sim.isolate(eid, "MAINTENANCE")
    sim.submit_car_call("E1", 20)
    sim.submit_hall_call(origin_floor=8, direction="UP")
    sim.submit_hall_call(origin_floor=12, direction="UP")
    print("\nNEW dispatch stops:", stops(sim))
    opened = ride(sim, "E1")
    print("NEW door-open sequence:", opened)
    assert opened[:3] == [8, 12, 20]


def test_hall_call_duplicate_merged(sim):
    """FR-1.22 / VT-16 control: five presses -> one request."""
    ids = {sim.submit_hall_call(origin_floor=7, direction="DOWN")[0]["request_id"] for _ in range(5)}
    assert len(ids) == 1


def test_tie_break_lower_id(sim):
    """FR-1.5 control."""
    req, _ = sim.submit_hall_call(origin_floor=10, direction="UP")
    assert req["assigned_car"] == "E1"


def test_dispatch_excludes_maintenance(sim):
    """FR-1.6 control."""
    sim.isolate("E1", "MAINTENANCE")
    req, _ = sim.submit_hall_call(origin_floor=10, direction="UP")
    assert req["assigned_car"] == "E2"


def test_freight_never_b1(sim):
    """FR-1.10 / FR-1.13 control."""
    with pytest.raises(OperationalError):
        sim.submit_hall_call(origin_floor=-1, call_type="FREIGHT")
    with pytest.raises(OperationalError):
        sim.submit_car_call("E5", -1)


def test_reassignment_keeps_acceptance_time(sim):
    """FR-1.18 control."""
    req, _ = sim.submit_hall_call(origin_floor=20, direction="UP")
    sim.advance(2)
    sim.isolate("E1", "MAINTENANCE")
    st = sim.hall_call_status(req["request_id"])
    assert st["accepted_at"] == req["accepted_at"] and st["reassignment_count"] == 1
