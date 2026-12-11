"""QA verification of GitHub issue #7 from a valid at-floor precondition.

The original #7 sequence reports an obstruction while the car is moving. This variant
uses only a valid sequence: the car stops at a served floor with a later stop pending,
the obstruction starts while the doors are open, and it later clears. Software test stub only.
"""

from simulation.operational import OperationalSimulator


def test_issue_7_at_floor_obstruction_clear_does_not_move_with_door_open() -> None:
    sim = OperationalSimulator(auto_advance=False, load_from_db=False)
    car = sim.cars["E1"]
    sim.submit_car_call("E1", 3)
    sim.submit_car_call("E1", 10)
    for _ in range(10):
        if car.current_floor == 3 and car.door_state == "OPEN":
            break
        sim.advance(1)
    assert (car.current_floor, car.door_state) == (3, "OPEN"), "precondition: stopped at floor 3 with doors open"
    print(f"Stopped: floor={car.current_floor}, door={car.door_state}, pending stops={[s.floor for s in car.stops]}")

    sim.door_obstruction("E1", True)  # valid: car is stopped at a served floor with doors open
    sim.advance(4)  # normal dwell expires while the sensor is still active
    print(f"Obstruction active 4 s: floor={car.current_floor}, door={car.door_state}")
    sim.door_obstruction("E1", False)
    print(f"Obstruction cleared: floor={car.current_floor}, door={car.door_state}")

    floor_after_clear = car.current_floor
    trajectory = []
    for _ in range(3):
        sim.advance(1)
        trajectory.append((car.current_floor, car.direction, car.door_state))
    print(f"Next 3 s: {trajectory}")
    moved_open = [step for step in trajectory if step[0] != floor_after_clear and step[2] == "OPEN"]
    assert not moved_open, f"E1 moved from floor {floor_after_clear} with the door OPEN: {moved_open}"
