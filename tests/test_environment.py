"""Tests for the EnvironmentSimulator (blocked edges, congestion, reset)."""

from __future__ import annotations

import pytest

from core.campus_map import CampusMapError
from core.environment import EnvironmentSimulator


def test_block_and_unblock(sample_graph):
    sim = EnvironmentSimulator(sample_graph)
    sim.block_connection("S", "A")
    assert sim.blocked_connections()
    assert sample_graph.edge_cost("S", "A") is None
    sim.unblock_connection("S", "A")
    assert not sim.blocked_connections()
    assert sample_graph.edge_cost("S", "A") == 3.0


def test_congestion_increases_cost(sample_graph):
    sim = EnvironmentSimulator(sample_graph)
    new_cost = sim.apply_congestion("S", "A", multiplier=3.0)
    assert new_cost == pytest.approx(9.0)
    assert sample_graph.edge_cost("S", "A") == pytest.approx(9.0)
    assert len(sim.congested_connections()) == 1


def test_reset_restores_base_costs_and_status(sample_graph):
    sim = EnvironmentSimulator(sample_graph)
    sim.block_connection("S", "A")
    sim.apply_congestion("B", "G", multiplier=4.0)
    assert sim.is_modified()
    sim.reset()
    assert not sim.is_modified()
    assert sample_graph.edge_cost("S", "A") == 3.0
    assert sample_graph.edge_cost("B", "G") == 4.0
    assert sample_graph.open_connection_count == sample_graph.connection_count


def test_summary_counts(sample_graph):
    sim = EnvironmentSimulator(sample_graph)
    sim.block_connection("S", "A")
    summary = sim.summary()
    assert summary["blocked_connections"] == 1
    assert summary["open_connections"] == summary["total_connections"] - 1


def test_block_unknown_connection_raises(sample_graph):
    sim = EnvironmentSimulator(sample_graph)
    with pytest.raises(CampusMapError):
        sim.block_connection("S", "B")


def test_negative_multiplier_raises(sample_graph):
    sim = EnvironmentSimulator(sample_graph)
    with pytest.raises(CampusMapError):
        sim.apply_congestion("S", "A", multiplier=-1.0)
