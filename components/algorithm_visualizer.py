"""Step-by-step view of how BFS, Dijkstra and A* explore the campus."""

import matplotlib.pyplot as plt
import streamlit as st

from algorithms import available_algorithms, create_pathfinder
from components.ui import walkable_location_ids


def draw_graph(campus_map, explored, current, path, compact_labels=False):
    """Draw the campus graph with Matplotlib and colour the search progress.

    Node markers are always drawn. In compact mode the numeric labels are
    shown only for explored/current/path nodes (the full numbering stays
    available for the start/destination selectors), which keeps the tiny
    rendering readable on small screens. Default behaviour is unchanged.
    """
    fig, ax = plt.subplots(figsize=(10, 7))

    for edge in campus_map.sorted_connections():
        a = campus_map.get_location(edge.source)
        b = campus_map.get_location(edge.destination)
        if not (a.walkable and b.walkable):
            continue  # paths to Campus Lake are never searched
        if campus_map.is_blocked(edge.source, edge.destination):
            style, color = "--", "#DC2626"  # blocked: dashed red
        elif edge.current_cost > edge.base_cost + 1e-12:
            style, color = ":", "#D97706"  # congested: dotted amber
        else:
            style, color = "-", "lightgray"  # open: solid grey
        ax.plot([a.x, b.x], [a.y, b.y], style, color=color, zorder=1)

    if path:
        xs = [campus_map.get_location(node).x for node in path]
        ys = [campus_map.get_location(node).y for node in path]
        ax.plot(xs, ys, color="green", linewidth=3, zorder=2)

    # Number each location so long names do not overlap on the map.
    for number, node in enumerate(walkable_location_ids(campus_map), start=1):
        place = campus_map.get_location(node)
        if node == current:
            colour = "deepskyblue"
        elif node in explored:
            colour = "orange"
        else:
            colour = "lightgray"
        ax.scatter(place.x, place.y, s=260, color=colour, edgecolors="black", zorder=3)
        if (
            compact_labels
            and node not in explored
            and node != current
            and node not in (path or [])
        ):
            continue  # compact mode: marker remains, number text omitted
        ax.text(
            place.x,
            place.y,
            str(number),
            ha="center",
            va="center",
            fontsize=8,
            zorder=4,
        )

    ax.set_aspect("equal")
    ax.axis("off")
    return fig


def render_visualizer(campus_map):
    """Controls, drawing and explanation for one search."""
    ids = walkable_location_ids(campus_map)
    numbers = {node: number for number, node in enumerate(ids, start=1)}

    def label(node):
        return f"{numbers[node]}. {campus_map.get_location(node).name}"

    col_algo, col_start, col_goal = st.columns([1, 2, 2])
    name = col_algo.selectbox("Algorithm", available_algorithms(), key="vis_algo")
    start = col_start.selectbox("Start", ids, format_func=label, key="vis_start")
    goal = col_goal.selectbox(
        "Destination", ids, index=1, format_func=label, key="vis_goal"
    )

    if start == goal:
        st.info("Start and destination are the same, so there is nothing to search.")
        return

    finder = create_pathfinder(name, campus_map)
    result = finder.find_path(start, goal)
    order = finder.explored_order
    total = len(order)
    if total == 0:  # defensive: the built-in finders always explore >= 1 node
        st.warning("No exploration steps were recorded for this search.")
        return

    step = 1
    if total > 1:
        # The key changes with the search, so each new search starts at step 1.
        step = st.slider("Step", 1, total, 1, key=f"vis_step_{name}_{start}_{goal}")

    # Clamp defensively: a stored step may exceed total if the environment
    # changed (fewer nodes explored) since the slider was last rendered.
    step = min(max(step, 1), total)

    current = order[step - 1]
    finished = step == total
    fig = draw_graph(
        campus_map,
        set(order[:step]),
        current,
        result.path if finished else [],
        compact_labels=bool(st.session_state.get("compact_map_labels", False)),
    )
    st.pyplot(fig)
    plt.close(fig)

    st.markdown(f"**Step {step} of {total}: exploring {label(current)}**")
    if name == "BFS":
        st.write(
            "BFS takes the oldest node in its queue, so it spreads level by level."
        )
    elif name == "Dijkstra":
        g = finder.best_cost[current]
        st.write(f"Dijkstra takes the cheapest node so far: g(n) = {g:.1f}")
    else:
        g = finder.best_cost[current]
        h = finder.heuristic(current, goal)
        st.write(
            f"A* takes the lowest f(n) = g(n) + h(n) = {g:.1f} + {h:.1f} = {g + h:.1f}"
        )

    if finished and result.found:
        st.success("Route: " + " → ".join(label(node) for node in result.path))
    elif finished:
        st.warning("No route found: the needed connections are blocked.")

    st.caption(
        "Blue: current. Orange: explored. Grey: not explored. Green: final route. "
        "Dashed red: blocked. Dotted amber: congested. "
        "Walkthroughs are educational and are not saved to Recent Routes."
    )
