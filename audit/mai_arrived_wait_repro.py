"""Reproduce exclusion of an arrived hall call from wait-time metrics.

Run only on a disposable seeded PostgreSQL database. Inserted rows roll back.
"""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

from analytics.traffic_metrics import TrafficMetrics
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

    start = datetime(2020, 1, 2, 14, 0, tzinfo=timezone.utc)
    end = start + timedelta(minutes=1)
    try:
        old_rows = await conn.fetchval(
            "SELECT count(*) FROM hall_calls WHERE created_at >= $1 AND created_at <= $2",
            start, end,
        )
        if old_rows:
            raise RuntimeError("QA window already contains hall calls")
        await conn.execute(
            """INSERT INTO hall_calls
            (call_id, origin_floor, direction, status, created_at,
             arrived_at, wait_time_seconds, traffic_profile)
            VALUES ('qa-mai-arrived', 1, 'UP', 'ARRIVED', $1, $2, 30, 'PEAK')""",
            start, start + timedelta(seconds=30),
        )
        report = await TrafficMetrics.get_wait_time_kpis(
            start, end, traffic_profile="PEAK", db_pool=TransactionPool,
        )
        print("#42 arrived hall call: expected measured wait=30s; "
              f"actual completed_calls={report.completed_calls}, "
              f"mean_wait_seconds={report.mean_wait_seconds}, "
              f"total_calls={report.total_calls}")
    finally:
        await transaction.rollback()
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
