"""
algorithms.dijkstra
===================

Dijkstra's algorithm — minimum-total-cost search using non-negative weights.

A min-heap priority queue (``heapq``) repeatedly expands the discovered node
with the lowest accumulated cost ``g(n)``. The implementation ignores blocked
connections (the ``CampusMap.neighbors`` query excludes them).
"""

from __future__ import annotations

import heapq
import time
from typing import Dict, List, Tuple

from core.campus_map import CampusMap
from core.models import RouteResult
from core.pathfinder import Pathfinder


class DijkstraPathfinder(Pathfinder):
    """Dijkstra's minimum-cost search over the campus graph."""

    name = "Dijkstra"

    def find_path(self, start: str, goal: str) -> RouteResult:
        self._validate_endpoints(start, goal)
        self.explored_order = []  # nodes in the order they were explored
        self.best_cost = {}  # reset; aliased to dist below once searching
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

        dist: Dict[str, float] = {start: 0.0}
        parent: Dict[str, str] = {}
        self.best_cost = dist  # node -> cost from start, g(n)
        visited = set()
        counter = 0
        heap: List[Tuple[float, int, str]] = [(0.0, counter, start)]
        explored = 0
        found = False

        while heap:
            cost, _tie, node = heapq.heappop(heap)
            if node in visited:
                continue
            visited.add(node)
            explored += 1
            self.explored_order.append(node)
            if node == goal:
                found = True
                break
            for neighbor, weight in self.campus_map.neighbors(node):
                if neighbor in visited:
                    continue
                candidate = cost + weight
                if candidate < dist.get(neighbor, float("inf")):
                    dist[neighbor] = candidate
                    parent[neighbor] = node
                    counter += 1
                    heapq.heappush(heap, (candidate, counter, neighbor))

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
            cost=dist[goal],
            explored=explored,
            elapsed_ms=elapsed,
            message="Found the minimum-total-cost route.",
        )
