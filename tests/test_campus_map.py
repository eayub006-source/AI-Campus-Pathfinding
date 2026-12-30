"""Tests for CampusMap loading, validation, queries, and updates."""

from __future__ import annotations

import pytest

from core.campus_map import CampusMap, CampusMapError
from core.models import Connection, Location


# ---------------------------------------------------------------------------
# Loading the real dataset
# ---------------------------------------------------------------------------
def test_load_real_dataset(real_map):
    assert real_map.location_count >= 10
    assert real_map.connection_count >= 10
    assert real_map.blocked_connection_count == 0


def test_real_dataset_is_connected(real_map):
    """Every location is reachable from the first location."""
    ids = real_map.location_ids()
    adjacency = {node: [] for node in ids}
    for conn in real_map.connections:
        adjacency[conn.source].append(conn.destination)
        adjacency[conn.destination].append(conn.source)
    seen, stack = set(), [ids[0]]
    while stack:
        node = stack.pop()
        if node in seen:
            continue
        seen.add(node)
        stack.extend(adjacency[node])
    assert seen == set(ids)


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------
def _valid_data():
    return {
        "meta": {"directed": False},
        "locations": [
            {"id": "a", "name": "A", "x": 0.0, "y": 0.0},
            {"id": "b", "name": "B", "x": 1.0, "y": 0.0},
        ],
        "connections": [
            {"source": "a", "destination": "b", "base_cost": 1.0, "status": "open"}
        ],
    }


@pytest.mark.parametrize(
    "mutate, expected",
    [
        (
            lambda d: d["locations"].append({"id": "a", "name": "Dup", "x": 0, "y": 0}),
            "duplicate location id",
        ),
        (lambda d: d["connections"][0].update({"source": "zzz"}), "unknown location"),
        (lambda d: d["connections"][0].update({"base_cost": -1.0}), "non-negative"),
        (lambda d: d["connections"][0].update({"status": "weird"}), "status"),
        (lambda d: d.update({"locations": []}), "non-empty"),
        (
            lambda d: d["connections"].append(
                {"source": "a", "destination": "b", "base_cost": 2.0}
            ),
            "duplicate connection",
        ),
        (lambda d: d["meta"].update({"directed": True}), "undirected"),
    ],
)
def test_invalid_data_is_rejected(mutate, expected):
    data = _valid_data()
    mutate(data)
    errors = CampusMap.validate_data(data)
    assert any(expected in error for error in errors), errors
    with pytest.raises(CampusMapError):
        CampusMap.from_dict(data)


def test_malformed_json_raises(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{ not valid json", encoding="utf-8")
    with pytest.raises(CampusMapError):
        CampusMap.from_json(bad)


def test_missing_file_raises(tmp_path):
    with pytest.raises(CampusMapError):
        CampusMap.from_json(tmp_path / "missing.json")


def test_empty_graph_data_raises():
    with pytest.raises(CampusMapError):
        CampusMap.from_dict({"locations": [], "connections": []})


# ---------------------------------------------------------------------------
# Undirected behaviour
# ---------------------------------------------------------------------------
def test_graph_is_undirected(sample_graph):
    assert sample_graph.edge_cost("S", "A") == sample_graph.edge_cost("A", "S")
    assert dict(sample_graph.neighbors("A"))["S"] == 3.0


def test_block_is_bidirectional(sample_graph):
    sample_graph.block_connection("S", "A")
    assert sample_graph.is_blocked("S", "A")
    assert sample_graph.is_blocked("A", "S")
    assert sample_graph.edge_cost("A", "S") is None


# ---------------------------------------------------------------------------
# Queries and updates
# ---------------------------------------------------------------------------
def test_add_and_remove_location():
    cmap = CampusMap(
        locations=[Location("a", "A"), Location("b", "B")],
        connections=[Connection("a", "b", 1.0)],
    )
    cmap.add_location(Location("c", "C", x=2.0, y=0.0))
    assert cmap.has_location("c")
    cmap.add_connection(Connection("b", "c", 1.0))
    cmap.remove_location("b")
    assert not cmap.has_location("b")
    assert all("b" not in c.pair for c in cmap.connections)


def test_update_location_rename(real_map):
    updated = real_map.update_location("main_gate", name="Main Gate (North)")
    assert updated.name == "Main Gate (North)"
    assert real_map.get_location("main_gate").name == "Main Gate (North)"


def test_add_duplicate_location_raises():
    cmap = CampusMap(locations=[Location("a", "A")])
    with pytest.raises(CampusMapError):
        cmap.add_location(Location("a", "A2"))


def test_remove_missing_connection_raises(sample_graph):
    with pytest.raises(CampusMapError):
        sample_graph.remove_connection("S", "B")


def test_get_unknown_location_raises(real_map):
    with pytest.raises(CampusMapError):
        real_map.get_location("does_not_exist")


# ---------------------------------------------------------------------------
# Round-trip
# ---------------------------------------------------------------------------
def test_save_and_reload_round_trip(real_map, tmp_path):
    out = tmp_path / "roundtrip.json"
    real_map.save(out)
    reloaded = CampusMap.from_json(out)
    assert reloaded.location_count == real_map.location_count
    assert reloaded.connection_count == real_map.connection_count
