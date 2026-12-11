"""Probe for PERF-5 / CAP-1: 100+ simultaneous active requests.

Submits every distinct hall call (B1..30, both directions) plus car calls on
E1..E4 until more than the default backlog limit (100) are active, then checks
that the backlog is exposed and that every request is eventually served.
Run from the repository root:  python audit/perf5_backlog_probe.py
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from simulation.operational import OperationalSimulator  # noqa: E402


def main() -> None:
    sim = OperationalSimulator()
    sim.reset(base_time=datetime(2026, 6, 1, 7, 30, tzinfo=timezone.utc))
    hall_ids = []
    for floor in [-1, *range(1, 31)]:
        for direction in ("UP", "DOWN"):
            if (floor == -1 and direction == "DOWN") or (floor == 30 and direction == "UP"):
                continue
            req, _ = sim.submit_hall_call(origin_floor=floor, direction=direction)
            hall_ids.append(req["request_id"])
    car_ids = []
    for car in ("E1", "E2", "E3", "E4"):
        for floor in range(2, 31, 2):
            car_ids.append(sim.submit_car_call(car, floor)["request_id"])
    m = sim.metrics()
    print("submitted hall calls:", len(hall_ids), "car calls:", len(car_ids))
    print("active_requests:", m["active_requests"], "backlog_limit:", m["backlog_limit"],
          "backlog_exceeded:", m["backlog_exceeded"], "backlog_count:", m["backlog_count"])
    backlog_events = [e for e in sim.events if "BACKLOG" in str(e).upper()]
    print("backlog events:", len(backlog_events), backlog_events[:1])
    for tick in range(1, 3001):
        sim.advance(1)
        if sim.metrics()["active_requests"] == 0:
            break
    m = sim.metrics()
    lost = [r for r in sim.hall_calls.values() if r.status in ("CANCELLED", "FAILED")]
    lost += [r for r in sim.car_calls.values() if r.status in ("CANCELLED", "FAILED", "REJECTED")]
    print(f"drained after {tick} ticks; still active: {m['active_requests']}; cancelled/failed: {len(lost)}")


if __name__ == "__main__":
    main()
