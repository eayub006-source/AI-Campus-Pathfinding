"""Overview dashboard page."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from analysis.route_analyzer import RouteAnalyzer
from components.ui import (
    environment_status,
    metric_grid,
    navigate_button,
    page_header,
    render_map,
)
from core.campus_map import CampusMap
from core.environment import EnvironmentSimulator
from core.models import RouteResult
from services.route_history import RouteHistory
from services.route_service import RouteService

ALGORITHM_CARDS = [
    {
        "Algorithm": "BFS",
        "Optimizes": "Fewest edges",
        "Edge weights": "Ignored (unweighted baseline)",
        "Data structure": "Queue",
    },
    {
        "Algorithm": "Dijkstra",
        "Optimizes": "Minimum total cost",
        "Edge weights": "Non-negative",
        "Data structure": "Priority queue (heapq)",
    },
    {
        "Algorithm": "A*",
        "Optimizes": "Minimum total cost",
        "Edge weights": "Non-negative + Euclidean heuristic",
        "Data structure": "Priority queue (heapq)",
    },
]


def render_dashboard(
    campus_map: CampusMap,
    simulator: EnvironmentSimulator,
    service: RouteService,
    history: RouteHistory,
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

    metric_grid(
        [
            ("Campus locations", campus_map.location_count, "Named nodes on the map"),
            ("Connections", campus_map.connection_count, "Walkable edges"),
            ("Available", campus_map.open_connection_count, "Currently open edges"),
            ("Blocked", campus_map.blocked_connection_count, "Currently blocked edges"),
            ("Environment", "Modified" if modified else "Normal", status_message),
        ],
        per_row=3,
    )

    st.divider()
    st.subheader("Quick navigation")
    col_a, col_b, col_c, col_d = st.columns(4)
    with col_a:
        navigate_button("Route Planner", "🧭 Plan a route")
    with col_b:
        navigate_button("Route History", "🗂️ View history")
    with col_c:
        navigate_button("Analytics Dashboard", "📊 View analytics")
    with col_d:
        navigate_button("Environment Simulator", "🛠️ Simulate changes")

    st.divider()
    st.subheader("Campus network overview")
    render_map(campus_map, title="Campus overview", key="overview_map")

    st.divider()
    st.subheader("Available algorithms")
    st.dataframe(
        pd.DataFrame(ALGORITHM_CARDS), width="stretch", hide_index=True
    )

    st.divider()
    st.subheader("Recent route searches")
    _render_recent_searches(campus_map, history)

    last_result: RouteResult | None = st.session_state.get("last_result")
    if last_result is not None:
        st.divider()
        st.subheader("Current session result")
        _render_result_summary(campus_map, last_result)


def _render_recent_searches(campus_map: CampusMap, history: RouteHistory) -> None:
    try:
        records = history.store.all()[:5]
    except Exception as exc:  # storage problems should not break the overview
        st.warning(f"Could not read route history: {exc}")
        return

    if not records:
        st.info("No route searches recorded yet. Use **Plan a route** above.")
        return

    rows = [
        {
            "Timestamp": record.timestamp,
            "Algorithm": record.algorithm,
            "Source": record.source_name,
            "Destination": record.destination_name,
            "Found": "Yes" if record.found else "No",
            "Cost": round(record.total_cost, 2),
            "Edges": record.edge_count,
        }
        for record in records
    ]
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)


def _render_result_summary(campus_map: CampusMap, result: RouteResult) -> None:
    if not result.found:
        st.error(f"**{result.algorithm}** — {result.message}")
        return
    metric_grid(
        [
            ("Algorithm", result.algorithm, "Search method used"),
            ("Total cost", f"{result.total_cost:.2f}", "Sum of edge costs"),
            ("Edges", result.edge_count, "Number of connections"),
            ("Explored nodes", result.explored_nodes, "Nodes expanded during the search"),
            ("Time (ms)", f"{result.execution_time_ms:.3f}", "Measured search time"),
        ],
        per_row=3,
    )
    st.markdown(f"**Route:** {RouteAnalyzer.format_path(campus_map, result.path)}")
