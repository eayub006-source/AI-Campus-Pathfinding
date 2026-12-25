"""
core.models
===========

Shared, UI-free domain data classes used by every layer of the application.

These classes are deliberately simple containers. Validation of *graph*
invariants (unique ids, valid endpoints, non-negative costs) lives in
:class:`core.campus_map.CampusMap`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

from config import STATUS_BLOCKED, STATUS_OPEN


# ---------------------------------------------------------------------------
# Location
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Location:
    """A campus location (graph node)."""

    id: str
    name: str
    category: str = "general"
    x: float = 0.0
    y: float = 0.0
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "x": self.x,
            "y": self.y,
            "description": self.description,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Location":
        return cls(
            id=str(data["id"]),
            name=str(data.get("name", data["id"])),
            category=str(data.get("category", "general")),
            x=float(data.get("x", 0.0)),
            y=float(data.get("y", 0.0)),
            description=str(data.get("description", "")),
        )


# ---------------------------------------------------------------------------
# Connection
# ---------------------------------------------------------------------------
@dataclass
class Connection:
    """A walkable connection (graph edge).

    ``base_cost`` is the original travel cost from the data file. ``current_cost``
    is the cost used during routing and may be increased by the environment
    simulator to represent congestion. ``status`` is ``"open"`` or ``"blocked"``.
    """

    source: str
    destination: str
    base_cost: float
    current_cost: float = None  # type: ignore[assignment]
    status: str = STATUS_OPEN

    def __post_init__(self) -> None:
        if self.current_cost is None:
            self.current_cost = self.base_cost
        self.current_cost = float(self.current_cost)
        self.base_cost = float(self.base_cost)
        if self.status not in (STATUS_OPEN, STATUS_BLOCKED):
            raise ValueError(
                f"Invalid connection status {self.status!r}; "
                f"expected {STATUS_OPEN!r} or {STATUS_BLOCKED!r}."
            )

    @property
    def pair(self) -> frozenset:
        """Unordered endpoint pair (the graph is undirected)."""
        return frozenset((self.source, self.destination))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source": self.source,
            "destination": self.destination,
            "base_cost": self.base_cost,
            "status": self.status,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Connection":
        return cls(
            source=str(data["source"]),
            destination=str(data["destination"]),
            base_cost=float(data["base_cost"]),
            current_cost=(
                float(data["current_cost"]) if "current_cost" in data else None
            ),
            status=str(data.get("status", STATUS_OPEN)),
        )


# ---------------------------------------------------------------------------
# RouteResult
# ---------------------------------------------------------------------------
@dataclass
class RouteResult:
    """Consistent result structure returned by every pathfinding algorithm."""

    algorithm: str
    start: str
    goal: str
    found: bool
    path: List[str] = field(default_factory=list)
    total_cost: float = 0.0
    edge_count: int = 0
    explored_nodes: int = 0
    execution_time_ms: float = 0.0
    message: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "algorithm": self.algorithm,
            "start": self.start,
            "goal": self.goal,
            "found": self.found,
            "path": list(self.path),
            "total_cost": self.total_cost,
            "edge_count": self.edge_count,
            "explored_nodes": self.explored_nodes,
            "execution_time_ms": self.execution_time_ms,
            "message": self.message,
        }

    def to_standard_dict(self) -> Dict[str, Any]:
        """Shared-interface view of a result.

        Provides the ``source`` / ``destination`` / ``success`` aliases used by
        the Route History and Analytics layers *without* changing the existing
        result fields that the algorithms and the rest of the app rely on.
        """
        data = self.to_dict()
        data.update(
            {
                "source": self.start,
                "destination": self.goal,
                "success": self.found,
                "execution_time": self.execution_time_ms,
            }
        )
        return data
