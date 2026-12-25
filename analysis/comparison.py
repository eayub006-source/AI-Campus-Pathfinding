"""Compare BFS, Dijkstra and A* on the same campus graph."""

import pandas as pd

from algorithms import available_algorithms, create_pathfinder


class ComparisonEngine:
    """Run every algorithm with the same start, goal and environment."""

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
            times = []
            for _ in range(repeats):
                result = finder.find_path(start, goal)
                times.append(result.execution_time_ms)

            rows.append({
                "Algorithm": name,
                "Found": result.found,
                # None means "no route", so it is not mistaken for zero cost.
                "Path cost": round(result.total_cost, 2) if result.found else None,
                "Path length": result.edge_count if result.found else None,
                "Explored nodes": result.explored_nodes,
                "Avg time (ms)": round(sum(times) / len(times), 3),
            })
        return pd.DataFrame(rows)
