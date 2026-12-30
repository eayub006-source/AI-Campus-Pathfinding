"""Algorithm Lab page: educational explanations of the three algorithms."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from analysis.comparison import ComparisonEngine
from components.algorithm_visualizer import render_visualizer
from components.ui import page_header, walkable_location_ids

PSEUDOCODE = {
    "BFS": """
```
function BFS(graph, start, goal):
    if start == goal: return [start]
    queue ← deque([start])
    visited ← {start}
    parent ← {}
    while queue not empty:
        node ← queue.popleft()
        if node == goal: return reconstruct(parent, start, goal)
        for neighbor in graph.neighbors(node):     # open edges only
            if neighbor not in visited:
                visited.add(neighbor)
                parent[neighbor] ← node
                queue.append(neighbor)
    return no path
```
""",
    "Dijkstra": """
```
function Dijkstra(graph, start, goal):
    if start == goal: return [start]
    dist ← {start: 0}
    parent ← {}
    heap ← [(0, start)]                  # min-heap on g(n)
    visited ← {}
    while heap not empty:
        (cost, node) ← heappop(heap)
        if node in visited: continue
        visited.add(node)
        if node == goal: return reconstruct(parent, start, goal)
        for (neighbor, w) in graph.neighbors(node):
            if neighbor not in visited and cost + w < dist.get(neighbor, ∞):
                dist[neighbor] ← cost + w
                parent[neighbor] ← node
                heappush(heap, (cost + w, neighbor))
    return no path
```
""",
    "A*": """
```
function AStar(graph, start, goal):
    if start == goal: return [start]
    open ← min-heap [(h(start), 0, start)]     # ordered by f(n) = g(n) + h(n)
    g ← {start: 0}
    parent ← {}
    closed ← {}
    while open not empty:
        (f, _, node) ← heappop(open)
        if node in closed: continue
        closed.add(node)
        if node == goal: return reconstruct(parent, start, goal)
        for (neighbor, w) in graph.neighbors(node):
            tentative ← g[node] + w
            if tentative < g.get(neighbor, ∞):
                g[neighbor] ← tentative
                parent[neighbor] ← node
                heappush(open, (tentative + h(neighbor, goal), tentative, neighbor))
    return no path
```
""",
}

EXPLANATIONS = {
    "BFS": {
        "summary": (
            "Breadth-First Search explores the graph **level by level** using a "
            "FIFO queue. It expands all nodes at distance 1, then distance 2, "
            "and so on."
        ),
        "objective": "Fewest edges (unweighted).",
        "weights": "Ignores edge costs — every edge counts as one hop.",
        "optimal": "Yes, for the number of edges on an unweighted graph.",
        "complexity": "Time O(V + E) · Space O(V).",
        "notes": (
            "BFS is the **baseline**. It is not a minimum weighted-cost "
            "optimizer: when edges have different costs, the fewest-edges path "
            "can be far more expensive than the cheapest path."
        ),
    },
    "Dijkstra": {
        "summary": (
            "Dijkstra's algorithm uses a **priority queue** to always expand the "
            "discovered node with the lowest accumulated cost g(n)."
        ),
        "objective": "Minimum total cost.",
        "weights": "Requires non-negative edge weights (validated at load).",
        "optimal": "Yes, for graphs with non-negative weights.",
        "complexity": "Time O((V + E) log V) · Space O(V).",
        "notes": (
            "Blocked connections are excluded by the graph query, so Dijkstra "
            "automatically routes around them."
        ),
    },
    "A*": {
        "summary": (
            "A* orders the frontier by **f(n) = g(n) + h(n)**, combining the "
            "accumulated cost with an estimate of the remaining cost."
        ),
        "objective": "Minimum total cost, with heuristic guidance.",
        "weights": "Non-negative weights, plus a heuristic h(n).",
        "optimal": (
            "Yes, when h(n) is admissible (never overestimates the true "
            "remaining cost)."
        ),
        "complexity": "Time O((V + E) log V) · Space O(V).",
        "notes": (
            "This project uses `h(n) = scale × euclidean_distance(n, goal)`. "
            "Because every edge cost is at least the straight-line distance "
            "between its endpoints, a scale of 1.0 is admissible and A* returns "
            "the same minimum cost as Dijkstra — usually exploring fewer nodes. "
            "A scale above 1.0 is faster but no longer guarantees optimality."
        ),
    },
}


def _render_live_comparison(campus_map) -> None:
    """Run all three algorithms on the chosen locations and show the metrics."""
    st.markdown("**Try it on the campus**")
    ids = walkable_location_ids(campus_map)

    def name_of(location_id):
        return campus_map.get_location(location_id).name

    start = st.selectbox("Start", ids, format_func=name_of, key="lab_start")
    goal = st.selectbox(
        "Destination", ids, index=1, format_func=name_of, key="lab_goal"
    )

    table = ComparisonEngine(campus_map).run(start, goal)
    st.dataframe(table, hide_index=True)
    if not table["Found"].all():
        st.warning("No route: the connections needed are blocked.")
    st.caption(
        "BFS finds the fewest edges. Dijkstra and A* find the lowest total cost. "
        "Timing: one warm-up run (discarded) plus 5 timed repeats per algorithm "
        "on the same inputs; **Median time (ms)** is the primary metric "
        "(Avg time (ms) is retained for continuity). Times on this small graph "
        "are indicative only and can vary. "
        "Lab runs are educational and are not saved to Route History."
    )


def _render_heuristic_comparison(campus_map) -> None:
    """Run the A* heuristic experiments for the live-comparison endpoints."""
    st.markdown("**Heuristic experiments (A*)**")
    ids = walkable_location_ids(campus_map)
    start = st.session_state.get("lab_start", ids[0])
    goal = st.session_state.get("lab_goal", ids[-1])
    start_name = campus_map.get_location(start).name
    goal_name = campus_map.get_location(goal).name
    st.caption(
        f"Same scenario as the live comparison above: **{start_name} → "
        f"{goal_name}**, same map and environment (including any simulator "
        "changes), same warm-up + repeated-timing methodology."
    )

    table = ComparisonEngine(campus_map).heuristic_comparison(start, goal)
    st.dataframe(table, hide_index=True)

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
    st.caption(
        "Median time (ms) is the primary timing metric (one warm-up run "
        "plus 5 timed repeats each); times are indicative only. Lab runs "
        "are not saved to Route History."
    )


def render_algorithm_lab(campus_map) -> None:
    page_header(
        "Algorithm Lab",
        "Understand how each search explores the campus graph, and when to use it.",
    )

    st.markdown(
        "All three algorithms return the same result structure: found status, "
        "path, total cost, edge count, explored nodes, and execution time. Use "
        "the **Route Planner** to run them on the same scenario."
    )

    tabs = st.tabs(["BFS", "Dijkstra", "A*", "Comparison", "Visualize"])
    for tab, name in zip(tabs, ["BFS", "Dijkstra", "A*"], strict=False):
        with tab:
            info = EXPLANATIONS[name]
            with st.container(key=f"split_lab_{name.replace('*', 'star')}"):
                col_facts, col_code = st.columns([1, 1.25], gap="large")
            with col_facts:
                st.markdown(info["summary"])
                st.markdown(f"**Objective:** {info['objective']}")
                st.markdown(f"**Weights:** {info['weights']}")
                st.markdown(f"**Optimality:** {info['optimal']}")
                st.markdown(f"**Complexity:** {info['complexity']}")
                st.markdown(f"**Notes:** {info['notes']}")
            with col_code:
                st.markdown("**Pseudocode**")
                st.markdown(PSEUDOCODE[name])

    with tabs[3]:
        st.markdown("**Side-by-side**")
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Algorithm": name,
                        "Optimizes": EXPLANATIONS[name]["objective"],
                        "Edge weights": EXPLANATIONS[name]["weights"],
                        "Time": EXPLANATIONS[name]["complexity"]
                        .split("·")[0]
                        .replace("Time", "")
                        .strip(),
                    }
                    for name in ["BFS", "Dijkstra", "A*"]
                ]
            ),
            width="stretch",
            hide_index=True,
        )
        st.markdown(
            "On the approximate PAF-IAST campus, BFS and Dijkstra can choose "
            "different paths — for example, from **Business Incubation Center "
            "(BIC)** to **Boys Hostel**, BFS takes 6 edges at an approximate "
            "cost of 1532.8 m, while Dijkstra takes 7 edges at 1516.3 m. This "
            "is why weighted search matters. Campus Lake is excluded from the "
            "search graph because it is a non-walkable landmark."
        )
        st.info(
            "A* and Dijkstra return equal minimum costs on this map because the "
            "Euclidean heuristic is admissible. A* normally explores fewer nodes."
        )

        _render_live_comparison(campus_map)

        st.divider()
        _render_heuristic_comparison(campus_map)

    with tabs[4]:
        render_visualizer(campus_map)
