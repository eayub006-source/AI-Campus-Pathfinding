"""Analytics Dashboard page — KPIs and charts from real route history."""

from __future__ import annotations

import logging
from typing import Optional

import plotly.express as px
import streamlit as st

import config
from analysis.analytics import HistoryAnalytics
from components.ui import metric_grid, page_header
from services.route_history import RouteHistory, RouteHistoryError

logger = logging.getLogger(__name__)


def render_analytics(history: RouteHistory) -> None:
    page_header(
        "Analytics Dashboard",
        "KPIs and trends computed from the recorded route searches.",
    )

    try:
        frame_empty = history.count() == 0
        if frame_empty:
            st.info(
                "No route history yet. Calculate a route in the **Route Planner** "
                "and it will appear here automatically."
            )
            return
        records = _apply_filters(history)
    except RouteHistoryError as exc:
        logger.warning("Analytics load failed (%s)", type(exc).__name__)
        st.error("Could not load analytics. Please try again later.")
        return
    analytics = HistoryAnalytics(history)
    kpis = analytics.kpis(records)

    metric_grid(
        [
            ("Total searches", kpis["total_searches"], "Recorded route calculations"),
            (
                "Most used algorithm",
                kpis["most_used_algorithm"] or "—",
                "Highest-frequency algorithm",
            ),
            (
                "Avg execution time",
                f"{kpis['avg_execution_time']:.3f} ms",
                "Mean search time across all searches",
            ),
            (
                "Avg route cost",
                f"{kpis['avg_route_cost']:.2f}"
                if kpis["avg_route_cost"] is not None
                else "—",
                "Mean cost over successful routes",
            ),
            (
                "Popular destination",
                kpis["most_popular_destination"] or "—",
                "Most frequent destination",
            ),
            (
                "Popular start",
                kpis["most_popular_source"] or "—",
                "Most frequent starting location",
            ),
        ],
        per_row=3,
    )

    st.divider()

    if records is None or not records:
        st.info("No records match the selected filters.")
        return

    _render_charts(analytics, records)


def _apply_filters(history: RouteHistory) -> Optional[list]:
    with st.expander("Filters", expanded=False):
        algorithms = history.facets()[0]
        algorithm = st.selectbox(
            "Algorithm",
            ["All"] + algorithms,
            key="analytics_algorithm",
        )
        col_start, col_end, col_reset = st.columns([1, 1, 1])
        start_date = col_start.date_input("From", value=None, key="analytics_start")
        end_date = col_end.date_input("To", value=None, key="analytics_end")
        if col_reset.button("Reset filters", width="content"):
            for key in ("analytics_algorithm", "analytics_start", "analytics_end"):
                st.session_state.pop(key, None)

    return history.list_records(
        algorithm=None if algorithm == "All" else algorithm,
        start_date=start_date.isoformat() if start_date else None,
        end_date=end_date.isoformat() if end_date else None,
    )


def _render_charts(analytics: HistoryAnalytics, records: list) -> None:
    usage = analytics.algorithm_usage(records)
    col_a, col_b = st.columns(2)
    with col_a:
        _chart(
            px.pie(
                usage,
                names="algorithm",
                values="count",
                title="Algorithm usage distribution",
                color_discrete_sequence=px.colors.qualitative.Set2,
            ),
            key="chart_algorithm_usage",
        )
    with col_b:
        over_time = analytics.searches_over_time(records)
        _chart(
            px.line(
                over_time,
                x="date",
                y="count",
                markers=True,
                title="Searches over time",
                labels={"date": "Date", "count": "Searches"},
                color_discrete_sequence=[config.ACCENT_COLOR],
            ),
            key="chart_over_time",
        )

    col_c, col_d = st.columns(2)
    with col_c:
        destinations = analytics.top_destinations(records)
        _chart(
            px.bar(
                destinations,
                x="count",
                y="destination_name",
                orientation="h",
                title="Most popular destinations",
                labels={"destination_name": "Destination", "count": "Searches"},
                color_discrete_sequence=[config.ACCENT_COLOR],
            ),
            key="chart_destinations",
        )
    with col_d:
        sources = analytics.top_sources(records)
        _chart(
            px.bar(
                sources,
                x="count",
                y="source_name",
                orientation="h",
                title="Most popular starting locations",
                labels={"source_name": "Starting location", "count": "Searches"},
                color_discrete_sequence=[config.ACCENT_COLOR],
            ),
            key="chart_sources",
        )

    col_e, col_f = st.columns(2)
    with col_e:
        avg_time = analytics.avg_time_by_algorithm(records)
        _chart(
            px.bar(
                avg_time,
                x="algorithm",
                y="avg_time_ms",
                title="Average execution time by algorithm",
                labels={"algorithm": "Algorithm", "avg_time_ms": "Avg time (ms)"},
                color_discrete_sequence=[config.ACCENT_COLOR],
            ),
            key="chart_avg_time",
        )
    with col_f:
        avg_cost = analytics.avg_cost_by_algorithm(records)
        _chart(
            px.bar(
                avg_cost,
                x="algorithm",
                y="avg_cost",
                title="Average route cost by algorithm",
                labels={"algorithm": "Algorithm", "avg_cost": "Avg cost"},
                color_discrete_sequence=[config.ACCENT_COLOR],
            ),
            key="chart_avg_cost",
        )

    frequency = analytics.search_frequency(records)
    _chart(
        px.bar(
            frequency,
            x="hour",
            y="count",
            title="Route search frequency (hour of day)",
            labels={"hour": "Hour (UTC)", "count": "Searches"},
            color_discrete_sequence=[config.ACCENT_COLOR],
        ),
        key="chart_frequency",
    )


def _chart(fig, key: str) -> None:
    fig.update_layout(margin=dict(l=10, r=10, t=50, b=10), title_x=0.5)
    st.plotly_chart(fig, width="stretch", key=key)
