
"""Tests for the BFS, Dijkstra and A* comparison engine."""

import pandas as pd
import pytest

from analysis.comparison import ComparisonEngine
from algorithms import available_algorithms


def get_row(results, algorithm):
    """Get one algorithm's result from the comparison DataFrame."""
    rows = results[
        results["Algorithm"].str.lower() == algorithm.lower()
    ]
    assert len(rows) == 1
    return rows.iloc[0]


def test_comparison_returns_dataframe(sample_graph):
    results = ComparisonEngine(sample_graph).run("S", "G")
    assert isinstance(results, pd.DataFrame)


def test_comparison_returns_all_algorithms(sample_graph):
    results = ComparisonEngine(sample_graph).run("S", "G")
    assert set(results["Algorithm"]) == set(available_algorithms())


def test_comparison_has_three_algorithms(sample_graph):
    results = ComparisonEngine(sample_graph).run("S", "G")
    assert len(results) == 3


def test_comparison_has_expected_columns(sample_graph):
    results = ComparisonEngine(sample_graph).run("S", "G")
    expected = {
        "Algorithm", "Found", "Path cost", "Path length",
        "Explored nodes", "Avg time (ms)"
    }
    assert expected.issubset(set(results.columns))


def test_all_algorithms_find_route(sample_graph):
    results = ComparisonEngine(sample_graph).run("S", "G")
    assert results["Found"].all()


def test_bfs_minimises_edges(sample_graph):
    results = ComparisonEngine(sample_graph).run("S", "G")
    row = get_row(results, "BFS")
    assert row["Path length"] == 1
    assert row["Path cost"] == pytest.approx(100.0)


def test_dijkstra_minimises_cost(sample_graph):
    results = ComparisonEngine(sample_graph).run("S", "G")
    row = get_row(results, "Dijkstra")
    assert row["Path length"] == 3
    assert row["Path cost"] == pytest.approx(10.0)


def test_astar_minimises_cost(sample_graph):
    results = ComparisonEngine(sample_graph).run("S", "G")
    row = get_row(results, "A*")
    assert row["Path length"] == 3
    assert row["Path cost"] == pytest.approx(10.0)


def test_bfs_and_dijkstra_choose_different_lengths(sample_graph):
    results = ComparisonEngine(sample_graph).run("S", "G")
    bfs = get_row(results, "BFS")
    dijkstra = get_row(results, "Dijkstra")
    assert bfs["Path length"] != dijkstra["Path length"]


def test_dijkstra_and_astar_agree_on_cost(sample_graph):
    results = ComparisonEngine(sample_graph).run("S", "G")
    dijkstra = get_row(results, "Dijkstra")
    astar = get_row(results, "A*")
    assert dijkstra["Path cost"] == pytest.approx(astar["Path cost"])


def test_blocked_connection_bfs(sample_graph):
    sample_graph.block_connection("S", "A")
    results = ComparisonEngine(sample_graph).run("S", "G")
    row = get_row(results, "BFS")
    assert row["Path cost"] == pytest.approx(100.0)


def test_blocked_connection_dijkstra(sample_graph):
    sample_graph.block_connection("S", "A")
    results = ComparisonEngine(sample_graph).run("S", "G")
    row = get_row(results, "Dijkstra")
    assert row["Path cost"] == pytest.approx(100.0)


def test_blocked_connection_astar(sample_graph):
    sample_graph.block_connection("S", "A")
    results = ComparisonEngine(sample_graph).run("S", "G")
    row = get_row(results, "A*")
    assert row["Path cost"] == pytest.approx(100.0)


def test_dijkstra_responds_to_congestion(sample_graph):
    sample_graph.set_edge_cost("S", "A", 50.0)
    sample_graph.set_edge_cost("A", "B", 50.0)
    results = ComparisonEngine(sample_graph).run("S", "G")
    row = get_row(results, "Dijkstra")
    assert row["Path cost"] == pytest.approx(100.0)


def test_astar_responds_to_congestion(sample_graph):
    sample_graph.set_edge_cost("S", "A", 50.0)
    sample_graph.set_edge_cost("A", "B", 50.0)
    results = ComparisonEngine(sample_graph).run("S", "G")
    row = get_row(results, "A*")
    assert row["Path cost"] == pytest.approx(100.0)


def test_bfs_keeps_edge_minimising_choice_under_congestion(sample_graph):
    sample_graph.set_edge_cost("S", "G", 300.0)
    results = ComparisonEngine(sample_graph).run("S", "G")
    row = get_row(results, "BFS")
    assert row["Path length"] == 1
    assert row["Path cost"] == pytest.approx(300.0)


def test_weighted_algorithms_avoid_congested_direct_edge(sample_graph):
    sample_graph.set_edge_cost("S", "G", 300.0)
    results = ComparisonEngine(sample_graph).run("S", "G")
    for algorithm in ("Dijkstra", "A*"):
        row = get_row(results, algorithm)
        assert row["Path cost"] == pytest.approx(10.0)


def test_start_equals_goal(sample_graph):
    results = ComparisonEngine(sample_graph).run("G", "G")
    assert results["Found"].all()
    assert (results["Path cost"] == 0.0).all()
    assert (results["Path length"] == 0).all()


def test_unreachable_destination(disconnected_graph):
    results = ComparisonEngine(disconnected_graph).run("S", "G")
    assert not results["Found"].any()
    assert results["Path cost"].isna().all()
    assert results["Path length"].isna().all()


def test_unknown_start_raises(sample_graph):
    with pytest.raises(ValueError, match="Unknown location"):
        ComparisonEngine(sample_graph).run("UNKNOWN", "G")


def test_unknown_goal_raises(sample_graph):
    with pytest.raises(ValueError, match="Unknown location"):
        ComparisonEngine(sample_graph).run("S", "UNKNOWN")


def test_zero_repeats_raises(sample_graph):
    with pytest.raises(ValueError, match="repeats must be at least 1"):
        ComparisonEngine(sample_graph).run("S", "G", repeats=0)


def test_negative_repeats_raises(sample_graph):
    with pytest.raises(ValueError, match="repeats must be at least 1"):
        ComparisonEngine(sample_graph).run("S", "G", repeats=-1)


def test_single_repeat_is_supported(sample_graph):
    results = ComparisonEngine(sample_graph).run("S", "G", repeats=1)
    assert len(results) == 3


def test_comparison_does_not_mutate_graph(sample_graph):
    original_cost = sample_graph.edge_cost("S", "A")
    original_direct_cost = sample_graph.edge_cost("S", "G")

    ComparisonEngine(sample_graph).run("S", "G")

    assert sample_graph.edge_cost("S", "A") == original_cost
    assert sample_graph.edge_cost("S", "G") == original_direct_cost
