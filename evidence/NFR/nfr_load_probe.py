"""Probe for CAP-1, PERF-4 and PERF-6 (VT-24 style load).

Seeds 600 apartments (30 floors x 20) and 3,000 resident credentials through the
credential API, raises more than 100 active requests on E1..E5, and measures
API response times (PERF-1/PERF-2 proxies) while the load is active. It then
injects critical events (HELP, MEDICAL, FIRE) and checks that every incident and
its audit record are in PostgreSQL after the scenario (PERF-6).

Needs the PostgreSQL database from seed.sql (DATABASE_URL or the default DSN).
Run from the repository root:  python audit/nfr_load_probe.py
"""

from __future__ import annotations

import asyncio
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from conftest import api_test_session, bearer, login_dashboard, seed_user_row  # noqa: E402
from db import DbConnectionPool  # noqa: E402
from simulation.operational import operational_simulator  # noqa: E402

PEAK = __import__("datetime").datetime(2026, 6, 1, 7, 30, tzinfo=__import__("datetime").timezone.utc)


def summary(name: str, samples: list[float]) -> None:
    s = sorted(samples)
    p95 = s[max(0, int(round(0.95 * len(s))) - 1)]
    print(f"{name}: n={len(s)} mean={statistics.mean(s)*1000:.1f} ms "
          f"p95={p95*1000:.1f} ms max={s[-1]*1000:.1f} ms over_1s={sum(x > 1 for x in s)}")


async def timed(samples: list[float], coro):
    t0 = time.perf_counter()
    resp = await coro
    samples.append(time.perf_counter() - t0)
    return resp


async def main() -> None:
    async with api_test_session(base_time=PEAK) as client:
        admin = await login_dashboard(client, "ADMIN-CARD-0001")

        # 1. 600 apartments, 3,000 credentials (5 per apartment)
        issue_t: list[float] = []
        cards: list[tuple[str, int]] = []
        for floor in range(1, 31):
            for apt in range(1, 21):
                uid = await seed_user_row(full_name=f"Res {floor}-{apt}", role="RESIDENT",
                                          apartment_unit=f"{floor}{apt:02d}", assigned_floor=floor)
                for k in range(5):
                    cid = f"CAP1-{floor:02d}{apt:02d}-{k}"
                    r = await timed(issue_t, client.post(
                        "/api/v1/acs/credentials/manage", headers=bearer(admin),
                        json_body={"action": "ISSUE", "target_user_id": uid, "target_credential_id": cid}))
                    assert r.status_code == 200, r.text
                    if k == 0 and apt in (1, 2):
                        cards.append((cid, floor))
        async with DbConnectionPool.acquire() as conn:
            n_users = await conn.fetchval("SELECT count(*) FROM users WHERE role='RESIDENT'")
            n_cred = await conn.fetchval("SELECT count(*) FROM credentials WHERE credential_id LIKE 'CAP1-%'")
        print("residents:", n_users, "credentials:", n_cred)
        summary("credential ISSUE latency", issue_t)

        # 2. >100 active requests: every hall call plus cab destinations on E1..E5
        hall_t: list[float] = []
        cab_t: list[float] = []
        hall_ids = []
        for floor in [-1, *range(1, 31)]:
            for d in ("UP", "DOWN"):
                if (floor == -1 and d == "DOWN") or (floor == 30 and d == "UP"):
                    continue
                r = await timed(hall_t, client.post("/api/v1/operational/hall-calls",
                                                    json_body={"origin_floor": floor, "direction": d}))
                assert r.status_code == 201, r.text
                hall_ids.append(r.json())
        cars = ["E1", "E2", "E3", "E4", "E5"]
        allowed = 0
        for i, (cid, floor) in enumerate(cards):
            car = cars[i % 5]
            await timed(cab_t, client.post("/api/v1/acs/auth/cab/swipe", json_body={
                "elevator_id": car, "credential_id": cid, "origin_floor": 1}))
            r = await timed(cab_t, client.post("/api/v1/acs/cab/destination", json_body={
                "elevator_id": car, "origin_floor": 1, "requested_floor": floor}))
            allowed += r.status_code == 200
            if r.status_code != 200:
                print("denied:", car, floor, r.json().get("reason_code"))
        for car in cars:  # B1 needs no card (SEC-2.5)
            r = await timed(cab_t, client.post("/api/v1/acs/cab/destination", json_body={
                "elevator_id": car, "origin_floor": 1, "requested_floor": -1}))
            allowed += r.status_code == 200
        m = operational_simulator.metrics()
        print("hall calls:", len(hall_ids), "cab destinations allowed:", allowed)
        print("active_requests:", m["active_requests"], "backlog_exceeded:", m["backlog_exceeded"],
              "backlog_count:", m["backlog_count"])
        summary("hall call latency", hall_t)
        summary("cab swipe/destination latency", cab_t)

        # 3. State refresh under load (PERF-2 proxy) while the clock runs
        state_t: list[float] = []
        moved = set()
        moved_t = {}
        start_floor = {c["elevator_id"]: c.get("current_floor") for c in operational_simulator.fleet_status()["elevators"]}
        for _ in range(300):
            r = await client.post("/api/v1/system/clock/tick", headers=bearer(admin), json_body={"steps": 1})
            if r.status_code == 401:
                admin = await login_dashboard(client, "ADMIN-CARD-0001")
                continue
            fs = await timed(state_t, client.get("/api/v1/fleet/status"))
            for c in fs.json().get("elevators", []):
                if c.get("current_floor") != start_floor.get(c["elevator_id"]):
                    moved.add(c["elevator_id"])
                    moved_t.setdefault(c["elevator_id"], _)
        summary("fleet status latency under load", state_t)
        m = operational_simulator.metrics()
        print("cars that moved (first tick):", moved_t, "fleet_count:", m["fleet_count"])
        print("after 300 s: active_requests:", m["active_requests"],
              "completed hall:", m["completed_hall_calls"], "/", m["total_hall_calls"],
              "completed car calls:", m["completed_car_calls"])
        for _ in range(20):
            admin = await login_dashboard(client, "ADMIN-CARD-0001")
            await client.post("/api/v1/system/clock/tick", headers=bearer(admin), json_body={"steps": 60})
        m = operational_simulator.metrics()
        statuses = [h["status"] for h in operational_simulator.hall_call_status()]
        print("after +1200 s: active_requests:", m["active_requests"],
              "hall statuses:", {s: statuses.count(s) for s in set(statuses)})

        # 4. PERF-6: critical events persisted
        operational_simulator.trigger_emergency("E2", "HELP")
        operational_simulator.trigger_emergency("E3", "MEDICAL")
        operational_simulator.building_emergency("FIRE")
        admin = await login_dashboard(client, "ADMIN-CARD-0001")
        await client.post("/api/v1/system/clock/tick", headers=bearer(admin), json_body={"steps": 5})
        mem = {i["incident_id"] for i in operational_simulator.list_incidents()}
        async with DbConnectionPool.acquire() as conn:
            db_inc = {r["incident_id"] for r in await conn.fetch("SELECT incident_id FROM incidents")}
            audit_n = await conn.fetchval("SELECT count(*) FROM audit_log_chain")
            alerts_n = await conn.fetchval("SELECT count(*) FROM security_alerts")
            hb_n = await conn.fetchval("SELECT count(*) FROM system_heartbeats")
            trips_n = await conn.fetchval("SELECT count(*) FROM trips")
        print("incidents in memory:", len(mem), "in DB:", len(db_inc), "missing:", sorted(mem - db_inc))
        print("audit rows:", audit_n, "security alerts:", alerts_n, "heartbeats:", hb_n, "trips:", trips_n)
        r = await client.post("/api/v1/acs/logs/audit/verify", headers=bearer(admin), json_body={})
        print("audit verify:", r.status_code, r.text[:200])


if __name__ == "__main__":
    asyncio.run(main())
