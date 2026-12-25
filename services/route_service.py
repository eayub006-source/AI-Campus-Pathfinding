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


class RouteService:
    """Validate selections and compute routes against the campus map."""

    def __init__(
        self,
        campus_map: CampusMap,
        simulator: EnvironmentSimulator | None = None,
    ) -> None:
        self.campus_map = campus_map
        self.simulator = simulator or EnvironmentSimulator(campus_map)

    # ------------------------------------------------------------------
    # Metadata
    # ------------------------------------------------------------------
    def algorithms(self) -> List[str]:
        return available_algorithms()

    def location_names(self) -> dict:
        """Map location id -> display name (sorted by name for the UI)."""
        return {
            loc.id: loc.name
            for loc in sorted(
                self.campus_map.locations.values(), key=lambda item: item.name
            )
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
            return finder.find_path(start, goal)
        except CampusMapError as exc:
            return RouteResult(
                algorithm=algorithm,
                start=start,
                goal=goal,
                found=False,
                message=str(exc),
            )

    # ------------------------------------------------------------------
    # Environment
    # ------------------------------------------------------------------
    def reset_environment(self) -> None:
        self.simulator.reset()
