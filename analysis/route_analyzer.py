"""
analysis.route_analyzer
=======================

Metrics helpers derived from :class:`core.models.RouteResult`.

This is intentionally small in the MVP: it formats results for display and
provides the row structure later reused by the Algorithm Comparison view.
"""

from __future__ import annotations

from typing import Dict, List, Sequence

from core.campus_map import CampusMap
from core.models import RouteResult


class RouteAnalyzer:
    """Summarize and format route results."""

    @staticmethod
    def format_path(campus_map: CampusMap, path: Sequence[str]) -> str:
        """Render a path as 'A → B → C' using display names."""
        return " → ".join(campus_map.get_location(node).name for node in path)

    @staticmethod
    def summary(result: RouteResult) -> Dict[str, object]:
        """One-row summary of a single result."""
        return {
            "algorithm": result.algorithm,
            "found": result.found,
            "edges": result.edge_count,
            "cost": round(result.total_cost, 2),
            "explored": result.explored_nodes,
            "time_ms": round(result.execution_time_ms, 3),
        }

    @staticmethod
    def compare(results: Sequence[RouteResult]) -> List[Dict[str, object]]:
        """One row per algorithm, suitable for a comparison table."""
        return [RouteAnalyzer.summary(result) for result in results]
