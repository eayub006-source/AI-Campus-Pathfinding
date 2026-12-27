"""Tests for live-replanning staleness detection.

The Route Planner caches the last computed route in session state; these
helpers decide when that cached route no longer matches the user's current
selections or the campus environment and must be recomputed.
"""

from algorithms.dijkstra import DijkstraPathfinder
from core.environment import EnvironmentSimulator
from core.models import RouteResult
from services.route_service import (
    RouteService,
    path_is_valid,
    result_needs_replan,
)


def _dijkstra(graph, start="S", goal="G"):
    return DijkstraPathfinder(graph).find_path(start, goal)


def test_current_result_needs_no_replan(sample_graph):
    result = _dijkstra(sample_graph)
    assert not result_needs_replan(sample_graph, result, "S", "G", "Dijkstra")


def test_none_result_needs_no_replan(sample_graph):
    assert not result_needs_replan(sample_graph, None, "S", "G", "Dijkstra")


def test_changed_selection_needs_replan(sample_graph):
    result = _dijkstra(sample_graph)
    assert result_needs_replan(sample_graph, result, "A", "G", "Dijkstra")
    assert result_needs_replan(sample_graph, result, "S", "B", "Dijkstra")
    assert result_needs_replan(sample_graph, result, "S", "G", "A*")


def test_blocked_leg_needs_replan(sample_graph):
    result = _dijkstra(sample_graph)
    assert result.path == ["S", "A", "B", "G"]
    EnvironmentSimulator(sample_graph).block_connection("A", "B")
    assert result_needs_replan(sample_graph, result, "S", "G", "Dijkstra")


def test_unknown_node_in_path_needs_replan(sample_graph):
    result = RouteResult(
        algorithm="Dijkstra",
        start="S",
        goal="G",
        found=True,
        path=["S", "ghost", "G"],
        total_cost=1.0,
    )
    assert result_needs_replan(sample_graph, result, "S", "G", "Dijkstra")


def test_unreachable_result_replans_only_on_input_change(disconnected_graph):
    result = _dijkstra(disconnected_graph)
    assert not result.found
    assert not result_needs_replan(
        disconnected_graph, result, "S", "G", "Dijkstra"
    )
    assert result_needs_replan(disconnected_graph, result, "S", "B", "Dijkstra")


def test_path_is_valid_cases(sample_graph, real_map):
    assert path_is_valid(sample_graph, ["S", "A", "B", "G"])
    assert path_is_valid(sample_graph, ["S"])  # zero-edge route
    assert not path_is_valid(sample_graph, [])
    assert not path_is_valid(sample_graph, ["S", "ghost"])
    # Non-walkable landmark can never be part of a travelled path.
    assert not path_is_valid(real_map, ["main_gate", "campus_lake"])
    EnvironmentSimulator(sample_graph).block_connection("B", "G")
    assert not path_is_valid(sample_graph, ["S", "A", "B", "G"])


def test_replan_after_block_reroutes_then_reports_no_route(sample_graph):
    """End-to-end: cache -> block a leg -> replan reroutes -> disconnect -> no route."""
    simulator = EnvironmentSimulator(sample_graph)
    service = RouteService(sample_graph, simulator=simulator)

    result = service.compute_route("S", "G", "Dijkstra")
    assert result.path == ["S", "A", "B", "G"]

    simulator.block_connection("A", "B")
    assert result_needs_replan(sample_graph, result, "S", "G", "Dijkstra")
    rerouted = service.compute_route("S", "G", "Dijkstra")
    assert rerouted.found and rerouted.path == ["S", "G"]

    simulator.block_connection("S", "G")
    assert result_needs_replan(sample_graph, rerouted, "S", "G", "Dijkstra")
    unreachable = service.compute_route("S", "G", "Dijkstra")
    assert not unreachable.found
    assert "No route" in unreachable.message or unreachable.message
