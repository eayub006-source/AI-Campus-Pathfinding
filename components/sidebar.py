"""Navigation sidebar and environment status."""

from __future__ import annotations

import streamlit as st

import config
from components.ui import environment_status, walkable_location_ids
from core.campus_map import CampusMap
from core.environment import EnvironmentSimulator

PAGE_ICONS = {
    "Overview": "space_dashboard",
    "Campus Map": "map",
    "Route Planner": "route",
    "Route History": "history",
    "Analytics Dashboard": "monitoring",
    "Environment Simulator": "tune",
    "Algorithm Lab": "science",
    "About & Documentation": "info",
}

_BRAND = f"""
<div class="brand">
<svg width="38" height="38" viewBox="0 0 38 38" aria-hidden="true">
<rect width="38" height="38" rx="11" fill="{config.INK_COLOR}"/>
<path d="M11 27V20a4 4 0 0 1 4-4h8a4 4 0 0 0 4-4v-1" fill="none"
 stroke="#fff" stroke-width="2.6" stroke-linecap="round"/>
<circle cx="11" cy="27" r="3.6" fill="{config.POSITIVE_COLOR}"/>
<circle cx="27" cy="11" r="3.6" fill="#7FA9F5"/>
</svg>
<div><div class="brand-name">PAF-IAST Campus Pathfinding</div>
<div class="brand-sub">COMP-212L · Haripur</div></div>
</div>
"""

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
        st.markdown(_BRAND, unsafe_allow_html=True)

        page = st.radio(
            "Navigate",
            PAGES,
            key="nav",
            format_func=lambda name: f":material/{PAGE_ICONS[name]}: {name}",
            label_visibility="collapsed",
        )

        st.markdown("<p class='side-label'>Environment</p>", unsafe_allow_html=True)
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

        st.checkbox(
            "Compact map labels",
            key="compact_map_labels",
            help=(
                "Show only start, destination, route and landmark labels "
                "(recommended on small screens). All other locations remain "
                "visible as markers with hover details. Off = full labels."
            ),
        )

        st.caption(
            "PAF-IAST layout is approximate and not surveyed. No real GPS, "
            "live pedestrian tracking, or officially surveyed navigation data."
        )
    return page
