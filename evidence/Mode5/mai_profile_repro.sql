-- Issue #36: the implementation predicate includes an unlabelled call.
-- Run only on a disposable seeded SREMS database; sample rows are rolled back.
BEGIN;
INSERT INTO hall_calls (call_id, origin_floor, direction, status, created_at, wait_time_seconds, traffic_profile)
VALUES
  ('qa-mai-peak', 1, 'UP', 'COMPLETED', '2026-12-08 00:00:00+00', 20, 'PEAK'),
  ('qa-mai-unlabelled', 1, 'UP', 'COMPLETED', '2026-12-08 00:00:00+00', 200, NULL);
SELECT count(*) AS selected_calls, avg(wait_time_seconds) AS mean_wait_seconds
FROM hall_calls
WHERE created_at >= '2026-12-08 00:00:00+00'
  AND created_at <= '2026-12-09 00:00:00+00'
  AND (traffic_profile IS NULL OR traffic_profile = 'PEAK');
ROLLBACK;
