"""Tests for structured route-direction generation."""

import pytest

from algorithms.dijkstra import DijkstraPathfinder
from analysis.route_directions import build_directions, format_directions
from core.campus_map import CampusMap
from core.environment import EnvironmentSimulator
from core.models import Connection, Location, RouteResult


def _result(algorithm, graph, start, goal):
    return DijkstraPathfinder(graph).find_path(start, goal)


def test_steps_for_weighted_route_on_sample_graph(sample_graph):
    result = _result("Dijkstra", sample_graph, "S", "G")
    assert result.path == ["S", "A", "B", "G"]

    steps = build_directions(sample_graph, result)
    assert [(s.from_id, s.to_id) for s in steps] == [
        ("S", "A"),
        ("A", "B"),
        ("B", "G"),
    ]
    assert [s.distance for s in steps] == [3.0, 3.0, 4.0]
    assert steps[-1].cumulative_distance == pytest.approx(result.total_cost)
    # The whole sample route runs east (+x): every bearing is east.
    assert [s.bearing for s in steps] == ["east", "east", "east"]
    assert steps[0].instruction.startswith("Head east toward")
    assert steps[1].instruction.startswith("Continue east toward")
    assert steps[0].to_name == "A"
    assert steps[-1].to_name == "Goal"


def test_turn_instruction_from_bearing_change():
    # North leg, then east leg -> right turn at the intermediate node.
    graph = CampusMap(
        locations=[
            Location("S", "Start", x=0.0, y=0.0),
            Location("A", "Corner", x=0.0, y=10.0),
            Location("G", "Goal", x=10.0, y=10.0),
        ],
        connections=[Connection("S", "A", 10.0), Connection("A", "G", 10.0)],
    )
    result = _result("Dijkstra", graph, "S", "G")
    steps = build_directions(graph, result)
    assert [s.bearing for s in steps] == ["north", "east"]
    assert "At Corner, turn right" in steps[1].instruction


def test_congested_leg_is_annotated(sample_graph):
    EnvironmentSimulator(sample_graph).apply_congestion(
        "S", "A", multiplier=3.0
    )  # 3 -> 9
    result = _result("Dijkstra", sample_graph, "S", "G")
    steps = build_directions(sample_graph, result)
    assert "congested" in steps[0].instruction
    assert steps[0].distance == pytest.approx(9.0)


def test_identical_endpoints_have_no_steps(sample_graph):
    result = _result("Dijkstra", sample_graph, "S", "S")
    assert result.found and result.path == ["S"]
    assert build_directions(sample_graph, result) == []
    assert "same location" in format_directions(sample_graph, result)


def test_unreachable_route_has_no_directions(disconnected_graph):
    result = _result("Dijkstra", disconnected_graph, "S", "G")
    assert not result.found
    assert build_directions(disconnected_graph, result) == []
    assert "No route found" in format_directions(disconnected_graph, result)


def test_formatted_text_is_complete_and_honest(sample_graph):
    result = _result("Dijkstra", sample_graph, "S", "G")
    text = format_directions(sample_graph, result)
    assert "Dijkstra: Start → Goal" in text
    assert "Total approximate distance: 10.0 m over 3 connection(s)." in text
    assert "Arrive at Goal." in text
    assert "approximate" in text.lower()


def test_missing_location_degrades_gracefully(sample_graph):
    result = RouteResult(
        algorithm="Dijkstra",
        start="S",
        goal="ghost",
        found=True,
        path=["S", "ghost"],
        total_cost=0.0,
    )
    steps = build_directions(sample_graph, result)  # must not raise
    assert steps[0].to_name == "ghost"


def test_directions_on_real_map_have_no_lake_leg(real_map):
    result = _result("Dijkstra", real_map, "main_gate", "technology_park_fitp")
    steps = build_directions(real_map, result)
    assert steps
    assert all(s.from_id != "campus_lake" and s.to_id != "campus_lake" for s in steps)
    assert steps[-1].cumulative_distance == pytest.approx(result.total_cost)
