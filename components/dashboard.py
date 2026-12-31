"""Overview dashboard page."""

from __future__ import annotations

import logging
from html import escape

import streamlit as st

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


def render_dashboard(
    campus_map: CampusMap,
    simulator: EnvironmentSimulator,
    service: RouteService,
    history: RouteHistory,
) -> None:
    walkable_ids = walkable_location_ids(campus_map)
    page_header(
        "Find your way around campus",
        f"Plan routes between {len(walkable_ids)} places and see how blocked or "
        "busy walkways change them.",
    )

    with st.container(horizontal=True):
        navigate_button(
            "Plan a Route", "Plan a route", icon=":material/route:", primary=True
        )
        navigate_button("Explore Campus", "Explore campus", icon=":material/map:")

    modified, status_message = environment_status(simulator)

    routable_connections = [
        c
        for c in campus_map.connections
        if campus_map.get_location(c.source).walkable
        and campus_map.get_location(c.destination).walkable
    ]
    routable_open = sum(1 for c in routable_connections if c.status == "open")

    metric_grid(
        [
            ("Places", len(walkable_ids), "Places you can route between"),
            (
                "Open walkways",
                f"{routable_open} of {len(routable_connections)}",
                "Walkable connections that are not blocked",
            ),
            ("Environment", "Modified" if modified else "Normal", status_message),
        ],
        per_row=3,
    )

    col_map, col_side = map_and_panel("overview")
    with col_map, st.container(key="card_overview_map"):
        section_header("Campus map", "Approximate layout")
        render_map(
            campus_map, title="", key="overview_map", height=600, display_width=680
        )
    with col_side:
        last_result: RouteResult | None = st.session_state.get("last_result")
        if last_result is not None:
            with st.container(key="card_overview_result"):
                section_header("Your current route")
                _render_result_summary(campus_map, last_result)
        with st.container(key="card_overview_recent"):
            section_header("Recent routes")
            _render_recent_searches(history)

    approximate_layout_notice(campus_map)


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
            ("Cost", f"{result.total_cost:.0f}", "Approximate metres"),
            ("Edges", result.edge_count, "Number of connections"),
        ],
        per_row=2,
    )
    st.markdown(f"**Route:** {RouteAnalyzer.format_path(campus_map, result.path)}")
    navigate_button("Plan a Route", "Open route")
