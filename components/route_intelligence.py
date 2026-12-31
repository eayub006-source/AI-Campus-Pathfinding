"""Route Intelligence: how the algorithms compare, shown inside Analytics."""

from __future__ import annotations

from html import escape

import streamlit as st

import config
from analysis.comparison import ComparisonEngine
from components.ui import section_header, walkable_location_ids
from core.campus_map import CampusMap


def render_route_comparison(campus_map: CampusMap) -> None:
    """Run all three algorithms on one chosen route, plus the A* experiments."""
    ids = walkable_location_ids(campus_map)

    def name_of(location_id: str) -> str:
        return campus_map.get_location(location_id).name

    def index_of(state_key: str, fallback: int) -> int:
        chosen = st.session_state.get(state_key)
        return ids.index(chosen) if chosen in ids else fallback

    with st.container(key="card_route_comparison"):
        section_header(
            "Compare one route",
            "Every algorithm runs on the same places and the current environment.",
        )
        col_start, col_goal = st.columns(2)
        start = col_start.selectbox(
            "Start",
            ids,
            index=index_of("start", 0),
            format_func=name_of,
            key="compare_start",
        )
        goal = col_goal.selectbox(
            "Destination",
            ids,
            index=index_of("goal", 1),
            format_func=name_of,
            key="compare_goal",
        )

        engine = ComparisonEngine(campus_map)
        table = engine.run(start, goal)
        if table["Found"].all():
            st.markdown(_comparison_cards(table), unsafe_allow_html=True)
        else:
            st.warning("No route: the connections needed are blocked.")
        with st.expander("Full comparison table"):
            st.dataframe(table, hide_index=True, width="stretch")
        st.caption(
            "BFS finds the fewest edges. Dijkstra and A* find the lowest total "
            "cost. Timing: one warm-up run (discarded) plus 5 timed repeats per "
            "algorithm on the same inputs; **Median time (ms)** is the primary "
            "metric (Avg time (ms) is retained for continuity). Times on this "
            "small graph are indicative only and can vary. Comparisons are not "
            "saved to Recent Routes."
        )

        with st.expander("A* heuristic experiments"):
            _render_heuristics(engine, start, goal, name_of(start), name_of(goal))


def _comparison_cards(table) -> str:
    """One card per algorithm; the lowest cost is named, not just coloured."""
    best = table["Path cost"].min()
    cards = []
    for row in table.to_dict("records"):
        name = row["Algorithm"]
        badge = (
            "<span class='badge'>Lowest cost</span>" if row["Path cost"] == best else ""
        )
        cards.append(
            f"<div><b><i style='background:{config.ALGORITHM_COLORS[name]}'></i>"
            f"{escape(name)}{badge}</b>"
            f"<div class='big'>{row['Path cost']:.2f}</div>"
            f"<p>Path cost over {row['Path length']:.0f} edges</p>"
            f"<p>{row['Explored nodes']} nodes explored</p>"
            f"<p>{row['Median time (ms)']:.3f} ms median</p></div>"
        )
    return f"<div class='algo'>{''.join(cards)}</div>"


def _render_heuristics(
    engine: ComparisonEngine, start: str, goal: str, start_name: str, goal_name: str
) -> None:
    st.markdown("**Heuristic experiments (A*)**")
    st.caption(
        f"Same scenario as the comparison above: **{start_name} → "
        f"{goal_name}**, same map and environment (including any simulator "
        "changes), same warm-up + repeated-timing methodology."
    )
    st.dataframe(
        engine.heuristic_comparison(start, goal), hide_index=True, width="stretch"
    )
    st.markdown(
        "A heuristic is **admissible** if it never overestimates the true "
        "remaining cost — admissible A* is guaranteed to return a "
        "minimum-cost route. It is **consistent** if every step's estimate "
        "changes by at most that step's cost; consistency additionally "
        "guarantees each node is expanded optimally the first time.\n\n"
        "- **Euclidean (scale 1.0)** — admissible (and consistent) on this "
        "dataset because every edge cost is at least the straight-line "
        "distance: guaranteed minimum cost, usually with fewer expansions "
        "than Dijkstra.\n"
        "- **Zero** — `h(n) = 0` for every node: A* becomes Dijkstra.\n"
        "- **Manhattan** — `|dx| + |dy|` can overestimate wherever a "
        "diagonal shortcut exists, so it is **not** guaranteed optimal "
        "here (it may still find the optimum on a given scenario).\n"
        "- **Scaled Euclidean (×1.5)** — greedier: typically explores "
        "fewer nodes, but scale > 1 can overestimate, so the result is "
        "**not guaranteed** minimum-cost and is labelled as such above."
    )
