"""
visualization.map_view
======================

Plotly rendering of the campus graph.

This module depends only on the domain model (:class:`core.campus_map.CampusMap`)
and Plotly — never on Streamlit — so it can be unit-tested and reused anywhere.

Presentation notes
------------------
The underlying dataset coordinates are never moved. Readability is improved
purely at render time:

* node markers are drawn separately from text labels;
* labels are wrapped, use a smaller consistent font, and are placed by a
  deterministic collision-avoidance pass (no label should cover another
  label or a node marker where the geometry allows);
* a selected route is drawn as a translucent halo under a solid core line,
  after the base network and before the nodes, so it stands out without
  hiding the remaining connections;
* axis ranges are padded tightly around the data extent and the figure
  height follows the data aspect ratio with compact margins, which reduces
  empty space on desktop and keeps label text at a readable absolute size
  when Streamlit stretches the chart to smaller screens.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Set, Tuple

import plotly.graph_objects as go

import config
from core.campus_map import CampusMap

# ---------------------------------------------------------------------------
# Styling constants
# ---------------------------------------------------------------------------
COLOR_NODE_DEFAULT = "#8A94A3"  # slate ring around a white marker
COLOR_NODE_PATH = config.ACCENT_COLOR
COLOR_NODE_CHECKED = "#CFE0FB"  # pale accent: visited during a search
COLOR_NODE_START = config.POSITIVE_COLOR
COLOR_NODE_GOAL = config.INK_COLOR
COLOR_NODE_LANDMARK = "#4BA3C7"  # sky blue, non-walkable landmark (e.g. lake)
COLOR_EDGE_DEFAULT = "#C3CAD4"  # light slate
COLOR_EDGE_DIMMED = "#DDE1E6"  # paler slate for non-route edges when a route is shown
COLOR_EDGE_CONGESTED = "#D97706"  # amber
COLOR_EDGE_BLOCKED = "#DC2626"  # red
COLOR_EDGE_ROUTE = config.ACCENT_COLOR
COLOR_EDGE_LAKESIDE = "#A9D3E4"  # pale blue, drawn but not routable
COLOR_EDGE_ROUTE_HALO = "rgba(42, 107, 224, 0.16)"
COLOR_HALO_START = "rgba(14, 159, 110, 0.18)"
COLOR_HALO_CURRENT = "rgba(42, 107, 224, 0.20)"
COLOR_HALO_GOAL = "rgba(29, 37, 48, 0.14)"
COLOR_HALO_LANDMARK = "rgba(75, 163, 199, 0.16)"
COLOR_PLOT_BACKGROUND = "#FAFAF8"
COLOR_LEADER = "rgba(100, 116, 139, 0.35)"

SIZE_NODE_DEFAULT = 13
SIZE_NODE_PATH = 17
SIZE_NODE_ENDPOINT = 22
SIZE_NODE_LANDMARK = 16
SIZE_HALO = 42

WIDTH_EDGE_DEFAULT = 2.0
WIDTH_EDGE_DIMMED = 1.7
WIDTH_EDGE_CONGESTED = 3.5
WIDTH_EDGE_BLOCKED = 2.0
WIDTH_EDGE_ROUTE = 5.0
WIDTH_EDGE_ROUTE_HALO = 11.0
WIDTH_LEADER = 1.0

LABEL_FONT_SIZE = 9
LABEL_MAX_CHARS = 17
LABEL_CHAR_PX = 4.7
LABEL_LINE_PX = 11.7
SCALE_BAR_METRES = 200
LABEL_COLORS = {
    "normal": "#4A5361",
    "path": "#1F4FA8",
    "start": "#0A6B4A",
    "goal": config.INK_COLOR,
    "landmark": "#24698A",
}

# A label box is (x_min, x_max, y_min, y_max) in data coordinates.
_Box = Tuple[float, float, float, float]
_LabelPlacement = Tuple[
    float, float, str, _Box
]  # centre x, centre y, wrapped text, box


def path_edges(path: Optional[Sequence[str]]) -> Set[frozenset]:
    """Convert a node path into a set of unordered edge pairs."""
    if not path or len(path) < 2:
        return set()
    return {frozenset((a, b)) for a, b in zip(path, path[1:], strict=False)}


def _node_role(
    node_id: str,
    start: Optional[str],
    goal: Optional[str],
    path: Optional[Sequence[str]],
) -> str:
    if start is not None and node_id == start:
        return "start"
    if goal is not None and node_id == goal:
        return "goal"
    if path and node_id in path:
        return "path"
    return "normal"


# ---------------------------------------------------------------------------
# Label wrapping and collision-aware placement (render-time only)
# ---------------------------------------------------------------------------
def _wrap_label(name: str, max_chars: int = LABEL_MAX_CHARS) -> str:
    """Wrap a location name to at most ``max_chars`` characters per line."""
    lines: List[str] = []
    current = ""
    for word in name.split():
        tokens = (
            [word]
            if len(word) <= max_chars
            else [word[i : i + max_chars] for i in range(0, len(word), max_chars)]
        )
        for token in tokens:
            if not current:
                current = token
            elif len(current) + 1 + len(token) <= max_chars:
                current = f"{current} {token}"
            else:
                lines.append(current)
                current = token
    if current:
        lines.append(current)
    return "<br>".join(lines) or name


def _label_dimensions(text: str, char_w: float, line_h: float) -> Tuple[float, float]:
    lines = text.split("<br>")
    width = max((len(line) for line in lines), default=0) * char_w
    height = max(len(lines), 1) * line_h
    return float(width), float(height)


def _overlap_area(a: _Box, b: _Box) -> float:
    width = min(a[1], b[1]) - max(a[0], b[0])
    height = min(a[3], b[3]) - max(a[2], b[2])
    return float(width * height) if width > 0 and height > 0 else 0.0


def _segment_intersects_box(
    x1: float, y1: float, x2: float, y2: float, box: _Box
) -> bool:
    """Liang–Barsky segment/box intersection test."""
    xmin, xmax, ymin, ymax = box
    if xmin <= x1 <= xmax and ymin <= y1 <= ymax:
        return True
    if xmin <= x2 <= xmax and ymin <= y2 <= ymax:
        return True
    dx, dy = x2 - x1, y2 - y1
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x1 - xmin), (dx, xmax - x1), (-dy, y1 - ymin), (dy, ymax - y1)):
        if p == 0:
            if q < 0:
                return False
        else:
            r = q / p
            if p < 0:
                t0 = max(t0, r)
            else:
                t1 = min(t1, r)
            if t0 > t1:
                return False
    return True


def _compute_label_anchors(
    campus_map: CampusMap,
    bounds: Tuple[float, float, float, float],
    start: Optional[str] = None,
    goal: Optional[str] = None,
    path: Optional[Sequence[str]] = None,
    display_width: Optional[int] = None,
) -> Dict[str, _LabelPlacement]:
    """Choose a label anchor for every location without moving any node.

    Labels are placed greedily, most important/crowded first. Each candidate
    (top/bottom/left/right/diagonals) is scored by overlap with already
    placed labels, covering other node markers, crossing edges, leaving the
    plot bounds, distance from its node, and a mild preference for placing
    labels away from the campus centroid. Fully deterministic.

    ``display_width`` is the expected plot width in pixels. Label text has a
    fixed pixel size, so a narrower plot needs larger boxes in data units.
    """
    locations = campus_map.sorted_locations()
    if not locations:
        return {}
    by_id = {loc.id: loc for loc in locations}
    min_x, max_x, min_y, max_y = bounds
    x_range = max(max_x - min_x, 1.0)
    y_range = max(max_y - min_y, 1.0)
    scale = max(x_range, y_range)
    char_w = x_range / 160.0
    line_h = y_range / 50.0
    if display_width is not None:
        units_per_px = x_range / max(display_width, 1)
        char_w = LABEL_CHAR_PX * units_per_px
        line_h = LABEL_LINE_PX * units_per_px
    gap_x = x_range * 0.018
    gap_y = y_range * 0.028

    segments: List[Tuple[float, float, float, float]] = []
    for conn in campus_map.connections:
        if conn.source in by_id and conn.destination in by_id:
            a, b = by_id[conn.source], by_id[conn.destination]
            segments.append((a.x, a.y, b.x, b.y))

    centroid_x = sum(loc.x for loc in locations) / len(locations)
    centroid_y = sum(loc.y for loc in locations) / len(locations)

    def _nearest_neighbour_distance(loc) -> float:
        return min(
            (
                math.hypot(loc.x - other.x, loc.y - other.y)
                for other in locations
                if other.id != loc.id
            ),
            default=scale,
        )

    def _priority(loc) -> Tuple[int, float, str]:
        role = _node_role(loc.id, start, goal, path)
        if role in ("start", "goal"):
            rank = 0
        elif role == "path":
            rank = 1
        elif not loc.walkable:
            rank = 2
        else:
            rank = 3
        return (rank, _nearest_neighbour_distance(loc), loc.id)

    placed_boxes: List[_Box] = []
    anchors: Dict[str, _LabelPlacement] = {}

    for loc in sorted(locations, key=_priority):
        text = _wrap_label(loc.name)
        width, height = _label_dimensions(text, char_w, line_h)
        half_w, half_h = width / 2.0, height / 2.0
        candidates = [
            (loc.x, loc.y + half_h + gap_y),  # top
            (loc.x, loc.y - half_h - gap_y),  # bottom
            (loc.x + half_w + gap_x, loc.y),  # right
            (loc.x - half_w - gap_x, loc.y),  # left
            (loc.x + half_w + gap_x, loc.y + half_h + gap_y),  # top-right
            (loc.x - half_w - gap_x, loc.y + half_h + gap_y),  # top-left
            (loc.x + half_w + gap_x, loc.y - half_h - gap_y),  # bottom-right
            (loc.x - half_w - gap_x, loc.y - half_h - gap_y),  # bottom-left
            (loc.x + half_w * 0.55 + gap_x, loc.y + half_h + gap_y),
            (loc.x - half_w * 0.55 - gap_x, loc.y + half_h + gap_y),
            (loc.x + half_w * 0.55 + gap_x, loc.y - half_h - gap_y),
            (loc.x - half_w * 0.55 - gap_x, loc.y - half_h - gap_y),
        ]

        best: Optional[Tuple[float, int, float, float, _Box]] = None
        for index, (cx, cy) in enumerate(candidates):
            box: _Box = (cx - half_w, cx + half_w, cy - half_h, cy + half_h)
            score = math.hypot(cx - loc.x, cy - loc.y) / scale * 3.0

            # Mild preference for labels pointing away from the centroid.
            vx, vy = loc.x - centroid_x, loc.y - centroid_y
            ox, oy = cx - loc.x, cy - loc.y
            v_len = math.hypot(vx, vy)
            o_len = math.hypot(ox, oy)
            if v_len > 0 and o_len > 0:
                score += max(0.0, -(vx * ox + vy * oy) / (v_len * o_len)) * 1.5

            # Penalise leaving the plot bounds.
            overflow_x = max(min_x - box[0], 0.0) + max(box[1] - max_x, 0.0)
            overflow_y = max(min_y - box[2], 0.0) + max(box[3] - max_y, 0.0)
            score += (overflow_x + overflow_y) / 10.0

            box_area = max(width * height, 1.0)
            for placed in placed_boxes:
                area = _overlap_area(box, placed)
                if area > 0:
                    score += 100.0 * (area / box_area) + 10.0

            for other in locations:
                if other.id == loc.id:
                    continue
                if (
                    box[0] - 3.0 <= other.x <= box[1] + 3.0
                    and box[2] - 3.0 <= other.y <= box[3] + 3.0
                ):
                    score += 28.0

            for seg in segments:
                if _segment_intersects_box(seg[0], seg[1], seg[2], seg[3], box):
                    score += 2.5

            ranked = (score, index, cx, cy, box)
            if best is None or ranked[:2] < best[:2]:
                best = ranked

        if best is None:  # candidates is never empty
            raise RuntimeError("label placement found no candidate box")
        _, _, cx, cy, box = best
        anchors[loc.id] = (cx, cy, text, box)
        placed_boxes.append(box)

    return anchors


#: ``(label, colour, symbol)`` rows for a legend drawn outside the figure.
LEGEND_ITEMS = (
    ("Location", COLOR_NODE_DEFAULT, "ring"),
    ("Landmark, not walkable", COLOR_NODE_LANDMARK, "diamond"),
    ("Open", COLOR_EDGE_DEFAULT, "line"),
    ("Congested", COLOR_EDGE_CONGESTED, "line"),
    ("Blocked", COLOR_EDGE_BLOCKED, "dash"),
    ("Route", COLOR_EDGE_ROUTE, "line"),
    ("Lakeside link", COLOR_EDGE_LAKESIDE, "dash"),
)


#: Extra legend rows while replaying a search.
SEARCH_LEGEND_ITEMS = (
    ("Checked", COLOR_NODE_PATH, "ring checked"),
    ("Checking now", COLOR_NODE_PATH, "ring now"),
)


def build_campus_figure(
    campus_map: CampusMap,
    path: Optional[Sequence[str]] = None,
    start: Optional[str] = None,
    goal: Optional[str] = None,
    title: str = "Campus Map",
    compact_labels: bool = False,
    display_width: Optional[int] = None,
    explored: Optional[Sequence[str]] = None,
    current: Optional[str] = None,
) -> go.Figure:
    """Build an interactive Plotly figure of the campus graph.

    Parameters
    ----------
    campus_map:
        The graph to draw. Node coordinates are used exactly as stored;
        only label anchors are computed at render time.
    path:
        Optional ordered node ids to highlight as the selected route.
    start, goal:
        Optional node ids marked as the start and destination.
    title:
        Figure title.
    compact_labels:
        When True, only essential labels are drawn (start, goal, route
        nodes, and non-walkable landmarks such as Campus Lake); every
        other location keeps its marker and hover details but no text
        label. This is the user-selectable compact mode for small
        screens — Streamlit exposes no reliable viewport width to the
        server, so density is never switched automatically. The default
        (False) preserves the full desktop labelling.
    display_width:
        Expected plot width in pixels, used only to space labels when the
        map shares a row with a side panel.
    explored, current:
        Optional search progress: places already checked, and the place
        being checked now. ``current`` alone also highlights one place.
    """
    checked = set(explored or [])
    highlighted = path_edges(path)
    locations = campus_map.sorted_locations()

    # Axis labelling comes from the dataset metadata so the map stays honest about
    # what x/y mean (metres in the local tangent plane for PAF-IAST, arbitrary
    # units for older/test datasets).
    coordinate_units = str((campus_map.meta or {}).get("coordinate_units", ""))
    in_metres = "metre" in coordinate_units or "meter" in coordinate_units
    if in_metres:
        # A scale bar replaces the axes: easier to read, same information.
        x_title = y_title = ""
    else:
        x_title = "X (arbitrary units)"
        y_title = "Y (arbitrary units)"

    # Tight, data-driven plot bounds: pad just enough for wrapped labels and
    # markers at the extremes instead of leaving large empty margins.
    if locations:
        data_min_x = min(loc.x for loc in locations)
        data_max_x = max(loc.x for loc in locations)
        data_min_y = min(loc.y for loc in locations)
        data_max_y = max(loc.y for loc in locations)
    else:
        data_min_x = data_min_y = 0.0
        data_max_x = data_max_y = 1.0
    data_x_range = max(data_max_x - data_min_x, 1.0)
    data_y_range = max(data_max_y - data_min_y, 1.0)
    x_pad = data_x_range * 0.10
    y_pad = data_y_range * 0.10
    plot_min_x, plot_max_x = data_min_x - x_pad, data_max_x + x_pad
    plot_min_y, plot_max_y = data_min_y - y_pad, data_max_y + y_pad
    bounds = (plot_min_x, plot_max_x, plot_min_y, plot_max_y)
    anchors = _compute_label_anchors(
        campus_map,
        bounds,
        start=start,
        goal=goal,
        path=path,
        display_width=display_width,
    )
    # Rendered text runs slightly wider than the estimate used for placement,
    # so leave room for labels at the right edge without moving any label.
    plot_max_x += data_x_range * 0.025

    def _hover_for(loc) -> str:
        description = f"<br>{loc.description}" if loc.description else ""
        source = f"<br>Source: {loc.source}" if getattr(loc, "source", "") else ""
        walkable_text = "Yes" if loc.walkable else "No — landmark only (not routable)"
        return (
            f"<b>{loc.name}</b><br>ID: {loc.id}<br>Category: {loc.category}"
            f"<br>Confidence: {loc.confidence}<br>Walkable: {walkable_text}"
            f"{source}{description}"
        )

    # ---- node markers (separate from labels so anchors can move) ----------
    xs: List[float] = []
    ys: List[float] = []
    colors: List[str] = []
    outlines: List[str] = []
    sizes: List[float] = []
    halo: List[Tuple[float, float, str]] = []
    letters: List[Tuple[float, float, str]] = []
    hover: List[str] = []

    lx: List[float] = []
    ly: List[float] = []
    lhover: List[str] = []

    for loc in locations:
        if loc.id == current:
            halo.append((loc.x, loc.y, COLOR_HALO_CURRENT))
        if not loc.walkable:
            lx.append(loc.x)
            ly.append(loc.y)
            lhover.append(_hover_for(loc))
            halo.append((loc.x, loc.y, COLOR_HALO_LANDMARK))
            continue
        role = _node_role(loc.id, start, goal, path)
        xs.append(loc.x)
        ys.append(loc.y)
        if role == "start":
            colors.append(COLOR_NODE_START)
            outlines.append("white")
            halo.append((loc.x, loc.y, COLOR_HALO_START))
            letters.append((loc.x, loc.y, "A"))
            sizes.append(SIZE_NODE_ENDPOINT)
        elif role == "goal":
            colors.append(COLOR_NODE_GOAL)
            outlines.append("white")
            halo.append((loc.x, loc.y, COLOR_HALO_GOAL))
            letters.append((loc.x, loc.y, "B"))
            sizes.append(SIZE_NODE_ENDPOINT)
        elif loc.id == current:
            colors.append(COLOR_NODE_PATH)
            outlines.append("white")
            sizes.append(SIZE_NODE_ENDPOINT)
        elif loc.id in checked:
            colors.append(COLOR_NODE_CHECKED)
            outlines.append(COLOR_NODE_PATH)
            sizes.append(SIZE_NODE_PATH)
        elif role == "path":
            colors.append("white")
            outlines.append(COLOR_NODE_PATH)
            sizes.append(SIZE_NODE_PATH)
        else:
            colors.append("white")
            outlines.append(COLOR_NODE_DEFAULT)
            sizes.append(SIZE_NODE_DEFAULT)
        hover.append(_hover_for(loc))

    node_trace = go.Scatter(
        x=xs,
        y=ys,
        mode="markers",
        marker=dict(
            color=colors,
            size=sizes,
            line=dict(width=2.0, color=outlines),
        ),
        customdata=hover,
        hovertemplate="%{customdata}<extra></extra>",
        name="Locations",
        showlegend=True,
    )

    # Soft rings and A/B letters mark the endpoints without relying on colour.
    halo_trace = go.Scatter(
        x=[item[0] for item in halo],
        y=[item[1] for item in halo],
        mode="markers",
        marker=dict(size=SIZE_HALO, color=[item[2] for item in halo]),
        hoverinfo="skip",
        showlegend=False,
        name="Marker halo",
    )
    letter_trace = go.Scatter(
        x=[item[0] for item in letters],
        y=[item[1] for item in letters],
        mode="text",
        text=[f"<b>{item[2]}</b>" for item in letters],
        textposition="middle center",
        textfont=dict(size=11, color="white"),
        hoverinfo="skip",
        showlegend=False,
        name="Endpoint letters",
    )

    landmark_trace = go.Scatter(
        x=lx,
        y=ly,
        mode="markers",
        marker=dict(
            color=COLOR_NODE_LANDMARK,
            size=SIZE_NODE_LANDMARK,
            symbol="diamond",
            line=dict(width=1.2, color="white"),
        ),
        customdata=lhover,
        hovertemplate="%{customdata}<extra></extra>",
        name="Landmark (non-walkable)",
        showlegend=bool(lx),
    )

    # Which locations get a text label. Compact mode keeps only the
    # essential ones; all markers/hover data above are unaffected.
    labeled_ids = {loc.id for loc in locations}
    if compact_labels:
        labeled_ids = {loc.id for loc in locations if not loc.walkable} | set(
            path or []
        )
        if start is not None:
            labeled_ids.add(start)
        if goal is not None:
            labeled_ids.add(goal)
        if current is not None:
            labeled_ids.add(current)

    # ---- labels (collision-placed, small consistent type) -----------------
    label_traces: List[go.Scatter] = []
    leader_x: List[Optional[float]] = []
    leader_y: List[Optional[float]] = []
    leader_threshold = max(data_x_range * 0.035, data_y_range * 0.045)
    for loc in locations:
        if loc.id not in labeled_ids:
            continue  # compact mode: marker + hover remain, no text label
        anchor_x, anchor_y, text, box = anchors[loc.id]
        role = _node_role(loc.id, start, goal, path)
        colour_key = "landmark" if not loc.walkable else role
        label_traces.append(
            go.Scatter(
                x=[anchor_x],
                y=[anchor_y],
                mode="text",
                text=[text],
                textposition="middle center",
                textfont=dict(size=LABEL_FONT_SIZE, color=LABEL_COLORS[colour_key]),
                hoverinfo="skip",
                cliponaxis=False,
                showlegend=False,
                name=f"label:{loc.id}",
            )
        )
        if math.hypot(anchor_x - loc.x, anchor_y - loc.y) > leader_threshold:
            # Leader stops at the label-box edge nearest the node.
            edge_x = min(max(loc.x, box[0]), box[1])
            edge_y = min(max(loc.y, box[2]), box[3])
            leader_x.extend([loc.x, edge_x, None])
            leader_y.extend([loc.y, edge_y, None])

    leader_trace = go.Scatter(
        x=leader_x,
        y=leader_y,
        mode="lines",
        line=dict(color=COLOR_LEADER, width=WIDTH_LEADER, dash="dot"),
        hoverinfo="skip",
        showlegend=False,
        name="Label leader lines",
    )

    # ---- edges: base network first, route halo/core last (before nodes) ---
    base_edge_traces: List[go.Scatter] = []
    route_halo_traces: List[go.Scatter] = []
    route_core_traces: List[go.Scatter] = []
    has_route = bool(highlighted)
    for conn in campus_map.sorted_connections():
        loc_a = campus_map.get_location(conn.source)
        loc_b = campus_map.get_location(conn.destination)
        pair = conn.pair

        is_lakeside = not (
            campus_map.get_location(conn.source).walkable
            and campus_map.get_location(conn.destination).walkable
        )
        congested = conn.current_cost > conn.base_cost + 1e-12
        if pair in highlighted:
            style = (
                "route",
                COLOR_EDGE_ROUTE,
                WIDTH_EDGE_ROUTE,
                "solid",
                "Selected route",
            )
        elif is_lakeside:
            # Lakeside sightlines are drawn for context but are not walkable
            # routing edges while the landmark endpoint is non-walkable.
            style = (
                "base",
                COLOR_EDGE_LAKESIDE,
                2.0,
                "dot",
                "Lakeside (non-walkable landmark)",
            )
        elif conn.status == config.STATUS_BLOCKED:
            style = (
                "base",
                COLOR_EDGE_BLOCKED,
                WIDTH_EDGE_BLOCKED,
                "dash",
                "Blocked connection",
            )
        elif congested:
            style = (
                "base",
                COLOR_EDGE_CONGESTED,
                WIDTH_EDGE_CONGESTED,
                "solid",
                "Congested connection",
            )
        elif has_route:
            # Keep non-route edges visible but visually subordinate to the route.
            style = (
                "base",
                COLOR_EDGE_DIMMED,
                WIDTH_EDGE_DIMMED,
                "solid",
                "Open connection",
            )
        else:
            style = (
                "base",
                COLOR_EDGE_DEFAULT,
                WIDTH_EDGE_DEFAULT,
                "solid",
                "Open connection",
            )
        kind, color, width, dash, label = style

        status_text = (
            "blocked"
            if conn.status == config.STATUS_BLOCKED
            else (
                f"congested ({conn.current_cost / conn.base_cost:.1f}x)"
                if congested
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
        if kind == "route":
            route_halo_traces.append(
                go.Scatter(
                    x=[loc_a.x, loc_b.x],
                    y=[loc_a.y, loc_b.y],
                    mode="lines",
                    line=dict(color=COLOR_EDGE_ROUTE_HALO, width=WIDTH_EDGE_ROUTE_HALO),
                    hoverinfo="skip",
                    showlegend=False,
                    name="Selected route halo",
                    legendgroup="Selected route",
                )
            )
            route_core_traces.append(
                go.Scatter(
                    x=[loc_a.x, loc_b.x],
                    y=[loc_a.y, loc_b.y],
                    mode="lines",
                    line=dict(color=color, width=width, dash=dash),
                    hovertemplate=f"{edge_hover}<extra></extra>",
                    showlegend=False,
                    name=label,
                    legendgroup=label,
                )
            )
        else:
            base_edge_traces.append(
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

    # Fixed canvas aspect follows the data aspect ratio so equal-scale axes
    # fill the plot instead of leaving large empty bands. Plotly's responsive
    # scaling (enabled in components.ui.render_map) then shrinks/grows the
    # whole canvas proportionally on smaller screens rather than stretching
    # the axis ranges; compact side/bottom margins reclaim space, while the
    # larger top margin separates the title from the legend row.
    plot_x_range = max(plot_max_x - plot_min_x, 1.0)
    plot_y_range = max(plot_max_y - plot_min_y, 1.0)
    fig_width = 1040
    fig_height = int(
        min(880, max(700, round(130 + 994 * (plot_y_range / plot_x_range))))
    )

    fig = go.Figure(
        data=[
            *base_edge_traces,
            *route_halo_traces,
            *route_core_traces,
            leader_trace,
            halo_trace,
            node_trace,
            letter_trace,
            landmark_trace,
            *label_traces,
            *legend_traces,
        ]
    )
    axis_font = dict(size=11)
    tick_font = dict(size=9)
    fig.update_layout(
        # Left-aligned title + top-right legend share the header band without
        # overlapping on desktop widths.
        title=dict(
            text=title,
            x=0.02,
            xanchor="left",
            font=dict(size=15, color=config.INK_COLOR),
        ),
        font=dict(family=config.FONT_FAMILY, color=config.MUTED_COLOR),
        dragmode="pan",
        hoverlabel=dict(
            bgcolor="white",
            bordercolor=config.LINE_COLOR,
            font=dict(color=config.INK_COLOR, size=12),
            align="left",
        ),
        autosize=True,
        width=fig_width,
        height=fig_height,
        plot_bgcolor=COLOR_PLOT_BACKGROUND,
        paper_bgcolor=COLOR_PLOT_BACKGROUND if in_metres else "white",
        xaxis=dict(
            title=dict(text=x_title, font=axis_font),
            range=[plot_min_x, plot_max_x],
            constrain="domain",  # keep the campus fitted when resized
            tickfont=tick_font,
            showgrid=True,
            gridcolor="#F0F0EC",
            zeroline=False,
        ),
        yaxis=dict(
            title=dict(text=y_title, font=axis_font),
            range=[plot_min_y, plot_max_y],
            constrain="domain",
            tickfont=tick_font,
            showgrid=True,
            gridcolor="#F0F0EC",
            zeroline=False,
            scaleanchor="x",
            scaleratio=1,
        ),
        margin=dict(l=30, r=16, t=92 if title else 48, b=38),
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            bgcolor="rgba(255,255,255,0)",
            font=dict(size=10),
        ),
        hovermode="closest",
    )
    if in_metres:
        fig.update_xaxes(showticklabels=False)
        fig.update_yaxes(showticklabels=False)
        _add_scale_bar(fig, plot_min_x + x_pad * 0.4, plot_min_y + y_pad * 0.35)
    return fig


def _add_scale_bar(fig: go.Figure, x: float, y: float) -> None:
    """Draw a scale bar in data units, so it stays correct when zooming."""
    fig.add_shape(
        type="line",
        x0=x,
        x1=x + SCALE_BAR_METRES,
        y0=y,
        y1=y,
        line=dict(color=config.MUTED_COLOR, width=2),
    )
    fig.add_annotation(
        x=x,
        y=y,
        text=f"≈ {SCALE_BAR_METRES} m",
        showarrow=False,
        xanchor="left",
        yanchor="bottom",
        font=dict(size=10, color=config.MUTED_COLOR),
    )


def render_campus_map(**kwargs) -> go.Figure:
    """Convenience wrapper used by the UI (kept intentionally thin)."""
    return build_campus_figure(**kwargs)
