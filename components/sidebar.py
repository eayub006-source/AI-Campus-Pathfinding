"""Navigation sidebar and environment status."""

from __future__ import annotations

import streamlit as st

import config
from components.ui import environment_status, walkable_location_ids
from core.campus_map import CampusMap
from core.environment import EnvironmentSimulator

PAGES = [
    "Overview",
    "Campus Map",
    "Route Planner",
    "Route History",
    "Analytics Dashboard",
    "Environment Simulator",
    "Algorithm Lab",
    "About & Documentation",
]


def render_sidebar(campus_map: CampusMap, simulator: EnvironmentSimulator) -> str:
    with st.sidebar:
        st.markdown("### 🗺️ PAF-IAST Campus Pathfinding")
        st.caption(config.APP_SUBTITLE)
        st.divider()

        page = st.radio("Navigate", PAGES, key="nav")

        st.divider()
        st.markdown("**Environment**")
        modified, message = environment_status(simulator)
        if modified:
            st.warning(message)
        else:
            st.success(message)
        walkable_count = len(walkable_location_ids(campus_map))
        landmark_count = campus_map.location_count - walkable_count
        routable = sum(
            1
            for c in campus_map.connections
            if campus_map.get_location(c.source).walkable
            and campus_map.get_location(c.destination).walkable
        )
        st.caption(
            f"{walkable_count} walkable locations · {landmark_count} landmark · "
            f"{routable} routable connections"
        )
        st.caption(
            f"History storage: {st.session_state.get('history_storage_label', '—')}"
        )

        st.divider()
        st.markdown("**Map labels**")
        st.checkbox(
            "Compact map labels",
            key="compact_map_labels",
            help=(
                "Show only start, destination, route and landmark labels "
                "(recommended on small screens). All other locations remain "
                "visible as markers with hover details. Off = full labels."
            ),
        )

        st.divider()
        st.caption(
            "PAF-IAST layout is approximate and not surveyed. No real GPS, "
            "live pedestrian tracking, or officially surveyed navigation data."
        )
    return page
