"""Regression for GitHub issue #7 in the software-only simulator."""

from simulation.operational import OperationalError, OperationalSimulator


def test_issue_7_e1_does_not_move_with_door_open_after_obstruction_clears() -> None:
    sim = OperationalSimulator(auto_advance=False, load_from_db=False)
    car = sim.cars["E1"]
    assert car.current_floor == 1 and car.door_state == "CLOSED"

    sim.submit_car_call("E1", 20)
    sim.advance(3)
    assert car.direction == "UP"
    assert 1 < car.current_floor < 20
    print(f"After 3 s: floor={car.current_floor}, direction={car.direction}, door={car.door_state}")

    for active in (True, False):
        try:
            sim.door_obstruction("E1", active)
        except OperationalError:
            print(f"Obstruction active={active}: event rejected")
        else:
            print(f"Obstruction active={active}: floor={car.current_floor}, door={car.door_state}")

    floor_after_clear = car.current_floor
    sim.advance(2)
    print(f"After 2 more s: floor={car.current_floor}, direction={car.direction}, door={car.door_state}")
    assert car.current_floor == floor_after_clear or car.door_state != "OPEN", (
        f"E1 moved from floor {floor_after_clear} to {car.current_floor} with the door OPEN"
    )
