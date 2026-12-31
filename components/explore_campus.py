"""Explore Campus page: browse places and start a route from any of them."""

from __future__ import annotations

from html import escape

import streamlit as st

from components.ui import (
    approximate_layout_notice,
    map_and_panel,
    page_header,
    render_map,
    section_header,
)
from core.campus_map import CampusMap


def _use_in_planner(endpoint: str, location_id: str) -> None:
    """Button callback: set ``start`` or ``goal`` and open the planner."""
    st.session_state[endpoint] = location_id
    st.session_state.nav = "Plan a Route"


def render_explore_campus(campus_map: CampusMap) -> None:
    page_header(
        "Explore Campus",
        "Find a building, see what it connects to, and plan a route from it.",
    )

    locations = sorted(campus_map.locations.values(), key=lambda loc: loc.name)
    ids = [loc.id for loc in locations]
    default = ids.index("library") if "library" in ids else 0

    col_map, col_panel = map_and_panel("explore")
    # The panel runs first so the map can highlight the chosen place.
    with col_panel, st.container(key="card_explore_place"):
        place = st.selectbox(
            "Find a place",
            ids,
            index=default,
            format_func=lambda item: campus_map.get_location(item).name,
            key="explore_place",
        )
        _render_place(campus_map, place)
    with col_map, st.container(key="card_campus_map"):
        render_map(
            campus_map,
            title="",
            key="campus_map_page",
            height=640,
            display_width=680,
            current=place,
        )

    st.caption(
        "Hover over a place or a walkway on the map for its details. Drag to "
        "move the map and use the toolbar to zoom."
    )
    approximate_layout_notice(campus_map, compact=True)


def _render_place(campus_map: CampusMap, location_id: str) -> None:
    location = campus_map.get_location(location_id)
    section_header(location.name, location.category.capitalize())
    if location.description:
        st.markdown(location.description)

    if location.walkable:
        st.button(
            "Route to here",
            type="primary",
            icon=":material/route:",
            width="stretch",
            on_click=_use_in_planner,
            args=("goal", location_id),
        )
        st.button(
            "Start from here",
            icon=":material/trip_origin:",
            width="stretch",
            on_click=_use_in_planner,
            args=("start", location_id),
        )
        neighbours = sorted(
            campus_map.neighbors(location_id),
            key=lambda item: campus_map.get_location(item[0]).name,
        )
        section_header("Direct walkways")
        if neighbours:
            rows = "".join(
                f"<div class='row'>{escape(campus_map.get_location(node).name)}"
                f"<small>Cost {cost:.0f}</small></div>"
                for node, cost in neighbours
            )
            st.markdown(f"<div class='rows'>{rows}</div>", unsafe_allow_html=True)
        else:
            st.warning("Every walkway to this place is currently blocked.")
    else:
        st.info("A landmark only. Routes never start, end, or pass through here.")

    st.caption(f"Position: {location.confidence}. Source: {location.source or '—'}")
