"""
services.history_store
======================

Pluggable persistence backends for route history.

The rest of the application depends only on the :class:`HistoryStore`
interface, so the storage mechanism can be swapped without touching the UI,
the history service, or the analytics layer.

Backends
--------
- :class:`SQLiteHistoryStore` — default. Uses the Python standard-library
  ``sqlite3`` module (no extra dependencies). Suitable for local runs, Docker
  containers with a mounted volume, and any host with persistent disk.
- :class:`PostgresHistoryStore` — used automatically when a database URL is
  configured (environment variable or Streamlit secret). This is the option
  that keeps history durable on platforms with an ephemeral filesystem, such
  as Streamlit Community Cloud. The driver is imported lazily so the
  dependency is only required when this backend is actually used.
- :class:`InMemoryHistoryStore` — for tests and ephemeral sessions.

Credentials are never hardcoded: the database URL comes from the environment
or Streamlit secrets.
"""

from __future__ import annotations

import json
import logging
import os
import sqlite3
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, List

import config
from core.route_record import RouteRecord

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------
_CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS route_history (
    search_id          TEXT PRIMARY KEY,
    timestamp          TEXT NOT NULL,
    algorithm          TEXT NOT NULL,
    source_id          TEXT NOT NULL,
    source_name        TEXT NOT NULL,
    destination_id     TEXT NOT NULL,
    destination_name   TEXT NOT NULL,
    found              INTEGER NOT NULL,
    path               TEXT NOT NULL,
    path_names         TEXT NOT NULL,
    total_cost         REAL NOT NULL,
    edge_count         INTEGER NOT NULL,
    explored_nodes     INTEGER NOT NULL,
    execution_time_ms  REAL NOT NULL,
    environment        TEXT NOT NULL,
    message            TEXT NOT NULL
);
"""

_CREATE_INDEX_SQL = """
CREATE INDEX IF NOT EXISTS idx_route_history_timestamp
    ON route_history (timestamp);
CREATE INDEX IF NOT EXISTS idx_route_history_algorithm
    ON route_history (algorithm);
CREATE INDEX IF NOT EXISTS idx_route_history_algo_timestamp
    ON route_history (algorithm, timestamp);
"""

_COLUMNS = (
    "search_id",
    "timestamp",
    "algorithm",
    "source_id",
    "source_name",
    "destination_id",
    "destination_name",
    "found",
    "path",
    "path_names",
    "total_cost",
    "edge_count",
    "explored_nodes",
    "execution_time_ms",
    "environment",
    "message",
)


def _row_to_record(row: Any) -> RouteRecord:
    """Build a :class:`RouteRecord` from a database row (tuple or tuple-like)."""
    data = dict(zip(_COLUMNS, row, strict=False))
    data["path"] = json.loads(data["path"])
    data["path_names"] = json.loads(data["path_names"])
    data["environment"] = json.loads(data["environment"])
    return RouteRecord.from_dict(data)


# ---------------------------------------------------------------------------
# Pagination / filtering helpers (shared by all backends)
# ---------------------------------------------------------------------------
_SEARCH_COLUMNS = (
    "algorithm",
    "source_name",
    "source_id",
    "destination_name",
    "destination_id",
    "path_names",
    "message",
)


def _normalize_term(value: str) -> str:
    """Normalize a filter term the way record matching does."""
    return value.casefold().replace("_", " ")


def _escape_like(term: str) -> str:
    """Escape LIKE wildcards in a user term (used with ESCAPE '\\')."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _validate_page_args(offset: int, limit: int | None) -> None:
    if offset < 0:
        raise ValueError("offset must be at least 0")
    if limit is not None and limit < 1:
        raise ValueError("limit must be at least 1 when given")


# NOTE for security reviewers (Bandit B608): SQL text in this module is
# assembled only from constant fragments. Identifiers come solely from
# the module-level _COLUMNS constant, and every user-supplied value is
# bound as a query parameter (? / %s placeholders) -- never interpolated.
# Targeted nosec-B608 markers below document this at each call site.
def _filtered_where(
    placeholder: str,
    *,
    algorithm: str | None = None,
    source: str | None = None,
    destination: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    search: str | None = None,
) -> tuple[str, list]:
    """Build a parameterized WHERE clause mirroring the history filters.

    Semantics match ``RouteHistory.list_records`` exactly: exact
    case/underscore-insensitive matches for algorithm/source/destination,
    ISO-date bounds on the timestamp's date part, and a substring search
    across the same fields as ``RouteRecord.matches_search``. Values are
    always bound parameters; only fixed column names are interpolated.
    """
    clauses: list[str] = []
    params: list = []
    if algorithm:
        clauses.append(f"LOWER(algorithm) = {placeholder}")
        params.append(algorithm.casefold())
    if source:
        needle = _normalize_term(source)
        clauses.append(
            f"(LOWER(REPLACE(source_id, '_', ' ')) = {placeholder} "
            f"OR LOWER(REPLACE(source_name, '_', ' ')) = {placeholder})"
        )
        params.extend([needle, needle])
    if destination:
        needle = _normalize_term(destination)
        clauses.append(
            f"(LOWER(REPLACE(destination_id, '_', ' ')) = {placeholder} "
            f"OR LOWER(REPLACE(destination_name, '_', ' ')) = {placeholder})"
        )
        params.extend([needle, needle])
    if start_date:
        clauses.append(f"substr(timestamp, 1, 10) >= {placeholder}")
        params.append(start_date)
    if end_date:
        clauses.append(f"substr(timestamp, 1, 10) <= {placeholder}")
        params.append(end_date)
    if search:
        like = "%" + _escape_like(_normalize_term(search)) + "%"
        condition = " OR ".join(
            f"LOWER(REPLACE({column}, '_', ' ')) LIKE {placeholder} ESCAPE '\\'"
            for column in _SEARCH_COLUMNS
        )
        clauses.append(f"({condition})")
        params.extend([like] * len(_SEARCH_COLUMNS))
    where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    return where, params


def _record_matches(
    record: RouteRecord,
    *,
    algorithm: str | None = None,
    source: str | None = None,
    destination: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    search: str | None = None,
) -> bool:
    """In-memory equivalent of :func:`_filtered_where` (same semantics)."""
    if algorithm and record.algorithm.casefold() != algorithm.casefold():
        return False
    if source and _normalize_term(source) not in (
        record.source_id.casefold().replace("_", " "),
        record.source_name.casefold().replace("_", " "),
    ):
        return False
    if destination and _normalize_term(destination) not in (
        record.destination_id.casefold().replace("_", " "),
        record.destination_name.casefold().replace("_", " "),
    ):
        return False
    if start_date and record.date < start_date:
        return False
    if end_date and record.date > end_date:
        return False
    if search and not record.matches_search(search):
        return False
    return True


# ---------------------------------------------------------------------------
# Interface
# ---------------------------------------------------------------------------
class HistoryStore(ABC):
    """Abstract history storage backend."""

    @abstractmethod
    def add(self, record: RouteRecord) -> None:
        """Insert (or replace) a record."""

    @abstractmethod
    def all(self) -> List[RouteRecord]:
        """Return every record, newest first."""

    @abstractmethod
    def clear(self) -> int:
        """Delete all records and return the number removed."""

    @abstractmethod
    def count(self) -> int:
        """Return the number of stored records."""

    @abstractmethod
    def page(
        self,
        *,
        offset: int = 0,
        limit: int | None = None,
        algorithm: str | None = None,
        source: str | None = None,
        destination: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        search: str | None = None,
    ) -> List[RouteRecord]:
        """Return one filtered page (newest first) without loading all rows."""

    @abstractmethod
    def count_filtered(
        self,
        *,
        algorithm: str | None = None,
        source: str | None = None,
        destination: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        search: str | None = None,
    ) -> int:
        """Count records matching the filters (see :meth:`page`)."""

    @abstractmethod
    def facets(self) -> tuple[List[str], List[str], List[str]]:
        """Distinct (algorithms, source names, destination names), sorted."""

    def close(self) -> None:
        """Release resources. Optional for stateless backends."""
        return None


# ---------------------------------------------------------------------------
# In-memory backend
# ---------------------------------------------------------------------------
class InMemoryHistoryStore(HistoryStore):
    """Volatile store, primarily for tests and ephemeral sessions."""

    def __init__(self) -> None:
        self._records: List[RouteRecord] = []

    def add(self, record: RouteRecord) -> None:
        self._records = [r for r in self._records if r.search_id != record.search_id]
        self._records.append(record)

    def all(self) -> List[RouteRecord]:
        return sorted(self._records, key=lambda r: r.timestamp, reverse=True)

    def clear(self) -> int:
        removed = len(self._records)
        self._records = []
        return removed

    def count(self) -> int:
        return len(self._records)

    def page(
        self,
        *,
        offset: int = 0,
        limit: int | None = None,
        algorithm: str | None = None,
        source: str | None = None,
        destination: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        search: str | None = None,
    ) -> List[RouteRecord]:
        _validate_page_args(offset, limit)
        matched = [
            record
            for record in self.all()
            if _record_matches(
                record,
                algorithm=algorithm,
                source=source,
                destination=destination,
                start_date=start_date,
                end_date=end_date,
                search=search,
            )
        ]
        return matched[offset : offset + limit if limit is not None else None]

    def count_filtered(
        self,
        *,
        algorithm: str | None = None,
        source: str | None = None,
        destination: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        search: str | None = None,
    ) -> int:
        return sum(
            1
            for record in self._records
            if _record_matches(
                record,
                algorithm=algorithm,
                source=source,
                destination=destination,
                start_date=start_date,
                end_date=end_date,
                search=search,
            )
        )

    def facets(self) -> tuple[List[str], List[str], List[str]]:
        records = self.all()
        return (
            sorted({r.algorithm for r in records}),
            sorted({r.source_name for r in records}),
            sorted({r.destination_name for r in records}),
        )


# ---------------------------------------------------------------------------
# SQLite backend
# ---------------------------------------------------------------------------
class SQLiteHistoryStore(HistoryStore):
    """History persisted in a local SQLite database file."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(_CREATE_TABLE_SQL)
            for statement in _CREATE_INDEX_SQL.strip().split(";"):
                if statement.strip():
                    conn.execute(statement)

    def _connect(self) -> sqlite3.Connection:
        # A short timeout avoids failures when two sessions write concurrently.
        return sqlite3.connect(self.path, timeout=10)

    def add(self, record: RouteRecord) -> None:
        placeholders = ", ".join("?" for _ in _COLUMNS)
        columns = ", ".join(_COLUMNS)
        values = (
            record.search_id,
            record.timestamp,
            record.algorithm,
            record.source_id,
            record.source_name,
            record.destination_id,
            record.destination_name,
            1 if record.found else 0,
            json.dumps(record.path),
            json.dumps(record.path_names),
            record.total_cost,
            record.edge_count,
            record.explored_nodes,
            record.execution_time_ms,
            json.dumps(record.environment),
            record.message,
        )
        with self._connect() as conn:
            conn.execute(
                f"INSERT OR REPLACE INTO route_history ({columns}) "
                f"VALUES ({placeholders})",
                values,
            )

    def all(self) -> List[RouteRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM route_history ORDER BY timestamp DESC, rowid DESC"
            ).fetchall()
        return [_row_to_record(row) for row in rows]

    def clear(self) -> int:
        with self._connect() as conn:
            removed = conn.execute("SELECT COUNT(*) FROM route_history").fetchone()[0]
            conn.execute("DELETE FROM route_history")
        return int(removed)

    def count(self) -> int:
        with self._connect() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM route_history").fetchone()[0])

    def page(
        self,
        *,
        offset: int = 0,
        limit: int | None = None,
        algorithm: str | None = None,
        source: str | None = None,
        destination: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        search: str | None = None,
    ) -> List[RouteRecord]:
        _validate_page_args(offset, limit)
        where, params = _filtered_where(
            "?",
            algorithm=algorithm,
            source=source,
            destination=destination,
            start_date=start_date,
            end_date=end_date,
            search=search,
        )
        sql = (
            f"SELECT * FROM route_history{where} "  # nosec B608
            "ORDER BY timestamp DESC, rowid DESC LIMIT ? OFFSET ?"
        )
        with self._connect() as conn:
            rows = conn.execute(
                sql, [*params, limit if limit is not None else -1, offset]
            ).fetchall()
        return [_row_to_record(row) for row in rows]

    def count_filtered(
        self,
        *,
        algorithm: str | None = None,
        source: str | None = None,
        destination: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        search: str | None = None,
    ) -> int:
        where, params = _filtered_where(
            "?",
            algorithm=algorithm,
            source=source,
            destination=destination,
            start_date=start_date,
            end_date=end_date,
            search=search,
        )
        sql = f"SELECT COUNT(*) FROM route_history{where}"  # nosec B608
        with self._connect() as conn:
            return int(conn.execute(sql, params).fetchone()[0])

    def facets(self) -> tuple[List[str], List[str], List[str]]:
        with self._connect() as conn:
            algorithms = [
                row[0]
                for row in conn.execute(
                    "SELECT DISTINCT algorithm FROM route_history ORDER BY algorithm"
                ).fetchall()
            ]
            sources = [
                row[0]
                for row in conn.execute(
                    "SELECT DISTINCT source_name FROM route_history "
                    "ORDER BY source_name"
                ).fetchall()
            ]
            destinations = [
                row[0]
                for row in conn.execute(
                    "SELECT DISTINCT destination_name FROM route_history "
                    "ORDER BY destination_name"
                ).fetchall()
            ]
        return algorithms, sources, destinations


# ---------------------------------------------------------------------------
# Postgres backend
# ---------------------------------------------------------------------------
# Bounded so a sleeping managed compute (Neon scale-to-zero wake + TLS)
# has time to respond without hanging app startup indefinitely.
POSTGRES_CONNECT_TIMEOUT_SECONDS = 10


def _postgres_connect_kwargs(url: str) -> dict:
    """Extra connect kwargs for psycopg2, defaulting what the URL leaves out.

    - ``connect_timeout`` bounds connection attempts (a scaled-to-zero
      Neon compute needs a moment to wake).
    - ``sslmode=require`` because managed providers such as Neon reject
      non-TLS connections outright.

    Explicit ``connect_timeout``/``sslmode`` in the URL always win (local
    non-TLS databases can opt out with ``?sslmode=disable``).
    ``channel_binding`` is deliberately not defaulted: older libpq builds
    reject unknown options, and Neon connection strings already carry it.
    """
    kwargs = {}
    if "connect_timeout" not in url:
        kwargs["connect_timeout"] = POSTGRES_CONNECT_TIMEOUT_SECONDS
    if "sslmode" not in url:
        kwargs["sslmode"] = "require"
    return kwargs


def _postgres_upsert_sql() -> str:
    """INSERT ... ON CONFLICT statement replacing the whole row on conflict.

    Mirrors the SQLite backend's ``INSERT OR REPLACE`` semantics: re-adding
    an existing ``search_id`` updates every column, not just the timestamp.
    """
    placeholders = ", ".join("%s" for _ in _COLUMNS)
    columns = ", ".join(_COLUMNS)
    updates = ", ".join(f"{column} = EXCLUDED.{column}" for column in _COLUMNS[1:])
    return (
        f"INSERT INTO route_history ({columns}) VALUES ({placeholders}) "  # nosec B608
        f"ON CONFLICT (search_id) DO UPDATE SET {updates}"
    )


class PostgresHistoryStore(HistoryStore):
    """History persisted in a PostgreSQL database.

    ``psycopg2`` is imported lazily so it is only required when this backend is
    selected. The connection URL is supplied by the caller (environment or
    Streamlit secret) — never hardcoded.
    """

    def __init__(self, url: str) -> None:
        try:
            import psycopg2  # type: ignore
        except ImportError as exc:  # pragma: no cover - depends on environment
            raise RuntimeError(
                "PostgresHistoryStore requires the 'psycopg2' package. "
                "Install it with: pip install psycopg2-binary"
            ) from exc
        self._psycopg2 = psycopg2
        self.url = url
        with self._connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute(_CREATE_TABLE_SQL)
                for statement in _CREATE_INDEX_SQL.strip().split(";"):
                    if statement.strip():
                        cursor.execute(statement)

    def _connect(self):  # pragma: no cover - requires a live database
        return self._psycopg2.connect(self.url, **_postgres_connect_kwargs(self.url))

    def add(self, record: RouteRecord) -> None:  # pragma: no cover
        values = (
            record.search_id,
            record.timestamp,
            record.algorithm,
            record.source_id,
            record.source_name,
            record.destination_id,
            record.destination_name,
            1 if record.found else 0,
            json.dumps(record.path),
            json.dumps(record.path_names),
            record.total_cost,
            record.edge_count,
            record.explored_nodes,
            record.execution_time_ms,
            json.dumps(record.environment),
            record.message,
        )
        with self._connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute(_postgres_upsert_sql(), values)

    def all(self) -> List[RouteRecord]:  # pragma: no cover
        with self._connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT * FROM route_history "
                    "ORDER BY timestamp DESC, search_id DESC"
                )
                rows = cursor.fetchall()
        return [_row_to_record(row) for row in rows]

    def clear(self) -> int:  # pragma: no cover
        with self._connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT COUNT(*) FROM route_history")
                removed = cursor.fetchone()[0]
                cursor.execute("DELETE FROM route_history")
        return int(removed)

    def count(self) -> int:  # pragma: no cover
        with self._connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT COUNT(*) FROM route_history")
                return int(cursor.fetchone()[0])

    def page(  # pragma: no cover
        self,
        *,
        offset: int = 0,
        limit: int | None = None,
        algorithm: str | None = None,
        source: str | None = None,
        destination: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        search: str | None = None,
    ) -> List[RouteRecord]:
        _validate_page_args(offset, limit)
        where, params = _filtered_where(
            "%s",
            algorithm=algorithm,
            source=source,
            destination=destination,
            start_date=start_date,
            end_date=end_date,
            search=search,
        )
        sql = (
            f"SELECT * FROM route_history{where} "  # nosec B608
            "ORDER BY timestamp DESC, search_id DESC LIMIT %s OFFSET %s"
        )
        with self._connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql, [*params, limit, offset])
                rows = cursor.fetchall()
        return [_row_to_record(row) for row in rows]

    def count_filtered(  # pragma: no cover
        self,
        *,
        algorithm: str | None = None,
        source: str | None = None,
        destination: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        search: str | None = None,
    ) -> int:
        where, params = _filtered_where(
            "%s",
            algorithm=algorithm,
            source=source,
            destination=destination,
            start_date=start_date,
            end_date=end_date,
            search=search,
        )
        with self._connect() as conn:
            with conn.cursor() as cursor:
                sql = f"SELECT COUNT(*) FROM route_history{where}"  # nosec B608
                cursor.execute(sql, params)
                return int(cursor.fetchone()[0])

    def facets(self) -> tuple[List[str], List[str], List[str]]:  # pragma: no cover
        with self._connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT DISTINCT algorithm FROM route_history ORDER BY algorithm"
                )
                algorithms = [row[0] for row in cursor.fetchall()]
                cursor.execute(
                    "SELECT DISTINCT source_name FROM route_history "
                    "ORDER BY source_name"
                )
                sources = [row[0] for row in cursor.fetchall()]
                cursor.execute(
                    "SELECT DISTINCT destination_name FROM route_history "
                    "ORDER BY destination_name"
                )
                destinations = [row[0] for row in cursor.fetchall()]
        return algorithms, sources, destinations


# ---------------------------------------------------------------------------
# Configuration / factory
# ---------------------------------------------------------------------------
def resolve_database_url() -> str:
    """Resolve a database URL from the environment or Streamlit secrets.

    Order of precedence:
    1. ``ROUTE_HISTORY_DATABASE_URL`` environment variable
    2. ``DATABASE_URL`` environment variable
    3. Streamlit secret ``history.database_url`` (or top-level ``database_url``)

    Returns an empty string when nothing is configured (SQLite is then used).
    """
    for variable in ("ROUTE_HISTORY_DATABASE_URL", "DATABASE_URL"):
        value = os.getenv(variable, "").strip()
        if value:
            return value

    try:  # Streamlit is an optional dependency for this module's unit tests.
        import streamlit as st  # type: ignore

        secrets = getattr(st, "secrets", None)
        if secrets:
            history_secrets = secrets.get("history", {}) or {}
            url = history_secrets.get("database_url") or secrets.get("database_url")
            if url:
                return str(url)
    except Exception as exc:
        # Secrets are optional (env vars may provide the URL instead).
        logger.debug("Streamlit secrets unavailable (%s)", type(exc).__name__)

    return ""


def create_history_store(
    database_url: str | None = None,
    path: Path | str | None = None,
) -> HistoryStore:
    """Create the appropriate history store.

    Parameters
    ----------
    database_url:
        Explicit database URL. When ``None`` the URL is resolved from the
        environment / Streamlit secrets. An empty string means "use SQLite".
    path:
        SQLite file path (defaults to ``ROUTE_HISTORY_DB_PATH`` or the
        ``ROUTE_HISTORY_DB_PATH`` environment variable).
    """
    url = resolve_database_url() if database_url is None else database_url

    if url:
        if url.startswith("sqlite"):
            # e.g. sqlite:///path/to/history.db
            sqlite_path = url.split("///", 1)[-1] if "///" in url else None
            return SQLiteHistoryStore(sqlite_path or path or _default_sqlite_path())
        return PostgresHistoryStore(url)

    return SQLiteHistoryStore(path or _default_sqlite_path())


def _default_sqlite_path() -> Path:
    env_path = os.getenv("ROUTE_HISTORY_DB_PATH", "").strip()
    if env_path:
        return Path(env_path)
    return Path(config.ROUTE_HISTORY_DB_PATH)
