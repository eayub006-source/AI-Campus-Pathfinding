"""Navigation sidebar and environment status."""

from __future__ import annotations

import streamlit as st

import config
from components.ui import environment_status
from core.campus_map import CampusMap
from core.environment import EnvironmentSimulator

#: Navigation entries in display order, with their Material icon.
PAGE_ICONS = {
    "Overview": "space_dashboard",
    "Explore Campus": "map",
    "Plan a Route": "route",
    "Recent Routes": "history",
    "Environment Simulator": "tune",
    "Analytics": "monitoring",
    "About & Documentation": "info",
}
PAGES = list(PAGE_ICONS)

_BRAND = f"""
<div class="brand">
<svg width="38" height="38" viewBox="0 0 38 38" aria-hidden="true">
<rect width="38" height="38" rx="11" fill="{config.INK_COLOR}"/>
<path d="M11 27V20a4 4 0 0 1 4-4h8a4 4 0 0 0 4-4v-1" fill="none"
 stroke="#fff" stroke-width="2.6" stroke-linecap="round"/>
<circle cx="11" cy="27" r="3.6" fill="{config.POSITIVE_COLOR}"/>
<circle cx="27" cy="11" r="3.6" fill="#7FA9F5"/>
</svg>
<div class="brand-name">{config.APP_TITLE}</div>
</div>
"""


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

        # Shown only when something is blocked or congested.
        modified, message = environment_status(simulator)
        if modified:
            st.markdown("<p class='side-label'>Environment</p>", unsafe_allow_html=True)
            st.warning(message)
        st.checkbox(
            "Compact map labels",
            key="compact_map_labels",
            help=(
                "Show only start, destination, route and landmark labels "
                "(recommended on small screens). All other locations remain "
                "visible as markers with hover details. Off = full labels."
            ),
        )
    return page
