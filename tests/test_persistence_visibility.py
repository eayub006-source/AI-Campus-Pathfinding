"""Persistence visibility: route outcome vs history-write outcome.

A successfully calculated route must never be reported as saved unless
the history write actually succeeded, and a failed history write must
never invalidate the route itself.
"""

from __future__ import annotations

import pytest

from core.models import RouteResult
from services.history_store import InMemoryHistoryStore, PostgresHistoryStore
from services.route_history import RouteHistory
from services.route_service import (
    HISTORY_NOT_RECORDED,
    HISTORY_NOT_SAVED,
    HISTORY_SAVED,
    RouteService,
)

_SECRET_TEXT = "database unavailable at secret-host.internal"


class _FailingStore:
    """Store whose writes fail like an unreachable database."""

    def __init__(self, exc_factory=None):
        self._exc_factory = exc_factory or (lambda: RuntimeError(_SECRET_TEXT))

    def add(self, record):
        raise self._exc_factory()

    def all(self):
        raise self._exc_factory()

    def clear(self):
        raise self._exc_factory()

    def count(self):
        raise self._exc_factory()


def _service(real_map, store):
    return RouteService(real_map, history=RouteHistory(store=store))


def test_successful_route_and_write_reports_saved(real_map):
    history = RouteHistory(store=InMemoryHistoryStore())
    service = RouteService(real_map, history=history)

    outcome = service.compute_route_with_outcome(
        "main_gate", "technology_park_fitp", "Dijkstra"
    )

    assert outcome.result.found
    assert outcome.history_status == HISTORY_SAVED
    assert outcome.history_error is None
    assert history.count() == 1


def test_failed_write_keeps_route_and_reports_not_saved(real_map):
    service = _service(real_map, _FailingStore())

    outcome = service.compute_route_with_outcome(
        "main_gate", "library", "A*"
    )

    # The route itself is calculated and remains usable...
    assert outcome.result.found
    assert outcome.result.path[-1] == "library"
    # ...but persistence failure is reported honestly, without leaking
    # internal connection details into the user-facing message.
    assert outcome.history_status == HISTORY_NOT_SAVED
    assert outcome.history_error is not None
    assert "secret-host" not in outcome.history_error
    assert "RuntimeError" not in outcome.history_error


def test_database_connection_failure_is_not_saved_not_crash(real_map):
    service = _service(
        real_map,
        _FailingStore(lambda: ConnectionError("connection refused (secret)")),
    )

    outcome = service.compute_route_with_outcome(
        "main_gate", "library", "Dijkstra"
    )

    assert outcome.result.found
    assert outcome.history_status == HISTORY_NOT_SAVED
    assert "secret" not in (outcome.history_error or "")


def test_postgres_connect_failure_raises_at_store_creation(monkeypatch):
    import sys
    import types

    def boom(*args, **kwargs):
        raise RuntimeError("could not connect (secret-host)")

    monkeypatch.setitem(
        sys.modules, "psycopg2", types.SimpleNamespace(connect=boom)
    )
    with pytest.raises(RuntimeError, match="could not connect"):
        PostgresHistoryStore("postgresql://u:p@secret-host/db")


def test_failed_calculation_is_not_recorded(real_map):
    history = RouteHistory(store=InMemoryHistoryStore())
    service = RouteService(real_map, history=history)

    outcome = service.compute_route_with_outcome("nope", "library", "Dijkstra")

    assert not outcome.result.found
    assert outcome.history_status == HISTORY_NOT_RECORDED
    assert history.count() == 0


def test_unreachable_route_is_recorded_with_saved_status(disconnected_graph):
    history = RouteHistory(store=InMemoryHistoryStore())
    service = RouteService(disconnected_graph, history=history)

    outcome = service.compute_route_with_outcome("S", "G", "Dijkstra")

    assert not outcome.result.found
    assert outcome.history_status == HISTORY_SAVED
    assert history.count() == 1
    assert history.list_records()[0].found is False


def test_no_history_configured_reports_not_recorded(real_map):
    service = RouteService(real_map)  # history=None

    outcome = service.compute_route_with_outcome(
        "main_gate", "library", "BFS"
    )

    assert outcome.result.found
    assert outcome.history_status == HISTORY_NOT_RECORDED


def test_duplicate_write_attempts_do_not_duplicate():
    history = RouteHistory(store=InMemoryHistoryStore())
    result = RouteResult(
        algorithm="Dijkstra",
        start="main_gate",
        goal="library",
        found=True,
        path=["main_gate", "library"],
        total_cost=10.0,
        edge_count=1,
        explored_nodes=2,
        execution_time_ms=0.1,
        message="ok",
    )
    history.record(result, search_id="fixed-id", timestamp="2026-12-27T10:00:00+00:00")
    updated = RouteResult(
        algorithm="Dijkstra",
        start="main_gate",
        goal="library",
        found=True,
        path=["main_gate", "library"],
        total_cost=42.5,
        edge_count=1,
        explored_nodes=2,
        execution_time_ms=0.1,
        message="ok",
    )
    history.record(updated, search_id="fixed-id", timestamp="2026-12-27T11:00:00+00:00")

    assert history.count() == 1
    assert history.get("fixed-id").total_cost == 42.5


def test_legacy_compute_route_still_returns_result(real_map):
    service = _service(real_map, InMemoryHistoryStore())
    result = service.compute_route("main_gate", "library", "Dijkstra")
    assert result.found and result.path[-1] == "library"
