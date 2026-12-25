"""Navigation sidebar and environment status."""

from __future__ import annotations

import streamlit as st

import config
from components.ui import environment_status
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
        st.markdown("### 🗺️ AI Campus Pathfinding")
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
        st.caption(
            f"{campus_map.location_count} locations · "
            f"{campus_map.connection_count} connections"
        )
        st.caption(f"History storage: {st.session_state.get('history_storage_label', '—')}")

        st.divider()
        st.caption(
            "Simulated campus data. No real GPS, live pedestrian tracking, "
            "or officially surveyed navigation data."
        )
    return page
