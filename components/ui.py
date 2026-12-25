"""
components.ui
=============

Small shared Streamlit helpers: page headers, metric rows, map rendering, and
connection selectors. Keeping them here avoids duplicating UI plumbing across
pages.
"""

from __future__ import annotations

from typing import List, Sequence, Tuple

import streamlit as st

import config
from core.campus_map import CampusMap
from core.environment import EnvironmentSimulator
from core.models import Connection
from visualization.map_view import build_campus_figure


def inject_styles() -> None:
    """Inject a small amount of CSS for a cleaner, product-like layout."""
    st.markdown(
        """
        <style>
        .page-title { font-size: 1.55rem; font-weight: 700; color: #0F172A;
                      margin: 0 0 .2rem 0; padding: 0; }
        .page-sub { color: #475569; margin: 0 0 1.1rem 0; }
        div[data-testid="stMetric"] { background: #F8FAFC;
            border: 1px solid #E2E8F0; border-radius: 10px; padding: 8px 10px; }
        div[data-testid="stMetric"] label { color: #64748B; font-size: .78rem; }
        div[data-testid="stMetric"] div[data-testid="stMetricValue"] {
            color: #0F172A; font-weight: 600; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def page_header(title: str, subtitle: str = "") -> None:
    st.markdown(f"<h1 class='page-title'>{title}</h1>", unsafe_allow_html=True)
    if subtitle:
        st.markdown(f"<p class='page-sub'>{subtitle}</p>", unsafe_allow_html=True)


def metric_row(items: Sequence[Tuple[str, object, str]]) -> None:
    """Render a row of metric cards. ``items`` = (label, value, help)."""
    columns = st.columns(len(items))
    for column, (label, value, help_text) in zip(columns, items):
        column.metric(label, value, help=help_text)


def metric_grid(
    items: Sequence[Tuple[str, object, str]], per_row: int = 3
) -> None:
    """Render metric cards wrapped over multiple rows.

    More robust than a single long row on tablet/mobile widths.
    """
    items = list(items)
    for start in range(0, len(items), per_row):
        columns = st.columns(per_row)
        for column, (label, value, help_text) in zip(columns, items[start : start + per_row]):
            column.metric(label, value, help=help_text)


def navigate_button(page: str, label: str | None = None) -> None:
    """Button that switches the sidebar navigation to ``page``.

    The navigation radio is backed by the ``nav`` session-state key, so the
    value can only be changed from a callback (which runs before the widget is
    instantiated).
    """

    def _go() -> None:
        st.session_state.nav = page

    st.button(label or page, on_click=_go, width="stretch")


def render_map(
    campus_map: CampusMap,
    path: Sequence[str] | None = None,
    start: str | None = None,
    goal: str | None = None,
    title: str = "Campus Map",
    key: str | None = None,
) -> None:
    """Render the campus graph with Plotly."""
    fig = build_campus_figure(
        campus_map, path=path, start=start, goal=goal, title=title
    )
    st.plotly_chart(fig, width="stretch", key=key)


def connection_choices(campus_map: CampusMap) -> Tuple[List[Connection], List[str]]:
    """Return connections and their display labels for a selector."""
    connections = campus_map.sorted_connections()
    labels = [
        f"{campus_map.get_location(c.source).name} ↔ "
        f"{campus_map.get_location(c.destination).name}"
        for c in connections
    ]
    return connections, labels


def environment_status(simulator: EnvironmentSimulator) -> Tuple[bool, str]:
    """Return ``(is_modified, message)`` describing the environment."""
    summary = simulator.summary()
    blocked = summary["blocked_connections"]
    congested = summary["congested_connections"]
    if blocked or congested:
        return True, f"Modified — {blocked} blocked, {congested} congested"
    return False, "Normal — all connections open at base cost"
