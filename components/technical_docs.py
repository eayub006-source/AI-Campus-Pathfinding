"""Technical Documentation: the reference sections of the About page."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from components.algorithm_visualizer import render_visualizer
from components.ui import info_cards, section_header
from core.campus_map import CampusMap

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


def render_technical_docs(campus_map: CampusMap) -> None:
    """Four reference sections, one tab each."""
    algorithms, architecture, database, environment = st.tabs(
        [
            "Pathfinding Algorithms",
            "System Architecture",
            "Database & Persistence",
            "Dynamic Environment Simulation",
        ]
    )
    with algorithms:
        _render_algorithms(campus_map)
    with architecture:
        _render_architecture()
    with database:
        _render_database()
    with environment:
        _render_environment()


def _render_algorithms(campus_map: CampusMap) -> None:
    section_header(
        "Three searches, one result format",
        "Each returns found status, path, total cost, edge count, explored "
        "nodes, and execution time.",
    )
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Algorithm": name,
                    "Optimizes": info["objective"],
                    "Edge weights": info["weights"],
                    "Complexity": info["complexity"],
                }
                for name, info in EXPLANATIONS.items()
            ]
        ),
        width="stretch",
        hide_index=True,
    )

    *algorithm_tabs, walkthrough = st.tabs([*EXPLANATIONS, "Step-by-step walkthrough"])
    for tab, (name, info) in zip(algorithm_tabs, EXPLANATIONS.items(), strict=True):
        with tab:
            st.markdown(info["summary"])
            st.markdown(f"**Optimality:** {info['optimal']}")
            st.markdown(f"**Notes:** {info['notes']}")
            with st.expander("Pseudocode"):
                st.markdown(f"**Pseudocode: {name}**")
                st.markdown(PSEUDOCODE[name])
    with walkthrough:
        render_visualizer(campus_map)

    section_header("Why weighted search matters")
    st.markdown(
        "On the approximate PAF-IAST campus, BFS and Dijkstra can choose "
        "different paths. From **Business Incubation Center (BIC)** to "
        "**Boys Hostel**, BFS takes 6 edges at an approximate cost of "
        "1532.8 m, while Dijkstra takes 7 edges at 1516.3 m."
    )
    st.markdown(
        "A* and Dijkstra return equal minimum costs on this map because the "
        "Euclidean heuristic is admissible. A* normally explores fewer nodes. "
        "Campus Lake is excluded from the search graph because it is a "
        "non-walkable landmark."
    )
    st.caption("Compare all three on any route in **Analytics**, Route Intelligence.")


def _render_architecture() -> None:
    section_header(
        "Layered design",
        "Each layer has one job. The algorithms know nothing "
        "about the interface, so they are tested on their own.",
    )
    info_cards(
        [
            (
                "web",
                "Interface",
                "Streamlit pages in components/. app.py only starts "
                "the app, holds session state, and picks the page.",
            ),
            (
                "hub",
                "Services",
                "RouteService validates a request, runs the search, and "
                "records it through RouteHistory.",
            ),
            (
                "schema",
                "Domain model",
                "CampusMap loads and validates the graph. "
                "EnvironmentSimulator applies blocks and congestion.",
            ),
            (
                "route",
                "Algorithms",
                "BFS, Dijkstra, and A* share one Pathfinder "
                "interface and one result format.",
            ),
            (
                "database",
                "Data",
                "The campus map is a JSON file. Route history lives "
                "in SQLite or PostgreSQL.",
            ),
            (
                "monitoring",
                "Analysis and maps",
                "Separate modules compare algorithms, summarize history, and draw "
                "the campus map.",
            ),
        ]
    )
    section_header("What happens when you plan a route")
    st.markdown(
        "1. You choose a start, a destination, and an algorithm.\n"
        "2. RouteService checks the selection against the campus map.\n"
        "3. The chosen algorithm runs and returns a route result.\n"
        "4. The result is saved to route history, with its environment.\n"
        "5. The map redraws with the route highlighted."
    )
    st.markdown(
        "The graph is **undirected**: every connection can be walked both ways at "
        "the same cost, and blocking it blocks both directions."
    )
    st.caption(
        "More detail in the repository: `docs/ARCHITECTURE.md`, "
        "`docs/INTERFACES.md`, and `docs/DEVELOPMENT.md`."
    )


def _render_database() -> None:
    section_header(
        "Where route history is stored",
        "The first available option is used, so routing never depends on a database.",
    )
    info_cards(
        [
            (
                "cloud",
                "PostgreSQL",
                "Used when a database URL is configured. Keeps "
                "history on hosts whose own disk is temporary.",
            ),
            ("hard_drive", "SQLite", "The default. A local file that needs no setup."),
            (
                "memory",
                "In-memory",
                "Automatic fallback when no persistent store can "
                "be opened. Lasts for the current session only.",
            ),
        ]
    )
    section_header("What is recorded")
    st.markdown(
        "Every valid search is saved, including those that found no route: a unique "
        "ID, UTC timestamp, algorithm, start and destination, full path, cost, edge "
        "count, explored nodes, execution time, a found flag, and a snapshot of "
        "blocked and congested connections."
    )
    section_header("How it behaves")
    st.markdown(
        "- A failed save never breaks routing. The route is still shown and marked "
        "**Not saved**.\n"
        "- Filtering, search, ordering, and paging run in the database.\n"
        "- CSV and JSON exports cover every filtered record, not just the page.\n"
        "- Credentials come from the environment or Streamlit secrets, never from "
        "the source code."
    )
    st.caption("PostgreSQL setup is described in `docs/NEON_SETUP.md`.")


def _render_environment() -> None:
    section_header(
        "Changing the campus",
        "Changes apply to your session only and never edit the campus data file.",
    )
    info_cards(
        [
            (
                "block",
                "Block",
                "A blocked connection is left out of every search, in "
                "both directions, until it is reopened.",
            ),
            (
                "groups",
                "Congest",
                "Congestion multiplies a connection's base cost, "
                "from 1 to 10 times. It is a setting, not live data.",
            ),
            (
                "restart_alt",
                "Reset",
                "Every connection returns to open at its base cost.",
            ),
        ]
    )
    section_header("How routes respond")
    st.markdown(
        "- An existing route can be recalculated automatically after each change.\n"
        "- If that option is off, the route is replanned when you return to "
        "**Plan a Route**, so a blocked route is never shown as current.\n"
        "- When no path is left, the destination is reported as unreachable.\n"
        "- Connections to Campus Lake cannot be changed, because they are not "
        "walkable."
    )
