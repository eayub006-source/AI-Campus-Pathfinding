"""
services.result_adapter
=======================

Compatibility adapter between the working result object and the shared result
interface agreed with the algorithm/comparison workstream.

The canonical in-code object is :class:`core.models.RouteResult` (fields
``start`` / ``goal`` / ``found`` / ``execution_time_ms``). The shared,
serializable interface uses ``source`` / ``destination`` / ``success`` /
``execution_time``.

This module lets the Route History and Analytics layers accept **either** shape
without modifying the algorithms or the existing result class.
"""

from __future__ import annotations

from typing import Any, Dict

from core.models import RouteResult
from core.route_record import RouteRecord


def normalize_standard_dict(data: Dict[str, Any]) -> Dict[str, Any]:
    """Map either result shape onto a single canonical dictionary.

    Accepts ``source``/``destination``/``success``/``execution_time`` as well
    as ``start``/``goal``/``found``/``execution_time_ms``.
    """
    path = list(data.get("path", []) or [])
    found = data.get("found", data.get("success", False))
    return {
        "algorithm": str(data.get("algorithm", "")),
        "source": str(data.get("source", data.get("start", ""))),
        "destination": str(data.get("destination", data.get("goal", ""))),
        "path": path,
        "total_cost": float(data.get("total_cost", 0.0) or 0.0),
        "edge_count": int(
            data.get("edge_count", max(0, len(path) - 1)) or 0
        ),
        "explored_nodes": int(data.get("explored_nodes", 0) or 0),
        "execution_time_ms": float(
            data.get("execution_time_ms", data.get("execution_time", 0.0)) or 0.0
        ),
        "found": bool(found),
        "message": str(data.get("message", "")),
    }


def standard_to_result(data: Dict[str, Any]) -> RouteResult:
    """Convert a standard/legacy result dictionary into a ``RouteResult``."""
    normalized = normalize_standard_dict(data)
    return RouteResult(
        algorithm=normalized["algorithm"],
        start=normalized["source"],
        goal=normalized["destination"],
        found=normalized["found"],
        path=normalized["path"],
        total_cost=normalized["total_cost"],
        edge_count=normalized["edge_count"],
        explored_nodes=normalized["explored_nodes"],
        execution_time_ms=normalized["execution_time_ms"],
        message=normalized["message"],
    )


def record_from_any(
    source: Any,
    campus_map: Any | None = None,
    environment: Dict[str, Any] | None = None,
    search_id: str | None = None,
    timestamp: str | None = None,
) -> RouteRecord:
    """Build a :class:`RouteRecord` from a ``RouteResult`` or a result dict.

    Raises
    ------
    TypeError
        If ``source`` is neither a ``RouteResult`` nor a mapping.
    """
    if isinstance(source, RouteResult):
        return RouteRecord.from_result(
            source,
            campus_map=campus_map,
            environment=environment,
            search_id=search_id,
            timestamp=timestamp,
        )
    if isinstance(source, dict):
        return RouteRecord.from_result(
            standard_to_result(source),
            campus_map=campus_map,
            environment=environment,
            search_id=search_id,
            timestamp=timestamp,
        )
    raise TypeError(
        "source must be a RouteResult or a result dictionary, "
        f"got {type(source).__name__}"
    )
