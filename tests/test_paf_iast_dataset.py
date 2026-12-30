"""PAF-IAST dataset tests: provenance, landmark handling, and routing.

These tests pin the approved dataset contract:

- 29 locations / 43 connections, 28 walkable + Campus Lake landmark;
- only Campus Lake is ``verified``, everything else is ``approximate``;
- the lake is drawn but never routable;
- BFS/Dijkstra/A* agree on cost for the weighted algorithms;
- isolating a leaf location makes it genuinely unreachable.
"""

from __future__ import annotations

import pytest

from algorithms.astar import AStarPathfinder
from algorithms.bfs import BFSPathfinder
from algorithms.dijkstra import DijkstraPathfinder
from core.campus_map import CampusMap, CampusMapError
from services.route_service import RouteService

ALL_ALGORITHMS = [BFSPathfinder, DijkstraPathfinder, AStarPathfinder]


def test_dataset_counts_and_meta(real_map):
    assert real_map.location_count == 29
    assert real_map.connection_count == 43
    assert len(real_map.walkable_location_ids()) == 28
    assert "PAF-IAST" in real_map.meta["name"]
    assert "approximate" in real_map.meta["name"]
    assert real_map.meta["coordinate_units"] == "metres_local_tangent_plane"
    assert real_map.meta["directed"] is False


def test_only_campus_lake_is_verified(real_map):
    verified = [
        loc.id for loc in real_map.sorted_locations() if loc.confidence == "verified"
    ]
    assert verified == ["campus_lake"]
    approximate = [
        loc for loc in real_map.sorted_locations() if loc.confidence == "approximate"
    ]
    assert len(approximate) == 28
    assert all(loc.source for loc in real_map.sorted_locations())
    assert all(
        loc.latitude is not None and loc.longitude is not None
        for loc in real_map.sorted_locations()
    )
    assert all(
        c.confidence == "approximate" and c.evidence for c in real_map.connections
    )


def test_campus_lake_is_non_walkable_landmark(real_map):
    lake = real_map.get_location("campus_lake")
    assert lake.walkable is False
    assert lake.category == "landmark"
    assert "campus_lake" not in real_map.walkable_location_ids()
    assert real_map.neighbors("campus_lake") == []
    assert all("campus_lake" != n for n, _ in real_map.neighbors("library"))
    assert real_map.edge_cost("library", "campus_lake") is None


def test_walkable_graph_is_connected(real_map):
    """All 28 walkable locations are reachable without the lake."""
    ids = set(real_map.walkable_location_ids())
    seen, stack = set(), ["main_gate"]
    while stack:
        node = stack.pop()
        if node in seen:
            continue
        seen.add(node)
        stack.extend(n for n, _ in real_map.neighbors(node))
    assert seen == ids


@pytest.mark.parametrize("finder", ALL_ALGORITHMS)
def test_algorithms_reject_lake_endpoint(real_map, finder):
    with pytest.raises(CampusMapError):
        finder(real_map).find_path("main_gate", "campus_lake")
    with pytest.raises(CampusMapError):
        finder(real_map).find_path("campus_lake", "library")


def test_route_service_excludes_and_rejects_landmark(real_map):
    service = RouteService(real_map)
    assert "campus_lake" not in service.location_names()
    errors = service.validate_selection("main_gate", "campus_lake")
    assert any("landmark" in e for e in errors)
    result = service.compute_route("campus_lake", "library", "Dijkstra")
    assert not result.found
    assert "landmark" in result.message


@pytest.mark.parametrize(
    "start, goal",
    [
        ("main_gate", "technology_park_fitp"),
        ("main_gate", "girls_hostel"),
        ("library", "cafeteria"),
        ("parking_area", "library"),
        ("boys_hostel", "football_ground"),
        ("c_agriculture_food", "main_gate"),
    ],
)
def test_weighted_algorithms_agree_on_real_campus(real_map, start, goal):
    dijkstra = DijkstraPathfinder(real_map).find_path(start, goal)
    astar = AStarPathfinder(real_map).find_path(start, goal)
    assert dijkstra.found and astar.found
    assert astar.total_cost == pytest.approx(dijkstra.total_cost)
    assert astar.explored_nodes <= dijkstra.explored_nodes
    assert "campus_lake" not in dijkstra.path
    assert "campus_lake" not in astar.path
    for a, b in zip(dijkstra.path, dijkstra.path[1:], strict=False):
        assert real_map.edge_cost(a, b) is not None


def test_bfs_fewest_edges_on_real_campus(real_map):
    result = BFSPathfinder(real_map).find_path("main_gate", "technology_park_fitp")
    assert result.found
    assert result.path[0] == "main_gate"
    assert result.path[-1] == "technology_park_fitp"
    assert result.edge_count == 6
    assert "campus_lake" not in result.path


@pytest.mark.parametrize("finder", ALL_ALGORITHMS)
def test_unreachable_leaf_destination(real_map, finder):
    """Blocking a leaf location's only edge makes it unreachable."""
    real_map.block_connection("main_gate", "transport_office")
    result = finder(real_map).find_path("main_gate", "transport_office")
    assert not result.found
    assert result.path == []
    assert "unreachable" in result.message.lower()


def test_invalid_confidence_and_latitude_rejected():
    base = {
        "meta": {"directed": False},
        "locations": [
            {"id": "a", "name": "A", "x": 0.0, "y": 0.0, "confidence": "surveyed"},
            {"id": "b", "name": "B", "x": 1.0, "y": 0.0, "latitude": 999.0},
        ],
        "connections": [{"source": "a", "destination": "b", "base_cost": 1.0}],
    }
    errors = CampusMap.validate_data(base)
    assert any("confidence" in e for e in errors)
    assert any("latitude" in e for e in errors)


def test_edge_costs_cover_straight_line_distance(real_map):
    """Admissibility invariant: every edge cost >= straight-line distance.

    This is what makes the Euclidean A* heuristic admissible (hence
    optimal) on this dataset — the guarantee the Algorithm Lab's heuristic
    comparison labels rely on. The builder enforces it at generation time
    (`tools/build_campus_map.py --check`); this guards the shipped JSON.
    """
    import math

    for conn in real_map.sorted_connections():
        a = real_map.get_location(conn.source)
        b = real_map.get_location(conn.destination)
        straight = math.hypot(b.x - a.x, b.y - a.y)
        assert conn.base_cost + 1e-9 >= straight, (conn.source, conn.destination)


def test_lake_is_never_a_routing_neighbour(real_map):
    """Context edges to Campus Lake must never enter the routable graph."""
    for node_id in real_map.walkable_location_ids():
        neighbour_ids = {nid for nid, _cost in real_map.neighbors(node_id)}
        assert "campus_lake" not in neighbour_ids


def test_every_location_has_provenance_and_valid_coordinates(real_map):
    """Shipped locations carry finite coordinates and a named source."""
    import math

    for loc in real_map.locations.values():
        assert math.isfinite(loc.x) and math.isfinite(loc.y)
        assert loc.latitude is not None and -90.0 <= loc.latitude <= 90.0
        assert loc.longitude is not None and -180.0 <= loc.longitude <= 180.0
        assert loc.confidence in {"verified", "approximate"}
        assert loc.source.strip(), loc.id


def test_all_walkable_locations_are_offered_as_endpoints(real_map):
    """Every walkable location is selectable; landmarks never are."""
    from services.route_service import RouteService

    offered = set(RouteService(real_map).location_names())
    assert offered == set(real_map.walkable_location_ids())
    assert "campus_lake" not in offered
