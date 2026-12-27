"""
algorithms.astar
================

A* search — heuristic-guided minimum-cost search.

Evaluation function: ``f(n) = g(n) + h(n)``

- ``g(n)`` — accumulated cost from the start to ``n``.
- ``h(n)`` — estimated remaining cost from ``n`` to the goal.

Heuristic
---------
``h(n) = heuristic_scale * distance(coord(n), coord(goal))`` where the
distance metric is selectable via ``heuristic_kind``:

- ``"euclidean"`` (default): straight-line distance.
- ``"manhattan"``: ``|dx| + |dy|`` axis-aligned distance.
- ``"zero"``: ``h(n) = 0`` — A* degenerates to Dijkstra's algorithm.

Admissibility: every edge cost is defined as (or rounded up from) the
straight-line distance between its endpoints, so the true remaining cost is
never less than that straight-line distance. With the Euclidean heuristic at
``heuristic_scale = 1.0`` the heuristic therefore never overestimates, and A*
returns the same minimum total cost as Dijkstra. A scale greater than ``1.0``,
and the Manhattan metric on this (diagonal-capable) map, can overestimate the
true remaining cost and void the optimality guarantee (the result message
reports this; see :attr:`heuristic_is_admissible`).
"""

from __future__ import annotations

import heapq
import time
from typing import Dict, List, Tuple

import config
from core.campus_map import CampusMap
from core.models import RouteResult
from core.pathfinder import Pathfinder


class AStarPathfinder(Pathfinder):
    """A* search over the campus graph using a Euclidean-distance heuristic."""

    name = "A*"

    #: Heuristic distance metrics understood by :meth:`heuristic`.
    HEURISTIC_KINDS = ("euclidean", "manhattan", "zero")

    def __init__(
        self,
        campus_map: CampusMap,
        heuristic_scale: float | None = None,
        heuristic_kind: str = "euclidean",
    ):
        super().__init__(campus_map)
        if heuristic_kind not in self.HEURISTIC_KINDS:
            raise ValueError(
                f"Unknown heuristic {heuristic_kind!r}. "
                f"Available: {list(self.HEURISTIC_KINDS)}"
            )
        self.heuristic_kind = heuristic_kind
        self.heuristic_scale = (
            float(config.HEURISTIC_SCALE)
            if heuristic_scale is None
            else float(heuristic_scale)
        )

    def heuristic(self, node: str, goal: str) -> float:
        """Estimated remaining cost from ``node`` to ``goal``."""
        if self.heuristic_kind == "zero":
            return 0.0
        loc_node = self.campus_map.get_location(node)
        loc_goal = self.campus_map.get_location(goal)
        if self.heuristic_kind == "manhattan":
            distance = abs(loc_node.x - loc_goal.x) + abs(loc_node.y - loc_goal.y)
        else:  # euclidean
            distance = self._euclidean(self.campus_map, node, goal)
        return self.heuristic_scale * distance

    @property
    def heuristic_is_admissible(self) -> bool:
        """Whether ``h`` is guaranteed never to overestimate on this map.

        Zero is trivially admissible. Euclidean is admissible at scale
        ≤ 1.0 because every edge cost is at least the straight-line
        distance. Manhattan can exceed the true remaining cost whenever
        a diagonal shortcut exists, so it is not admissible here (except
        the degenerate scale-0 case, which is the zero heuristic).
        """
        if self.heuristic_kind == "zero":
            return True
        if self.heuristic_kind == "manhattan":
            return self.heuristic_scale == 0.0
        return self.heuristic_scale <= 1.0 + 1e-12

    def find_path(self, start: str, goal: str) -> RouteResult:
        self._validate_endpoints(start, goal)
        self.explored_order = []  # nodes in the order they were explored
        self.best_cost = {}  # reset; aliased to g_score below once searching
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

        g_score: Dict[str, float] = {start: 0.0}
        parent: Dict[str, str] = {}
        self.best_cost = g_score  # node -> cost from start, g(n)
        closed = set()
        counter = 0
        heap: List[Tuple[float, int, str]] = [
            (self.heuristic(start, goal), counter, start)
        ]
        explored = 0
        found = False

        while heap:
            _f, _tie, node = heapq.heappop(heap)
            if node in closed:
                continue
            closed.add(node)
            explored += 1
            self.explored_order.append(node)
            if node == goal:
                found = True
                break
            for neighbor, weight in self.campus_map.neighbors(node):
                if neighbor in closed:
                    continue
                tentative = g_score[node] + weight
                if tentative < g_score.get(neighbor, float("inf")):
                    g_score[neighbor] = tentative
                    parent[neighbor] = node
                    counter += 1
                    f_score = tentative + self.heuristic(neighbor, goal)
                    heapq.heappush(heap, (f_score, counter, neighbor))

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
        message = "Found the minimum-total-cost route."
        if not self.heuristic_is_admissible:
            message += (
                " Note: the heuristic may overestimate, so optimality "
                "is not guaranteed."
            )
        return self._make_result(
            start,
            goal,
            True,
            path=path,
            cost=g_score[goal],
            explored=explored,
            elapsed_ms=elapsed,
            message=message,
        )
