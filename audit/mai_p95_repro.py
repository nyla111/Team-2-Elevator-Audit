"""Pure-function reproduction of issue #37; no database is needed."""

from analytics.helpers import calculate_percentile


values = [1, 100]
observed = calculate_percentile(values, 95)
nearest_rank = 100
print(f"waits={values}, backend_p95={observed}, nearest_rank_p95={nearest_rank}")
assert observed == 95.05
