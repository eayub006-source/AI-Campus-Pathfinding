"""Tests for the shared result-interface adapter."""

from __future__ import annotations

import pytest

from core.models import RouteResult
from core.route_record import RouteRecord
from services.history_store import SQLiteHistoryStore
from services.result_adapter import (
    normalize_standard_dict,
    record_from_any,
    standard_to_result,
)
from services.route_history import RouteHistory

STANDARD = {
    "algorithm": "A*",
    "source": "Main Gate",
    "destination": "Library",
    "path": ["main_gate", "library"],
    "total_cost": 12.5,
    "execution_time": 0.75,
    "explored_nodes": 4,
    "success": True,
}


def test_normalize_standard_dict():
    normalized = normalize_standard_dict(STANDARD)
    assert normalized["algorithm"] == "A*"
    assert normalized["source"] == "Main Gate"
    assert normalized["destination"] == "Library"
    assert normalized["execution_time_ms"] == pytest.approx(0.75)
    assert normalized["found"] is True
    assert normalized["edge_count"] == 1


def test_normalize_legacy_dict():
    legacy = {
        "algorithm": "BFS",
        "start": "main_gate",
        "goal": "library",
        "path": ["main_gate", "library"],
        "found": True,
        "execution_time_ms": 0.2,
    }
    normalized = normalize_standard_dict(legacy)
    assert normalized["source"] == "main_gate"
    assert normalized["destination"] == "library"
    assert normalized["execution_time_ms"] == pytest.approx(0.2)


def test_standard_to_result():
    result = standard_to_result(STANDARD)
    assert isinstance(result, RouteResult)
    assert result.algorithm == "A*"
    assert result.start == "Main Gate"
    assert result.goal == "Library"
    assert result.found is True
    assert result.execution_time_ms == pytest.approx(0.75)


def test_record_from_route_result():
    result = RouteResult(
        algorithm="Dijkstra",
        start="main_gate",
        goal="library",
        found=True,
        path=["main_gate", "library"],
        total_cost=9.0,
        edge_count=1,
        explored_nodes=3,
        execution_time_ms=0.1,
    )
    record = record_from_any(result)
    assert record.algorithm == "Dijkstra"
    assert record.source_id == "main_gate"
    assert record.found is True


def test_record_from_standard_dict():
    record = record_from_any(STANDARD)
    assert record.algorithm == "A*"
    assert record.source_id == "Main Gate"
    assert record.destination_id == "Library"
    assert record.execution_time_ms == pytest.approx(0.75)


def test_record_from_any_rejects_unknown_type():
    with pytest.raises(TypeError):
        record_from_any("not a result")


def test_history_record_any_accepts_dict(tmp_path):
    history = RouteHistory(store=SQLiteHistoryStore(tmp_path / "any.db"))
    history.record_any(STANDARD, search_id="std-1")
    history.record_any(
        RouteResult(
            algorithm="BFS",
            start="main_gate",
            goal="library",
            found=True,
            path=["main_gate", "library"],
            total_cost=1.0,
            edge_count=1,
            explored_nodes=2,
            execution_time_ms=0.05,
        ),
        search_id="res-1",
    )
    assert history.count() == 2
    assert {record.algorithm for record in history.store.all()} == {"A*", "BFS"}
