"""
core.pathfinder
===============

:class:`Pathfinder` — the shared interface implemented by every search
algorithm. It guarantees a consistent :class:`core.models.RouteResult`
format so the UI, analyzer, and history layers can treat all algorithms
identically.

Algorithms are deliberately independent of the user interface: they depend
only on :class:`core.campus_map.CampusMap`.
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from typing import Dict, List

from core.campus_map import CampusMap, CampusMapError
from core.models import RouteResult


class Pathfinder(ABC):
    """Abstract base class for campus route-search algorithms."""

    #: Human-readable algorithm name used in results and the UI.
    name: str = "base"

    def __init__(self, campus_map: CampusMap) -> None:
        if not isinstance(campus_map, CampusMap):
            raise TypeError("Pathfinder requires a CampusMap instance.")
        self.campus_map = campus_map
        # Visualization instrumentation, populated by ``find_path``. Safe to
        # read before the first search: ``explored_order`` lists nodes in
        # expansion order; ``best_cost`` maps node -> g(n) for the weighted
        # finders (Dijkstra/A*) and stays empty for BFS.
        self.explored_order: List[str] = []
        self.best_cost: Dict[str, float] = {}

    # ------------------------------------------------------------------
    # Interface
    # ------------------------------------------------------------------
    @abstractmethod
    def find_path(self, start: str, goal: str) -> RouteResult:
        """Return a :class:`RouteResult` for a route from ``start`` to ``goal``."""

    # ------------------------------------------------------------------
    # Shared helpers for subclasses
    # ------------------------------------------------------------------
    def _validate_endpoints(self, start: str, goal: str) -> None:
        if not self.campus_map.has_location(start):
            raise CampusMapError(f"Unknown start location {start!r}.")
        if not self.campus_map.has_location(goal):
            raise CampusMapError(f"Unknown destination location {goal!r}.")
        # Landmarks (for example the campus lake) are drawn but not routable.
        if not self.campus_map.is_walkable(start):
            raise CampusMapError(
                f"Start location {start!r} is a landmark, not a routable "
                "location."
            )
        if not self.campus_map.is_walkable(goal):
            raise CampusMapError(
                f"Destination location {goal!r} is a landmark, not a routable "
                "location."
            )

    def _make_result(
        self,
        start: str,
        goal: str,
        found: bool,
        path: List[str] | None = None,
        cost: float = 0.0,
        explored: int = 0,
        elapsed_ms: float = 0.0,
        message: str = "",
    ) -> RouteResult:
        path = list(path or [])
        return RouteResult(
            algorithm=self.name,
            start=start,
            goal=goal,
            found=found,
            path=path,
            total_cost=float(cost) if found else 0.0,
            edge_count=max(0, len(path) - 1),
            explored_nodes=int(explored),
            execution_time_ms=float(elapsed_ms),
            message=message,
        )

    @staticmethod
    def _reconstruct(parent: Dict[str, str], start: str, goal: str) -> List[str]:
        """Rebuild the path from a ``parent`` map produced during search."""
        path = [goal]
        node = goal
        while node != start:
            node = parent[node]
            path.append(node)
        path.reverse()
        return path

    @staticmethod
    def _path_cost(campus_map: CampusMap, path: List[str]) -> float:
        """Sum the current edge costs along ``path``."""
        total = 0.0
        for a, b in zip(path, path[1:]):
            cost = campus_map.edge_cost(a, b)
            if cost is None:
                raise CampusMapError(
                    f"Path uses an unavailable connection {a!r}-{b!r}."
                )
            total += cost
        return total

    @staticmethod
    def _euclidean(campus_map: CampusMap, a: str, b: str) -> float:
        loc_a = campus_map.get_location(a)
        loc_b = campus_map.get_location(b)
        return math.hypot(loc_a.x - loc_b.x, loc_a.y - loc_b.y)
