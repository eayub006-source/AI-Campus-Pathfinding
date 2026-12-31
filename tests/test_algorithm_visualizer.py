"""Tests for the step-by-step Algorithm Visualizer.

Coverage, in three layers:

1. Finder instrumentation (``explored_order`` / ``best_cost``) on the
   controlled graphs from ``conftest.py`` and the real PAF-IAST map.
2. ``draw_graph`` Matplotlib rendering: walkable-only edges (Campus Lake
   excluded), blocked/congested styling, node colour states, node
   numbering, and the final-path overlay. Assertions are structural
   (artist properties), never pixel/image comparisons.
3. ``render_visualizer`` end-to-end via Streamlit AppTest on the real app:
   per-algorithm rendering, the Step slider, per-step explanations,
   identical-endpoint and unreachable handling, and stale-slider safety
   when the environment changes.

Visualizer runs are educational and ephemeral by design (nothing is
written to Recent Routes); these tests pin that the visualization itself
works, not any history side-effects.
"""

from __future__ import annotations

import re

import matplotlib

matplotlib.use("Agg")  # headless rendering; must precede pyplot import
import matplotlib.colors as mpl_colors
import matplotlib.pyplot as plt
import pytest
from streamlit.testing.v1 import AppTest

import config
from algorithms.astar import AStarPathfinder
from algorithms.bfs import BFSPathfinder
from algorithms.dijkstra import DijkstraPathfinder
from components.algorithm_visualizer import draw_graph
from core.environment import EnvironmentSimulator

APP = str(config.PROJECT_ROOT / "app.py")
ALL_FINDERS = [BFSPathfinder, DijkstraPathfinder, AStarPathfinder]
MAIN_GATE = "main_gate"
FITP = "technology_park_fitp"


@pytest.fixture(autouse=True)
def _close_figures():
    yield
    plt.close("all")


def _uses_connection(path, a, b) -> bool:
    """True if ``a``-``b`` appears as consecutive nodes in ``path`` (either way)."""
    return any({x, y} == {a, b} for x, y in zip(path, path[1:], strict=False))


# ---------------------------------------------------------------------------
# 1. Finder instrumentation: explored_order / best_cost
# ---------------------------------------------------------------------------
def test_attributes_are_safe_before_first_search(sample_graph):
    """Instrumentation exists (empty) on a fresh finder -- no AttributeError."""
    for finder_cls in ALL_FINDERS:
        finder = finder_cls(sample_graph)
        assert finder.explored_order == []
        assert finder.best_cost == {}


def test_bfs_records_explored_order(sample_graph):
    finder = BFSPathfinder(sample_graph)
    result = finder.find_path("S", "G")

    assert result.found
    assert result.path == ["S", "G"]
    # BFS pops S, A, then G (B is enqueued but never expanded).
    assert finder.explored_order == ["S", "A", "G"]
    assert len(finder.explored_order) == result.explored_nodes
    assert finder.best_cost == {}  # BFS is unweighted: no g(n) tracking


def test_dijkstra_records_order_and_best_cost(sample_graph):
    finder = DijkstraPathfinder(sample_graph)
    result = finder.find_path("S", "G")

    assert result.found
    assert result.path == ["S", "A", "B", "G"]
    assert finder.explored_order == ["S", "A", "B", "G"]
    assert len(finder.explored_order) == result.explored_nodes
    assert finder.best_cost == {"S": 0.0, "A": 3.0, "B": 6.0, "G": 10.0}
    assert finder.best_cost["G"] == pytest.approx(result.total_cost)


def test_astar_records_order_and_best_cost(sample_graph):
    finder = AStarPathfinder(sample_graph)
    result = finder.find_path("S", "G")

    assert result.found
    assert result.path == ["S", "A", "B", "G"]
    assert finder.explored_order == ["S", "A", "B", "G"]
    assert len(finder.explored_order) == result.explored_nodes
    assert finder.best_cost == {"S": 0.0, "A": 3.0, "B": 6.0, "G": 10.0}
    assert finder.best_cost["G"] == pytest.approx(result.total_cost)


def test_explored_order_resets_between_calls(sample_graph):
    finder = DijkstraPathfinder(sample_graph)
    finder.find_path("S", "G")
    assert finder.explored_order == ["S", "A", "B", "G"]

    finder.find_path("S", "G")  # second search: no accumulation
    assert finder.explored_order == ["S", "A", "B", "G"]

    result = finder.find_path("G", "G")  # identical endpoints: clean slate
    assert result.found
    assert finder.explored_order == []
    assert finder.best_cost == {}


@pytest.mark.parametrize("finder_cls", ALL_FINDERS)
def test_identical_endpoints_have_empty_instrumentation(sample_graph, finder_cls):
    finder = finder_cls(sample_graph)
    result = finder.find_path("S", "S")

    assert result.found
    assert result.path == ["S"]
    assert finder.explored_order == []
    assert finder.best_cost == {}


@pytest.mark.parametrize("finder_cls", ALL_FINDERS)
def test_unreachable_records_partial_order(disconnected_graph, finder_cls):
    finder = finder_cls(disconnected_graph)
    result = finder.find_path("S", "G")

    assert not result.found
    assert finder.explored_order[0] == "S"
    assert "G" not in finder.explored_order
    assert len(finder.explored_order) == result.explored_nodes == 2


@pytest.mark.parametrize("finder_cls", ALL_FINDERS)
def test_blocked_edge_absent_from_path_and_order(sample_graph, finder_cls):
    sample_graph.block_connection("S", "A")
    finder = finder_cls(sample_graph)
    result = finder.find_path("S", "G")

    assert result.found
    assert result.path == ["S", "G"]
    assert not _uses_connection(result.path, "S", "A")
    assert finder.explored_order == ["S", "G"]
    if finder_cls is not BFSPathfinder:
        assert finder.best_cost == {"S": 0.0, "G": 100.0}


@pytest.mark.parametrize("finder_cls", [DijkstraPathfinder, AStarPathfinder])
def test_congestion_reflected_in_best_cost(sample_graph, finder_cls):
    EnvironmentSimulator(sample_graph).apply_congestion("B", "G", multiplier=10.0)
    finder = finder_cls(sample_graph)
    result = finder.find_path("S", "G")

    assert result.found
    assert result.total_cost == pytest.approx(46.0)  # 3 + 3 + 40
    assert finder.best_cost["B"] == pytest.approx(6.0)
    assert finder.best_cost["G"] == pytest.approx(46.0)


@pytest.mark.parametrize("finder_cls", ALL_FINDERS)
def test_real_map_instrumentation_invariants(real_map, finder_cls):
    finder = finder_cls(real_map)
    result = finder.find_path(MAIN_GATE, FITP)

    assert result.found
    assert finder.explored_order[0] == MAIN_GATE
    assert finder.explored_order[-1] == FITP
    assert len(finder.explored_order) == result.explored_nodes
    assert len(set(finder.explored_order)) == len(finder.explored_order)
    assert "campus_lake" not in finder.explored_order
    if finder_cls is not BFSPathfinder:
        assert finder.best_cost[FITP] == pytest.approx(1189.3)
        assert "campus_lake" not in finder.best_cost


def test_real_map_astar_explores_no_more_than_dijkstra(real_map):
    dijkstra = DijkstraPathfinder(real_map).find_path(MAIN_GATE, FITP)
    astar_finder = AStarPathfinder(real_map)
    astar = astar_finder.find_path(MAIN_GATE, FITP)

    assert len(astar_finder.explored_order) <= dijkstra.explored_nodes
    assert astar.total_cost == pytest.approx(dijkstra.total_cost)


# ---------------------------------------------------------------------------
# 2. draw_graph rendering (structural assertions on Matplotlib artists)
# ---------------------------------------------------------------------------
def _line_between(ax, p1, p2):
    wanted = {tuple(p1), tuple(p2)}
    for line in ax.get_lines():
        points = list(zip(line.get_xdata(), line.get_ydata(), strict=True))
        if len(points) == 2 and set(points) == wanted:
            return line
    raise AssertionError(f"no edge line between {p1} and {p2}")


def _hex(color) -> str:
    return mpl_colors.to_hex(color)


def test_draw_graph_edges_numbering_and_axes(sample_graph):
    fig = draw_graph(sample_graph, explored=set(), current=None, path=[])
    ax = fig.axes[0]

    assert len(ax.get_lines()) == 4  # all sample edges
    assert [t.get_text() for t in ax.texts] == ["1", "2", "3", "4"]
    assert ax.get_aspect() in ("equal", 1.0)
    assert not ax.axison


def test_draw_graph_excludes_campus_lake_edges(real_map):
    walkable_ids = set(real_map.walkable_location_ids())
    expected_edges = sum(
        1
        for c in real_map.sorted_connections()
        if c.source in walkable_ids and c.destination in walkable_ids
    )
    fig = draw_graph(real_map, explored=set(), current=None, path=[])
    ax = fig.axes[0]

    assert expected_edges == 39  # 43 dataset edges minus 4 lakeside context edges
    assert len(ax.get_lines()) == expected_edges
    lake = real_map.get_location("campus_lake")
    for line in ax.get_lines():
        points = list(zip(line.get_xdata(), line.get_ydata(), strict=True))
        assert (lake.x, lake.y) not in points
    assert [t.get_text() for t in ax.texts] == [
        str(n) for n in range(1, len(walkable_ids) + 1)
    ]


def test_draw_graph_blocked_and_congested_styles(sample_graph):
    sample_graph.block_connection("S", "A")
    EnvironmentSimulator(sample_graph).apply_congestion("B", "G", multiplier=2.0)
    fig = draw_graph(sample_graph, explored=set(), current=None, path=[])
    ax = fig.axes[0]

    blocked = _line_between(ax, (0.0, 0.0), (3.0, 0.0))  # S-A
    assert blocked.get_linestyle() == "--"
    assert _hex(blocked.get_color()) == _hex("#DC2626")

    congested = _line_between(ax, (6.0, 0.0), (10.0, 0.0))  # B-G
    assert congested.get_linestyle() == ":"
    assert _hex(congested.get_color()) == _hex("#D97706")

    open_edge = _line_between(ax, (3.0, 0.0), (6.0, 0.0))  # A-B
    assert open_edge.get_linestyle() == "-"
    assert _hex(open_edge.get_color()) == _hex("lightgray")


def test_draw_graph_node_colour_states(sample_graph):
    fig = draw_graph(sample_graph, explored={"S", "A"}, current="A", path=[])
    ax = fig.axes[0]

    # One scatter collection per node, in walkable-id order [S, A, B, G].
    colours = [_hex(c.get_facecolor()[0]) for c in ax.collections]
    assert colours == [
        _hex("orange"),  # S: explored
        _hex("deepskyblue"),  # A: current
        _hex("lightgray"),  # B: unexplored
        _hex("lightgray"),  # G: unexplored
    ]


def test_draw_graph_compact_labels_only_number_relevant_nodes(sample_graph):
    numbers = {
        node: str(i)
        for i, node in enumerate(sample_graph.walkable_location_ids(), start=1)
    }
    fig = draw_graph(
        sample_graph, explored={"S", "A"}, current="A", path=[], compact_labels=True
    )
    ax = fig.axes[0]
    # Markers for every node remain; numbers only for explored/current.
    assert len(ax.collections) == 4
    assert [t.get_text() for t in ax.texts] == [numbers["S"], numbers["A"]]

    # Path nodes are numbered too even before they are explored.
    fig = draw_graph(
        sample_graph,
        explored={"S"},
        current="S",
        path=["S", "A", "B", "G"],
        compact_labels=True,
    )
    assert [t.get_text() for t in fig.axes[0].texts] == [
        numbers[n] for n in sample_graph.walkable_location_ids()
    ]


def test_draw_graph_final_path_overlay(sample_graph):
    fig = draw_graph(sample_graph, explored=set(), current=None, path=[])
    assert all(line.get_linewidth() != 3 for line in fig.axes[0].get_lines())

    fig = draw_graph(
        sample_graph, explored=set(), current=None, path=["S", "A", "B", "G"]
    )
    ax = fig.axes[0]
    path_lines = [line for line in ax.get_lines() if line.get_linewidth() == 3]
    assert len(path_lines) == 1
    assert _hex(path_lines[0].get_color()) == _hex("green")
    assert len(list(path_lines[0].get_xdata())) == 4


# ---------------------------------------------------------------------------
# 3. render_visualizer via AppTest (real app, About & Documentation page)
# ---------------------------------------------------------------------------
def _new_app() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    assert not at.exception, "application failed to boot"
    return at


def _open_visualizer(at: AppTest, algo=None, start=None, goal=None, env_blocked=None):
    at.radio[0].set_value("About & Documentation")
    at.run()
    assert not at.exception, "error after navigating to the documentation"
    if env_blocked is not None:
        at.session_state["env_blocked"] = env_blocked
    if algo is not None:
        at.session_state["vis_algo"] = algo
    if start is not None:
        at.session_state["vis_start"] = start
    if goal is not None:
        at.session_state["vis_goal"] = goal
    at.run()
    assert not at.exception, "error rendering the visualizer"
    return at


def _all_text(at: AppTest) -> str:
    parts = []
    for attr in ("markdown", "text"):
        for element in getattr(at, attr):
            parts.append(element.value or "")
    return "\n".join(parts)


def _step_slider(at: AppTest, algo: str, start: str, goal: str):
    key = f"vis_step_{algo}_{start}_{goal}"
    matches = [s for s in at.slider if s.key == key]
    assert len(matches) == 1, f"expected one step slider with key {key!r}"
    return matches[0]


@pytest.mark.parametrize("algo,total", [("BFS", 26), ("Dijkstra", 28), ("A*", 16)])
def test_visualizer_renders_for_each_algorithm(algo, total):
    """Main Gate -> FITP explored counts are pinned by the fixed dataset."""
    at = _open_visualizer(_new_app(), algo=algo, start=MAIN_GATE, goal=FITP)
    slider = _step_slider(at, algo, MAIN_GATE, FITP)
    assert slider.max == total
    assert f"Step 1 of {total}" in _all_text(at)


def test_slider_to_final_step_shows_route(real_map):
    at = _open_visualizer(_new_app(), algo="A*", start=MAIN_GATE, goal=FITP)
    slider = _step_slider(at, "A*", MAIN_GATE, FITP)
    slider.set_value(slider.max)
    at.run()
    assert not at.exception

    assert "Step 16 of 16" in _all_text(at)
    successes = [el.value or "" for el in at.success]
    assert any("Route:" in text for text in successes)
    fitp_number = real_map.walkable_location_ids().index(FITP) + 1
    fitp_label = f"{fitp_number}. {real_map.get_location(FITP).name}"
    assert any(fitp_label in text for text in successes)


def test_dijkstra_step_text_shows_g():
    at = _open_visualizer(_new_app(), algo="Dijkstra", start=MAIN_GATE, goal=FITP)
    # Step 1 expands the start node, whose g(n) is 0.
    assert "g(n) = 0.0" in _all_text(at)


def test_astar_step_text_shows_f():
    at = _open_visualizer(_new_app(), algo="A*", start=MAIN_GATE, goal=FITP)
    assert "f(n) = g(n) + h(n) =" in _all_text(at)


def test_identical_start_goal_shows_info_without_slider():
    at = _open_visualizer(_new_app(), algo="BFS", start="library", goal="library")
    infos = [el.value or "" for el in at.info]
    assert any("nothing to search" in text for text in infos)
    assert not [s for s in at.slider if str(s.key).startswith("vis_step")]


def test_unreachable_visualizer_shows_warning():
    at = _open_visualizer(
        _new_app(),
        algo="Dijkstra",
        start="transport_office",
        goal="library",
        env_blocked=[[MAIN_GATE, "transport_office"]],
    )
    warnings = [el.value or "" for el in at.warning]
    assert any("No route found" in text for text in warnings)
    assert not [s for s in at.slider if str(s.key).startswith("vis_step")]


def test_slider_shrinks_safely_when_environment_changes():
    """Stale step beyond a shrunken total must not crash (clamp regression)."""
    at = _open_visualizer(_new_app(), algo="A*", start=MAIN_GATE, goal=FITP)
    slider = _step_slider(at, "A*", MAIN_GATE, FITP)
    slider.set_value(slider.max)
    at.run()
    assert "Step 16 of 16" in _all_text(at)

    at.session_state["env_blocked"] = [
        ["admin_block", MAIN_GATE],
        ["library", "sino_pak_ai_center"],
        ["admin_block", "smart_classroom_complex"],
    ]
    at.run()
    assert not at.exception, "visualizer crashed after environment change"

    match = re.search(r"Step (\d+) of (\d+)", _all_text(at))
    assert match is not None
    step, total = int(match.group(1)), int(match.group(2))
    assert 1 <= step <= total


def test_visualizer_options_exclude_campus_lake():
    at = _open_visualizer(_new_app(), algo="BFS")
    for key in ("vis_start", "vis_goal"):
        options = [s for s in at.selectbox if s.key == key][0].options
        assert "campus_lake" not in list(options)
        assert len(list(options)) == 28
