"""Database-side pagination: identical semantics across store backends."""

from __future__ import annotations

import pytest

from core.models import RouteResult
from core.route_record import RouteRecord
from services.history_store import (
    InMemoryHistoryStore,
    PostgresHistoryStore,
    SQLiteHistoryStore,
)
from services.route_history import MAX_PAGE_SIZE, RouteHistory


def _record(
    search_id,
    day,
    *,
    algorithm="Dijkstra",
    source="main_gate",
    destination="library",
    cost=100.0,
):
    result = RouteResult(
        algorithm=algorithm,
        start=source,
        goal=destination,
        found=True,
        path=[source, destination],
        total_cost=cost,
        edge_count=1,
        explored_nodes=3,
        execution_time_ms=0.1,
        message="ok",
    )
    return RouteRecord.from_result(
        result,
        search_id=search_id,
        timestamp=f"2026-12-{day:02d}T10:00:00+00:00",
    )


# Newest-first order: p5, p4, p3, p2, p1
_DATASET = [
    _record("p1", 1),
    _record("p2", 2, algorithm="A*"),
    _record("p3", 3, source="library", destination="main_gate"),
    _record("p4", 4, algorithm="BFS", destination="boys_hostel"),
    _record("p5", 5, algorithm="A*"),
]


@pytest.fixture(params=["sqlite", "memory"])
def store(request, tmp_path):
    if request.param == "sqlite":
        return SQLiteHistoryStore(tmp_path / "page.db")
    return InMemoryHistoryStore()


@pytest.fixture()
def populated(store):
    for record in _DATASET:
        store.add(record)
    return store


def _ids(records):
    return [r.search_id for r in records]


def test_first_page(populated):
    assert _ids(populated.page(offset=0, limit=2)) == ["p5", "p4"]


def test_subsequent_and_last_pages(populated):
    assert _ids(populated.page(offset=2, limit=2)) == ["p3", "p2"]
    assert _ids(populated.page(offset=4, limit=2)) == ["p1"]


def test_empty_page_beyond_end(populated):
    assert populated.page(offset=99, limit=2) == []


def test_limit_none_returns_rest(populated):
    assert _ids(populated.page(offset=3)) == ["p2", "p1"]


def test_ordering_is_newest_first(populated):
    assert _ids(populated.page(offset=0, limit=5)) == ["p5", "p4", "p3", "p2", "p1"]


def test_count_filtered(populated):
    assert populated.count_filtered() == 5
    assert populated.count_filtered(algorithm="A*") == 2
    assert populated.count_filtered(algorithm="a*") == 2  # case-insensitive
    assert populated.count_filtered(destination="library") == 3


def test_filtering_with_pagination(populated):
    assert _ids(populated.page(offset=0, limit=1, algorithm="A*")) == ["p5"]
    assert _ids(populated.page(offset=1, limit=1, algorithm="A*")) == ["p2"]
    assert populated.page(offset=2, limit=1, algorithm="A*") == []


def test_source_and_destination_filters(populated):
    assert populated.count_filtered(source="main_gate") == 4
    assert populated.count_filtered(source="Main Gate") == 4
    assert populated.count_filtered(destination="boys_hostel") == 1
    assert _ids(populated.page(source="library")) == ["p3"]


def test_date_range_filter(populated):
    ids = _ids(populated.page(start_date="2026-12-02", end_date="2026-12-04"))
    assert ids == ["p4", "p3", "p2"]


def test_search_filter_with_pagination(populated):
    assert _ids(populated.page(search="boys")) == ["p4"]
    assert populated.count_filtered(search="MAIN_GATE") == 5
    assert _ids(populated.page(offset=0, limit=2, search="main_gate")) == ["p5", "p4"]


def test_like_wildcards_in_search_are_literal(populated):
    # "%" must not act as a wildcard (which would match everything).
    assert populated.page(search="%") == []
    assert populated.count_filtered(search="%") == 0


def test_invalid_store_page_args(populated):
    with pytest.raises(ValueError, match="offset"):
        populated.page(offset=-1, limit=2)
    with pytest.raises(ValueError, match="limit"):
        populated.page(offset=0, limit=0)


def test_facets(populated):
    algorithms, sources, destinations = populated.facets()
    assert algorithms == ["A*", "BFS", "Dijkstra"]
    assert sources == ["library", "main_gate"]
    assert destinations == ["boys_hostel", "library", "main_gate"]


def test_route_history_list_page(populated):
    history = RouteHistory(store=populated)
    records, total = history.list_page(page_number=2, page_size=2)
    assert _ids(records) == ["p3", "p2"]
    assert total == 5

    records, total = history.list_page(page_number=99, page_size=2)
    assert records == [] and total == 5

    records, total = history.list_page(page_number=1, page_size=1, algorithm="A*")
    assert _ids(records) == ["p5"] and total == 2


def test_route_history_list_page_validates_args(populated):
    history = RouteHistory(store=populated)
    with pytest.raises(ValueError, match="page_number"):
        history.list_page(page_number=0)
    with pytest.raises(ValueError, match="page_size"):
        history.list_page(page_size=0)
    with pytest.raises(ValueError, match="page_size"):
        history.list_page(page_size=MAX_PAGE_SIZE + 1)
    # Boundary values are accepted.
    records, _ = history.list_page(page_number=1, page_size=MAX_PAGE_SIZE)
    assert len(records) == 5


def test_cross_backend_consistency(tmp_path):
    sqlite_store = SQLiteHistoryStore(tmp_path / "consistency.db")
    memory_store = InMemoryHistoryStore()
    for record in _DATASET:
        sqlite_store.add(record)
        memory_store.add(record)

    combos = [
        {"offset": 0, "limit": 2},
        {"offset": 2, "limit": 2, "algorithm": "A*"},
        {"offset": 0, "limit": 10, "search": "library"},
        {"offset": 1, "limit": 2, "start_date": "2026-12-02", "end_date": "2026-12-04"},
        {"offset": 0, "limit": 3, "source": "main_gate"},
    ]
    for combo in combos:
        assert _ids(sqlite_store.page(**combo)) == _ids(memory_store.page(**combo))
        assert sqlite_store.count_filtered(
            **{k: v for k, v in combo.items() if k not in ("offset", "limit")}
        ) == memory_store.count_filtered(
            **{k: v for k, v in combo.items() if k not in ("offset", "limit")}
        )


class _FakeCursor:
    def __init__(self, log):
        self.log = log
        self.sql = ""

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.sql = sql
        self.log.append((sql, params))

    def fetchone(self):
        return (3,)

    def fetchall(self):
        if "DISTINCT algorithm" in self.sql:
            return [("A*",), ("Dijkstra",)]
        if "DISTINCT source_name" in self.sql:
            return [("Main Gate",)]
        if "DISTINCT destination_name" in self.sql:
            return [("Library",)]
        return [
            (
                "pg-1",
                "2026-12-27T10:00:00+00:00",
                "Dijkstra",
                "main_gate",
                "Main Gate",
                "library",
                "Library",
                1,
                '["main_gate", "library"]',
                '["Main Gate", "Library"]',
                364.7,
                3,
                20,
                0.42,
                "{}",
                "ok",
            )
        ]


class _FakeConnection:
    def __init__(self, log):
        self.log = log

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def cursor(self):
        return _FakeCursor(self.log)


def test_postgres_page_sql_uses_limit_offset_and_facets(monkeypatch):
    import sys
    import types

    executed = []

    def fake_connect(url, **kwargs):
        return _FakeConnection(executed)

    monkeypatch.setitem(
        sys.modules, "psycopg2", types.SimpleNamespace(connect=fake_connect)
    )
    store = PostgresHistoryStore("postgresql://u:p@host-pooler/db")

    page = store.page(offset=4, limit=2, algorithm="Dijkstra")
    assert [r.search_id for r in page] == ["pg-1"]
    page_sql, page_params = executed[-1]
    assert "LIMIT %s OFFSET %s" in page_sql
    assert "LOWER(algorithm) = %s" in page_sql
    assert page_params[-2:] == [2, 4]

    assert store.count_filtered(algorithm="Dijkstra") == 3
    count_sql, _ = executed[-1]
    assert "COUNT(*)" in count_sql

    algorithms, sources, destinations = store.facets()
    assert algorithms == ["A*", "Dijkstra"]
    assert sources == ["Main Gate"]
    assert destinations == ["Library"]
