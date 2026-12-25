"""
visualization.map_view
======================

Plotly rendering of the campus graph.

This module depends only on the domain model (:class:`core.campus_map.CampusMap`)
and Plotly — never on Streamlit — so it can be unit-tested and reused anywhere.
"""

from __future__ import annotations

from typing import Iterable, List, Optional, Sequence, Set

import plotly.graph_objects as go

import config
from core.campus_map import CampusMap
from core.models import Connection


# ---------------------------------------------------------------------------
# Styling constants
# ---------------------------------------------------------------------------
COLOR_NODE_DEFAULT = "#64748B"   # slate
COLOR_NODE_PATH = "#F59E0B"      # amber
COLOR_NODE_START = "#16A34A"     # green
COLOR_NODE_GOAL = "#DC2626"      # red
COLOR_NODE_LANDMARK = "#0284C7"  # sky blue, non-walkable landmark (e.g. lake)
COLOR_EDGE_DEFAULT = "#CBD5E1"   # light slate
COLOR_EDGE_CONGESTED = "#F59E0B"  # orange
COLOR_EDGE_BLOCKED = "#DC2626"   # red
COLOR_EDGE_ROUTE = config.ACCENT_COLOR
COLOR_EDGE_LAKESIDE = "#7DD3FC"  # pale blue, drawn but not routable

SIZE_NODE_DEFAULT = 15
SIZE_NODE_PATH = 19
SIZE_NODE_ENDPOINT = 25
SIZE_NODE_LANDMARK = 22

WIDTH_EDGE_DEFAULT = 2.0
WIDTH_EDGE_CONGESTED = 4.0
WIDTH_EDGE_BLOCKED = 2.0
WIDTH_EDGE_ROUTE = 5.5


def path_edges(path: Optional[Sequence[str]]) -> Set[frozenset]:
    """Convert a node path into a set of unordered edge pairs."""
    if not path or len(path) < 2:
        return set()
    return {frozenset((a, b)) for a, b in zip(path, path[1:])}


def _node_role(node_id: str, start: Optional[str], goal: Optional[str], path: Optional[Sequence[str]]) -> str:
    if start is not None and node_id == start:
        return "start"
    if goal is not None and node_id == goal:
        return "goal"
    if path and node_id in path:
        return "path"
    return "normal"


def build_campus_figure(
    campus_map: CampusMap,
    path: Optional[Sequence[str]] = None,
    start: Optional[str] = None,
    goal: Optional[str] = None,
    title: str = "Campus Map",
) -> go.Figure:
    """Build an interactive Plotly figure of the campus graph.

    Parameters
    ----------
    campus_map:
        The graph to draw.
    path:
        Optional ordered node ids to highlight as the selected route.
    start, goal:
        Optional node ids marked as the start and destination.
    title:
        Figure title.
    """
    highlighted = path_edges(path)

    # Axis titles come from the dataset metadata so the map stays honest about
    # what x/y mean (metres in the local tangent plane for PAF-IAST, arbitrary
    # units for older/test datasets).
    coordinate_units = str((campus_map.meta or {}).get("coordinate_units", ""))
    if "metre" in coordinate_units or "meter" in coordinate_units:
        x_title = "East (m) — local tangent plane, approximate"
        y_title = "North (m) — local tangent plane, approximate"
    else:
        x_title = "X (arbitrary units)"
        y_title = "Y (arbitrary units)"

    def _hover_for(loc) -> str:
        description = f"<br>{loc.description}" if loc.description else ""
        source = f"<br>Source: {loc.source}" if getattr(loc, "source", "") else ""
        walkable_text = "Yes" if loc.walkable else "No — landmark only (not routable)"
        return (
            f"<b>{loc.name}</b><br>ID: {loc.id}<br>Category: {loc.category}"
            f"<br>Confidence: {loc.confidence}<br>Walkable: {walkable_text}"
            f"{source}{description}"
        )

    # ---- walkable nodes --------------------------------------------------
    xs: List[float] = []
    ys: List[float] = []
    names: List[str] = []
    colors: List[str] = []
    sizes: List[float] = []
    hover: List[str] = []

    # ---- non-walkable landmarks (drawn, never routed through) ------------
    lx: List[float] = []
    ly: List[float] = []
    lnames: List[str] = []
    lhover: List[str] = []

    for loc in campus_map.sorted_locations():
        if not loc.walkable:
            lx.append(loc.x)
            ly.append(loc.y)
            lnames.append(loc.name)
            lhover.append(_hover_for(loc))
            continue
        role = _node_role(loc.id, start, goal, path)
        xs.append(loc.x)
        ys.append(loc.y)
        names.append(loc.name)
        if role == "start":
            colors.append(COLOR_NODE_START)
            sizes.append(SIZE_NODE_ENDPOINT)
        elif role == "goal":
            colors.append(COLOR_NODE_GOAL)
            sizes.append(SIZE_NODE_ENDPOINT)
        elif role == "path":
            colors.append(COLOR_NODE_PATH)
            sizes.append(SIZE_NODE_PATH)
        else:
            colors.append(COLOR_NODE_DEFAULT)
            sizes.append(SIZE_NODE_DEFAULT)
        hover.append(_hover_for(loc))

    node_trace = go.Scatter(
        x=xs,
        y=ys,
        mode="markers+text",
        text=names,
        textposition="top center",
        textfont=dict(size=11, color="#334155"),
        marker=dict(
            color=colors,
            size=sizes,
            line=dict(width=1.5, color="white"),
        ),
        customdata=hover,
        hovertemplate="%{customdata}<extra></extra>",
        name="Locations",
        showlegend=True,
    )

    landmark_trace = go.Scatter(
        x=lx,
        y=ly,
        mode="markers+text",
        text=lnames,
        textposition="top center",
        textfont=dict(size=11, color="#075985"),
        marker=dict(
            color=COLOR_NODE_LANDMARK,
            size=SIZE_NODE_LANDMARK,
            symbol="diamond",
            line=dict(width=1.5, color="white"),
        ),
        customdata=lhover,
        hovertemplate="%{customdata}<extra></extra>",
        name="Landmark (non-walkable)",
        showlegend=bool(lx),
    )

    # ---- edges -----------------------------------------------------------
    edge_traces: List[go.Scatter] = []
    for conn in campus_map.sorted_connections():
        loc_a = campus_map.get_location(conn.source)
        loc_b = campus_map.get_location(conn.destination)
        pair = conn.pair

        is_lakeside = not (
            campus_map.get_location(conn.source).walkable
            and campus_map.get_location(conn.destination).walkable
        )
        if pair in highlighted:
            color, width, dash = COLOR_EDGE_ROUTE, WIDTH_EDGE_ROUTE, "solid"
            label = "Selected route"
        elif is_lakeside:
            # Lakeside sightlines are drawn for context but are not walkable
            # routing edges while the landmark endpoint is non-walkable.
            color, width, dash = COLOR_EDGE_LAKESIDE, 2.0, "dot"
            label = "Lakeside (non-walkable landmark)"
        elif conn.status == config.STATUS_BLOCKED:
            color, width, dash = COLOR_EDGE_BLOCKED, WIDTH_EDGE_BLOCKED, "dash"
            label = "Blocked connection"
        elif conn.current_cost > conn.base_cost + 1e-12:
            color, width, dash = COLOR_EDGE_CONGESTED, WIDTH_EDGE_CONGESTED, "solid"
            label = "Congested connection"
        else:
            color, width, dash = COLOR_EDGE_DEFAULT, WIDTH_EDGE_DEFAULT, "solid"
            label = "Open connection"

        status_text = (
            "blocked"
            if conn.status == config.STATUS_BLOCKED
            else (
                f"congested ({conn.current_cost / conn.base_cost:.1f}x)"
                if conn.current_cost > conn.base_cost + 1e-12
                else "open"
            )
        )
        route_note = (
            "<br>Routable: No — incident to a non-walkable landmark"
            if is_lakeside
            else ""
        )
        evidence = (
            f"<br>Evidence: {conn.evidence}" if getattr(conn, "evidence", "") else ""
        )
        edge_hover = (
            f"<b>{loc_a.name} &harr; {loc_b.name}</b><br>"
            f"Base cost: {conn.base_cost:.2f}<br>"
            f"Current cost: {conn.current_cost:.2f}<br>"
            f"Status: {status_text}<br>"
            f"Confidence: {getattr(conn, 'confidence', 'approximate')}"
            f"{route_note}{evidence}"
        )
        edge_traces.append(
            go.Scatter(
                x=[loc_a.x, loc_b.x],
                y=[loc_a.y, loc_b.y],
                mode="lines",
                line=dict(color=color, width=width, dash=dash),
                hovertemplate=f"{edge_hover}<extra></extra>",
                name=label,
                showlegend=False,
                legendgroup=label,
            )
        )

    # ---- legend placeholders --------------------------------------------
    legend_entries = [
        ("Open connection", COLOR_EDGE_DEFAULT, "line"),
        ("Congested connection", COLOR_EDGE_CONGESTED, "line"),
        ("Blocked connection", COLOR_EDGE_BLOCKED, "line"),
        ("Selected route", COLOR_EDGE_ROUTE, "line"),
        ("Lakeside (non-walkable landmark)", COLOR_EDGE_LAKESIDE, "line"),
    ]
    legend_traces = [
        go.Scatter(
            x=[None],
            y=[None],
            mode="lines",
            line=dict(color=color, width=4),
            name=name,
            showlegend=True,
            hoverinfo="skip",
        )
        for name, color, _ in legend_entries
    ]

    fig = go.Figure(data=[node_trace, landmark_trace, *edge_traces, *legend_traces])
    fig.update_layout(
        title=dict(text=title, x=0.5, font=dict(size=18)),
        plot_bgcolor="white",
        paper_bgcolor="white",
        xaxis=dict(
            title=x_title,
            showgrid=True,
            gridcolor="#EEF2F6",
            zeroline=False,
        ),
        yaxis=dict(
            title=y_title,
            showgrid=True,
            gridcolor="#EEF2F6",
            zeroline=False,
            scaleanchor="x",
            scaleratio=1,
        ),
        margin=dict(l=40, r=30, t=70, b=50),
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            bgcolor="rgba(255,255,255,0.85)",
        ),
        hovermode="closest",
    )
    return fig


def render_campus_map(**kwargs) -> go.Figure:
    """Convenience wrapper used by the UI (kept intentionally thin)."""
    return build_campus_figure(**kwargs)
