"""Shared pytest fixtures for the AI-Campus-Pathfinding test suite."""

from __future__ import annotations

import json

import pytest

import config
from core.campus_map import CampusMap
from core.models import Connection, Location


@pytest.fixture
def sample_graph() -> CampusMap:
    """A graph where BFS and Dijkstra choose *different* optimal paths.

    S --3-- A --3-- B --4-- G      (3 edges, total cost 10)
    S ----------100------------ G   (1 edge,  total cost 100)

    BFS minimises edge count -> S -> G.
    Dijkstra/A* minimise cost -> S -> A -> B -> G.
    All costs are >= the straight-line distances, so the Euclidean heuristic
    stays admissible.
    """
    locations = [
        Location("S", "Start", x=0.0, y=0.0),
        Location("A", "A", x=3.0, y=0.0),
        Location("B", "B", x=6.0, y=0.0),
        Location("G", "Goal", x=10.0, y=0.0),
    ]
    connections = [
        Connection("S", "A", 3.0),
        Connection("A", "B", 3.0),
        Connection("B", "G", 4.0),
        Connection("S", "G", 100.0),
    ]
    return CampusMap(locations=locations, connections=connections)


@pytest.fixture
def disconnected_graph() -> CampusMap:
    """A graph with two components: S-A and G-B (G unreachable from S)."""
    locations = [
        Location("S", "Start", x=0.0, y=0.0),
        Location("A", "A", x=1.0, y=0.0),
        Location("G", "Goal", x=5.0, y=5.0),
        Location("B", "B", x=6.0, y=5.0),
    ]
    connections = [
        Connection("S", "A", 1.0),
        Connection("G", "B", 1.0),
    ]
    return CampusMap(locations=locations, connections=connections)


@pytest.fixture
def real_map() -> CampusMap:
    """The real simulated campus dataset shipped with the project."""
    return CampusMap.from_json(config.CAMPUS_MAP_PATH)


@pytest.fixture(autouse=True)
def _isolated_history_db(tmp_path, monkeypatch):
    """Keep the SQLite history store out of the repository during tests.

    The app resolves ``ROUTE_HISTORY_DB_PATH`` from the environment, so setting
    it here isolates AppTest runs (and any default-store usage) in a temp dir.
    """
    monkeypatch.setenv("ROUTE_HISTORY_DB_PATH", str(tmp_path / "test_history.db"))


def write_map(path, data) -> str:
    """Write a raw map dictionary to a JSON file and return its path."""
    path.write_text(json.dumps(data), encoding="utf-8")
    return str(path)
