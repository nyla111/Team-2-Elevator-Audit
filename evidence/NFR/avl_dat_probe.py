"""Probe for AVL-1 and DAT-2.

AVL-1: writes heartbeats for a 30-day window in which SREMS stops 6 hours before
the window ends (no heartbeats after that) and checks the reported availability.
DAT-2: connects as the application role srems_user, deletes one audit record and
checks whether the database refuses it and whether the integrity check notices.
Needs the PostgreSQL database from seed.sql. Run from the repository root:
python audit/avl_dat_probe.py
"""

from __future__ import annotations

import asyncio
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import asyncpg  # noqa: E402

from analytics.fleet_metrics import FleetMetrics  # noqa: E402
from acs.logs import Logging  # noqa: E402
from db import DEFAULT_DSN, DbConnectionPool  # noqa: E402

START = datetime(2026, 6, 1, tzinfo=timezone.utc)
END = START + timedelta(days=30)


async def heartbeats(conn, until: datetime, gap: tuple[datetime, datetime] | None = None) -> None:
    await conn.execute("DELETE FROM system_heartbeats")
    g0, g1 = gap if gap else (until, until)
    await conn.execute(
        """INSERT INTO system_heartbeats (timestamp, status, active_elevators_count,
                                          active_requests_count, active_incidents_count)
           SELECT t, 'UP', 5, 0, 0 FROM generate_series($1::timestamptz, $2::timestamptz,
                                                        interval '10 seconds') AS t
           WHERE NOT (t > $3::timestamptz AND t < $4::timestamptz)""",
        START, until, g0, g1)


async def main() -> None:
    await DbConnectionPool.init_pool()
    async with DbConnectionPool.acquire() as conn:
        await conn.execute("DELETE FROM audit_log_chain WHERE action_type IN ('SYSTEM_STARTUP','SYSTEM_SHUTDOWN')")
        for label, until, gap in [
            ("6 h outage in the middle", END, (START + timedelta(days=10), START + timedelta(days=10, hours=6))),
            ("SREMS down for the last 6 h of the window", END - timedelta(hours=6), None),
        ]:
            await heartbeats(conn, until, gap)
            rep = await FleetMetrics.get_downtime_summary(START, END)
            print(f"AVL-1 {label}: availability={rep.system_availability_pct}% "
                  f"meets_target={rep.meets_availability_target} (expected about 99.17%, False)")
        await conn.execute("DELETE FROM system_heartbeats")
    await DbConnectionPool.close_pool()

    conn = await asyncpg.connect(DEFAULT_DSN)  # application role srems_user
    n = await conn.fetchval("SELECT count(*) FROM audit_log_chain")
    try:
        res = await conn.execute(
            "DELETE FROM audit_log_chain WHERE ctid = (SELECT ctid FROM audit_log_chain "
            "ORDER BY timestamp DESC LIMIT 1)")
        print("DAT-2 delete newest audit record as srems_user:", res,
              "rows before:", n, "after:", await conn.fetchval("SELECT count(*) FROM audit_log_chain"))
    except asyncpg.PostgresError as exc:
        print("DAT-2 delete refused:", exc)
    await conn.close()
    await DbConnectionPool.init_pool()
    res = await Logging.verify_audit_chain(admin_credential_id="ADMIN-CARD-0001")
    print("integrity check after the delete:", res)
    await DbConnectionPool.close_pool()


if __name__ == "__main__":
    asyncio.run(main())
