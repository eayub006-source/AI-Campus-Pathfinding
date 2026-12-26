
"""Tests for the BFS, Dijkstra and A* comparison engine."""

import pandas as pd
import pytest

from analysis.comparison import ComparisonEngine
from algorithms import available_algorithms
from algorithms.astar import AStarPathfinder
from algorithms.bfs import BFSPathfinder
from algorithms.dijkstra import DijkstraPathfinder
from core.environment import EnvironmentSimulator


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


# ---------------------------------------------------------------------------
# Additional coverage: non-walkable endpoints, real campus, path-level
# blocked checks, and repeated-execution behaviour.
# ---------------------------------------------------------------------------
def _uses_connection(path, a, b):
    """True if ``a``-``b`` appears as consecutive nodes in ``path`` (either way)."""
    return any({x, y} == {a, b} for x, y in zip(path, path[1:]))


def test_campus_lake_start_raises(real_map):
    # Campus Lake is a non-walkable landmark: never a route endpoint.
    with pytest.raises(ValueError, match="not walkable"):
        ComparisonEngine(real_map).run("campus_lake", "library")


def test_campus_lake_goal_raises(real_map):
    with pytest.raises(ValueError, match="not walkable"):
        ComparisonEngine(real_map).run("library", "campus_lake")


def test_real_map_normal_comparison(real_map):
    results = ComparisonEngine(real_map).run(
        "main_gate", "technology_park_fitp"
    )
    assert results["Found"].all()
    for algorithm in ("BFS", "Dijkstra", "A*"):
        row = get_row(results, algorithm)
        assert row["Path cost"] == pytest.approx(1189.3)
        assert row["Path length"] == 6


def test_real_map_bfs_diverges_from_weighted_optimum(real_map):
    results = ComparisonEngine(real_map).run(
        "business_incubation_center", "boys_hostel"
    )
    bfs = get_row(results, "BFS")
    assert bfs["Path length"] == 6
    assert bfs["Path cost"] == pytest.approx(1532.8)
    for algorithm in ("Dijkstra", "A*"):
        row = get_row(results, algorithm)
        assert row["Path length"] == 7
        assert row["Path cost"] == pytest.approx(1516.3)


def test_real_map_blocked_connection_reroutes(real_map):
    real_map.block_connection("library", "sino_pak_ai_center")
    results = ComparisonEngine(real_map).run(
        "main_gate", "technology_park_fitp"
    )
    for algorithm in ("Dijkstra", "A*"):
        row = get_row(results, algorithm)
        assert row["Path cost"] == pytest.approx(1375.6)
        assert row["Path length"] == 8
    assert get_row(results, "BFS")["Path cost"] == pytest.approx(1705.3)


def test_blocked_connection_absent_from_sample_paths(sample_graph):
    # Path-level check (the engine table carries no path): no finder's
    # actual route may traverse the blocked S-A connection.
    sample_graph.block_connection("S", "A")
    for finder_cls in (BFSPathfinder, DijkstraPathfinder, AStarPathfinder):
        result = finder_cls(sample_graph).find_path("S", "G")
        assert result.found
        assert result.path == ["S", "G"]
        assert not _uses_connection(result.path, "S", "A")


def test_blocked_connection_absent_from_real_map_paths(real_map):
    real_map.block_connection("library", "sino_pak_ai_center")
    for finder_cls in (BFSPathfinder, DijkstraPathfinder, AStarPathfinder):
        result = finder_cls(real_map).find_path(
            "main_gate", "technology_park_fitp"
        )
        assert result.found
        assert not _uses_connection(
            result.path, "library", "sino_pak_ai_center"
        )


def test_real_map_congestion_updates_costs(real_map):
    EnvironmentSimulator(real_map).apply_congestion(
        "admin_block", "smart_classroom_complex", multiplier=3.0
    )
    results = ComparisonEngine(real_map).run(
        "main_gate", "technology_park_fitp"
    )
    for algorithm in ("Dijkstra", "A*"):
        assert get_row(results, algorithm)["Path cost"] == pytest.approx(1372.4)
    assert get_row(results, "BFS")["Path cost"] == pytest.approx(1377.3)


def test_bfs_path_unchanged_when_its_edge_is_congested(sample_graph):
    # BFS's chosen path is the direct edge; congesting it raises the
    # reported cost but cannot change the (edge-minimal) path itself.
    path_before = BFSPathfinder(sample_graph).find_path("S", "G").path
    EnvironmentSimulator(sample_graph).apply_congestion(
        "S", "G", multiplier=3.0
    )  # 100 -> 300
    path_after = BFSPathfinder(sample_graph).find_path("S", "G").path

    assert path_before == ["S", "G"]
    assert path_after == path_before
    row = get_row(ComparisonEngine(sample_graph).run("S", "G"), "BFS")
    assert row["Path length"] == 1
    assert row["Path cost"] == pytest.approx(300.0)


def test_identical_endpoints_on_real_map(real_map):
    results = ComparisonEngine(real_map).run("library", "library")
    assert results["Found"].all()
    assert (results["Path cost"] == 0.0).all()
    assert (results["Path length"] == 0).all()


def test_unreachable_when_all_routes_blocked(sample_graph):
    sample_graph.block_connection("S", "A")
    sample_graph.block_connection("S", "G")
    results = ComparisonEngine(sample_graph).run("S", "G")
    assert not results["Found"].any()
    assert results["Path cost"].isna().all()
    assert results["Path length"].isna().all()


def test_repeats_do_not_change_route_results(sample_graph):
    engine = ComparisonEngine(sample_graph)
    single = engine.run("S", "G", repeats=1)
    repeated = engine.run("S", "G", repeats=5)

    route_columns = [
        "Algorithm", "Found", "Path cost", "Path length", "Explored nodes"
    ]
    pd.testing.assert_frame_equal(
        single[route_columns].reset_index(drop=True),
        repeated[route_columns].reset_index(drop=True),
    )
    # Average execution time: present and sane for every algorithm.
    # (Exact values are never asserted -- they are inherently noisy.)
    for frame in (single, repeated):
        assert frame["Avg time (ms)"].notna().all()
        assert (frame["Avg time (ms)"] >= 0).all()
