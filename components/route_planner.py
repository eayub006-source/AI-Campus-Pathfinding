"""Plan a Route page: select locations + algorithm, compute and show a route."""

from __future__ import annotations

from html import escape

import streamlit as st

from algorithms import create_pathfinder
from analysis.route_directions import format_directions
from components.ui import (
    approximate_layout_notice,
    map_and_panel,
    metric_grid,
    navigate_button,
    page_header,
    render_map,
    section_header,
)
from core.campus_map import CampusMap
from core.models import RouteResult
from services.route_service import (
    HISTORY_NOT_RECORDED,
    HISTORY_NOT_SAVED,
    HISTORY_SAVED,
    RouteOutcome,
    RouteService,
    result_needs_replan,
)

MAP_HEIGHT = 600
MAP_DISPLAY_WIDTH = 680
ROUTE_VIEW = "Route"
SEARCH_VIEW = "How it was found"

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
) -> RouteOutcome | None:
    """Recompute ``result`` when the request or environment has moved on.

    Live replanning keeps the displayed route honest: changing the start,
    destination, or algorithm in the selectors, or changing the environment
    in the Simulator (even with its auto-recalculate option off), replaces
    the cached route with a fresh one — or a clear no-route result —
    instead of directions that no longer match the selections or that
    travel over a now-blocked connection.
    """
    env_changed = st.session_state.get("env_generation", 0) != st.session_state.get(
        "last_env_generation", 0
    )
    if env_changed or result_needs_replan(campus_map, result, start, goal, algorithm):
        return service.compute_route_with_outcome(start, goal, algorithm)
    return None


def _store_outcome(outcome: RouteOutcome) -> None:
    """Make ``outcome`` the displayed route for the current environment."""
    st.session_state.last_result = outcome.result
    st.session_state.last_history_status = outcome.history_status
    st.session_state.last_env_generation = st.session_state.get("env_generation", 0)


def render_route_planner(campus_map: CampusMap, service: RouteService) -> None:
    page_header(
        "Plan a Route",
        "Choose two places and an algorithm to see the recommended route. "
        "Costs are approximate metres.",
    )

    names = service.location_names()
    location_ids = list(names.keys())

    with st.container(key="card_planner_search"):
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
        with st.container(horizontal=True, vertical_alignment="center"):
            calculate = st.button(
                "Calculate Route", type="primary", icon=":material/route:"
            )
            st.button(
                "Swap start / destination",
                icon=":material/swap_horiz:",
                on_click=_swap_selection,
            )
            clear = st.button("Clear route", icon=":material/close:")
        st.caption(ALGORITHM_INFO.get(algorithm, ""))

    if calculate:
        with st.spinner("Finding the best route…"):
            _store_outcome(service.compute_route_with_outcome(start, goal, algorithm))
    if clear:
        st.session_state.last_result = None
        st.session_state.previous_result = None
        st.session_state.last_history_status = None
        st.session_state.last_env_generation = st.session_state.get("env_generation", 0)

    result: RouteResult | None = st.session_state.get("last_result")
    if result is not None:
        with st.spinner("Updating the route…"):
            replanned = _replan_if_stale(
                campus_map, service, result, start, goal, algorithm
            )
        if replanned is not None:
            st.session_state.previous_result = result
            _store_outcome(replanned)
            result = replanned.result
            st.info(
                "Route recalculated automatically because the selections or "
                "campus environment changed."
            )

    col_map, col_panel = map_and_panel("planner")
    with col_map, st.container(key="card_planner_map"):
        view = ROUTE_VIEW
        if result is not None:
            view = st.segmented_control(
                "Map view",
                [ROUTE_VIEW, SEARCH_VIEW],
                default=ROUTE_VIEW,
                key="planner_view",
                label_visibility="collapsed",
            )
        if result is not None and view == SEARCH_VIEW:
            _render_search_replay(campus_map, result)
        else:
            _render_planner_map(campus_map, result, start, goal)
    with col_panel, st.container(key="card_planner_details"):
        if result is None:
            section_header("Route details")
            st.info("Choose a start and destination, then select **Calculate Route**.")
        else:
            _render_details(
                campus_map, result, st.session_state.get("last_history_status")
            )

    st.caption(
        "Campus Lake is a non-walkable landmark, so it is not offered as a "
        "start or destination and routes never pass through it."
    )
    approximate_layout_notice(campus_map, compact=True)


def _render_planner_map(
    campus_map: CampusMap, result: RouteResult | None, start: str, goal: str
) -> None:
    """Draw the map: the route when there is one, else just the endpoints."""
    if result is None:
        render_map(
            campus_map,
            start=start,
            goal=goal,
            title="",
            key="planner_map_empty",
            height=MAP_HEIGHT,
            display_width=MAP_DISPLAY_WIDTH,
        )
    elif not result.found:
        render_map(
            campus_map,
            start=result.start,
            goal=result.goal,
            title="",
            key="planner_map_no_route",
            height=MAP_HEIGHT,
            display_width=MAP_DISPLAY_WIDTH,
        )
    else:
        render_map(
            campus_map,
            path=result.path,
            start=result.start,
            goal=result.goal,
            title="",
            key="planner_map",
            height=MAP_HEIGHT,
            display_width=MAP_DISPLAY_WIDTH,
        )


def _render_search_replay(campus_map: CampusMap, result: RouteResult) -> None:
    """Replay, on the campus map, how the algorithm found ``result``.

    The search is deterministic, so running it again on the same map gives
    the same steps. The replay is display only and is never saved.
    """
    finder = create_pathfinder(result.algorithm, campus_map)
    finder.find_path(result.start, result.goal)
    order = finder.explored_order
    total = len(order)
    if total == 0:
        st.info("Start and destination are the same, so there is nothing to search.")
        _render_planner_map(campus_map, result, result.start, result.goal)
        return

    step = total
    if total > 1:
        # Keyed by search, and clamped because blocking a walkway can shorten it.
        step = st.slider(
            "Search step",
            1,
            total,
            total,
            key=f"replay_{result.algorithm}_{result.start}_{result.goal}_{total}",
        )
    current = order[step - 1]
    finished = step == total

    name = campus_map.get_location(current).name
    if result.algorithm == "BFS":
        reason = (
            "It is the place that has waited longest, so BFS spreads level by level."
        )
    elif result.algorithm == "Dijkstra":
        reason = (
            "It has the lowest cost so far among the places still waiting: "
            f"{finder.best_cost[current]:.1f}."
        )
    else:
        so_far = finder.best_cost[current]
        remaining = finder.heuristic(current, result.goal)
        reason = (
            f"It has the lowest total: {so_far:.1f} so far + {remaining:.1f} "
            f"estimated to go = {so_far + remaining:.1f}."
        )
    st.markdown(f"**Step {step} of {total}: checking {name}.** {reason}")

    render_map(
        campus_map,
        path=result.path if finished and result.found else None,
        start=result.start,
        goal=result.goal,
        title="",
        key="planner_map_replay",
        height=MAP_HEIGHT,
        display_width=MAP_DISPLAY_WIDTH,
        explored=order[:step],
        current=current,
    )
    if finished and not result.found:
        st.caption("Every reachable place was checked without finding the destination.")


def _render_no_route(result: RouteResult, history_status: str | None) -> None:
    """Explain an unreachable destination and offer the way out."""
    section_header("No route available")
    st.error(result.message)
    st.markdown(
        "Every path between these two places is blocked. Reopen a connection "
        "in the simulator, or choose another destination."
    )
    navigate_button(
        "Environment Simulator", "Open the simulator", icon=":material/tune:"
    )
    if history_status == HISTORY_NOT_SAVED:
        st.warning("This result could not be saved to route history.")


def _itinerary_html(campus_map: CampusMap, path: list[str]) -> str:
    """Ordered stops as a vertical itinerary with the cost of each leg."""
    items = []
    last = len(path) - 1
    for index, node in enumerate(path):
        if index == 0:
            marker = "<span class='dot end start'>A</span>"
        elif index == last:
            marker = "<span class='dot end'>B</span>"
        else:
            marker = "<span class='dot'></span>"
        leg = ""
        if index < last:
            cost = campus_map.edge_cost(node, path[index + 1])
            if cost is not None:
                leg = f"<small>Next leg costs {cost:.0f}</small>"
        name = escape(campus_map.get_location(node).name)
        items.append(f"<li>{marker}{name}{leg}</li>")
    return f"<ol class='stops'>{''.join(items)}</ol>"


def _render_details(
    campus_map: CampusMap,
    result: RouteResult,
    history_status: str | None = None,
) -> None:
    if not result.found:
        _render_no_route(result, history_status)
        return

    history_metric = {
        HISTORY_SAVED: ("History", "Saved", "Recorded in Recent Routes"),
        HISTORY_NOT_SAVED: (
            "History",
            "Not saved",
            "History write failed — route still valid",
        ),
        HISTORY_NOT_RECORDED: (
            "History",
            "Not recorded",
            "No history write attempted",
        ),
    }.get(history_status, ("History", "Unknown", "Save status not reported"))

    section_header("Route details", result.message)
    if result.start == result.goal:
        st.info(
            "Start and destination are the same location — a zero-edge route "
            "was returned with zero cost."
        )
    if history_status == HISTORY_NOT_SAVED:
        st.warning(
            "Route calculated, but it could not be saved to route history. "
            "The route shown is still valid."
        )

    metric_grid(
        [
            (
                "Total cost",
                f"{result.total_cost:.2f}",
                "Sum of edge costs (m, approximate)",
            ),
            ("Edges", result.edge_count, "Number of connections in the route"),
            (
                "Explored nodes",
                result.explored_nodes,
                "Nodes expanded during the search",
            ),
            ("Time (ms)", f"{result.execution_time_ms:.3f}", "Measured search time"),
            ("Algorithm", result.algorithm, "Search method used"),
            history_metric,
        ],
        per_row=2,
    )

    st.markdown(_itinerary_html(campus_map, result.path), unsafe_allow_html=True)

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
