"""Search algorithm implementations (UI-free).

Each pathfinder extends :class:`core.pathfinder.Pathfinder` and returns a
consistent :class:`core.models.RouteResult`.
"""

from __future__ import annotations

from typing import Dict, List, Type

from algorithms.astar import AStarPathfinder
from algorithms.bfs import BFSPathfinder
from algorithms.dijkstra import DijkstraPathfinder
from core.campus_map import CampusMap
from core.pathfinder import Pathfinder

__all__ = [
    "AStarPathfinder",
    "BFSPathfinder",
    "DijkstraPathfinder",
    "Pathfinder",
    "available_algorithms",
    "create_pathfinder",
    "ALGORITHM_REGISTRY",
]

#: Registry mapping the UI-facing algorithm name to its implementation class.
ALGORITHM_REGISTRY: Dict[str, Type[Pathfinder]] = {
    BFSPathfinder.name: BFSPathfinder,
    DijkstraPathfinder.name: DijkstraPathfinder,
    AStarPathfinder.name: AStarPathfinder,
}


def available_algorithms() -> List[str]:
    """Return the algorithm names offered in the UI."""
    return list(ALGORITHM_REGISTRY.keys())


def create_pathfinder(name: str, campus_map: CampusMap) -> Pathfinder:
    """Instantiate a pathfinder by name.

    Raises
    ------
    ValueError
        If ``name`` is not a registered algorithm.
    """
    try:
        cls = ALGORITHM_REGISTRY[name]
    except KeyError as exc:
        raise ValueError(
            f"Unknown algorithm {name!r}. Available: {available_algorithms()}"
        ) from exc
    return cls(campus_map)
