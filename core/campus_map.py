"""
core.campus_map
===============

:class:`CampusMap` — the campus graph: loading, validation, queries, updates.

The graph is **undirected**: a connection ``{A, B}`` can be traversed in both
directions at the same cost. This rule is enforced here and used consistently
by the algorithms, the environment simulator, and the visualization.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import config
from config import STATUS_BLOCKED, STATUS_OPEN, VALID_STATUSES
from core.models import Connection, Location


class CampusMapError(ValueError):
    """Raised for invalid campus map data or invalid graph operations."""


class CampusMap:
    """In-memory representation of the campus graph.

    Parameters
    ----------
    locations:
        Iterable of :class:`Location` objects.
    connections:
        Iterable of :class:`Connection` objects.
    directed:
        Must be ``False``; the project models an undirected campus graph.
    """

    def __init__(
        self,
        locations: Iterable[Location] = (),
        connections: Iterable[Connection] = (),
        directed: bool = False,
        meta: Optional[Dict[str, Any]] = None,
    ) -> None:
        if directed:
            raise CampusMapError(
                "This project models an UNDIRECTED campus graph; "
                "directed=True is not supported."
            )
        #: Dataset-level metadata (name, coordinate units, accuracy, ...).
        self.meta: Dict[str, Any] = dict(meta or {})
        self._locations: Dict[str, Location] = {}
        self._connections: Dict[frozenset, Connection] = {}
        self._adj: Dict[str, Dict[str, Connection]] = {}

        for loc in locations:
            self._add_location_object(loc)
        for conn in connections:
            self._add_connection_object(conn)

    # ------------------------------------------------------------------
    # Loading / saving
    # ------------------------------------------------------------------
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CampusMap":
        """Build a map from a raw dictionary, validating it first."""
        errors = cls.validate_data(data)
        if errors:
            raise CampusMapError(
                "Invalid campus map data:\n- " + "\n- ".join(errors)
            )
        meta = data.get("meta", {}) or {}
        locations = [Location.from_dict(item) for item in data["locations"]]
        connections = [Connection.from_dict(item) for item in data["connections"]]
        return cls(
            locations=locations,
            connections=connections,
            directed=bool(meta.get("directed", False)),
            meta=meta,
        )

    @classmethod
    def from_json(cls, path: Path | str) -> "CampusMap":
        """Load and validate a campus map from a JSON file."""
        path = Path(path)
        if not path.exists():
            raise CampusMapError(f"Campus map file not found: {path}")
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise CampusMapError(f"Malformed JSON in {path}: {exc}") from exc
        if not isinstance(raw, dict):
            raise CampusMapError(
                f"Malformed campus map in {path}: top-level value must be an object."
            )
        return cls.from_dict(raw)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize the map to a JSON-compatible dictionary."""
        meta = {
            "name": "Campus",
            "directed": False,
            "version": "1.0",
        }
        meta.update(self.meta)
        # The graph is undirected by design; never persist a contradictory flag.
        meta["directed"] = False
        return {
            "meta": meta,
            "locations": [loc.to_dict() for loc in self.sorted_locations()],
            "connections": [c.to_dict() for c in self.sorted_connections()],
        }

    def save(self, path: Path | str) -> None:
        """Write the current map back to a JSON file."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=2) + "\n", encoding="utf-8")

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------
    @staticmethod
    def validate_data(data: Dict[str, Any]) -> List[str]:
        """Return a list of human-readable validation errors (empty if valid)."""
        errors: List[str] = []

        if not isinstance(data, dict):
            return ["top-level value must be a JSON object"]

        meta = data.get("meta", {}) or {}
        if not isinstance(meta, dict):
            errors.append("'meta' must be an object")
        elif meta.get("directed", False):
            errors.append(
                "'meta.directed' must be false; the campus graph is undirected"
            )

        raw_locations = data.get("locations")
        if not isinstance(raw_locations, list) or not raw_locations:
            errors.append("'locations' must be a non-empty list")
            raw_locations = []

        location_ids: List[str] = []
        for index, item in enumerate(raw_locations):
            where = f"locations[{index}]"
            if not isinstance(item, dict):
                errors.append(f"{where}: must be an object")
                continue
            loc_id = item.get("id")
            if not isinstance(loc_id, str) or not loc_id.strip():
                errors.append(f"{where}: 'id' must be a non-empty string")
            elif loc_id in location_ids:
                errors.append(f"{where}: duplicate location id {loc_id!r}")
            else:
                location_ids.append(loc_id)
            if "name" not in item or not str(item["name"]).strip():
                errors.append(f"{where}: 'name' must be a non-empty string")
            for axis in ("x", "y"):
                value = item.get(axis)
                if not CampusMap._is_number(value):
                    errors.append(f"{where}: {axis!r} must be a finite number")

            confidence = item.get("confidence", config.DEFAULT_CONFIDENCE)
            if confidence not in config.VALID_CONFIDENCES:
                errors.append(
                    f"{where}: 'confidence' must be one of "
                    f"{config.VALID_CONFIDENCES}, got {confidence!r}"
                )
            if not isinstance(item.get("source", ""), str):
                errors.append(f"{where}: 'source' must be a string")
            if "walkable" in item and not isinstance(item.get("walkable"), bool):
                errors.append(f"{where}: 'walkable' must be a boolean")
            for axis, low, high in (
                ("latitude", -90.0, 90.0),
                ("longitude", -180.0, 180.0),
            ):
                if axis not in item or item.get(axis) is None:
                    continue
                value = item.get(axis)
                if not CampusMap._is_number(value):
                    errors.append(f"{where}: {axis!r} must be a finite number")
                elif not low <= float(value) <= high:
                    errors.append(
                        f"{where}: {axis!r} must be between {low} and {high}"
                    )

        raw_connections = data.get("connections")
        if not isinstance(raw_connections, list) or not raw_connections:
            errors.append("'connections' must be a non-empty list")
            raw_connections = []

        seen_pairs: set = set()
        for index, item in enumerate(raw_connections):
            where = f"connections[{index}]"
            if not isinstance(item, dict):
                errors.append(f"{where}: must be an object")
                continue
            source = item.get("source")
            destination = item.get("destination")
            for key, value in (("source", source), ("destination", destination)):
                if not isinstance(value, str) or not value.strip():
                    errors.append(f"{where}: {key!r} must be a non-empty string")
                elif value not in location_ids:
                    errors.append(
                        f"{where}: {key} {value!r} references an unknown location"
                    )
            if (
                isinstance(source, str)
                and isinstance(destination, str)
                and source in location_ids
                and destination in location_ids
            ):
                pair = frozenset((source, destination))
                if len(pair) != 2:
                    errors.append(f"{where}: a connection cannot join a node to itself")
                elif pair in seen_pairs:
                    errors.append(
                        f"{where}: duplicate connection between "
                        f"{source!r} and {destination!r}"
                    )
                else:
                    seen_pairs.add(pair)

            cost = item.get("base_cost")
            if not CampusMap._is_number(cost):
                errors.append(f"{where}: 'base_cost' must be a finite number")
            elif float(cost) < 0:
                errors.append(f"{where}: 'base_cost' must be non-negative")

            if "current_cost" in item:
                current = item.get("current_cost")
                if not CampusMap._is_number(current):
                    errors.append(f"{where}: 'current_cost' must be a finite number")
                elif float(current) < 0:
                    errors.append(f"{where}: 'current_cost' must be non-negative")

            status = item.get("status", STATUS_OPEN)
            if status not in VALID_STATUSES:
                errors.append(
                    f"{where}: 'status' must be one of {VALID_STATUSES}, got {status!r}"
                )

            confidence = item.get("confidence", config.DEFAULT_CONFIDENCE)
            if confidence not in config.VALID_CONFIDENCES:
                errors.append(
                    f"{where}: 'confidence' must be one of "
                    f"{config.VALID_CONFIDENCES}, got {confidence!r}"
                )
            if not isinstance(item.get("evidence", ""), str):
                errors.append(f"{where}: 'evidence' must be a string")

        return errors

    @staticmethod
    def _is_number(value: Any) -> bool:
        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(float(value))
        )

    # ------------------------------------------------------------------
    # Read-only queries
    # ------------------------------------------------------------------
    @property
    def locations(self) -> Dict[str, Location]:
        return self._locations

    @property
    def connections(self) -> List[Connection]:
        return list(self._connections.values())

    @property
    def location_count(self) -> int:
        return len(self._locations)

    @property
    def connection_count(self) -> int:
        return len(self._connections)

    @property
    def open_connection_count(self) -> int:
        return sum(1 for c in self._connections.values() if c.status == STATUS_OPEN)

    @property
    def blocked_connection_count(self) -> int:
        return sum(1 for c in self._connections.values() if c.status == STATUS_BLOCKED)

    def location_ids(self) -> List[str]:
        return list(self._locations.keys())

    def sorted_locations(self) -> List[Location]:
        return [self._locations[k] for k in sorted(self._locations)]

    def sorted_connections(self) -> List[Connection]:
        return sorted(
            self._connections.values(),
            key=lambda c: tuple(sorted((c.source, c.destination))),
        )

    def has_location(self, location_id: str) -> bool:
        return location_id in self._locations

    def get_location(self, location_id: str) -> Location:
        try:
            return self._locations[location_id]
        except KeyError as exc:
            raise CampusMapError(f"Unknown location id {location_id!r}.") from exc

    def neighbors(self, location_id: str) -> List[Tuple[str, float]]:
        """Return ``(neighbor_id, current_cost)`` for all **open, walkable** edges.

        Edges incident to a non-walkable location (a landmark such as the campus
        lake) are excluded, so no algorithm can route through it or end on it.
        Results are sorted for deterministic algorithm behaviour.
        """
        if location_id not in self._adj:
            raise CampusMapError(f"Unknown location id {location_id!r}.")
        if not self.is_walkable(location_id):
            return []
        result = [
            (neighbor, conn.current_cost)
            for neighbor, conn in self._adj[location_id].items()
            if conn.status == STATUS_OPEN and self.is_walkable(neighbor)
        ]
        return sorted(result, key=lambda item: (item[0], item[1]))

    def is_walkable(self, location_id: str) -> bool:
        """Whether a location may be used as a routing node."""
        return bool(self.get_location(location_id).walkable)

    def walkable_location_ids(self) -> List[str]:
        """Ids of locations that take part in routing (excludes landmarks)."""
        return [
            location_id
            for location_id in self._locations
            if self._locations[location_id].walkable
        ]

    def get_connection(self, a: str, b: str) -> Optional[Connection]:
        """Return the connection between ``a`` and ``b``, or ``None``."""
        return self._connections.get(frozenset((a, b)))

    def is_blocked(self, a: str, b: str) -> bool:
        conn = self.get_connection(a, b)
        return bool(conn and conn.status == STATUS_BLOCKED)

    def edge_cost(self, a: str, b: str) -> Optional[float]:
        """Return the current cost of an **open, walkable** edge, or ``None``."""
        conn = self.get_connection(a, b)
        if conn is None or conn.status == STATUS_BLOCKED:
            return None
        if not (self.is_walkable(a) and self.is_walkable(b)):
            return None
        return conn.current_cost

    # ------------------------------------------------------------------
    # Mutations
    # ------------------------------------------------------------------
    def add_location(self, location: Location) -> None:
        self._add_location_object(location)

    def _add_location_object(self, location: Location) -> None:
        if location.id in self._locations:
            raise CampusMapError(f"Duplicate location id {location.id!r}.")
        self._locations[location.id] = location
        self._adj.setdefault(location.id, {})

    def update_location(self, location_id: str, **changes: Any) -> Location:
        """Rename/modify a location in place (the id is immutable)."""
        old = self.get_location(location_id)
        updated = Location(
            id=old.id,
            name=changes.get("name", old.name),
            category=changes.get("category", old.category),
            x=changes.get("x", old.x),
            y=changes.get("y", old.y),
            description=changes.get("description", old.description),
            latitude=changes.get("latitude", old.latitude),
            longitude=changes.get("longitude", old.longitude),
            confidence=changes.get("confidence", old.confidence),
            source=changes.get("source", old.source),
            walkable=changes.get("walkable", old.walkable),
        )
        self._locations[location_id] = updated
        return updated

    def remove_location(self, location_id: str) -> None:
        """Remove a location and every connection attached to it."""
        self.get_location(location_id)  # raises if unknown
        for pair in [p for p in self._connections if location_id in p]:
            self._remove_pair(pair)
        del self._locations[location_id]
        del self._adj[location_id]

    def add_connection(self, connection: Connection) -> None:
        self._add_connection_object(connection)

    def _add_connection_object(self, connection: Connection) -> None:
        for endpoint in (connection.source, connection.destination):
            if endpoint not in self._locations:
                raise CampusMapError(
                    f"Connection references unknown location {endpoint!r}."
                )
        if connection.source == connection.destination:
            raise CampusMapError("A connection cannot join a node to itself.")
        pair = connection.pair
        if pair in self._connections:
            raise CampusMapError(
                f"Duplicate connection between {connection.source!r} and "
                f"{connection.destination!r}."
            )
        self._connections[pair] = connection
        self._adj[connection.source][connection.destination] = connection
        self._adj[connection.destination][connection.source] = connection

    def remove_connection(self, a: str, b: str) -> None:
        pair = frozenset((a, b))
        if pair not in self._connections:
            raise CampusMapError(f"No connection between {a!r} and {b!r}.")
        self._remove_pair(pair)

    def _remove_pair(self, pair: frozenset) -> None:
        conn = self._connections.pop(pair)
        for endpoint in (conn.source, conn.destination):
            self._adj.get(endpoint, {}).pop(
                conn.destination if endpoint == conn.source else conn.source, None
            )

    def block_connection(self, a: str, b: str) -> None:
        conn = self._require_connection(a, b)
        conn.status = STATUS_BLOCKED

    def unblock_connection(self, a: str, b: str) -> None:
        conn = self._require_connection(a, b)
        conn.status = STATUS_OPEN

    def set_edge_cost(self, a: str, b: str, cost: float) -> None:
        """Set the current (simulated) cost of a connection."""
        if not self._is_number(cost) or float(cost) < 0:
            raise CampusMapError("Edge cost must be a finite non-negative number.")
        conn = self._require_connection(a, b)
        conn.current_cost = float(cost)

    def reset_environment(self) -> None:
        """Restore every connection to its base cost and open status."""
        for conn in self._connections.values():
            conn.current_cost = conn.base_cost
            conn.status = STATUS_OPEN

    def _require_connection(self, a: str, b: str) -> Connection:
        conn = self.get_connection(a, b)
        if conn is None:
            raise CampusMapError(f"No connection between {a!r} and {b!r}.")
        return conn

    def __repr__(self) -> str:  # pragma: no cover - debugging helper
        return (
            f"CampusMap(locations={self.location_count}, "
            f"connections={self.connection_count})"
        )
