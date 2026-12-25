"""Tests for the Route History model, storage backends, and service."""

from __future__ import annotations

import json

import pandas as pd
import pytest

from core.campus_map import CampusMap
from core.environment import EnvironmentSimulator
from core.models import RouteResult
from core.route_record import RouteRecord
from services.history_store import (
    InMemoryHistoryStore,
    SQLiteHistoryStore,
    create_history_store,
)
from services.route_history import RouteHistory, RouteHistoryError
from services.route_service import RouteService


# ---------------------------------------------------------------------------
# Fixtures / helpers
# ---------------------------------------------------------------------------
def _result(
    algorithm="Dijkstra",
    start="main_gate",
    goal="technology_park_fitp",
    found=True,
    path=None,
    cost=11.07,
    edges=4,
    explored=6,
    time_ms=0.42,
    message="ok",
):
    return RouteResult(
        algorithm=algorithm,
        start=start,
        goal=goal,
        found=found,
        path=path if path is not None else [start, goal],
        total_cost=cost,
        edge_count=edges,
        explored_nodes=explored,
        execution_time_ms=time_ms,
        message=message,
    )


@pytest.fixture
def history(tmp_path) -> RouteHistory:
    return RouteHistory(store=SQLiteHistoryStore(tmp_path / "history.db"))


@pytest.fixture
def populated(history) -> RouteHistory:
    history.record(
        _result("Dijkstra", "main_gate", "technology_park_fitp", cost=1189.3),
        campus_map=None,
        environment={"blocked": [], "congested": []},
        search_id="id-1",
        timestamp="2026-12-20T10:00:00+00:00",
    )
    history.record(
        _result("BFS", "main_gate", "library", cost=8.5, edges=3, explored=9),
        search_id="id-2",
        timestamp="2026-12-21T11:30:00+00:00",
    )
    history.record(
        _result("A*", "boys_hostel", "football_ground", cost=15.2),
        search_id="id-3",
        timestamp="2026-12-22T09:15:00+00:00",
    )
    history.record(
        _result("Dijkstra", "parking_area", "library", found=False, path=[]),
        search_id="id-4",
        timestamp="2026-12-23T14:00:00+00:00",
    )
    return history


# ---------------------------------------------------------------------------
# RouteRecord
# ---------------------------------------------------------------------------
def test_record_from_result_maps_fields(real_map):
    result = _result(goal="library", path=["main_gate", "admin_block", "smart_classroom_complex", "library"])
    record = RouteRecord.from_result(result, campus_map=real_map)

    assert record.algorithm == "Dijkstra"
    assert record.source_id == "main_gate"
    assert record.source_name == "Main Gate"
    assert record.destination_id == "library"
    assert record.destination_name == "Library"
    assert record.found is True
    assert record.path == ["main_gate", "admin_block", "smart_classroom_complex", "library"]
    assert record.path_names == ["Main Gate", "Administration Block", "Smart Classroom Complex", "Library"]
    assert record.total_cost == pytest.approx(11.07)
    assert record.edge_count == 4
    assert record.explored_nodes == 6
    assert record.execution_time_ms == pytest.approx(0.42)
    assert record.search_id  # generated
    assert record.timestamp  # generated


def test_search_ids_are_unique():
    a = RouteRecord.from_result(_result())
    b = RouteRecord.from_result(_result())
    assert a.search_id != b.search_id


def test_to_dict_and_from_dict_round_trip():
    record = RouteRecord.from_result(_result(), search_id="abc", timestamp="2026-12-20T10:00:00+00:00")
    restored = RouteRecord.from_dict(record.to_dict())
    assert restored == record


def test_from_dict_accepts_shared_interface_aliases():
    data = {
        "search_id": "x",
        "timestamp": "2026-12-20T10:00:00+00:00",
        "algorithm": "A*",
        "source": "main_gate",
        "destination": "library",
        "success": True,
        "path": ["main_gate", "library"],
        "total_cost": 5.0,
        "execution_time": 0.2,
    }
    record = RouteRecord.from_dict(data)
    assert record.source_id == "main_gate"
    assert record.destination_id == "library"
    assert record.found is True
    assert record.execution_time_ms == pytest.approx(0.2)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d.update({"search_id": ""}),
        lambda d: d.update({"timestamp": "not-a-date"}),
        lambda d: d.update({"algorithm": ""}),
        lambda d: d.update({"source": ""}),
        lambda d: d.update({"total_cost": -1}),
        lambda d: d.update({"edge_count": "four"}),
        lambda d: d.update({"path": "main_gate->library"}),
    ],
)
def test_from_dict_rejects_invalid_data(mutate):
    record = RouteRecord.from_result(_result())
    data = record.to_dict()
    mutate(data)
    with pytest.raises(ValueError):
        RouteRecord.from_dict(data)


def test_matches_search():
    record = RouteRecord.from_result(
        _result(path=["main_gate", "library"]), search_id="s"
    )
    assert record.matches_search("main gate")
    assert record.matches_search("Dijkstra")
    assert not record.matches_search("cafeteria")


# ---------------------------------------------------------------------------
# Storage backends
# ---------------------------------------------------------------------------
def test_sqlite_persists_across_instances(tmp_path):
    path = tmp_path / "persist.db"
    store = SQLiteHistoryStore(path)
    record = RouteRecord.from_result(_result(), search_id="persist-1")
    store.add(record)

    reopened = SQLiteHistoryStore(path)
    assert reopened.count() == 1
    assert reopened.all()[0].search_id == "persist-1"


def test_in_memory_store():
    store = InMemoryHistoryStore()
    store.add(RouteRecord.from_result(_result(), search_id="m1"))
    store.add(RouteRecord.from_result(_result(), search_id="m2"))
    assert store.count() == 2
    assert store.clear() == 2
    assert store.count() == 0


def test_factory_uses_sqlite_by_default(tmp_path, monkeypatch):
    monkeypatch.delenv("ROUTE_HISTORY_DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    store = create_history_store(path=tmp_path / "factory.db")
    assert isinstance(store, SQLiteHistoryStore)


# ---------------------------------------------------------------------------
# RouteHistory service
# ---------------------------------------------------------------------------
def test_record_and_count(history):
    history.record(_result(), search_id="r1")
    assert history.count() == 1
    assert history.get("r1") is not None
    assert history.get("missing") is None


def test_summary_counts(populated):
    assert populated.summary() == {"total": 4, "found": 3, "failed": 1}


def test_filter_by_algorithm(populated):
    records = populated.list_records(algorithm="Dijkstra")
    assert len(records) == 2
    assert all(r.algorithm == "Dijkstra" for r in records)


def test_filter_by_source_and_destination(populated):
    assert len(populated.list_records(source="main_gate")) == 2
    assert len(populated.list_records(source="Main Gate")) == 2  # by name
    assert len(populated.list_records(destination="library")) == 2
    assert len(populated.list_records(source="boys_hostel", destination="football_ground")) == 1


def test_filter_by_date_range(populated):
    records = populated.list_records(start_date="2026-12-21", end_date="2026-12-22")
    assert len(records) == 2
    assert {r.search_id for r in records} == {"id-2", "id-3"}


def test_search_query(populated):
    records = populated.list_records(search="library")
    assert len(records) == 2


def test_clear_removes_all(populated):
    assert populated.clear() == 4
    assert populated.count() == 0
    assert populated.list_records() == []


def test_export_csv_and_json(populated, tmp_path):
    csv_path = populated.export_csv(tmp_path / "history.csv")
    frame = pd.read_csv(csv_path)
    assert len(frame) == 4
    assert {
        "search_id",
        "timestamp",
        "algorithm",
        "source",
        "destination",
        "found",
        "path",
        "total_cost",
        "execution_time_ms",
    }.issubset(frame.columns)

    json_path = populated.export_json(tmp_path / "history.json")
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert len(payload) == 4
    assert payload[0]["search_id"]


def test_to_dataframe_empty(history):
    frame = history.to_dataframe()
    assert isinstance(frame, pd.DataFrame)
    assert frame.empty


# ---------------------------------------------------------------------------
# Integration with RouteService
# ---------------------------------------------------------------------------
def test_route_service_records_success(real_map, tmp_path):
    history = RouteHistory(store=SQLiteHistoryStore(tmp_path / "svc.db"))
    service = RouteService(real_map, history=history)

    result = service.compute_route("main_gate", "technology_park_fitp", "Dijkstra")
    assert result.found
    assert history.count() == 1
    record = history.store.all()[0]
    assert record.algorithm == "Dijkstra"
    assert record.source_id == "main_gate"
    assert record.destination_id == "technology_park_fitp"
    assert record.found is True
    assert record.total_cost == pytest.approx(result.total_cost)


def test_route_service_records_unreachable(real_map, tmp_path):
    """A valid selection with no route is still recorded with found=False."""
    history = RouteHistory(store=SQLiteHistoryStore(tmp_path / "svc.db"))
    service = RouteService(real_map, history=history)
    real_map.block_connection("main_gate", "admin_block")
    real_map.block_connection("main_gate", "parking_area")
    real_map.block_connection("main_gate", "transport_office")

    result = service.compute_route("main_gate", "technology_park_fitp", "Dijkstra")
    assert not result.found
    assert history.count() == 1
    assert history.store.all()[0].found is False


def test_route_service_ignores_invalid_selection(real_map, tmp_path):
    history = RouteHistory(store=SQLiteHistoryStore(tmp_path / "svc.db"))
    service = RouteService(real_map, history=history)
    result = service.compute_route("", "technology_park_fitp", "Dijkstra")
    assert not result.found
    assert history.count() == 0


def test_route_service_records_environment_snapshot(real_map, tmp_path):
    history = RouteHistory(store=SQLiteHistoryStore(tmp_path / "svc.db"))
    simulator = EnvironmentSimulator(real_map)
    service = RouteService(real_map, simulator=simulator, history=history)

    simulator.block_connection("library", "sino_pak_ai_center")
    simulator.apply_congestion("admin_block", "smart_classroom_complex", multiplier=3.0)

    service.compute_route("main_gate", "technology_park_fitp", "Dijkstra")
    environment = history.store.all()[0].environment
    assert "library" in environment["blocked"][0]
    assert any("admin_block" in pair for pair in environment["congested"])


def test_route_service_without_history_still_routes(real_map):
    service = RouteService(real_map)  # no history configured
    result = service.compute_route("main_gate", "library", "BFS")
    assert result.found


def test_history_error_wrapped_on_bad_store():
    class BrokenStore(InMemoryHistoryStore):
        def add(self, record):
            raise RuntimeError("disk full")

    history = RouteHistory(store=BrokenStore())
    with pytest.raises(RouteHistoryError):
        history.record(_result())
