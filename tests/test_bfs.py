"""Tests for Breadth-First Search (unweighted, fewest edges)."""

from __future__ import annotations

import pytest

from algorithms.bfs import BFSPathfinder
from core.campus_map import CampusMapError


def test_bfs_fewest_edges_not_lowest_cost(sample_graph):
    """BFS must pick the 1-edge path even though it is more expensive."""
    result = BFSPathfinder(sample_graph).find_path("S", "G")
    assert result.found
    assert result.path == ["S", "G"]
    assert result.edge_count == 1
    assert result.total_cost == pytest.approx(100.0)
    assert result.explored_nodes >= 1


def test_bfs_start_equals_goal(sample_graph):
    result = BFSPathfinder(sample_graph).find_path("S", "S")
    assert result.found
    assert result.path == ["S"]
    assert result.edge_count == 0
    assert result.total_cost == 0.0


def test_bfs_unreachable(disconnected_graph):
    result = BFSPathfinder(disconnected_graph).find_path("S", "G")
    assert not result.found
    assert result.path == []
    assert result.total_cost == 0.0
    assert "unreachable" in result.message.lower()


def test_bfs_avoids_blocked_edge(sample_graph):
    sample_graph.block_connection("S", "G")
    result = BFSPathfinder(sample_graph).find_path("S", "G")
    assert result.found
    assert "S" in result.path and "G" in result.path
    assert result.edge_count == 3  # S-A-B-G
    assert result.total_cost == pytest.approx(10.0)


def test_bfs_unknown_endpoint_raises(sample_graph):
    with pytest.raises(CampusMapError):
        BFSPathfinder(sample_graph).find_path("S", "nope")


def test_bfs_on_real_map(real_map):
    result = BFSPathfinder(real_map).find_path("main_gate", "technology_park_fitp")
    assert result.found
    assert result.path[0] == "main_gate"
    assert result.path[-1] == "technology_park_fitp"
    # Every consecutive pair must be an open connection.
    for a, b in zip(result.path, result.path[1:], strict=False):
        assert real_map.edge_cost(a, b) is not None
