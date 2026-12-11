"""Reproduce analytics window and heartbeat boundary defects on local PostgreSQL.

All inserted rows are rolled back. Use only a disposable, seeded SREMS database.
"""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

from analytics.fleet_metrics import FleetMetrics
from db import connect_db


async def main() -> None:
    conn = await connect_db(timeout=3.0)
    transaction = conn.transaction()
    await transaction.start()

    class TransactionPool:
        @staticmethod
        @asynccontextmanager
        async def acquire():
            yield conn

    def utc(hour: int, minute: int = 0) -> datetime:
        return datetime(2020, 1, 1, hour, minute, tzinfo=timezone.utc)

    try:
        existing_downtime = await conn.fetchval(
            """SELECT count(*) FROM car_downtime_intervals
            WHERE started_at <= $2 AND (ended_at IS NULL OR ended_at >= $1)""",
            utc(10), utc(10, 10),
        )
        existing_heartbeats = await conn.fetchval(
            "SELECT count(*) FROM system_heartbeats WHERE timestamp >= $1 AND timestamp <= $2",
            utc(11), utc(12, 1),
        )
        if existing_downtime or existing_heartbeats:
            raise RuntimeError("QA windows already contain rows; choose another isolated date")
        await conn.execute(
            """INSERT INTO car_downtime_intervals
            (interval_id, elevator_id, state, cause, started_at, ended_at,
             duration_seconds, is_ongoing)
            VALUES ('qa-mai-window', 'E1', 'FAULT', 'QA_BOUNDARY', $1, $2, 900, FALSE)
            """,
            utc(9, 50), utc(10, 5),
        )
        window_report = await FleetMetrics.get_downtime_summary(
            utc(10), utc(10, 10), report_time=utc(10, 10), db_pool=TransactionPool,
        )
        print("#39 window seconds=600, expected E1 downtime=300, actual=",
              window_report.per_car_downtime_seconds["E1"])

        for timestamp in (utc(11), utc(11) + timedelta(seconds=10)):
            await conn.execute(
                """INSERT INTO system_heartbeats
                (timestamp, status, active_elevators_count, active_requests_count)
                VALUES ($1, 'HEALTHY', 5, 0)""",
                timestamp,
            )
        heartbeat_report = await FleetMetrics.get_downtime_summary(
            utc(11), utc(11, 10), report_time=utc(11, 10), db_pool=TransactionPool,
        )
        print("#40 last heartbeat=11:00:10, report end=11:10:00, "
              "actual unannounced downtime=",
              heartbeat_report.unannounced_downtime_seconds,
              "availability=", heartbeat_report.system_availability_pct)

        down_start = utc(12)
        for seconds in range(0, 61, 10):
            await conn.execute(
                """INSERT INTO system_heartbeats
                (timestamp, status, active_elevators_count, active_requests_count)
                VALUES ($1, 'DOWN', 0, 0)""",
                down_start + timedelta(seconds=seconds),
            )
        down_report = await FleetMetrics.get_downtime_summary(
            down_start, down_start + timedelta(minutes=1),
            report_time=down_start + timedelta(minutes=1), db_pool=TransactionPool,
        )
        print("#41 all seven heartbeat statuses=DOWN for 60 seconds, "
              "actual unannounced downtime=",
              down_report.unannounced_downtime_seconds,
              "availability=", down_report.system_availability_pct)
    finally:
        await transaction.rollback()
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
