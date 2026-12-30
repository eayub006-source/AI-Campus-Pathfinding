"""
analysis.route_directions
=========================

Structured, human-readable directions for a computed route.

Directions are generated **only** from information already in the graph:
location names/coordinate positions and each connection's current cost.
Bearings and turn words are therefore approximate in exactly the same
way the underlying campus layout is approximate (see
``docs/CAMPUS_DATA.md``) — they are indicative guidance, not surveyed
turn-by-turn navigation. Nothing is invented: a leg's distance is the
connection's current cost, and its bearing is derived from the two
endpoint coordinates stored in the dataset.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from types import SimpleNamespace
from typing import List

from core.campus_map import CampusMap
from core.models import RouteResult

_COMPASS_POINTS = (
    "north",
    "northeast",
    "east",
    "southeast",
    "south",
    "southwest",
    "west",
    "northwest",
)


@dataclass(frozen=True)
class RouteStep:
    """One leg of a route: from one location to the next connected one."""

    index: int
    from_id: str
    from_name: str
    to_id: str
    to_name: str
    distance: float  # current cost of this connection (approximate metres)
    cumulative_distance: float
    bearing: str  # compass word derived from endpoint coordinates ("—" if unknown)
    instruction: str


def _safe_location(campus_map: CampusMap, location_id: str):
    """Location data for ``location_id``, degrading gracefully if absent."""
    try:
        return campus_map.get_location(location_id)
    except Exception:
        return SimpleNamespace(id=location_id, name=location_id, x=0.0, y=0.0)


def _bearing_degrees(dx: float, dy: float) -> float:
    """Compass bearing in degrees (0=north, clockwise) for offset (dx, dy)."""
    return (math.degrees(math.atan2(dx, dy)) + 360.0) % 360.0


def _compass_word(dx: float, dy: float) -> str:
    if dx == 0.0 and dy == 0.0:
        return "—"
    index = int(round(_bearing_degrees(dx, dy) / 45.0)) % 8
    return _COMPASS_POINTS[index]


def _turn_phrase(previous_degrees: float, current_degrees: float) -> str:
    """Describe the heading change between two consecutive legs."""
    diff = (current_degrees - previous_degrees + 180.0) % 360.0 - 180.0
    if abs(diff) <= 22.5:
        return "Continue"
    if abs(diff) > 157.5:
        return "Turn around"
    return "Turn right" if diff > 0 else "Turn left"


def build_directions(campus_map: CampusMap, result: RouteResult) -> List[RouteStep]:
    """Return one :class:`RouteStep` per connection on ``result.path``.

    Returns an empty list when there is nothing to travel (no route
    found, or start == destination).
    """
    if not result.found or not result.path or len(result.path) < 2:
        return []

    steps: List[RouteStep] = []
    cumulative = 0.0
    previous_degrees: float | None = None

    for index, (from_id, to_id) in enumerate(
        # Consecutive pairs: the second slice is one shorter by design.
        zip(result.path, result.path[1:], strict=False),
        start=1,
    ):
        origin = _safe_location(campus_map, from_id)
        destination = _safe_location(campus_map, to_id)
        dx = float(destination.x) - float(origin.x)
        dy = float(destination.y) - float(origin.y)
        bearing = _compass_word(dx, dy)
        degrees = _bearing_degrees(dx, dy) if (dx or dy) else None

        connection = campus_map.get_connection(from_id, to_id)
        if connection is not None:
            distance = float(connection.current_cost)
        else:
            distance = float(campus_map.edge_cost(from_id, to_id) or 0.0)
        cumulative += distance

        head = f"toward {destination.name}"
        if bearing != "—":
            head = f"{bearing} toward {destination.name}"
        if previous_degrees is None or degrees is None:
            instruction = f"Head {head} ({distance:.1f} m)."
        else:
            turn = _turn_phrase(previous_degrees, degrees)
            if turn == "Continue":
                instruction = f"Continue {head} ({distance:.1f} m)."
            elif turn == "Turn around":
                instruction = (
                    f"At {origin.name}, turn around and head {head} ({distance:.1f} m)."
                )
            else:
                instruction = (
                    f"At {origin.name}, {turn.lower()} and head {head} "
                    f"({distance:.1f} m)."
                )
        if (
            connection is not None
            and connection.current_cost > connection.base_cost + 1e-12
        ):
            instruction = (
                instruction.rstrip(".")
                + f" (congested: {connection.base_cost:.1f} m → "
                f"{connection.current_cost:.1f} m)."
            )
        if degrees is not None:
            previous_degrees = degrees

        steps.append(
            RouteStep(
                index=index,
                from_id=from_id,
                from_name=origin.name,
                to_id=to_id,
                to_name=destination.name,
                distance=distance,
                cumulative_distance=cumulative,
                bearing=bearing,
                instruction=instruction,
            )
        )
    return steps


def format_directions(campus_map: CampusMap, result: RouteResult) -> str:
    """Render :func:`build_directions` as plain downloadable text."""
    if not result.found:
        detail = f" ({result.message})" if result.message else ""
        return f"No route found{detail} — no directions available."
    if not result.path or len(result.path) < 2:
        return "Start and destination are the same location — no travel needed."

    steps = build_directions(campus_map, result)
    start_name = _safe_location(campus_map, result.path[0]).name
    goal_name = _safe_location(campus_map, result.path[-1]).name
    lines = [
        f"Route directions — {result.algorithm}: {start_name} → {goal_name}",
        f"Total approximate distance: {result.total_cost:.1f} m "
        f"over {len(steps)} connection(s).",
        "",
    ]
    lines.extend(f"{step.index}. {step.instruction}" for step in steps)
    lines.extend(
        [
            "",
            f"Arrive at {goal_name}.",
            "Note: distances and directions are derived from the approximate "
            "campus layout (not surveyed); treat them as indicative.",
        ]
    )
    return "\n".join(lines)
