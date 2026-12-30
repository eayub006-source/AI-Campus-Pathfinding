"""Overview dashboard page."""

from __future__ import annotations

import logging
from html import escape

import streamlit as st

import config
from analysis.route_analyzer import RouteAnalyzer
from components.ui import (
    approximate_layout_notice,
    environment_status,
    map_and_panel,
    metric_grid,
    navigate_button,
    page_header,
    render_map,
    section_header,
    walkable_location_ids,
)
from core.campus_map import CampusMap
from core.environment import EnvironmentSimulator
from core.models import RouteResult
from services.route_history import RouteHistory
from services.route_service import RouteService

logger = logging.getLogger(__name__)

ALGORITHM_CARDS = [
    ("BFS", "Fewest edges", "Queue. Ignores edge weights, so it is the baseline."),
    ("Dijkstra", "Minimum total cost", "Priority queue. Needs non-negative weights."),
    ("A*", "Minimum total cost", "Priority queue guided by a Euclidean heuristic."),
]


def render_dashboard(
    campus_map: CampusMap,
    simulator: EnvironmentSimulator,
    service: RouteService,
    history: RouteHistory,
) -> None:
    page_header(
        "Overview",
        "Find and compare walking routes across the PAF-IAST Haripur campus "
        "with BFS, Dijkstra, and A*.",
    )

    col_a, col_b, col_c, col_d = st.columns(4)
    with col_a:
        navigate_button(
            "Route Planner", "Plan a route", icon=":material/route:", primary=True
        )
    with col_b:
        navigate_button("Route History", "View history", icon=":material/history:")
    with col_c:
        navigate_button(
            "Analytics Dashboard", "View analytics", icon=":material/monitoring:"
        )
    with col_d:
        navigate_button(
            "Environment Simulator", "Simulate changes", icon=":material/tune:"
        )

    modified, status_message = environment_status(simulator)

    walkable_ids = walkable_location_ids(campus_map)
    landmark_count = campus_map.location_count - len(walkable_ids)
    routable_connections = [
        c
        for c in campus_map.connections
        if campus_map.get_location(c.source).walkable
        and campus_map.get_location(c.destination).walkable
    ]
    routable_open = sum(1 for c in routable_connections if c.status == "open")

    metric_grid(
        [
            ("Walkable locations", len(walkable_ids), "Routable nodes on the map"),
            ("Landmarks", landmark_count, "Drawn but not routable (e.g. Campus Lake)"),
            ("Connections", len(routable_connections), "Walkable edges (approximate)"),
            ("Available", routable_open, "Currently open walkable edges"),
            ("Environment", "Modified" if modified else "Normal", status_message),
        ],
        per_row=5,
    )

    col_map, col_side = map_and_panel("overview")
    with col_map, st.container(key="card_overview_map"):
        section_header("Campus network", "Approximate layout, distances in metres")
        render_map(
            campus_map, title="", key="overview_map", height=600, display_width=680
        )
    with col_side:
        last_result: RouteResult | None = st.session_state.get("last_result")
        if last_result is not None:
            with st.container(key="card_overview_result"):
                section_header("Current session result")
                _render_result_summary(campus_map, last_result)
        with st.container(key="card_overview_recent"):
            section_header("Recent route searches")
            _render_recent_searches(history)

    section_header("Available algorithms")
    st.markdown(_algorithm_cards_html(), unsafe_allow_html=True)

    approximate_layout_notice(campus_map)


def _algorithm_cards_html() -> str:
    cards = "".join(
        f"<div><b><i style='background:{config.ALGORITHM_COLORS[name]}'></i>"
        f"{name}</b><p>{goal}. {detail}</p></div>"
        for name, goal, detail in ALGORITHM_CARDS
    )
    return f"<div class='algo'>{cards}</div>"


def _render_recent_searches(history: RouteHistory) -> None:
    try:
        records = history.store.all()[:5]
    except Exception as exc:  # storage problems should not break the overview
        logger.warning("Recent searches load failed (%s)", type(exc).__name__)
        st.warning("Could not read route history. Routing still works.")
        return

    if not records:
        st.info("No route searches recorded yet. Use **Plan a route** above.")
        return

    rows = "".join(
        f"<div class='row'>{escape(record.source_name)} → "
        f"{escape(record.destination_name)}<small>{escape(record.algorithm)} · "
        + (
            f"cost {record.total_cost:.2f} · {record.edge_count} edges"
            if record.found
            else "no route found"
        )
        + f" · {escape(str(record.timestamp)[:16].replace('T', ' '))}</small></div>"
        for record in records
    )
    st.markdown(f"<div class='rows'>{rows}</div>", unsafe_allow_html=True)


def _render_result_summary(campus_map: CampusMap, result: RouteResult) -> None:
    if not result.found:
        st.error(f"**{result.algorithm}** — {result.message}")
        return
    metric_grid(
        [
            ("Algorithm", result.algorithm, "Search method used"),
            (
                "Total cost",
                f"{result.total_cost:.2f}",
                "Sum of edge costs (m, approximate)",
            ),
            ("Edges", result.edge_count, "Number of connections"),
            (
                "Explored nodes",
                result.explored_nodes,
                "Nodes expanded during the search",
            ),
            ("Time (ms)", f"{result.execution_time_ms:.3f}", "Measured search time"),
        ],
        per_row=2,
    )
    st.markdown(f"**Route:** {RouteAnalyzer.format_path(campus_map, result.path)}")
