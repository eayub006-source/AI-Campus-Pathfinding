"""Overview dashboard page."""

from __future__ import annotations

import streamlit as st

import config
from analysis.route_analyzer import RouteAnalyzer
from components.ui import environment_status, metric_row, page_header, render_map
from core.campus_map import CampusMap
from core.environment import EnvironmentSimulator
from core.models import RouteResult
from services.route_service import RouteService


def render_dashboard(
    campus_map: CampusMap,
    simulator: EnvironmentSimulator,
    service: RouteService,
) -> None:
    page_header(
        "Overview",
        "Find and compare routes across a simulated university campus using "
        "BFS, Dijkstra, and A*.",
    )

    st.markdown(
        "The campus is modelled as a **weighted graph**: locations are nodes, "
        "walkways are edges, and edge costs represent simulated travel cost. "
        "Select a start and destination in the **Route Planner**, or change the "
        "environment in the **Environment Simulator** to see routes adapt."
    )

    modified, status_message = environment_status(simulator)

    metric_row(
        [
            ("Campus locations", campus_map.location_count, "Named nodes on the map"),
            ("Connections", campus_map.connection_count, "Walkable edges"),
            ("Available", campus_map.open_connection_count, "Currently open edges"),
            ("Blocked", campus_map.blocked_connection_count, "Currently blocked edges"),
            ("Environment", "Modified" if modified else "Normal", status_message),
        ]
    )

    st.divider()
    render_map(campus_map, title="Campus overview", key="overview_map")

    last_result: RouteResult | None = st.session_state.get("last_result")
    st.divider()
    st.subheader("Recent route search")
    if last_result is None:
        st.info("No route calculated yet. Open the **Route Planner** to compute one.")
    else:
        _render_result_summary(campus_map, last_result)


def _render_result_summary(campus_map: CampusMap, result: RouteResult) -> None:
    if not result.found:
        st.error(f"**{result.algorithm}** — {result.message}")
        return
    metric_row(
        [
            ("Algorithm", result.algorithm, "Search method used"),
            ("Total cost", f"{result.total_cost:.2f}", "Sum of edge costs"),
            ("Edges", result.edge_count, "Number of connections"),
            ("Explored nodes", result.explored_nodes, "Nodes expanded during search"),
            ("Time (ms)", f"{result.execution_time_ms:.3f}", "Measured search time"),
        ]
    )
    st.markdown(
        f"**Route:** {RouteAnalyzer.format_path(campus_map, result.path)}"
    )
