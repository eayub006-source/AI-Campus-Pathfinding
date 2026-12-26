"""
algorithms.bfs
==============

Breadth-First Search (BFS) — the unweighted baseline.

BFS explores the graph level by level using a FIFO queue and returns the path
with the **fewest edges**. Edge travel costs are ignored during the search.

It is **not** a minimum weighted-cost optimizer; it is included so the weighted
algorithms (Dijkstra, A*) can be compared against an unweighted baseline.
"""

from __future__ import annotations

import time
from collections import deque
from typing import Dict, List

from core.campus_map import CampusMap
from core.models import RouteResult
from core.pathfinder import Pathfinder


class BFSPathfinder(Pathfinder):
    """Breadth-First Search over the campus graph (unweighted)."""

    name = "BFS"

    def find_path(self, start: str, goal: str) -> RouteResult:
        self._validate_endpoints(start, goal)
        self.explored_order = []  # nodes in the order they were explored
        started = time.perf_counter()

        if start == goal:
            elapsed = (time.perf_counter() - started) * 1000.0
            return self._make_result(
                start,
                goal,
                True,
                path=[start],
                cost=0.0,
                explored=0,
                elapsed_ms=elapsed,
                message="Start and destination are the same location.",
            )

        visited = {start}
        parent: Dict[str, str] = {}
        queue: deque = deque([start])
        explored = 0
        found = False

        while queue:
            node = queue.popleft()
            explored += 1
            self.explored_order.append(node)
            if node == goal:
                found = True
                break
            for neighbor, _cost in self.campus_map.neighbors(node):
                if neighbor not in visited:
                    visited.add(neighbor)
                    parent[neighbor] = node
                    queue.append(neighbor)

        elapsed = (time.perf_counter() - started) * 1000.0

        if not found:
            return self._make_result(
                start,
                goal,
                False,
                explored=explored,
                elapsed_ms=elapsed,
                message="No route found: the destination is unreachable.",
            )

        path: List[str] = self._reconstruct(parent, start, goal)
        return self._make_result(
            start,
            goal,
            True,
            path=path,
            cost=self._path_cost(self.campus_map, path),
            explored=explored,
            elapsed_ms=elapsed,
            message="Found the route with the fewest edges (unweighted).",
        )
