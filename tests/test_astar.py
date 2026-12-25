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
