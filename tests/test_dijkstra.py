"""Tests for Dijkstra's minimum-cost search."""

from __future__ import annotations

import pytest

from algorithms.dijkstra import DijkstraPathfinder
from core.campus_map import CampusMapError


def test_dijkstra_minimises_cost_not_edges(sample_graph):
    """Dijkstra must pick the 3-edge path because it is cheaper."""
    result = DijkstraPathfinder(sample_graph).find_path("S", "G")
    assert result.found
    assert result.path == ["S", "A", "B", "G"]
    assert result.edge_count == 3
    assert result.total_cost == pytest.approx(10.0)


def test_dijkstra_start_equals_goal(sample_graph):
    result = DijkstraPathfinder(sample_graph).find_path("G", "G")
    assert result.found
    assert result.path == ["G"]
    assert result.total_cost == 0.0
    assert result.edge_count == 0


def test_dijkstra_unreachable(disconnected_graph):
    result = DijkstraPathfinder(disconnected_graph).find_path("S", "G")
    assert not result.found
    assert result.total_cost == 0.0


def test_dijkstra_ignores_blocked_edges(sample_graph):
    sample_graph.block_connection("S", "A")
    result = DijkstraPathfinder(sample_graph).find_path("S", "G")
    assert result.found
    assert result.path == ["S", "G"]
    assert result.total_cost == pytest.approx(100.0)


def test_dijkstra_congestion_changes_route(sample_graph):
    """Raising the cheap path's cost makes the direct edge preferable."""
    sample_graph.set_edge_cost("S", "A", 50.0)
    sample_graph.set_edge_cost("A", "B", 50.0)
    result = DijkstraPathfinder(sample_graph).find_path("S", "G")
    assert result.path == ["S", "G"]
    assert result.total_cost == pytest.approx(100.0)


def test_dijkstra_unknown_endpoint_raises(sample_graph):
    with pytest.raises(CampusMapError):
        DijkstraPathfinder(sample_graph).find_path("nope", "G")


def test_dijkstra_on_real_map(real_map):
    result = DijkstraPathfinder(real_map).find_path("main_gate", "technology_park_fitp")
    assert result.found
    assert result.path[0] == "main_gate" and result.path[-1] == "technology_park_fitp"
    for a, b in zip(result.path, result.path[1:], strict=False):
        assert real_map.edge_cost(a, b) is not None
