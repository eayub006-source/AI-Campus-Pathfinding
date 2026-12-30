"""Compare BFS, Dijkstra and A* on the same campus graph."""

import statistics

import pandas as pd

from algorithms import available_algorithms, create_pathfinder
from algorithms.astar import AStarPathfinder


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

    def _validate_inputs(self, start, goal, repeats):
        if repeats < 1:
            raise ValueError("repeats must be at least 1")
        for location in (start, goal):
            if not self.campus_map.has_location(location):
                raise ValueError(f"Unknown location: {location}")
            if not self.campus_map.is_walkable(location):
                raise ValueError(f"Location is not walkable: {location}")

    def _timed_run(self, finder, start, goal, repeats):
        """Warm up ``finder`` then time ``repeats`` runs.

        Returns ``(result, median_ms, avg_ms)``.
        """
        # Warm-up (untimed, discarded): same inputs as the timed runs.
        for _ in range(self.WARMUP_RUNS):
            finder.find_path(start, goal)

        times = []
        result = None
        for _ in range(repeats):
            result = finder.find_path(start, goal)
            times.append(float(result.execution_time_ms))
        return (
            result,
            round(statistics.median(times), 3),
            round(statistics.fmean(times), 3),
        )

    def run(self, start, goal, repeats=5):
        """Return a table with one row of metrics per algorithm."""
        self._validate_inputs(start, goal, repeats)

        rows = []
        for name in available_algorithms():
            finder = create_pathfinder(name, self.campus_map)
            result, median_ms, avg_ms = self._timed_run(finder, start, goal, repeats)

            rows.append(
                {
                    "Algorithm": name,
                    "Found": result.found,
                    # None means "no route", so it is not mistaken for zero cost.
                    "Path cost": round(result.total_cost, 2) if result.found else None,
                    "Path length": result.edge_count if result.found else None,
                    "Explored nodes": result.explored_nodes,
                    # Median is the primary timing metric; mean retained for
                    # backward compatibility with existing consumers/tests.
                    "Median time (ms)": median_ms,
                    "Avg time (ms)": avg_ms,
                }
            )
        return pd.DataFrame(rows)

    def heuristic_comparison(self, start, goal, repeats=5):
        """Compare A* heuristic choices against the Dijkstra baseline.

        Every configuration runs on the same map, endpoints and
        environment with the same warm-up/repeat timing methodology as
        :meth:`run`. The ``Optimal guarantee`` column states — honestly,
        per configuration — whether a minimum-cost result is guaranteed:

        - Dijkstra: yes (non-negative weights).
        - A* Euclidean at scale 1.0: yes on this dataset (admissible:
          every edge cost is at least the straight-line distance).
        - A* with zero heuristic: yes, and behaviourally Dijkstra.
        - A* Manhattan: **no** — Manhattan distance can overestimate the
          true remaining cost where diagonal shortcuts exist.
        - A* scaled Euclidean (×1.5): **no** — scale > 1 can overestimate.

        Non-optimal configurations may still return the optimum on a
        given scenario; the label describes the guarantee, not the outcome.
        """
        self._validate_inputs(start, goal, repeats)
        campus_map = self.campus_map

        configs = [
            (
                "Dijkstra",
                "—",
                "Yes — minimum cost",
                lambda: create_pathfinder("Dijkstra", campus_map),
            ),
            (
                "A*",
                "Euclidean (scale 1.0)",
                "Yes — admissible on this dataset",
                lambda: AStarPathfinder(
                    campus_map, heuristic_kind="euclidean", heuristic_scale=1.0
                ),
            ),
            (
                "A*",
                "Zero (= Dijkstra)",
                "Yes — h = 0",
                lambda: AStarPathfinder(campus_map, heuristic_kind="zero"),
            ),
            (
                "A*",
                "Manhattan",
                "No — may overestimate",
                lambda: AStarPathfinder(campus_map, heuristic_kind="manhattan"),
            ),
            (
                "A*",
                "Scaled Euclidean (×1.5)",
                "No — scale > 1 may overestimate",
                lambda: AStarPathfinder(
                    campus_map, heuristic_kind="euclidean", heuristic_scale=1.5
                ),
            ),
        ]

        rows = []
        for algorithm, heuristic_label, guarantee, make_finder in configs:
            finder = make_finder()
            result, median_ms, avg_ms = self._timed_run(finder, start, goal, repeats)
            rows.append(
                {
                    "Algorithm": algorithm,
                    "Heuristic": heuristic_label,
                    "Optimal guarantee": guarantee,
                    "Found": result.found,
                    "Path cost": round(result.total_cost, 2) if result.found else None,
                    "Path length": result.edge_count if result.found else None,
                    "Explored nodes": result.explored_nodes,
                    "Median time (ms)": median_ms,
                    "Avg time (ms)": avg_ms,
                }
            )
        return pd.DataFrame(rows)
