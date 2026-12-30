"""Tests for the analytics engine computed from real route history."""

from __future__ import annotations

import pytest

from analysis.analytics import HistoryAnalytics
from core.models import RouteResult
from services.history_store import SQLiteHistoryStore
from services.route_history import RouteHistory


def _result(algorithm, start, goal, found=True, cost=0.0, time_ms=0.0):
    return RouteResult(
        algorithm=algorithm,
        start=start,
        goal=goal,
        found=found,
        path=[start, goal] if found else [],
        total_cost=cost,
        edge_count=1 if found else 0,
        explored_nodes=3,
        execution_time_ms=time_ms,
    )


@pytest.fixture
def history(tmp_path, real_map) -> RouteHistory:
    store = RouteHistory(store=SQLiteHistoryStore(tmp_path / "analytics.db"))
    rows = [
        (
            "Dijkstra",
            "main_gate",
            "technology_park_fitp",
            True,
            11.07,
            0.5,
            "2026-12-20T08:00:00+00:00",
        ),
        ("BFS", "main_gate", "library", True, 8.5, 0.3, "2026-12-21T12:00:00+00:00"),
        (
            "A*",
            "boys_hostel",
            "football_ground",
            True,
            15.2,
            0.7,
            "2026-12-22T18:00:00+00:00",
        ),
        (
            "Dijkstra",
            "parking_area",
            "library",
            False,
            0.0,
            0.1,
            "2026-12-23T09:30:00+00:00",
        ),
    ]
    for index, (algo, start, goal, found, cost, time_ms, ts) in enumerate(rows):
        store.record(
            _result(algo, start, goal, found, cost, time_ms),
            campus_map=real_map,
            search_id=f"rec-{index}",
            timestamp=ts,
        )
    return store


# ---------------------------------------------------------------------------
# KPIs
# ---------------------------------------------------------------------------
def test_kpis(history):
    kpis = HistoryAnalytics(history).kpis()
    assert kpis["total_searches"] == 4
    assert kpis["most_used_algorithm"] == "Dijkstra"
    assert kpis["avg_execution_time"] == pytest.approx(0.4)
    assert kpis["avg_route_cost"] == pytest.approx((11.07 + 8.5 + 15.2) / 3)
    assert kpis["most_popular_destination"] == "Library"
    assert kpis["most_popular_source"] == "Main Gate"


def test_kpis_empty(tmp_path):
    empty = RouteHistory(store=SQLiteHistoryStore(tmp_path / "empty.db"))
    kpis = HistoryAnalytics(empty).kpis()
    assert kpis["total_searches"] == 0
    assert kpis["most_used_algorithm"] is None
    assert kpis["avg_execution_time"] is None
    assert kpis["avg_route_cost"] is None


# ---------------------------------------------------------------------------
# Chart datasets
# ---------------------------------------------------------------------------
def test_algorithm_usage(history):
    frame = HistoryAnalytics(history).algorithm_usage()
    assert set(frame.columns) == {"algorithm", "count"}
    assert frame.set_index("algorithm")["count"].to_dict() == {
        "Dijkstra": 2,
        "BFS": 1,
        "A*": 1,
    }


def test_searches_over_time(history):
    frame = HistoryAnalytics(history).searches_over_time()
    assert frame["date"].tolist() == [
        "2026-12-20",
        "2026-12-21",
        "2026-12-22",
        "2026-12-23",
    ]
    assert frame["count"].tolist() == [1, 1, 1, 1]


def test_top_destinations_and_sources(history):
    analytics = HistoryAnalytics(history)
    destinations = analytics.top_destinations()
    assert destinations.iloc[0]["destination_name"] == "Library"
    assert destinations.iloc[0]["count"] == 2

    sources = analytics.top_sources()
    assert sources.iloc[0]["source_name"] == "Main Gate"
    assert sources.iloc[0]["count"] == 2


def test_averages_by_algorithm(history):
    analytics = HistoryAnalytics(history)
    avg_time = analytics.avg_time_by_algorithm().set_index("algorithm")
    assert avg_time.loc["A*", "avg_time_ms"] == pytest.approx(0.7)

    avg_cost = analytics.avg_cost_by_algorithm().set_index("algorithm")
    assert avg_cost.loc["Dijkstra", "avg_cost"] == pytest.approx(11.07)
    assert avg_cost.loc["BFS", "avg_cost"] == pytest.approx(8.5)


def test_search_frequency(history):
    frame = HistoryAnalytics(history).search_frequency()
    assert len(frame) == 24
    assert frame["count"].sum() == 4
    assert set(frame["hour"]) == set(range(24))


# ---------------------------------------------------------------------------
# Filtering + empty states
# ---------------------------------------------------------------------------
def test_filtered_records(history):
    records = history.list_records(algorithm="Dijkstra")
    kpis = HistoryAnalytics(history).kpis(records)
    assert kpis["total_searches"] == 2


def test_empty_chart_datasets(tmp_path):
    empty = RouteHistory(store=SQLiteHistoryStore(tmp_path / "empty.db"))
    analytics = HistoryAnalytics(empty)
    assert analytics.algorithm_usage().empty
    assert analytics.searches_over_time().empty
    assert analytics.top_destinations().empty
    assert analytics.top_sources().empty
    assert analytics.avg_time_by_algorithm().empty
    assert analytics.avg_cost_by_algorithm().empty
    frequency = analytics.search_frequency()
    assert len(frequency) == 24
    assert frequency["count"].sum() == 0


def test_date_range_filter(history):
    records = history.list_records(start_date="2026-12-21", end_date="2026-12-22")
    kpis = HistoryAnalytics(history).kpis(records)
    assert kpis["total_searches"] == 2
