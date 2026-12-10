"""Read-only reproduction of issue #35 on a local seeded database."""

import asyncio

from analytics.export_engine import ExportEngine
from db import DbConnectionPool


async def main():
    await DbConnectionPool.init_pool(timeout=2.0)
    try:
        result = await ExportEngine.export_run_report(
            "qa-mai-csv", "CSV", include_per_request=False,
            start_time="2026-12-08T00:00:00+00:00",
            end_time="2026-12-09T00:00:00+00:00",
        )
        print("summary sections:", ", ".join(result.summary.keys()))
        print("CSV content:", repr(result.content))
        print("summary included in CSV:", "wait_time_kpis" in result.content)
    finally:
        await DbConnectionPool.close_pool()


if __name__ == "__main__":
    asyncio.run(main())
