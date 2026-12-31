"""
components.ui
=============

Small shared Streamlit helpers: page headers, metric rows, map rendering, and
connection selectors. Keeping them here avoids duplicating UI plumbing across
pages.
"""

from __future__ import annotations

from html import escape
from typing import List, Sequence, Tuple

import streamlit as st

from components.theme import stylesheet
from core.campus_map import CampusMap
from core.environment import EnvironmentSimulator
from core.models import Connection
from visualization.map_view import (
    LEGEND_ITEMS,
    SEARCH_LEGEND_ITEMS,
    build_campus_figure,
)


def inject_styles() -> None:
    """Inject the shared stylesheet (see :mod:`components.theme`)."""
    st.html(stylesheet())


def page_header(title: str, subtitle: str = "") -> None:
    st.markdown(f"<h1 class='page-title'>{title}</h1>", unsafe_allow_html=True)
    if subtitle:
        st.markdown(f"<p class='page-sub'>{subtitle}</p>", unsafe_allow_html=True)


def section_header(title: str, subtitle: str = "") -> None:
    """Heading for a card or a group of cards."""
    sub = f"<p class='section-sub'>{escape(subtitle)}</p>" if subtitle else ""
    st.markdown(
        f"<h2 class='section-title'>{escape(title)}</h2>{sub}",
        unsafe_allow_html=True,
    )


def info_cards(items: Sequence[Tuple[str, str, str]], per_row: int = 3) -> None:
    """Grid of ``(icon, title, text)`` cards, 3 or 4 per row on wide screens."""
    cards = "".join(
        f"<div><b><span class='ms' aria-hidden='true'>{escape(icon)}</span>"
        f"{escape(title)}</b><p>{escape(text)}</p></div>"
        for icon, title, text in items
    )
    st.markdown(
        f"<div class='algo cols-{per_row}'>{cards}</div>", unsafe_allow_html=True
    )


def map_and_panel(key: str) -> list:
    """Two columns, map and side panel, that stack on narrower screens.

    Streamlit only stacks columns on phones; the stylesheet stacks rows keyed
    ``split_`` sooner so the panel is never squeezed beside the map.
    """
    with st.container(key=f"split_{key}"):
        return st.columns([2.2, 1])


def metric_grid(items: Sequence[Tuple[str, object, str]], per_row: int = 3) -> None:
    """Render metric cards wrapped over multiple rows.

    More robust than a single long row on tablet/mobile widths.
    """
    items = list(items)
    for start in range(0, len(items), per_row):
        columns = st.columns(per_row)
        for column, (label, value, help_text) in zip(
            columns, items[start : start + per_row], strict=False
        ):
            column.metric(label, value, help=help_text)


def navigate_button(
    page: str,
    label: str | None = None,
    icon: str | None = None,
    primary: bool = False,
) -> None:
    """Button that switches the sidebar navigation to ``page``.

    The navigation radio is backed by the ``nav`` session-state key, so the
    value can only be changed from a callback (which runs before the widget is
    instantiated).
    """

    def _go() -> None:
        st.session_state.nav = page

    st.button(
        label or page,
        on_click=_go,
        icon=icon,
        type="primary" if primary else "secondary",
        width="stretch",
    )


def _map_legend_html(searching: bool = False) -> str:
    rows = LEGEND_ITEMS + (SEARCH_LEGEND_ITEMS if searching else ())
    items = "".join(
        f"<span><i class='{symbol}' style='--c:{color}'></i>{escape(label)}</span>"
        for label, color, symbol in rows
    )
    return f"<div class='map-legend'>{items}</div>"


def render_map(
    campus_map: CampusMap,
    path: Sequence[str] | None = None,
    start: str | None = None,
    goal: str | None = None,
    title: str = "Campus Map",
    key: str | None = None,
    compact_labels: bool | None = None,
    height: int | None = None,
    display_width: int | None = None,
    explored: Sequence[str] | None = None,
    current: str | None = None,
) -> None:
    """Render the campus graph with Plotly.

    ``compact_labels=None`` (the default) follows the sidebar
    "Compact map labels" toggle in session state; pass True/False to
    force a mode. ``height`` and ``display_width`` tune the figure when the
    map shares a row with a side panel. ``explored`` and ``current`` show
    search progress or highlight one place. Streamlit cannot reliably report the
    browser viewport width to the server, so compact mode is always user-selected.
    """
    if compact_labels is None:
        compact_labels = bool(st.session_state.get("compact_map_labels", False))
    fig = build_campus_figure(
        campus_map,
        path=path,
        start=start,
        goal=goal,
        title=title,
        compact_labels=compact_labels,
        display_width=display_width,
        explored=explored,
        current=current,
    )
    # The legend is HTML so it wraps neatly at any width; Plotly would stack it.
    st.markdown(_map_legend_html(explored is not None), unsafe_allow_html=True)
    fig.update_layout(
        showlegend=False, margin={"l": 0, "r": 0, "t": 40 if title else 0, "b": 0}
    )
    if height is not None:
        fig.update_layout(height=height)
    # Responsive sizing lets the Overview, Explore Campus, and Plan a Route
    # maps (which all render through this helper) resize cleanly from
    # desktop down to smaller screens without distorting the equal-scale
    # axes. The figure's own height follows the data aspect ratio.
    st.plotly_chart(
        fig,
        width="stretch",
        theme=None,  # the figure carries its own palette and fonts
        config={
            "responsive": True,
            "displaylogo": False,
            "modeBarButtonsToRemove": ["select2d", "lasso2d", "autoScale2d"],
        },
        key=key,
    )


def walkable_location_ids(campus_map: CampusMap) -> List[str]:
    """Return routable location ids, tolerating older ``CampusMap`` objects.

    Current maps expose ``walkable_location_ids()`` directly. Older/mixed
    deployments (for example a newer ``app.py`` running against a stale
    ``core.campus_map`` module) may lack that convenience method, so fall back
    to ``is_walkable()`` and finally to each location's ``walkable`` attribute.
    This keeps application startup from crashing with ``AttributeError`` while
    preserving the PAF-IAST rule that non-walkable landmarks such as Campus
    Lake are never offered as route endpoints.
    """
    method = getattr(campus_map, "walkable_location_ids", None)
    if callable(method):
        return list(method())

    ids = list(campus_map.location_ids())
    is_walkable = getattr(campus_map, "is_walkable", None)
    if callable(is_walkable):
        return [location_id for location_id in ids if is_walkable(location_id)]

    locations = getattr(campus_map, "locations", None) or {}
    return [
        location_id
        for location_id in ids
        if bool(getattr(locations.get(location_id), "walkable", True))
    ]


def connection_choices(campus_map: CampusMap) -> Tuple[List[Connection], List[str]]:
    """Return routable connections and their display labels for a selector.

    Edges incident to a non-walkable landmark (for example the campus lake)
    are excluded: they are drawn on the map for context but cannot be blocked,
    congested, or routed over, so offering them in the Environment Simulator
    would be misleading.
    """
    connections = [
        conn
        for conn in campus_map.sorted_connections()
        if campus_map.get_location(conn.source).walkable
        and campus_map.get_location(conn.destination).walkable
    ]
    labels = [
        f"{campus_map.get_location(c.source).name} ↔ "
        f"{campus_map.get_location(c.destination).name}"
        for c in connections
    ]
    return connections, labels


def approximate_layout_notice(
    campus_map: CampusMap | None = None, compact: bool = False
) -> None:
    """Show the approximate-layout disclaimer used across the app.

    ``compact`` renders the same text as a caption, for pages where the map
    and its controls should come first.
    """
    meta = (campus_map.meta or {}) if campus_map is not None else {}
    name = str(meta.get("name", "PAF-IAST Haripur Campus (approximate)"))
    accuracy = str(
        meta.get(
            "accuracy",
            "Building positions are approximate and not surveyed; only "
            "Campus Lake is verified against an independent map source.",
        )
    )
    show = st.caption if compact else st.info
    show(
        f"**Approximate Campus Layout — {name}.** {accuracy} "
        "Edges incident to Campus Lake are drawn for context only and are "
        "not routable."
    )


def confidence_summary(campus_map: CampusMap) -> str:
    """One-line confidence census for a dataset, e.g. for the About page."""
    locations = campus_map.sorted_locations()
    verified = sum(1 for loc in locations if loc.confidence == "verified")
    approximate = sum(1 for loc in locations if loc.confidence == "approximate")
    landmarks = sum(1 for loc in locations if not loc.walkable)
    return (
        f"{len(locations)} locations: {verified} verified, "
        f"{approximate} approximate, {landmarks} non-walkable landmark(s)."
    )


def environment_status(simulator: EnvironmentSimulator) -> Tuple[bool, str]:
    """Return ``(is_modified, message)`` describing the environment."""
    summary = simulator.summary()
    blocked = summary["blocked_connections"]
    congested = summary["congested_connections"]
    if blocked or congested:
        return True, f"Modified — {blocked} blocked, {congested} congested"
    return False, "Normal — all connections open at base cost"


def history_storage_label(history) -> str:
    """One-line label for the active route-history backend.

    Shown on the Recent Routes page.
    """
    return {
        "SQLiteHistoryStore": "SQLite (persistent)",
        "PostgresHistoryStore": "PostgreSQL (persistent)",
        "InMemoryHistoryStore": "In-memory (session only)",
    }.get(type(history.store).__name__, type(history.store).__name__)
