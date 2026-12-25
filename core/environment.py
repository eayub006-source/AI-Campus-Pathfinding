"""
core.environment
================

:class:`EnvironmentSimulator` — dynamic changes to the campus graph.

It blocks/unblocks connections, applies simulated congestion by raising an
edge's current cost, and resets the environment. All changes are made through
:class:`core.campus_map.CampusMap`, so the algorithms and the visualization
observe the same state.
"""

from __future__ import annotations

from typing import Any, Dict, List

import config
from core.campus_map import CampusMap, CampusMapError
from core.models import Connection


class EnvironmentSimulator:
    """Apply and track simulated changes to the campus environment."""

    def __init__(self, campus_map: CampusMap) -> None:
        if not isinstance(campus_map, CampusMap):
            raise TypeError("EnvironmentSimulator requires a CampusMap instance.")
        self.campus_map = campus_map

    # ------------------------------------------------------------------
    # Modifications
    # ------------------------------------------------------------------
    def block_connection(self, a: str, b: str) -> None:
        """Block a connection in both directions."""
        self.campus_map.block_connection(a, b)

    def unblock_connection(self, a: str, b: str) -> None:
        """Re-open a previously blocked connection."""
        self.campus_map.unblock_connection(a, b)

    def set_edge_cost(self, a: str, b: str, cost: float) -> None:
        """Set the current simulated cost of a connection."""
        self.campus_map.set_edge_cost(a, b, cost)

    def apply_congestion(
        self, a: str, b: str, multiplier: float | None = None
    ) -> float:
        """Multiply a connection's base cost to simulate congestion.

        Returns the new current cost.
        """
        multiplier = (
            float(config.CONGESTION_MULTIPLIER)
            if multiplier is None
            else float(multiplier)
        )
        if multiplier < 0:
            raise CampusMapError("Congestion multiplier must be non-negative.")
        conn = self.campus_map.get_connection(a, b)
        if conn is None:
            raise CampusMapError(f"No connection between {a!r} and {b!r}.")
        new_cost = conn.base_cost * multiplier
        conn.current_cost = new_cost
        return new_cost

    def reset(self) -> None:
        """Restore all connections to their base cost and open status."""
        self.campus_map.reset_environment()

    # ------------------------------------------------------------------
    # Reporting
    # ------------------------------------------------------------------
    def blocked_connections(self) -> List[Connection]:
        return [
            c for c in self.campus_map.connections if c.status == config.STATUS_BLOCKED
        ]

    def congested_connections(self) -> List[Connection]:
        """Connections whose current cost is above their base cost."""
        return [
            c
            for c in self.campus_map.connections
            if c.current_cost > c.base_cost + 1e-12
        ]

    def is_modified(self) -> bool:
        return bool(self.blocked_connections() or self.congested_connections())

    def summary(self) -> Dict[str, int]:
        """Counts describing the current simulated environment."""
        return {
            "total_connections": self.campus_map.connection_count,
            "open_connections": self.campus_map.open_connection_count,
            "blocked_connections": len(self.blocked_connections()),
            "congested_connections": len(self.congested_connections()),
        }

    def describe(self) -> Dict[str, Any]:
        """JSON-serializable snapshot of the current environment.

        Used by the Route History service to record the conditions under which
        a route was calculated.
        """
        blocked = sorted(
            [conn.source, conn.destination] for conn in self.blocked_connections()
        )
        congested: List[List[Any]] = []
        for conn in self.congested_connections():
            factor = (
                round(conn.current_cost / conn.base_cost, 3)
                if conn.base_cost > 0
                else None
            )
            congested.append([conn.source, conn.destination, factor])
        congested.sort()
        return {"blocked": blocked, "congested": congested}
