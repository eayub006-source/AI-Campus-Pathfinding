"""Compare BFS, Dijkstra and A* on the same campus graph."""

import statistics

import pandas as pd

from algorithms import available_algorithms, create_pathfinder


class ComparisonEngine:
    """Run every algorithm with the same start, goal and environment.

    Timing methodology
    ------------------
    Each algorithm is measured under identical conditions (same graph,
    start and goal, one fresh finder per algorithm):

    1. **Warm-up** — one untimed ``find_path`` run exercises the code
       paths and interpreter caches so the first timed repeat is not a
       cold start.
    2. **Repeated timed runs** — ``repeats`` further runs are timed with
       each finder's own ``perf_counter`` measurement. Visualization is
       never involved, so no rendering overhead is measured.
    3. **Median is the primary metric** — the median is robust to the
       occasional outlier that dominates a mean on tiny graphs. The mean
       is still reported as ``Avg time (ms)`` for backward compatibility.

    Extremely small workloads can legitimately measure ~0 ms at the
    reported 3-decimal precision; the values are indicative, not a
    rigorous benchmark.
    """

    #: Number of untimed warm-up runs per algorithm before timing.
    WARMUP_RUNS = 1

    def __init__(self, campus_map):
        # Blocked and congested connections are stored in this map,
        # so all algorithms see exactly the same conditions.
        self.campus_map = campus_map

    def run(self, start, goal, repeats=5):
        """Return a table with one row of metrics per algorithm."""
        if repeats < 1:
            raise ValueError("repeats must be at least 1")
        for location in (start, goal):
            if not self.campus_map.has_location(location):
                raise ValueError(f"Unknown location: {location}")
            if not self.campus_map.is_walkable(location):
                raise ValueError(f"Location is not walkable: {location}")

        rows = []
        for name in available_algorithms():
            finder = create_pathfinder(name, self.campus_map)

            # Warm-up (untimed, discarded): same inputs as the timed runs.
            for _ in range(self.WARMUP_RUNS):
                finder.find_path(start, goal)

            times = []
            result = None
            for _ in range(repeats):
                result = finder.find_path(start, goal)
                times.append(float(result.execution_time_ms))

            rows.append({
                "Algorithm": name,
                "Found": result.found,
                # None means "no route", so it is not mistaken for zero cost.
                "Path cost": round(result.total_cost, 2) if result.found else None,
                "Path length": result.edge_count if result.found else None,
                "Explored nodes": result.explored_nodes,
                # Median is the primary timing metric; mean retained for
                # backward compatibility with existing consumers/tests.
                "Median time (ms)": round(statistics.median(times), 3),
                "Avg time (ms)": round(statistics.fmean(times), 3),
            })
        return pd.DataFrame(rows)
