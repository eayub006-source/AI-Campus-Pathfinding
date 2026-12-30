"""
core.route_record
=================

:class:`RouteRecord` — the persistent, serializable record of one route search.

A ``RouteRecord`` is produced from a :class:`core.models.RouteResult` via
:meth:`RouteRecord.from_result` and is the single shape consumed by the Route
History service and the Analytics dashboard.

The class is UI-free and storage-free: it knows nothing about Streamlit,
SQLite, or CSV. That keeps the history/analytics layers independent of both the
algorithms and the interface.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from core.models import RouteResult


def utc_timestamp() -> str:
    """Return the current UTC time as an ISO-8601 string (seconds precision)."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class RouteRecord:
    """One recorded route search."""

    search_id: str
    timestamp: str
    algorithm: str
    source_id: str
    source_name: str
    destination_id: str
    destination_name: str
    found: bool
    path: List[str] = field(default_factory=list)
    path_names: List[str] = field(default_factory=list)
    total_cost: float = 0.0
    edge_count: int = 0
    explored_nodes: int = 0
    execution_time_ms: float = 0.0
    environment: Dict[str, Any] = field(default_factory=dict)
    message: str = ""

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------
    @classmethod
    def from_result(
        cls,
        result: RouteResult,
        campus_map: Any | None = None,
        environment: Optional[Dict[str, Any]] = None,
        search_id: str | None = None,
        timestamp: str | None = None,
    ) -> "RouteRecord":
        """Adapt a :class:`RouteResult` into a record.

        ``source``/``destination``/``success`` in the shared interface map to
        ``start``/``goal``/``found`` here without modifying the working result
        object. Display names are resolved when a campus map is supplied.
        """

        def _name(location_id: str) -> str:
            if campus_map is None:
                return location_id
            try:
                return campus_map.get_location(location_id).name
            except Exception:
                return location_id

        path = list(result.path)
        path_names = [_name(node) for node in path]

        return cls(
            search_id=search_id or uuid.uuid4().hex,
            timestamp=timestamp or utc_timestamp(),
            algorithm=result.algorithm,
            source_id=result.start,
            source_name=_name(result.start),
            destination_id=result.goal,
            destination_name=_name(result.goal),
            found=bool(result.found),
            path=path,
            path_names=path_names,
            total_cost=float(result.total_cost),
            edge_count=int(result.edge_count),
            explored_nodes=int(result.explored_nodes),
            execution_time_ms=float(result.execution_time_ms),
            environment=dict(environment or {}),
            message=result.message,
        )

    # ------------------------------------------------------------------
    # Serialization
    # ------------------------------------------------------------------
    def to_dict(self) -> Dict[str, Any]:
        return {
            "search_id": self.search_id,
            "timestamp": self.timestamp,
            "algorithm": self.algorithm,
            "source": self.source_id,
            "source_name": self.source_name,
            "destination": self.destination_id,
            "destination_name": self.destination_name,
            "found": self.found,
            "success": self.found,
            "path": list(self.path),
            "path_names": list(self.path_names),
            "total_cost": self.total_cost,
            "edge_count": self.edge_count,
            "explored_nodes": self.explored_nodes,
            "execution_time_ms": self.execution_time_ms,
            "execution_time": self.execution_time_ms,
            "environment": self.environment,
            "message": self.message,
        }

    def to_csv_row(self) -> Dict[str, Any]:
        """Flat row suitable for CSV export."""
        return {
            "search_id": self.search_id,
            "timestamp": self.timestamp,
            "algorithm": self.algorithm,
            "source": self.source_name,
            "destination": self.destination_name,
            "found": "yes" if self.found else "no",
            "path": " -> ".join(self.path_names) if self.path_names else "",
            "total_cost": round(self.total_cost, 2),
            "edge_count": self.edge_count,
            "explored_nodes": self.explored_nodes,
            "execution_time_ms": round(self.execution_time_ms, 3),
            "blocked_connections": len(self.environment.get("blocked", [])),
            "congested_connections": len(self.environment.get("congested", [])),
            "message": self.message,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RouteRecord":
        """Rebuild a record from a dictionary, validating the fields.

        Accepts both the canonical keys (``source_id``, ``found``) and the
        shared-interface aliases (``source``, ``success``).
        """
        errors: List[str] = []

        def _get(*keys: str, default: Any = None) -> Any:
            for key in keys:
                if key in data and data[key] is not None:
                    return data[key]
            return default

        search_id = _get("search_id")
        if not isinstance(search_id, str) or not search_id.strip():
            errors.append("'search_id' must be a non-empty string")

        timestamp = _get("timestamp")
        if not isinstance(timestamp, str) or not timestamp.strip():
            errors.append("'timestamp' must be a non-empty string")
        else:
            try:
                datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
            except ValueError:
                errors.append(
                    f"'timestamp' is not a valid ISO-8601 value: {timestamp!r}"
                )

        algorithm = _get("algorithm")
        if not isinstance(algorithm, str) or not algorithm.strip():
            errors.append("'algorithm' must be a non-empty string")

        source_id = _get("source_id", "source")
        destination_id = _get("destination_id", "destination")
        for key, value in (("source", source_id), ("destination", destination_id)):
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{key!r} must be a non-empty string")

        found = bool(_get("found", "success", default=False))

        path = _get("path", default=[])
        if not isinstance(path, list) or not all(
            isinstance(node, str) for node in path
        ):
            errors.append("'path' must be a list of location ids")
            path = []

        path_names = _get("path_names", default=[])
        if not isinstance(path_names, list):
            path_names = list(path)

        environment = _get("environment", default={})
        if not isinstance(environment, dict):
            errors.append("'environment' must be an object")
            environment = {}

        numeric_fields = {
            "total_cost": _get("total_cost", default=0.0),
            "edge_count": _get("edge_count", default=0),
            "explored_nodes": _get("explored_nodes", default=0),
            "execution_time_ms": _get(
                "execution_time_ms", "execution_time", default=0.0
            ),
        }
        cleaned: Dict[str, float] = {}
        for key, value in numeric_fields.items():
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                errors.append(f"{key!r} must be a number")
                cleaned[key] = 0
            elif float(value) < 0:
                errors.append(f"{key!r} must be non-negative")
                cleaned[key] = 0
            else:
                cleaned[key] = float(value)

        if errors:
            raise ValueError("Invalid route record: " + "; ".join(errors))

        return cls(
            search_id=search_id,
            timestamp=timestamp,
            algorithm=algorithm,
            source_id=source_id,
            source_name=str(_get("source_name", default=source_id)),
            destination_id=destination_id,
            destination_name=str(_get("destination_name", default=destination_id)),
            found=found,
            path=path,
            path_names=[str(name) for name in path_names],
            total_cost=cleaned["total_cost"],
            edge_count=int(cleaned["edge_count"]),
            explored_nodes=int(cleaned["explored_nodes"]),
            execution_time_ms=cleaned["execution_time_ms"],
            environment=environment,
            message=str(_get("message", default="")),
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @property
    def date(self) -> str:
        """The calendar date (``YYYY-MM-DD``) portion of the timestamp."""
        return self.timestamp[:10]

    def matches_search(self, query: str) -> bool:
        """Case-insensitive search across names, ids, algorithm, and message.

        Underscores are treated as spaces so ``main_gate`` matches a search for
        ``main gate``.
        """
        if not query:
            return True
        needle = query.casefold().replace("_", " ")
        haystack = (
            " ".join(
                [
                    self.algorithm,
                    self.source_name,
                    self.source_id,
                    self.destination_name,
                    self.destination_id,
                    " ".join(self.path_names),
                    self.message,
                ]
            )
            .casefold()
            .replace("_", " ")
        )
        return needle in haystack

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, raw: str) -> "RouteRecord":
        return cls.from_dict(json.loads(raw))
