"""
app.py
======

Streamlit entry point for the AI Campus Pathfinding & Dynamic Route Optimizer.

This module contains **only** startup, session-state initialisation, and page
dispatch. All application logic lives in ``core``, ``algorithms``,
``services``, ``analysis``, ``visualization``, and ``components``.
"""

from __future__ import annotations

import streamlit as st

import config
from components.about import render_about
from components.algorithm_lab import render_algorithm_lab
from components.analytics import render_analytics
from components.dashboard import render_dashboard
from components.environment_simulator import render_environment_simulator
from components.route_history import render_route_history
from components.route_planner import render_route_planner
from components.sidebar import render_sidebar
from components.ui import history_storage_label, inject_styles, walkable_location_ids
from core.campus_map import CampusMap, CampusMapError
from core.environment import EnvironmentSimulator
from services.history_store import InMemoryHistoryStore
from services.route_history import RouteHistory
from services.route_service import RouteService


def _init_state() -> None:
    """Create session state once, then keep it across Streamlit reruns."""
    if "initialised" in st.session_state:
        return

    config.ensure_directories()

    # Environment changes are stored as plain, serializable data (lists and
    # dicts) rather than as live mutations of the graph object. The graph is
    # rebuilt from the data file + these records on every run, which keeps the
    # UI, algorithms, and visualization perfectly in sync.
    st.session_state.env_blocked = []
    st.session_state.env_costs = {}

    campus = CampusMap.from_json(config.CAMPUS_MAP_PATH)
    # Use the compatibility helper rather than assuming this exact
    # CampusMap build provides walkable_location_ids(); startup must not
    # crash if a deployment mixes a newer app.py with an older core module.
    ids = walkable_location_ids(campus)
    st.session_state.start = ids[0]
    # Prefer a meaningful default destination when it exists (non-walkable
    # landmarks are never offered as endpoints).
    st.session_state.goal = (
        "library" if "library" in ids else (ids[1] if len(ids) > 1 else ids[0])
    )
    st.session_state.algorithm = config.DEFAULT_ALGORITHM
    st.session_state.last_result = None
    st.session_state.previous_result = None
    st.session_state.auto_recalc = True
    st.session_state.env_generation = 0
    st.session_state.last_env_generation = 0
    st.session_state.initialised = True

    # Route history. Falls back to an in-memory store if no persistent store is
    # available (for example a read-only filesystem), so the app never breaks.
    try:
        history = RouteHistory()
        label = history_storage_label(history)
    except Exception:
        history = RouteHistory(store=InMemoryHistoryStore())
        label = "In-memory (session only)"
    st.session_state.history = history
    st.session_state.history_storage_label = label


def _build_campus_map() -> CampusMap:
    """Rebuild the campus graph from the data file plus recorded changes."""
    campus_map = CampusMap.from_json(config.CAMPUS_MAP_PATH)
    campus_map.reset_environment()

    for pair in st.session_state.get("env_blocked", []):
        try:
            campus_map.block_connection(pair[0], pair[1])
        except (CampusMapError, IndexError, TypeError):
            continue

    for key, cost in st.session_state.get("env_costs", {}).items():
        parts = str(key).split("|")
        if len(parts) != 2:
            continue
        try:
            campus_map.set_edge_cost(parts[0], parts[1], float(cost))
        except (CampusMapError, ValueError):
            continue

    return campus_map


def _footer_commit_label() -> str:
    """Deployed-commit label for the footer (see ``config.runtime_commit_label``).

    A Streamlit secret named ``APP_GIT_SHA`` takes precedence when set;
    otherwise provider env vars / a local ``.git`` are consulted and the
    label honestly falls back to "unknown".
    """
    override = ""
    try:
        override = str(st.secrets.get("APP_GIT_SHA", "") or "")
    except Exception:
        override = ""
    return config.runtime_commit_label(override=override)


def main() -> None:
    st.set_page_config(
        page_title=config.APP_TITLE,
        page_icon="🗺️",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_styles()
    _init_state()

    # Rebuild the graph from the data file plus recorded environment changes.
    # The simulator and service are lightweight wrappers built fresh each run.
    campus_map: CampusMap = _build_campus_map()
    st.session_state.campus_map = campus_map
    simulator: EnvironmentSimulator = EnvironmentSimulator(campus_map)
    history: RouteHistory = st.session_state.history
    service: RouteService = RouteService(campus_map, simulator, history=history)

    page = render_sidebar(campus_map, simulator)

    if page == "Overview":
        render_dashboard(campus_map, simulator, service, history)
    elif page == "Campus Map":
        _render_campus_map_page(campus_map)
    elif page == "Route Planner":
        render_route_planner(campus_map, service)
    elif page == "Route History":
        render_route_history(history, campus_map)
    elif page == "Analytics Dashboard":
        render_analytics(history)
    elif page == "Environment Simulator":
        render_environment_simulator(campus_map, simulator, service)
    elif page == "Algorithm Lab":
        render_algorithm_lab(campus_map)
    elif page == "About & Documentation":
        render_about(campus_map)

    st.markdown(
        "<div style='margin-top:3rem; color:#94A3B8; font-size:0.78rem;'>"
        "PAF-IAST Haripur Campus (approximate layout) · building positions are "
        "indicative, not surveyed · not real GPS or live traffic data."
        f" · {_footer_commit_label()}</div>",
        unsafe_allow_html=True,
    )


def _render_campus_map_page(campus_map: CampusMap) -> None:
    from components.ui import approximate_layout_notice, page_header, render_map

    page_header(
        "Campus Map",
        "PAF-IAST Haripur — approximate layout. Blocked and congested "
        "connections are styled differently; Campus Lake is a non-walkable "
        "landmark.",
    )
    approximate_layout_notice(campus_map)
    st.markdown(
        "Hover over a node for its confidence, source, and description, or "
        "over a connection for its base cost, current cost, confidence, and "
        "status. Use the **Route Planner** to highlight a route, or the "
        "**Environment Simulator** to change the map."
    )
    render_map(
        campus_map, title="PAF-IAST Campus Map (approximate)", key="campus_map_page"
    )


main()
