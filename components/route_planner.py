"""Route Planner page: select locations + algorithm, compute and show a route."""

from __future__ import annotations

import streamlit as st

from analysis.route_analyzer import RouteAnalyzer
from analysis.route_directions import format_directions
from components.ui import approximate_layout_notice, metric_grid, page_header, render_map
from core.campus_map import CampusMap
from core.models import RouteResult
from services.route_service import RouteService, result_needs_replan

ALGORITHM_INFO = {
    "BFS": "Breadth-First Search — fewest edges (unweighted baseline).",
    "Dijkstra": "Dijkstra's algorithm — minimum total cost (non-negative weights).",
    "A*": "A* search — minimum total cost guided by a Euclidean heuristic.",
}


def _swap_selection() -> None:
    """Swap start/destination from a button callback.

    The selectboxes are backed by the ``start``/``goal`` session-state keys, so
    they may only be updated from a callback (which runs before the widgets are
    instantiated).
    """
    st.session_state.start, st.session_state.goal = (
        st.session_state.goal,
        st.session_state.start,
    )


def _replan_if_stale(
    campus_map: CampusMap,
    service: RouteService,
    result: RouteResult,
    start: str,
    goal: str,
    algorithm: str,
) -> RouteResult | None:
    """Recompute ``result`` when the request or environment has moved on.

    Live replanning keeps the displayed route honest: changing the start,
    destination, or algorithm in the selectors, or changing the environment
    in the Simulator (even with its auto-recalculate option off), replaces
    the cached route with a fresh one — or a clear no-route result —
    instead of directions that no longer match the selections or that
    travel over a now-blocked connection.
    """
    env_changed = st.session_state.get(
        "env_generation", 0
    ) != st.session_state.get("last_env_generation", 0)
    if env_changed or result_needs_replan(
        campus_map, result, start, goal, algorithm
    ):
        return service.compute_route(start, goal, algorithm)
    return None


def render_route_planner(campus_map: CampusMap, service: RouteService) -> None:
    page_header(
        "Route Planner",
        "Select a start and destination at PAF-IAST Haripur, choose a search "
        "algorithm, and calculate a route. Costs are approximate metres.",
    )
    approximate_layout_notice(campus_map)

    names = service.location_names()
    location_ids = list(names.keys())

    col_start, col_goal, col_algo = st.columns([2, 2, 1.2])
    start = col_start.selectbox(
        "Start location", location_ids, format_func=names.get, key="start"
    )
    goal = col_goal.selectbox(
        "Destination", location_ids, format_func=names.get, key="goal"
    )
    algorithm = col_algo.selectbox(
        "Algorithm", service.algorithms(), key="algorithm"
    )
    st.caption(ALGORITHM_INFO.get(algorithm, ""))
    st.caption(
        "Campus Lake is a non-walkable landmark, so it is not offered as a "
        "start or destination and routes never pass through it."
    )

    col_calc, col_swap, col_clear = st.columns([1.2, 1, 1])
    if col_calc.button("Calculate Route", type="primary", width="stretch"):
        st.session_state.last_result = service.compute_route(start, goal, algorithm)
        st.session_state.last_env_generation = st.session_state.get(
            "env_generation", 0
        )
    col_swap.button(
        "Swap start / destination",
        width="stretch",
        on_click=_swap_selection,
    )
    if col_clear.button("Clear route", width="stretch"):
        st.session_state.last_result = None
        st.session_state.previous_result = None
        st.session_state.last_env_generation = st.session_state.get(
            "env_generation", 0
        )

    st.divider()

    result: RouteResult | None = st.session_state.get("last_result")
    if result is not None:
        replanned = _replan_if_stale(campus_map, service, result, start, goal, algorithm)
        if replanned is not None:
            st.session_state.previous_result = result
            st.session_state.last_result = replanned
            st.session_state.last_env_generation = st.session_state.get(
                "env_generation", 0
            )
            result = replanned
            st.info(
                "Route recalculated automatically because the selections or "
                "campus environment changed."
            )
    if result is None:
        st.info("Choose a start and destination, then select **Calculate Route**.")
        render_map(
            campus_map,
            start=start,
            goal=goal,
            title="Campus map — select locations",
            key="planner_map_empty",
        )
        return

    _render_result(campus_map, result)


def _render_result(campus_map: CampusMap, result: RouteResult) -> None:
    if not result.found:
        st.error(result.message)
        render_map(
            campus_map,
            start=result.start,
            goal=result.goal,
            title="Campus map — no route found",
            key="planner_map_no_route",
        )
        return

    if result.start == result.goal:
        st.info(
            "Start and destination are the same location — a zero-edge route "
            "was returned with zero cost."
        )

    metric_grid(
        [
            ("Algorithm", result.algorithm, "Search method used"),
            ("Total cost", f"{result.total_cost:.2f}", "Sum of edge costs (m, approximate)"),
            ("Edges", result.edge_count, "Number of connections in the route"),
            (
                "Explored nodes",
                result.explored_nodes,
                "Nodes expanded during the search",
            ),
            ("Time (ms)", f"{result.execution_time_ms:.3f}", "Measured search time"),
            ("Recorded", "Yes", "Saved to Route History"),
        ],
        per_row=3,
    )

    st.markdown("**Recommended route**")
    st.markdown(RouteAnalyzer.format_path(campus_map, result.path))

    with st.expander("Ordered locations", expanded=True):
        for index, node in enumerate(result.path, start=1):
            st.markdown(f"{index}. {campus_map.get_location(node).name}")

    directions_text = format_directions(campus_map, result)
    with st.expander("Step-by-step directions", expanded=False):
        st.text(directions_text)
        st.caption(
            "Derived from the approximate campus layout — indicative "
            "guidance, not surveyed turn-by-turn navigation."
        )
        st.download_button(
            "Download directions (.txt)",
            data=directions_text,
            file_name="route_directions.txt",
            mime="text/plain",
            width="stretch",
        )

    if result.message:
        st.caption(result.message)

    render_map(
        campus_map,
        path=result.path,
        start=result.start,
        goal=result.goal,
        title=f"Route — {result.algorithm}",
        key="planner_map",
    )
