"""Tests for the Route History model, storage backends, and service."""

from __future__ import annotations

import json

import pandas as pd
import pytest

from core.environment import EnvironmentSimulator
from core.models import RouteResult
from core.route_record import RouteRecord
from services.history_store import (
    _COLUMNS,
    POSTGRES_CONNECT_TIMEOUT_SECONDS,
    InMemoryHistoryStore,
    PostgresHistoryStore,
    SQLiteHistoryStore,
    _postgres_connect_kwargs,
    _postgres_upsert_sql,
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
    result = _result(
        goal="library",
        path=["main_gate", "admin_block", "smart_classroom_complex", "library"],
    )
    record = RouteRecord.from_result(result, campus_map=real_map)

    assert record.algorithm == "Dijkstra"
    assert record.source_id == "main_gate"
    assert record.source_name == "Main Gate"
    assert record.destination_id == "library"
    assert record.destination_name == "Library"
    assert record.found is True
    assert record.path == [
        "main_gate",
        "admin_block",
        "smart_classroom_complex",
        "library",
    ]
    assert record.path_names == [
        "Main Gate",
        "Administration Block",
        "Smart Classroom Complex",
        "Library",
    ]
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
    record = RouteRecord.from_result(
        _result(), search_id="abc", timestamp="2026-12-20T10:00:00+00:00"
    )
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
    assert (
        len(populated.list_records(source="boys_hostel", destination="football_ground"))
        == 1
    )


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


# ---------------------------------------------------------------------------
# Persistence hardening: replace semantics, Postgres SQL, error wrapping
# ---------------------------------------------------------------------------
def _record(search_id="dup-1", cost=10.0, timestamp="2026-12-20T10:00:00+00:00"):
    return RouteRecord.from_result(
        _result(cost=cost), search_id=search_id, timestamp=timestamp
    )


def test_sqlite_and_inmemory_replace_same_search_id(tmp_path):
    for store in (
        SQLiteHistoryStore(tmp_path / "replace.db"),
        InMemoryHistoryStore(),
    ):
        store.add(_record(cost=10.0))
        store.add(_record(cost=25.5, timestamp="2026-12-20T11:00:00+00:00"))
        assert store.count() == 1
        (stored,) = store.all()
        assert stored.total_cost == 25.5


def test_postgres_upsert_sql_updates_every_column():
    sql = _postgres_upsert_sql()
    assert "ON CONFLICT (search_id) DO UPDATE SET" in sql
    for column in _COLUMNS[1:]:
        assert f"{column} = EXCLUDED.{column}" in sql
    assert sql.count("%s") == len(_COLUMNS)


def test_postgres_connect_kwargs_defaults_timeout_and_ssl():
    # Bare URL: bounded timeout + TLS required (Neon rejects plaintext).
    assert _postgres_connect_kwargs("postgresql://host/db") == {
        "connect_timeout": POSTGRES_CONNECT_TIMEOUT_SECONDS,
        "sslmode": "require",
    }
    # Explicit connect_timeout wins; sslmode still defaulted.
    assert _postgres_connect_kwargs("postgresql://host/db?connect_timeout=2") == {
        "sslmode": "require"
    }
    # Explicit sslmode wins; timeout still defaulted.
    assert _postgres_connect_kwargs("postgresql://host/db?sslmode=verify-full") == {
        "connect_timeout": POSTGRES_CONNECT_TIMEOUT_SECONDS
    }
    # Fully-specified Neon pooled string passes through untouched.
    neon_url = (
        "postgresql://u:p@ep-example-pooler.ap-southeast-1.aws.neon.tech/db"
        "?sslmode=require&channel_binding=require&connect_timeout=10"
    )
    assert _postgres_connect_kwargs(neon_url) == {}
    # Local non-TLS dev databases opt out explicitly via the URL.
    assert _postgres_connect_kwargs("postgresql://host/db?sslmode=disable") == {
        "connect_timeout": POSTGRES_CONNECT_TIMEOUT_SECONDS
    }


class _FakeCursor:
    def __init__(self, log):
        self.log = log

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.log.append((sql, params))

    def fetchone(self):
        return (0,)

    def fetchall(self):
        return []


class _FakeConnection:
    def __init__(self, log):
        self.log = log

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def cursor(self):
        return _FakeCursor(self.log)


def test_postgres_store_uses_defaults_and_full_upsert(monkeypatch):
    import sys
    import types

    connects = []
    executed = []

    def fake_connect(url, **kwargs):
        connects.append((url, kwargs))
        return _FakeConnection(executed)

    fake_psycopg2 = types.SimpleNamespace(connect=fake_connect)
    monkeypatch.setitem(sys.modules, "psycopg2", fake_psycopg2)

    store = PostgresHistoryStore("postgresql://user:pass@db.internal/campus")
    store.add(_record(cost=10.0))
    store.add(_record(cost=25.5, timestamp="2026-12-20T11:00:00+00:00"))

    assert connects
    assert all(
        kwargs.get("connect_timeout") == POSTGRES_CONNECT_TIMEOUT_SECONDS
        and kwargs.get("sslmode") == "require"
        for _, kwargs in connects
    )
    inserts = [(sql, params) for sql, params in executed if "INSERT" in sql]
    assert [sql for sql, _ in inserts] == [_postgres_upsert_sql()] * 2
    cost_index = _COLUMNS.index("total_cost")
    assert inserts[0][1][cost_index] == 10.0
    assert inserts[1][1][cost_index] == 25.5


class _BrokenStore:
    """Store whose every operation fails, like an unreachable database."""

    def add(self, record):
        raise RuntimeError("database unavailable")

    def all(self):
        raise RuntimeError("database unavailable")

    def clear(self):
        raise RuntimeError("database unavailable")

    def count(self):
        raise RuntimeError("database unavailable")


def test_history_reads_wrap_store_errors():
    broken = RouteHistory(store=_BrokenStore())  # type: ignore[arg-type]
    with pytest.raises(RouteHistoryError, match="Could not load route history"):
        broken.list_records()
    with pytest.raises(RouteHistoryError, match="Could not count route history"):
        broken.count()
    with pytest.raises(RouteHistoryError, match="Could not load route history"):
        broken.summary()
    with pytest.raises(RouteHistoryError, match="Could not clear route history"):
        broken.clear()


def test_postgres_roundtrip_when_env_configured():
    """Live round-trip against a real PostgreSQL (opt-in via env var).

    Set ``ROUTE_HISTORY_TEST_DATABASE_URL`` to a disposable database
    (e.g. a Neon branch) to exercise the real driver end to end:

        ROUTE_HISTORY_TEST_DATABASE_URL=postgresql://... \\
            python -m pytest tests/test_route_history.py -k roundtrip

    The test inserts one uniquely-keyed record, verifies replace
    semantics, and deletes its row afterwards.
    """
    import os
    import uuid

    psycopg2 = pytest.importorskip("psycopg2")
    url = os.environ.get("ROUTE_HISTORY_TEST_DATABASE_URL", "").strip()
    if not url:
        pytest.skip("ROUTE_HISTORY_TEST_DATABASE_URL not set")

    store = create_history_store(database_url=url)
    assert isinstance(store, PostgresHistoryStore)
    search_id = f"roundtrip-{uuid.uuid4().hex}"
    try:
        store.add(_record(search_id=search_id, cost=10.0))
        matches = [r for r in store.all() if r.search_id == search_id]
        assert len(matches) == 1
        assert matches[0].total_cost == 10.0

        store.add(
            _record(
                search_id=search_id,
                cost=25.5,
                timestamp="2026-12-20T11:00:00+00:00",
            )
        )
        matches = [r for r in store.all() if r.search_id == search_id]
        assert len(matches) == 1  # replaced, not duplicated
        assert matches[0].total_cost == 25.5
    finally:
        with psycopg2.connect(url) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "DELETE FROM route_history WHERE search_id = %s",
                    (search_id,),
                )
