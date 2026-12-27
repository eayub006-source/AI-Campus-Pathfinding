"""
services.route_service
======================

Orchestration layer between the UI and the graph/algorithms.

The UI never calls an algorithm directly; it calls :class:`RouteService`, which
validates input, selects the pathfinder, and returns a consistent
:class:`core.models.RouteResult` — including friendly results for invalid
input instead of raising through the interface.
"""

from __future__ import annotations

from typing import List

import config
from algorithms import available_algorithms, create_pathfinder
from core.campus_map import CampusMap, CampusMapError
from core.environment import EnvironmentSimulator
from core.models import RouteResult
from core.pathfinder import Pathfinder
from services.route_history import RouteHistory


def path_is_valid(campus_map: CampusMap, path: Sequence[str]) -> bool:
    """Whether ``path`` could still be travelled on the current map.

    Every node must exist and be walkable, and every consecutive pair must
    have an existing, unblocked connection. A single-node path (the
    zero-edge same-location route) is valid when that node is walkable; an
    empty path is never valid.
    """
    if not path:
        return False
    for node in path:
        if not campus_map.has_location(node) or not campus_map.is_walkable(node):
            return False
    return all(
        campus_map.get_connection(a, b) is not None
        and not campus_map.is_blocked(a, b)
        for a, b in zip(path, path[1:])
    )


def result_needs_replan(
    campus_map: CampusMap,
    result: RouteResult | None,
    start: str | None,
    goal: str | None,
    algorithm: str | None,
) -> bool:
    """Whether a cached ``result`` no longer matches the current request.

    A result needs replanning when the requested start, destination, or
    algorithm differs from the ones that produced it, or when its path is
    no longer travelable (a leg was blocked or removed). An unreachable
    result with unchanged inputs is left alone — the caller separately
    watches for environment changes that might make a route appear.
    """
    if result is None:
        return False
    if (result.start, result.goal, result.algorithm) != (start, goal, algorithm):
        return True
    if not result.found:
        return False
    return not path_is_valid(campus_map, result.path)


class RouteService:
    """Validate selections and compute routes against the campus map.

    When a :class:`RouteHistory` is supplied, every valid route request is
    recorded automatically (including unreachable-destination results, which are
    stored with ``found=False``). Recording failures never break routing.
    """

    def __init__(
        self,
        campus_map: CampusMap,
        simulator: EnvironmentSimulator | None = None,
        history: RouteHistory | None = None,
    ) -> None:
        self.campus_map = campus_map
        self.simulator = simulator or EnvironmentSimulator(campus_map)
        self.history = history

    # ------------------------------------------------------------------
    # Metadata
    # ------------------------------------------------------------------
    def algorithms(self) -> List[str]:
        return available_algorithms()

    def location_names(self) -> dict:
        """Map walkable location id -> display name (sorted by name).

        Non-walkable landmarks (for example Campus Lake) are intentionally
        excluded so they can never be chosen as a route endpoint in the UI.
        """
        return {
            loc.id: loc.name
            for loc in sorted(
                self.campus_map.locations.values(), key=lambda item: item.name
            )
            if loc.walkable
        }

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------
    def validate_selection(self, start: str | None, goal: str | None) -> List[str]:
        """Return a list of user-facing validation errors (empty when valid)."""
        errors: List[str] = []
        if not start:
            errors.append("Please choose a starting location.")
        elif not self.campus_map.has_location(start):
            errors.append(f"Unknown starting location {start!r}.")
        if not goal:
            errors.append("Please choose a destination.")
        elif not self.campus_map.has_location(goal):
            errors.append(f"Unknown destination {goal!r}.")
        if start and self.campus_map.has_location(start) and not self.campus_map.is_walkable(start):
            name = self.campus_map.get_location(start).name
            errors.append(
                f"{name} is a landmark and cannot be used as a starting location."
            )
        if goal and self.campus_map.has_location(goal) and not self.campus_map.is_walkable(goal):
            name = self.campus_map.get_location(goal).name
            errors.append(
                f"{name} is a landmark and cannot be used as a destination."
            )
        return errors

    # ------------------------------------------------------------------
    # Routing
    # ------------------------------------------------------------------
    def compute_route(
        self, start: str, goal: str, algorithm: str | None = None
    ) -> RouteResult:
        """Compute a route, converting errors into a friendly result."""
        algorithm = algorithm or config.DEFAULT_ALGORITHM
        errors = self.validate_selection(start, goal)
        if errors:
            return RouteResult(
                algorithm=algorithm,
                start=start or "",
                goal=goal or "",
                found=False,
                message=" ".join(errors),
            )
        try:
            finder: Pathfinder = create_pathfinder(algorithm, self.campus_map)
            result = finder.find_path(start, goal)
        except CampusMapError as exc:
            result = RouteResult(
                algorithm=algorithm,
                start=start,
                goal=goal,
                found=False,
                message=str(exc),
            )
        self._record(result)
        return result

    def _record(self, result: RouteResult) -> None:
        """Persist a result to the history service, if one is configured."""
        if self.history is None:
            return
        try:
            self.history.record(
                result,
                campus_map=self.campus_map,
                environment=self.simulator.describe(),
            )
        except Exception:
            # History is a secondary concern: never let it break routing.
            pass

    # ------------------------------------------------------------------
    # Environment
    # ------------------------------------------------------------------
    def reset_environment(self) -> None:
        self.simulator.reset()
