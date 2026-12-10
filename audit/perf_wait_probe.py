"""Probe for BUG-4 / PERF-8..PERF-10 (VT-23).

Re-runs Team 2's traffic profiles against the in-memory simulator and compares
the published VT-23 result with more realistic variants:

* ``scale``: real seconds per simulator tick. The stub moves one floor per tick
  and keeps doors open for two ticks, with no acceleration or door
  open/close time. A scale of 2 to 3 approximates a residential car
  (about 2-3 s per floor including acceleration, 4-6 s door cycle).
* ``ride``: after pickup the passenger presses a destination floor, so the car
  is busy carrying them. The original profile only issues hall calls; the car
  is free again as soon as it reaches the caller.
* ``interval``: real seconds between passenger arrivals.

Run from the repository root:  python audit/perf_wait_probe.py
No database is needed.
"""

from __future__ import annotations

import math
import random
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from simulation.operational import OperationalSimulator  # noqa: E402
from simulation.traffic_profiles import (  # noqa: E402
    OFF_PEAK_PROFILE,
    PEAK_PROFILE,
    TrafficProfileConfig,
)


def run(config: TrafficProfileConfig, *, interval_s: float, scale: float, ride: bool) -> dict:
    sim = OperationalSimulator()
    sim.reset(base_time=config.base_time)
    rng = random.Random(config.seed)  # same call sequence as run_traffic_profile
    dest_rng = random.Random(config.seed + 1)
    duration_ticks = math.ceil(config.duration_seconds / scale)
    next_arrival = 0.0
    pending: dict[str, int] = {}  # hall request id -> destination floor

    for tick in range(duration_ticks + 600):
        real_t = tick * scale
        while tick < duration_ticks and next_arrival <= real_t:
            roll = rng.random()
            if roll < config.b1_share:
                origin, direction = -1, "UP"
            elif roll < config.b1_share + config.up_share * (1.0 - config.b1_share):
                origin, direction = rng.randint(1, 29), "UP"
            else:
                origin, direction = rng.randint(2, 30), "DOWN"
            if direction == "UP":
                dest = dest_rng.randint(max(2, origin + 1), 30)
            else:
                dest = dest_rng.choice([1, 1, 1, -1]) if origin > 1 else -1
            req, merged = sim.submit_hall_call(
                origin_floor=origin, direction=direction, traffic_profile=config.name
            )
            if ride and not merged:
                pending[req["request_id"]] = dest
            next_arrival += interval_s

        if ride:
            for rid, dest in list(pending.items()):
                hall = sim.hall_calls[rid]
                if hall.status in ("COMPLETED", "CANCELLED", "FAILED"):
                    pending.pop(rid)
                    if hall.status == "COMPLETED" and hall.assigned_car:
                        try:
                            sim.submit_car_call(hall.assigned_car, dest)
                        except Exception:
                            pass
        sim.advance(1)
        if tick >= duration_ticks and all(
            r.status in ("COMPLETED", "CANCELLED", "FAILED") for r in sim.hall_calls.values()
        ):
            break

    waits = sorted(r.wait_seconds * scale for r in sim.hall_calls.values() if r.wait_seconds is not None)
    unfinished = sum(r.status not in ("COMPLETED", "CANCELLED", "FAILED") for r in sim.hall_calls.values())
    p95 = waits[max(0, math.ceil(0.95 * len(waits)) - 1)] if waits else None
    return {
        "calls": len(sim.hall_calls),
        "mean": statistics.mean(waits) if waits else None,
        "p95": p95,
        "max": waits[-1] if waits else None,
        "unfinished": unfinished,
    }


def main() -> None:
    rows = [
        ("PEAK as published (VT-23)", PEAK_PROFILE, 8, 1, False),
        ("PEAK + passengers ride to destination", PEAK_PROFILE, 8, 1, True),
        ("PEAK + ride, 2 s/floor, 4 s doors", PEAK_PROFILE, 8, 2, True),
        ("PEAK + ride, 3 s/floor, 6 s doors", PEAK_PROFILE, 8, 3, True),
        ("PEAK + ride, 2 s/floor, 1 arrival / 4 s", PEAK_PROFILE, 4, 2, True),
        ("PEAK + ride, 3 s/floor, 1 arrival / 4 s", PEAK_PROFILE, 4, 3, True),
        ("OFF_PEAK as published (VT-23)", OFF_PEAK_PROFILE, 20, 1, False),
        ("OFF_PEAK + ride, 3 s/floor, 6 s doors", OFF_PEAK_PROFILE, 20, 3, True),
    ]
    print(f"{'scenario':45} {'calls':>5} {'mean':>7} {'p95':>7} {'max':>7} {'unfin':>5}")
    for name, cfg, interval, scale, ride in rows:
        r = run(cfg, interval_s=interval, scale=scale, ride=ride)
        fmt = lambda v: f"{v:7.1f}" if v is not None else "      -"
        print(f"{name:45} {r['calls']:5d} {fmt(r['mean'])} {fmt(r['p95'])} {fmt(r['max'])} {r['unfinished']:5d}")
    print("\nTargets: PERF-9 peak mean <= 60 s, p95 <= 120 s; PERF-10 off-peak mean <= 90 s.")


if __name__ == "__main__":
    main()
