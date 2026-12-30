"""Tests for campus-map rendering: labels, route prominence, and layout.

These tests exercise the Plotly figure builder only. They assert that the
render-time improvements (wrapped collision-placed labels, halo+core route
highlight, compact aspect-following layout) are present while the dataset
itself is unchanged.
"""

from __future__ import annotations

from visualization.map_view import (
    LABEL_FONT_SIZE,
    _compute_label_anchors,
    _overlap_area,
    _wrap_label,
    build_campus_figure,
)

ROUTE = [
    "main_gate",
    "admin_block",
    "smart_classroom_complex",
    "library",
    "sino_pak_ai_center",
    "oric",
    "technology_park_fitp",
]


def _traces_named(fig, name):
    return [trace for trace in fig.data if trace.name == name]


def test_labels_are_separate_small_and_cover_every_location(real_map):
    fig = build_campus_figure(real_map, path=ROUTE, start="main_gate", goal=ROUTE[-1])
    label_traces = [t for t in fig.data if (t.name or "").startswith("label:")]

    assert len(label_traces) == real_map.location_count == 29
    assert all(trace.mode == "text" for trace in label_traces)
    assert all(trace.textfont.size == LABEL_FONT_SIZE == 9 for trace in label_traces)

    rendered = {
        " ".join(str(trace.text[0]).replace("<br>", " ").split())
        for trace in label_traces
    }
    expected = {loc.name for loc in real_map.sorted_locations()}
    assert rendered == expected


def _label_ids(fig):
    return {
        trace.name.split(":", 1)[1]
        for trace in fig.data
        if (trace.name or "").startswith("label:")
    }


def test_compact_labels_keep_only_essential_labels(real_map):
    fig = build_campus_figure(
        real_map,
        path=ROUTE,
        start="main_gate",
        goal=ROUTE[-1],
        compact_labels=True,
    )

    # Route nodes (incl. start/goal) plus the non-walkable landmark.
    assert _label_ids(fig) == set(ROUTE) | {"campus_lake"}
    assert len(_label_ids(fig)) < real_map.location_count

    # Every location still has its marker + hover data.
    locations = _traces_named(fig, "Locations")[0]
    landmarks = _traces_named(fig, "Landmark (non-walkable)")[0]
    assert len(locations.customdata) == 28
    assert len(landmarks.customdata) == 1


def test_compact_labels_without_route_keep_endpoints_and_landmark(real_map):
    fig = build_campus_figure(
        real_map, start="main_gate", goal="library", compact_labels=True
    )
    assert _label_ids(fig) == {"main_gate", "library", "campus_lake"}


def test_full_labels_remain_the_default(real_map):
    fig = build_campus_figure(real_map, path=ROUTE, start="main_gate", goal=ROUTE[-1])
    assert len(_label_ids(fig)) == real_map.location_count


def test_label_wrapping_keeps_lines_short():
    wrapped = _wrap_label("Faculty of Computing, Art, Architecture & Design (FCAAD)")
    lines = wrapped.split("<br>")
    assert len(lines) >= 3
    assert all(len(line) <= 17 for line in lines)
    assert " ".join(lines).split() == (
        "Faculty of Computing, Art, Architecture & Design (FCAAD)".split()
    )


def test_label_anchors_do_not_overlap(real_map):
    fig = build_campus_figure(real_map, path=ROUTE, start="main_gate", goal=ROUTE[-1])
    bounds = (
        fig.layout.xaxis.range[0],
        fig.layout.xaxis.range[1],
        fig.layout.yaxis.range[0],
        fig.layout.yaxis.range[1],
    )
    anchors = _compute_label_anchors(
        real_map, bounds, start="main_gate", goal=ROUTE[-1], path=ROUTE
    )
    assert len(anchors) == 29
    ids = sorted(anchors)
    for i, left_id in enumerate(ids):
        # Anchors are render offsets only: every label stays near its node
        # rather than the node coordinate being moved.
        loc = real_map.get_location(left_id)
        cx, cy, _, _ = anchors[left_id]
        assert abs(cx - loc.x) < 250
        assert abs(cy - loc.y) < 200
        for right_id in ids[i + 1 :]:
            overlap = _overlap_area(anchors[left_id][3], anchors[right_id][3])
            assert overlap == 0, (left_id, right_id, overlap)


def test_route_is_halo_plus_core_drawn_before_nodes(real_map):
    fig = build_campus_figure(real_map, path=ROUTE, start="main_gate", goal=ROUTE[-1])
    names = [trace.name for trace in fig.data]

    halo = _traces_named(fig, "Selected route halo")
    core = [t for t in _traces_named(fig, "Selected route") if t.line.width == 5.0]
    assert len(halo) == len(ROUTE) - 1
    assert len(core) == len(ROUTE) - 1
    assert all(trace.line.width > core[0].line.width for trace in halo)
    assert "rgba(" in halo[0].line.color and "0.16" in halo[0].line.color

    # Halo then core for the (first) route edge, both before the node markers;
    # non-route base edges are still drawn underneath.
    first_core = names.index("Selected route")
    assert names.index("Selected route halo") < first_core
    assert first_core < names.index("Locations")
    assert _traces_named(fig, "Open connection")  # base network not hidden


def test_layout_is_compact_and_bounded(real_map):
    fig = build_campus_figure(real_map)
    assert 700 <= fig.layout.height <= 880
    assert fig.layout.width == 1040  # fixed aspect canvas for responsive scaling
    margin = fig.layout.margin
    assert margin.l <= 36 and margin.r <= 24 and margin.t <= 98 and margin.b <= 45

    x_range = fig.layout.xaxis.range
    y_range = fig.layout.yaxis.range
    # Tight padding around the 950x710 m data extent (not huge empty bands).
    assert 1000 < (x_range[1] - x_range[0]) < 1250
    assert 750 < (y_range[1] - y_range[0]) < 1000
    assert fig.layout.yaxis.scaleanchor == "x"
    assert fig.layout.yaxis.scaleratio == 1


def test_dataset_coordinates_unchanged_by_rendering(real_map):
    before = {loc.id: (loc.x, loc.y) for loc in real_map.sorted_locations()}
    build_campus_figure(real_map, path=ROUTE, start="main_gate", goal=ROUTE[-1])
    after = {loc.id: (loc.x, loc.y) for loc in real_map.sorted_locations()}
    assert before == after
    assert real_map.location_count == 29
    assert real_map.connection_count == 43


def test_labels_do_not_overlap_beside_a_side_panel(real_map):
    """A narrower plot needs more label room; none may collide at panel width."""
    fig = build_campus_figure(real_map)
    bounds = (*fig.layout.xaxis.range, *fig.layout.yaxis.range)
    anchors = _compute_label_anchors(
        real_map, bounds, start="main_gate", goal="library", display_width=680
    )
    boxes = [placement[3] for placement in anchors.values()]
    for index, box in enumerate(boxes):
        assert all(_overlap_area(box, other) == 0 for other in boxes[index + 1 :])


def test_endpoints_are_marked_by_letter_not_only_colour(real_map):
    fig = build_campus_figure(real_map, path=ROUTE, start=ROUTE[0], goal=ROUTE[-1])
    letters = _traces_named(fig, "Endpoint letters")[0]
    assert sorted(letters.text) == ["<b>A</b>", "<b>B</b>"]
