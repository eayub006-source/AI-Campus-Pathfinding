"""Route History page: search, filter, inspect, export, and clear records."""

from __future__ import annotations

import json
import logging
from typing import List, Optional

import pandas as pd
import streamlit as st

from components.ui import (
    history_storage_label,
    metric_grid,
    page_header,
    section_header,
)
from core.campus_map import CampusMap
from core.route_record import RouteRecord
from services.route_history import RouteHistory, RouteHistoryError

logger = logging.getLogger(__name__)

_FILTER_KEYS = (
    "history_search",
    "history_algorithm",
    "history_source",
    "history_destination",
    "history_start",
    "history_end",
    "history_detail",
)


def render_route_history(history: RouteHistory, campus_map: CampusMap) -> None:
    page_header(
        "Route History",
        "Every route calculation is recorded here with its environment and metrics.",
    )

    try:
        total = history.count()
    except RouteHistoryError as exc:
        logger.warning("Route history count failed (%s)", type(exc).__name__)
        st.error("Could not read route history. Please try again later.")
        return

    metric_grid(
        [
            ("Recorded searches", total, "Total records currently stored"),
            (
                "Storage",
                history_storage_label(history),
                "Where the records are persisted",
            ),
        ],
        per_row=2,
    )

    if total == 0:
        st.info(
            "No route searches recorded yet. Use the **Route Planner** to "
            "calculate a route — it will be saved here automatically."
        )
        return

    try:
        params = _render_filter_widgets(history)
        # Back to the first page whenever the filter selection changes.
        signature = tuple(
            params[key]
            for key in (
                "algorithm",
                "source",
                "destination",
                "start_date",
                "end_date",
                "search",
            )
        )
        if st.session_state.get("history_filter_sig") != signature:
            st.session_state["history_filter_sig"] = signature
            st.session_state["history_page"] = 1
        page_size = st.selectbox(
            "Records per page",
            [10, 25, 50, 100],
            index=1,
            key="history_page_size",
            width=180,
        )
        page_number = int(st.session_state.get("history_page", 1))
        records, total_filtered = history.list_page(
            page_number=page_number, page_size=page_size, **params
        )
        total_pages = max(1, -(-total_filtered // page_size))
        if page_number > total_pages:
            page_number = total_pages
            st.session_state["history_page"] = page_number
            records, total_filtered = history.list_page(
                page_number=page_number, page_size=page_size, **params
            )
        # Exports intentionally cover every filtered record, not just the page.
        export_records = history.list_records(**params)
    except RouteHistoryError as exc:
        logger.warning("Route history load failed (%s)", type(exc).__name__)
        st.error("Could not load route history. Please try again later.")
        return
    with st.container(key="card_history_table"):
        _render_table(records)
        _render_pagination(page_number, total_pages, total_filtered, page_size)
    with st.container(key="card_history_export"):
        section_header("Export and clear", "Exports cover every filtered record.")
        _render_export_and_clear(history, export_records)
    if records:
        with st.container(key="card_history_detail"):
            _render_detail(history, records)


# ---------------------------------------------------------------------------
# Filters
# ---------------------------------------------------------------------------
def _render_filter_widgets(history: RouteHistory) -> dict:
    """Render the filter widgets and return them as ``list_page`` kwargs."""
    algorithms, sources, destinations = history.facets()

    with st.container(key="card_history_filters"):
        search = st.text_input(
            "Search",
            key="history_search",
            placeholder="Algorithm, location, path, or message",
        )
        col_a, col_b, col_c = st.columns(3)
        algorithm = col_a.selectbox(
            "Algorithm", ["All"] + algorithms, key="history_algorithm"
        )
        source = col_b.selectbox("Source", ["All"] + sources, key="history_source")
        destination = col_c.selectbox(
            "Destination", ["All"] + destinations, key="history_destination"
        )
        col_d, col_e, col_f = st.columns([1, 1, 1], vertical_alignment="bottom")
        start_date = col_d.date_input("From", value=None, key="history_start")
        end_date = col_e.date_input("To", value=None, key="history_end")
        if col_f.button("Reset filters", width="stretch"):
            for key in _FILTER_KEYS:
                st.session_state.pop(key, None)
            st.session_state["history_page"] = 1

    return {
        "algorithm": None if algorithm == "All" else algorithm,
        "source": None if source == "All" else source,
        "destination": None if destination == "All" else destination,
        "start_date": start_date.isoformat() if start_date else None,
        "end_date": end_date.isoformat() if end_date else None,
        "search": search or None,
    }


def _render_pagination(
    page_number: int, total_pages: int, total_filtered: int, page_size: int
) -> None:
    """Prev/Next navigation for the database-paginated history table."""
    first = (page_number - 1) * page_size + 1 if total_filtered else 0
    last = min(page_number * page_size, total_filtered)
    col_prev, col_info, col_next = st.columns([1, 2, 1])
    if col_prev.button(
        "Previous page",
        icon=":material/chevron_left:",
        width="stretch",
        disabled=page_number <= 1,
    ):
        st.session_state["history_page"] = page_number - 1
        st.rerun()
    col_info.caption(
        f"Page {page_number} of {total_pages} · {total_filtered} record(s) "
        f"· showing {first}–{last}"
    )
    if col_next.button(
        "Next page",
        icon=":material/chevron_right:",
        icon_position="right",
        width="stretch",
        disabled=page_number >= total_pages,
    ):
        st.session_state["history_page"] = page_number + 1
        st.rerun()


# ---------------------------------------------------------------------------
# Table
# ---------------------------------------------------------------------------
def _render_table(records: List[RouteRecord]) -> None:
    section_header("Recorded searches", f"{len(records)} record(s) on this page")
    if not records:
        st.info("No records match the selected filters.")
        return

    rows = [
        {
            "Timestamp": record.timestamp,
            "Algorithm": record.algorithm,
            "Source": record.source_name,
            "Destination": record.destination_name,
            "Found": "Yes" if record.found else "No",
            "Cost": round(record.total_cost, 2),
            "Edges": record.edge_count,
            "Explored": record.explored_nodes,
            "Time (ms)": round(record.execution_time_ms, 3),
            "Path": " → ".join(record.path_names) if record.path_names else "—",
        }
        for record in records
    ]
    frame = pd.DataFrame(rows)
    st.dataframe(frame, width="stretch", hide_index=True)


def _render_detail(history: RouteHistory, records: List[RouteRecord]) -> None:
    if not records:
        return
    section_header("Record details")

    def _label(record: RouteRecord) -> str:
        return (
            f"{record.timestamp} · {record.algorithm} · "
            f"{record.source_name} → {record.destination_name}"
        )

    selected = st.selectbox(
        "Select a record",
        [record.search_id for record in records],
        format_func=lambda sid: _label(_find(records, sid)),
        key="history_detail",
    )
    record = _find(records, selected)
    if record is None:
        return

    metric_grid(
        [
            ("Algorithm", record.algorithm, "Search method"),
            ("Found", "Yes" if record.found else "No", "Whether a route was found"),
            ("Total cost", f"{record.total_cost:.2f}", "Sum of edge costs"),
            ("Edges", record.edge_count, "Connections in the route"),
            ("Explored nodes", record.explored_nodes, "Nodes expanded"),
            (
                "Execution time",
                f"{record.execution_time_ms:.3f} ms",
                "Measured search time",
            ),
        ],
        per_row=3,
    )

    section_header("Complete path")
    st.markdown(" → ".join(record.path_names) if record.path_names else "—")

    section_header("Environment conditions")
    st.json(record.environment)

    if record.message:
        st.caption(record.message)


def _find(records: List[RouteRecord], search_id: str) -> Optional[RouteRecord]:
    for record in records:
        if record.search_id == search_id:
            return record
    return None


# ---------------------------------------------------------------------------
# Export / clear
# ---------------------------------------------------------------------------
def _render_export_and_clear(history: RouteHistory, records: List[RouteRecord]) -> None:
    col_csv, col_json, col_clear = st.columns(3)

    csv_data = pd.DataFrame([record.to_csv_row() for record in records]).to_csv(
        index=False
    )
    col_csv.download_button(
        "Export CSV",
        data=csv_data,
        file_name="route_history.csv",
        mime="text/csv",
        width="stretch",
    )

    json_data = json.dumps(
        [record.to_dict() for record in records], indent=2, ensure_ascii=False
    )
    col_json.download_button(
        "Export JSON",
        data=json_data,
        file_name="route_history.json",
        mime="application/json",
        width="stretch",
    )

    with col_clear:
        confirm = st.checkbox(
            "Confirm deletion",
            key="history_clear_confirm",
            help="Required before history can be cleared.",
        )
        if st.button("Clear history", disabled=not confirm, width="stretch"):
            try:
                removed = history.clear()
                st.success(f"Deleted {removed} record(s).")
                st.rerun()
            except RouteHistoryError as exc:
                logger.warning("Route history clear failed (%s)", type(exc).__name__)
                st.error("Could not clear history. Please try again later.")
