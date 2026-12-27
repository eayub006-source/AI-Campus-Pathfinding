"""Tests for A* search and its consistency with Dijkstra."""

from __future__ import annotations

import pytest

from algorithms.astar import AStarPathfinder
from algorithms.dijkstra import DijkstraPathfinder
from core.campus_map import CampusMapError


def test_astar_matches_dijkstra_cost(sample_graph):
    astar = AStarPathfinder(sample_graph).find_path("S", "G")
    dijkstra = DijkstraPathfinder(sample_graph).find_path("S", "G")
    assert astar.found and dijkstra.found
    assert astar.total_cost == pytest.approx(dijkstra.total_cost)
    assert astar.path == ["S", "A", "B", "G"]


def test_astar_start_equals_goal(sample_graph):
    result = AStarPathfinder(sample_graph).find_path("A", "A")
    assert result.found
    assert result.path == ["A"]
    assert result.total_cost == 0.0


def test_astar_unreachable(disconnected_graph):
    result = AStarPathfinder(disconnected_graph).find_path("S", "G")
    assert not result.found
    assert result.total_cost == 0.0


def test_astar_heuristic_is_admissible_by_default(sample_graph):
    finder = AStarPathfinder(sample_graph)
    assert finder.heuristic_is_admissible
    # h(n) never exceeds the true remaining cost on this map.
    assert finder.heuristic("S", "G") <= 100.0
    assert finder.heuristic("B", "G") <= 4.0


def test_astar_scales_with_scale_factor(sample_graph):
    finder = AStarPathfinder(sample_graph, heuristic_scale=2.0)
    assert not finder.heuristic_is_admissible
    assert finder.heuristic("S", "G") == pytest.approx(20.0)


def test_astar_unknown_endpoint_raises(sample_graph):
    with pytest.raises(CampusMapError):
        AStarPathfinder(sample_graph).find_path("S", "nope")


@pytest.mark.parametrize(
    "start, goal",
    [
        ("main_gate", "technology_park_fitp"),
        ("main_gate", "girls_hostel"),
        ("library", "cafeteria"),
        ("parking_area", "library"),
    ],
)
def test_astar_equals_dijkstra_on_real_map(real_map, start, goal):
    astar = AStarPathfinder(real_map).find_path(start, goal)
    dijkstra = DijkstraPathfinder(real_map).find_path(start, goal)
    assert astar.found and dijkstra.found
    assert astar.total_cost == pytest.approx(dijkstra.total_cost)
    assert astar.edge_count == dijkstra.edge_count


def test_astar_explores_no_more_nodes_than_dijkstra(real_map):
    for start, goal in [
        ("main_gate", "technology_park_fitp"),
        ("main_gate", "girls_hostel"),
    ]:
        astar = AStarPathfinder(real_map).find_path(start, goal)
        dijkstra = DijkstraPathfinder(real_map).find_path(start, goal)
        assert astar.explored_nodes <= dijkstra.explored_nodes


def _diagonal_graph():
    """S(0,0) -> G(3,4): Euclidean 5 vs Manhattan 7 (Manhattan overestimates)."""
    from core.campus_map import CampusMap
    from core.models import Connection, Location

    locations = [
        Location("S", "Start", x=0.0, y=0.0),
        Location("A", "Mid", x=3.0, y=0.0),
        Location("G", "Goal", x=3.0, y=4.0),
    ]
    connections = [
        Connection("S", "A", 3.0),
        Connection("A", "G", 4.0),
        Connection("S", "G", 5.0),
    ]
    return CampusMap(locations=locations, connections=connections)


def test_zero_heuristic_reproduces_dijkstra(sample_graph, real_map):
    for graph, start, goal in [
        (sample_graph, "S", "G"),
        (real_map, "main_gate", "technology_park_fitp"),
    ]:
        zero = AStarPathfinder(graph, heuristic_kind="zero")
        assert zero.heuristic(start, goal) == 0.0
        assert zero.heuristic_is_admissible
        astar = zero.find_path(start, goal)
        dijkstra = DijkstraPathfinder(graph).find_path(start, goal)
        assert astar.found
        assert astar.total_cost == pytest.approx(dijkstra.total_cost)
        assert astar.explored_nodes == dijkstra.explored_nodes
        assert "not guaranteed" not in astar.message


def test_manhattan_heuristic_values_and_admissibility():
    graph = _diagonal_graph()
    manhattan = AStarPathfinder(graph, heuristic_kind="manhattan")
    euclidean = AStarPathfinder(graph, heuristic_kind="euclidean")
    assert manhattan.heuristic("S", "G") == pytest.approx(7.0)
    assert euclidean.heuristic("S", "G") == pytest.approx(5.0)
    assert not manhattan.heuristic_is_admissible
    assert euclidean.heuristic_is_admissible


def test_manhattan_result_is_never_better_than_optimum():
    graph = _diagonal_graph()
    result = AStarPathfinder(graph, heuristic_kind="manhattan").find_path("S", "G")
    optimal = DijkstraPathfinder(graph).find_path("S", "G").total_cost
    assert result.found
    assert result.total_cost + 1e-9 >= optimal
    assert "not guaranteed" in result.message


def test_scaled_euclidean_is_not_admissible():
    finder = AStarPathfinder(_diagonal_graph(), heuristic_scale=1.5)
    assert not finder.heuristic_is_admissible
    assert finder.heuristic("S", "G") == pytest.approx(7.5)


def test_unknown_heuristic_kind_raises(sample_graph):
    with pytest.raises(ValueError, match="Unknown heuristic"):
        AStarPathfinder(sample_graph, heuristic_kind="chebyshev")
