"""Analytics page: route activity from history, plus Route Intelligence."""

from __future__ import annotations

import logging
from textwrap import wrap
from typing import Optional

import plotly.express as px
import streamlit as st

import config
from analysis.analytics import HistoryAnalytics
from components.route_intelligence import render_route_comparison
from components.ui import metric_grid, page_header, section_header
from core.campus_map import CampusMap
from services.route_history import RouteHistory, RouteHistoryError

logger = logging.getLogger(__name__)


def render_analytics(history: RouteHistory, campus_map: CampusMap) -> None:
    page_header(
        "Analytics",
        "Trends from the recorded route searches, and how the algorithms compare.",
    )
    loaded = _render_history_overview(history)

    st.markdown(
        "<h2 class='group-title'>Route Intelligence</h2>", unsafe_allow_html=True
    )
    # Independent of saved history, so it works before the first search and
    # when the history database is unavailable.
    render_route_comparison(campus_map)
    if loaded is not None:
        _render_performance(*loaded)


def _render_history_overview(
    history: RouteHistory,
) -> tuple[HistoryAnalytics, list] | None:
    """KPIs and activity charts; returns the loaded records when there are any."""
    try:
        frame_empty = history.count() == 0
        if frame_empty:
            st.info(
                "No route history yet. Calculate a route in **Plan a Route** "
                "and it will appear here automatically."
            )
            return None
        records = _apply_filters(history)
    except RouteHistoryError as exc:
        logger.warning("Analytics load failed (%s)", type(exc).__name__)
        st.error("Could not load analytics. Please try again later.")
        return None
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

    if records is None or not records:
        st.info("No records match the selected filters.")
        return None

    _render_activity(analytics, records)
    return analytics, records


def _apply_filters(history: RouteHistory) -> Optional[list]:
    with st.container(key="card_analytics_filters"):
        algorithms = history.facets()[0]
        col_algorithm, col_start, col_end, col_reset = st.columns(
            [1.4, 1, 1, 0.8], vertical_alignment="bottom"
        )
        algorithm = col_algorithm.selectbox(
            "Algorithm",
            ["All"] + algorithms,
            key="analytics_algorithm",
        )
        start_date = col_start.date_input("From", value=None, key="analytics_start")
        end_date = col_end.date_input("To", value=None, key="analytics_end")
        if col_reset.button("Reset filters", width="stretch"):
            for key in ("analytics_algorithm", "analytics_start", "analytics_end"):
                st.session_state.pop(key, None)

    return history.list_records(
        algorithm=None if algorithm == "All" else algorithm,
        start_date=start_date.isoformat() if start_date else None,
        end_date=end_date.isoformat() if end_date else None,
    )


def _render_performance(analytics: HistoryAnalytics, records: list) -> None:
    section_header(
        "Performance across your searches",
        "Averages cover whichever routes were searched, so they are not a "
        "like-for-like benchmark. Use the comparison above for that.",
    )
    col_a, col_b, col_c = st.columns(3)
    with col_a:
        _algorithm_bar(
            analytics.avg_time_by_algorithm(records),
            value="avg_time_ms",
            title="Average time (ms)",
            text_format=".3f",
            key="chart_avg_time",
        )
    with col_b:
        _algorithm_bar(
            analytics.avg_cost_by_algorithm(records),
            value="avg_cost",
            title="Average cost",
            text_format=".0f",
            key="chart_avg_cost",
        )
    with col_c:
        _algorithm_bar(
            analytics.algorithm_usage(records),
            value="count",
            title="Searches",
            text_format=".0f",
            key="chart_algorithm_usage",
        )


def _render_activity(analytics: HistoryAnalytics, records: list) -> None:
    section_header("Route activity")
    col_d, col_e = st.columns(2)
    with col_d:
        fig = px.line(
            analytics.searches_over_time(records),
            x="date",
            y="count",
            markers=True,
            labels={"date": "Date", "count": "Searches"},
            color_discrete_sequence=[config.ACCENT_COLOR],
        )
        fig.update_traces(line_width=2, marker_size=8)
        # One tick per day: the default axis invents sub-day ticks when the
        # history spans only a day or two.
        fig.update_xaxes(type="category")
        fig.update_yaxes(rangemode="tozero")
        _chart(fig, "Searches over time", key="chart_over_time")
    with col_e:
        fig = px.bar(
            analytics.search_frequency(records),
            x="hour",
            y="count",
            labels={"hour": "Hour (UTC)", "count": "Searches"},
            color_discrete_sequence=[config.ACCENT_COLOR],
        )
        _chart(fig, "Searches by hour of day", key="chart_frequency")

    col_f, col_g = st.columns(2)
    with col_f:
        _ranking(
            analytics.top_destinations(records),
            name="destination_name",
            title="Most popular destinations",
            key="chart_destinations",
        )
    with col_g:
        _ranking(
            analytics.top_sources(records),
            name="source_name",
            title="Most popular starting locations",
            key="chart_sources",
        )


def _algorithm_bar(frame, value: str, title: str, text_format: str, key: str) -> None:
    """One bar per algorithm, each in its fixed colour with a direct label."""
    fig = px.bar(
        frame,
        x="algorithm",
        y=value,
        color="algorithm",
        color_discrete_map=config.ALGORITHM_COLORS,
        category_orders={"algorithm": list(config.ALGORITHM_COLORS)},
        text_auto=text_format,
        labels={"algorithm": "Algorithm", value: title},
    )
    fig.update_traces(textposition="outside", cliponaxis=False, width=0.45)
    fig.update_layout(showlegend=False)
    fig.update_xaxes(title_text="")
    fig.update_yaxes(visible=False)
    _chart(fig, title, key=key, height=250)


def _ranking(frame, name: str, title: str, key: str) -> None:
    """Horizontal ranking with the most frequent entry at the top."""
    fig = px.bar(
        frame,
        x="count",
        y=name,
        orientation="h",
        labels={name: "Location", "count": "Searches"},
        color_discrete_sequence=[config.ACCENT_COLOR],
        text_auto=True,
    )
    fig.update_traces(textposition="outside", cliponaxis=False, width=0.55)
    fig.update_xaxes(visible=False)
    names = list(frame[name])
    fig.update_yaxes(
        autorange="reversed",
        tickvals=names,
        ticktext=["<br>".join(wrap(text, 24)) for text in names],
    )
    _chart(fig, title, key=key, height=60 + 38 * max(len(frame), 2))


def _chart(fig, title: str, key: str, height: int = 300) -> None:
    fig.update_traces(marker_cornerradius=4, selector={"type": "bar"})
    fig.update_layout(
        height=height,
        margin={"l": 8, "r": 24, "t": 24, "b": 8},
        paper_bgcolor=config.SURFACE_COLOR,
        plot_bgcolor=config.SURFACE_COLOR,
        font={"family": config.FONT_FAMILY, "color": config.MUTED_COLOR, "size": 12},
        hoverlabel={
            "bgcolor": config.SURFACE_COLOR,
            "bordercolor": config.LINE_COLOR,
            "font": {"color": config.INK_COLOR},
        },
        bargap=0.35,
    )
    axis = {
        "gridcolor": "#F0F0EC",
        "linecolor": config.LINE_COLOR,
        "zeroline": False,
        "automargin": True,
    }
    fig.update_xaxes(showgrid=False, **axis)
    # Card titles already name the measure; counts only need whole-number ticks.
    fig.update_yaxes(title_text="", tickformat="~d", nticks=6, **axis)
    with st.container(key=f"card_{key}"):
        section_header(title)
        st.plotly_chart(
            fig,
            width="stretch",
            key=key,
            theme=None,
            config={"displayModeBar": False},
        )
