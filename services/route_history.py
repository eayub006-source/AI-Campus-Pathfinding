"""
services.route_history
======================

The Route History service: record, query, filter, export, and clear route
searches.

The service is a thin, UI-free facade over a :class:`HistoryStore`. It consumes
:class:`core.models.RouteResult` objects (via :class:`core.route_record.RouteRecord`)
and never imports Streamlit, so it can be unit-tested and reused anywhere.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

import config
from core.models import RouteResult
from core.route_record import RouteRecord
from services.history_store import HistoryStore, create_history_store
from services.result_adapter import record_from_any


class RouteHistoryError(RuntimeError):
    """Raised when history persistence or export fails."""


MAX_PAGE_SIZE = 500


class RouteHistory:
    """Record and query route-search history."""

    def __init__(self, store: HistoryStore | None = None) -> None:
        self.store: HistoryStore = store or create_history_store()

    # ------------------------------------------------------------------
    # Recording
    # ------------------------------------------------------------------
    def record(
        self,
        result: RouteResult,
        campus_map: Any | None = None,
        environment: Optional[Dict[str, Any]] = None,
        search_id: str | None = None,
        timestamp: str | None = None,
    ) -> RouteRecord:
        """Store a route result and return the created record."""
        record = RouteRecord.from_result(
            result,
            campus_map=campus_map,
            environment=environment,
            search_id=search_id,
            timestamp=timestamp,
        )
        return self._save(record)

    def record_any(
        self,
        source: object,
        campus_map: Any | None = None,
        environment: Optional[Dict[str, Any]] = None,
        search_id: str | None = None,
        timestamp: str | None = None,
    ) -> RouteRecord:
        """Store a :class:`RouteResult` **or** a standard result dictionary."""
        return self._save(
            record_from_any(
                source,
                campus_map=campus_map,
                environment=environment,
                search_id=search_id,
                timestamp=timestamp,
            )
        )

    def _save(self, record: RouteRecord) -> RouteRecord:
        try:
            self.store.add(record)
        except Exception as exc:  # surface a domain-specific error
            raise RouteHistoryError(f"Could not save route history: {exc}") from exc
        return record

    def _all_records(self) -> List[RouteRecord]:
        """Load every record, surfacing store failures as RouteHistoryError."""
        try:
            return self.store.all()
        except Exception as exc:
            raise RouteHistoryError(f"Could not load route history: {exc}") from exc

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------
    def list_records(
        self,
        algorithm: str | None = None,
        source: str | None = None,
        destination: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        search: str | None = None,
    ) -> List[RouteRecord]:
        """Return records matching the given filters (newest first)."""
        records = self._all_records()

        if algorithm:
            records = [r for r in records if r.algorithm.lower() == algorithm.lower()]
        if source:
            records = [
                r for r in records if _matches_location(r, source, "source")
            ]
        if destination:
            records = [
                r for r in records if _matches_location(r, destination, "destination")
            ]
        if start_date:
            records = [r for r in records if r.date >= start_date]
        if end_date:
            records = [r for r in records if r.date <= end_date]
        if search:
            records = [r for r in records if r.matches_search(search)]
        return records

    def get(self, search_id: str) -> Optional[RouteRecord]:
        for record in self._all_records():
            if record.search_id == search_id:
                return record
        return None

    def count(self) -> int:
        try:
            return int(self.store.count())
        except Exception as exc:
            raise RouteHistoryError(f"Could not count route history: {exc}") from exc

    def list_page(
        self,
        page_number: int = 1,
        page_size: int = 50,
        *,
        algorithm: str | None = None,
        source: str | None = None,
        destination: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        search: str | None = None,
    ) -> tuple[List[RouteRecord], int]:
        """Return ``(page_records, total_matching)`` via database-side paging.

        Filters behave exactly as in :meth:`list_records`, but only the
        requested page is transferred from the store. ``page_number``
        starts at 1; ``page_size`` must be within ``1..MAX_PAGE_SIZE``.
        Pages beyond the end return ``([], total)``.
        """
        if page_number < 1:
            raise ValueError("page_number must be at least 1")
        if page_size < 1 or page_size > MAX_PAGE_SIZE:
            raise ValueError(f"page_size must be between 1 and {MAX_PAGE_SIZE}")
        filters = {
            "algorithm": algorithm,
            "source": source,
            "destination": destination,
            "start_date": start_date,
            "end_date": end_date,
            "search": search,
        }
        try:
            records = self.store.page(
                offset=(page_number - 1) * page_size,
                limit=page_size,
                **filters,
            )
            total = self.store.count_filtered(**filters)
        except RouteHistoryError:
            raise
        except Exception as exc:
            raise RouteHistoryError(f"Could not load route history: {exc}") from exc
        return records, int(total)

    def facets(self) -> tuple[List[str], List[str], List[str]]:
        """Distinct filter values (algorithms, sources, destinations)."""
        try:
            return self.store.facets()
        except Exception as exc:
            raise RouteHistoryError(f"Could not load route history: {exc}") from exc

    def clear(self) -> int:
        """Delete all records and return the number removed."""
        try:
            return int(self.store.clear())
        except Exception as exc:
            raise RouteHistoryError(f"Could not clear route history: {exc}") from exc

    # ------------------------------------------------------------------
    # Export
    # ------------------------------------------------------------------
    def to_dataframe(self, records: Optional[List[RouteRecord]] = None) -> pd.DataFrame:
        """Return records as a Pandas DataFrame (empty frame when none)."""
        rows = [
            record.to_csv_row()
            for record in (records if records is not None else self._all_records())
        ]
        return pd.DataFrame(rows)

    def export_csv(self, path: Path | str | None = None) -> Path:
        """Export all records to CSV and return the file path."""
        target = Path(path) if path else Path(config.ROUTE_HISTORY_CSV_PATH)
        target.parent.mkdir(parents=True, exist_ok=True)
        records = self._all_records()
        try:
            if records:
                fieldnames = list(records[0].to_csv_row().keys())
            else:
                fieldnames = [
                    "search_id",
                    "timestamp",
                    "algorithm",
                    "source",
                    "destination",
                    "found",
                    "path",
                    "total_cost",
                    "edge_count",
                    "explored_nodes",
                    "execution_time_ms",
                    "blocked_connections",
                    "congested_connections",
                    "message",
                ]
            with target.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                for record in records:
                    writer.writerow(record.to_csv_row())
        except OSError as exc:
            raise RouteHistoryError(f"Could not export CSV: {exc}") from exc
        return target

    def export_json(self, path: Path | str | None = None) -> Path:
        """Export all records to JSON and return the file path."""
        target = Path(path) if path else Path(config.ROUTE_HISTORY_JSON_PATH)
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            payload = [record.to_dict() for record in self._all_records()]
            target.write_text(
                json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            raise RouteHistoryError(f"Could not export JSON: {exc}") from exc
        return target

    # ------------------------------------------------------------------
    # Aggregate counts (KPIs live in analysis.analytics)
    # ------------------------------------------------------------------
    def summary(self) -> Dict[str, int]:
        records = self._all_records()
        return {
            "total": len(records),
            "found": sum(1 for r in records if r.found),
            "failed": sum(1 for r in records if not r.found),
        }

    def close(self) -> None:
        self.store.close()


def _matches_location(record: RouteRecord, value: str, kind: str) -> bool:
    """Match a filter value against a record's source or destination.

    Matches either the id or the display name, case-insensitively, treating
    underscores as spaces.
    """
    needle = value.casefold().replace("_", " ")
    if kind == "source":
        candidates = (record.source_id, record.source_name)
    else:
        candidates = (record.destination_id, record.destination_name)
    return any(candidate.casefold().replace("_", " ") == needle for candidate in candidates)
