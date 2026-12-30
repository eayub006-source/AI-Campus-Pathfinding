"""Environment Simulator page: block/unblock edges, congestion, reset."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from analysis.route_analyzer import RouteAnalyzer
from components.ui import (
    approximate_layout_notice,
    connection_choices,
    map_and_panel,
    metric_grid,
    page_header,
    render_map,
    section_header,
)
from core.campus_map import CampusMap
from core.environment import EnvironmentSimulator
from core.models import RouteResult
from services.route_service import HISTORY_NOT_SAVED, RouteService


def _pair_key(a: str, b: str) -> str:
    return "|".join(sorted((a, b)))


def _record_block(a: str, b: str) -> None:
    blocked = [list(pair) for pair in st.session_state.env_blocked]
    pair = sorted((a, b))
    if pair not in blocked:
        blocked.append(pair)
    st.session_state.env_blocked = blocked


def _record_unblock(a: str, b: str) -> None:
    st.session_state.env_blocked = [
        pair for pair in st.session_state.env_blocked if sorted(pair) != sorted((a, b))
    ]


def _record_cost(a: str, b: str, cost: float) -> None:
    costs = dict(st.session_state.env_costs)
    costs[_pair_key(a, b)] = float(cost)
    st.session_state.env_costs = costs


def _record_reset() -> None:
    st.session_state.env_blocked = []
    st.session_state.env_costs = {}


def _after_environment_change(service: RouteService) -> None:
    """Optionally recompute an existing route after an environment change."""
    state = st.session_state
    # Bump the environment generation so other pages (Route Planner) can
    # tell their cached route predates this change and replan themselves
    # when this page's auto-recalculate option is off.
    state.env_generation = state.get("env_generation", 0) + 1
    current: RouteResult | None = state.get("last_result")
    if current is not None and state.get("auto_recalc", True):
        state.previous_result = current
        outcome = service.compute_route_with_outcome(
            state.get("start"), state.get("goal"), state.get("algorithm")
        )
        state.last_result = outcome.result
        state.last_history_status = outcome.history_status
        state.last_env_generation = state.env_generation
    # Re-render the whole app so the sidebar status and map reflect the change
    # immediately (the sidebar is rendered before this handler runs).
    st.rerun()


def render_environment_simulator(
    campus_map: CampusMap,
    simulator: EnvironmentSimulator,
    service: RouteService,
) -> None:
    page_header(
        "Environment Simulator",
        "Block or congest approximate PAF-IAST walkways and watch the "
        "recommended route change.",
    )
    col_map, col_panel = map_and_panel("simulator")
    with col_map, st.container(key="card_simulator_map"):
        render_map(campus_map, title="", key="env_map", height=600, display_width=680)
    with col_panel, st.container(key="card_simulator_controls"):
        _render_controls(campus_map, simulator, service)

    with st.container(key="card_simulator_route"):
        _render_route_impact(campus_map, service)
    st.caption(
        "Lakeside edges incident to Campus Lake are excluded because the lake "
        "is a non-walkable landmark."
    )
    approximate_layout_notice(campus_map, compact=True)


def _render_controls(
    campus_map: CampusMap,
    simulator: EnvironmentSimulator,
    service: RouteService,
) -> None:
    """Connection picker and the block / congest / reset actions."""
    section_header("Change a connection", "The map updates immediately.")
    connections, labels = connection_choices(campus_map)
    selected = st.selectbox(
        "Select a connection",
        labels,
        key="env_conn",
        help="Connections are undirected.",
    )
    conn = next(
        c for c, label in zip(connections, labels, strict=False) if label == selected
    )
    a, b = conn.source, conn.destination
    name_a = campus_map.get_location(a).name
    name_b = campus_map.get_location(b).name

    status_text = (
        "Blocked"
        if conn.status == "blocked"
        else ("Congested" if conn.current_cost > conn.base_cost + 1e-12 else "Open")
    )
    metric_grid(
        [
            ("Base cost", f"{conn.base_cost:.2f}", "Cost with no congestion"),
            ("Current cost", f"{conn.current_cost:.2f}", "Cost used for routing"),
        ],
        per_row=2,
    )
    st.metric("Status", status_text)

    st.checkbox(
        "Automatically recalculate the route after each change",
        value=st.session_state.get("auto_recalc", True),
        key="auto_recalc",
    )

    multiplier = st.number_input(
        "Congestion multiplier",
        min_value=1.0,
        max_value=10.0,
        value=2.0,
        step=0.5,
        key="env_multiplier",
        help="Multiplies the base cost to simulate congestion.",
    )

    col_block, col_unblock = st.columns(2)
    col_congest, col_reset = st.columns(2)
    if col_block.button("Block", width="stretch", disabled=conn.status == "blocked"):
        _record_block(a, b)
        simulator.block_connection(a, b)
        _after_environment_change(service)
    if col_unblock.button(
        "Unblock", width="stretch", disabled=conn.status != "blocked"
    ):
        _record_unblock(a, b)
        simulator.unblock_connection(a, b)
        _after_environment_change(service)

    if col_congest.button(
        "Apply congestion",
        width="stretch",
        disabled=conn.status == "blocked",
    ):
        new_cost = simulator.apply_congestion(a, b, multiplier)
        _record_cost(a, b, new_cost)
        _after_environment_change(service)
    if col_reset.button("Reset environment", width="stretch"):
        _record_reset()
        simulator.reset()
        _after_environment_change(service)

    st.caption(
        f"Selected: **{name_a} ↔ {name_b}** · confidence: "
        f"{getattr(conn, 'confidence', 'approximate')}"
        + (f" · evidence: {conn.evidence}" if getattr(conn, "evidence", "") else "")
    )


def _render_route_impact(campus_map: CampusMap, service: RouteService) -> None:
    last: RouteResult | None = st.session_state.get("last_result")
    previous: RouteResult | None = st.session_state.get("previous_result")

    if last is None:
        st.info(
            "No route calculated yet. Use the **Route Planner** first, then "
            "change the environment to see the route adapt."
        )
        return

    if st.button("Recalculate route now", width="content"):
        st.session_state.previous_result = last
        outcome = service.compute_route_with_outcome(
            st.session_state.get("start"),
            st.session_state.get("goal"),
            st.session_state.get("algorithm"),
        )
        st.session_state.last_result = outcome.result
        st.session_state.last_history_status = outcome.history_status
        st.session_state.last_env_generation = st.session_state.get("env_generation", 0)
        st.rerun()

    if st.session_state.get("last_history_status") == HISTORY_NOT_SAVED:
        st.warning("The latest route could not be saved to route history.")

    section_header("Current route")
    if last.found:
        st.markdown(RouteAnalyzer.format_path(campus_map, last.path))
        st.caption(
            f"{last.algorithm} · cost {last.total_cost:.2f} · "
            f"{last.edge_count} edges · {last.explored_nodes} explored"
        )
    else:
        st.error(last.message)

    if previous is not None and previous.found and last.found:
        section_header("Effect of the last environment change")
        rows = RouteAnalyzer.compare([previous, last])
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
        if previous.path != last.path:
            st.success("The optimal route changed after the environment update.")
        else:
            st.info("The optimal route stayed the same after the environment update.")
