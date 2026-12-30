#!/usr/bin/env python3
"""Exhaustively verify the routing algorithms against independent oracles.

Every ordered pair of routable campus locations is checked:

1. **Optimality** -- Dijkstra, A* with the Euclidean heuristic (scale 1.0)
   and A* with the zero heuristic must match an independent Bellman-Ford
   oracle implemented in this script (not imported from the app).
2. **BFS** -- every returned path must be valid (consecutive open edges,
   endpoints correct, reported cost equal to the recomputed cost) and must
   use the fewest possible edges (independent BFS oracle).
3. **Heuristic properties** -- the Euclidean heuristic at scale 1.0 must be
   admissible and consistent over the whole graph.
4. **Non-guaranteed configurations** -- Manhattan A* and Euclidean A* at
   scale 1.5 are *not* guaranteed optimal. This script counts how often
   they return a suboptimal (but always valid, never below-optimal) route.
5. **Blocked / congested behaviour** -- with edges blocked, routing must
   report failure gracefully and reroute optimally; with edge costs
   raised (congestion), Dijkstra and Euclidean A* must still match the
   oracle on the modified graph.
6. **Invalid inputs** -- unknown ids and landmarks must raise
   ``CampusMapError``; start == goal returns a zero-cost found route.

Run from anywhere (paths are resolved relative to this file)::

    python tools/verify_algorithms.py
    python tools/verify_algorithms.py --output docs/ALGORITHM_VERIFICATION.md

Exit code is 0 when every *guaranteed* configuration passes, 1 otherwise,
so the script can gate CI. Results are deterministic for a given dataset.
"""

from __future__ import annotations

import argparse
import math
import sys
from collections import deque
from pathlib import Path
from typing import Dict, List, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from algorithms.astar import AStarPathfinder  # noqa: E402
from algorithms.bfs import BFSPathfinder  # noqa: E402
from algorithms.dijkstra import DijkstraPathfinder  # noqa: E402
from core.campus_map import CampusMap, CampusMapError  # noqa: E402
from core.models import STATUS_OPEN  # noqa: E402

DATA_PATH = PROJECT_ROOT / "data" / "campus_map.json"
EPS = 1e-9

WeightedGraph = Dict[str, List[Tuple[str, float]]]
UnweightedGraph = Dict[str, List[str]]


# ---------------------------------------------------------------------------
# Independent oracles (deliberately not imported from the app algorithms)
# ---------------------------------------------------------------------------


def bellman_ford(graph: WeightedGraph, source: str) -> Dict[str, float]:
    """Shortest weighted distances from ``source`` (textbook relaxation)."""
    dist = {node: math.inf for node in graph}
    dist[source] = 0.0
    edges = [(u, v, w) for u, nbrs in graph.items() for v, w in nbrs]
    for _ in range(len(graph) - 1):
        changed = False
        for u, v, w in edges:
            if dist[u] + w < dist[v] - EPS:
                dist[v] = dist[u] + w
                changed = True
        if not changed:
            break
    return dist


def bfs_hops(graph: UnweightedGraph, source: str) -> Dict[str, float]:
    """Fewest-edge distances from ``source`` via plain breadth-first search."""
    hops: Dict[str, float] = {node: math.inf for node in graph}
    hops[source] = 0
    queue = deque([source])
    while queue:
        node = queue.popleft()
        for neighbor in graph[node]:
            if math.isinf(hops[neighbor]):
                hops[neighbor] = hops[node] + 1
                queue.append(neighbor)
    return hops


def weighted_graph(campus_map: CampusMap, nodes: List[str]) -> WeightedGraph:
    return {node: campus_map.neighbors(node) for node in nodes}


def unweighted_graph(campus_map: CampusMap, nodes: List[str]) -> UnweightedGraph:
    return {
        node: [neighbor for neighbor, _cost in campus_map.neighbors(node)]
        for node in nodes
    }


def path_is_valid(campus_map: CampusMap, result) -> bool:
    """True when ``result`` is a found route whose cost recomputes exactly."""
    if not result.found or not result.path:
        return False
    if result.path[0] != result.start or result.path[-1] != result.goal:
        return False
    total = 0.0
    for a, b in zip(result.path, result.path[1:], strict=False):
        conn = campus_map.get_connection(a, b)
        if conn is None or conn.status != STATUS_OPEN:
            return False
        total += conn.current_cost
    return math.isclose(total, result.total_cost, rel_tol=EPS, abs_tol=EPS)


def costs_match(actual: float, expected: float) -> bool:
    if math.isinf(expected):
        return math.isinf(actual)
    return math.isclose(actual, expected, rel_tol=EPS, abs_tol=EPS)


# ---------------------------------------------------------------------------
# Verification sections (each returns (lines, passed))
# ---------------------------------------------------------------------------


def check_optimality(campus_map, nodes, pairs, true_dists):
    finders = {
        "Dijkstra": DijkstraPathfinder(campus_map),
        "A* (Euclidean, scale 1.0)": AStarPathfinder(
            campus_map, heuristic_scale=1.0, heuristic_kind="euclidean"
        ),
        "A* (zero heuristic)": AStarPathfinder(
            campus_map, heuristic_scale=1.0, heuristic_kind="zero"
        ),
    }
    lines = [
        "## 1. Optimality vs. independent Bellman-Ford oracle",
        "",
        f"All {len(pairs)} ordered pairs of routable locations.",
        "",
        "| Configuration | Cost mismatches | Invalid paths |",
        "| --- | ---: | ---: |",
    ]
    passed = True
    for name, finder in finders.items():
        mismatches = 0
        invalid = 0
        for start, goal in pairs:
            result = finder.find_path(start, goal)
            optimal = true_dists[start][goal]
            if math.isinf(optimal):
                if result.found:
                    mismatches += 1
                continue
            if not result.found or not costs_match(result.total_cost, optimal):
                mismatches += 1
            if result.found and not path_is_valid(campus_map, result):
                invalid += 1
        ok = mismatches == 0 and invalid == 0
        passed = passed and ok
        lines.append(
            f"| {name} | {mismatches} | {invalid} | {'PASS' if ok else 'FAIL'} |"
        )
    lines.append("")
    return lines, passed


def check_bfs(campus_map, nodes, pairs, true_hops):
    finder = BFSPathfinder(campus_map)
    invalid = 0
    hop_mismatches = 0
    for start, goal in pairs:
        result = finder.find_path(start, goal)
        if not result.found:
            if not math.isinf(true_hops[start][goal]):
                hop_mismatches += 1
            continue
        if not path_is_valid(campus_map, result):
            invalid += 1
        if result.edge_count != true_hops[start][goal]:
            hop_mismatches += 1
    lines = [
        "## 2. BFS validity and fewest edges",
        "",
        f"- Invalid returned paths: **{invalid}**",
        f"- Hop-count mismatches vs. oracle: **{hop_mismatches}**",
        "",
    ]
    return lines, invalid == 0 and hop_mismatches == 0


def check_heuristic_properties(campus_map, nodes, pairs, graph, true_dists):
    finder = AStarPathfinder(
        campus_map, heuristic_scale=1.0, heuristic_kind="euclidean"
    )
    admissibility_violations = 0
    for start, goal in pairs:
        if finder.heuristic(start, goal) > true_dists[start][goal] + EPS:
            admissibility_violations += 1
    open_edges = sorted(
        {frozenset((u, v)) for u, nbrs in graph.items() for v, _w in nbrs},
        key=lambda pair: sorted(pair),
    )
    consistency_violations = 0
    for edge in open_edges:
        u, v = sorted(edge)
        cost = campus_map.edge_cost(u, v)
        if cost is None:
            continue
        for goal in nodes:
            if finder.heuristic(u, goal) > cost + finder.heuristic(v, goal):
                consistency_violations += 1
            if finder.heuristic(v, goal) > cost + finder.heuristic(u, goal):
                consistency_violations += 1
    total_checks = len(open_edges) * len(nodes) * 2
    lines = [
        "## 3. Euclidean heuristic properties (scale 1.0)",
        "",
        f"- Admissibility violations (h > true distance): "
        f"**{admissibility_violations}** of {len(pairs)} pairs",
        f"- Consistency violations (h(u) > c(u,v) + h(v)): "
        f"**{consistency_violations}** of {total_checks} edge/goal checks",
        "",
    ]
    passed = admissibility_violations == 0 and consistency_violations == 0
    return lines, passed


def check_non_guaranteed(campus_map, nodes, pairs, true_dists):
    configs = {
        "A* (Manhattan, scale 1.0)": AStarPathfinder(
            campus_map, heuristic_scale=1.0, heuristic_kind="manhattan"
        ),
        "A* (Euclidean, scale 1.5)": AStarPathfinder(
            campus_map, heuristic_scale=1.5, heuristic_kind="euclidean"
        ),
    }
    lines = [
        "## 4. Non-guaranteed configurations (informational)",
        "",
        "These configurations are labelled non-guaranteed in the UI. They",
        "may return a suboptimal route, but every returned route must still",
        "be valid and must never cost less than the true optimum.",
        "",
        "| Configuration | Suboptimal routes | Below optimum | Invalid |",
        "| --- | ---: | ---: | ---: |",
    ]
    below_total = 0
    invalid_total = 0
    for name, finder in configs.items():
        suboptimal = 0
        below = 0
        invalid = 0
        for start, goal in pairs:
            result = finder.find_path(start, goal)
            optimal = true_dists[start][goal]
            if result.found and not path_is_valid(campus_map, result):
                invalid += 1
            if not result.found:
                if not math.isinf(optimal):
                    suboptimal += 1
                continue
            if result.total_cost < optimal - EPS:
                below += 1
            elif not costs_match(result.total_cost, optimal):
                suboptimal += 1
        below_total += below
        invalid_total += invalid
        lines.append(f"| {name} | {suboptimal} of {len(pairs)} | {below} | {invalid} |")
    lines.append("")
    # Informational: suboptimal counts do not fail the run; invalid paths
    # or below-optimum costs would (they would indicate a real bug).
    return lines, below_total == 0 and invalid_total == 0


def check_blocked(base_map, nodes, pairs):
    campus_map = CampusMap.from_dict(base_map.to_dict())
    hub = nodes[0]
    for neighbor, _cost in campus_map.neighbors(hub):
        campus_map.block_connection(hub, neighbor)
    finders = [
        DijkstraPathfinder(campus_map),
        AStarPathfinder(campus_map, heuristic_scale=1.0, heuristic_kind="euclidean"),
        BFSPathfinder(campus_map),
    ]
    failures = 0
    for other in nodes:
        if other == hub:
            continue
        for finder in finders:
            if finder.find_path(hub, other).found:
                failures += 1
            if finder.find_path(other, hub).found:
                failures += 1
    remaining = [n for n in nodes if n != hub]
    remaining_pairs = [(a, b) for a in remaining for b in remaining if a != b]
    graph = weighted_graph(campus_map, nodes)
    dists = {n: bellman_ford(graph, n) for n in nodes}
    dijkstra = DijkstraPathfinder(campus_map)
    reroute_mismatches = 0
    unreachable_remaining = 0
    for start, goal in remaining_pairs:
        result = dijkstra.find_path(start, goal)
        optimal = dists[start][goal]
        if math.isinf(optimal):
            # Blocking the hub can split the remaining graph; pairs across
            # the split are correctly unreachable (oracle agrees: inf).
            unreachable_remaining += 1
            if result.found:
                reroute_mismatches += 1
            continue
        if not result.found or not costs_match(result.total_cost, optimal):
            reroute_mismatches += 1
    lines = [
        "## 5. Blocked / unreachable behaviour",
        "",
        f"All edges incident to `{hub}` blocked. Routes to/from it must",
        "be reported as not found (no exception, no partial path); routes",
        "among the remaining locations must stay optimal wherever the",
        "remaining graph is still connected.",
        "",
        f"- Routes wrongly reported as found: **{failures}**",
        f"- Optimality mismatches among remaining locations: **{reroute_mismatches}**",
        f"- Remaining pairs unreachable across the split (oracle: inf): "
        f"**{unreachable_remaining}**",
        "",
    ]
    return lines, failures == 0 and reroute_mismatches == 0


def check_congested(base_map, nodes, pairs):
    campus_map = CampusMap.from_dict(base_map.to_dict())
    probe = DijkstraPathfinder(campus_map).find_path(nodes[0], nodes[-1])
    raised = 0
    for a, b in zip(probe.path, probe.path[1:], strict=False):
        cost = campus_map.edge_cost(a, b)
        if cost is not None:
            campus_map.set_edge_cost(a, b, cost * 4.0)
            raised += 1
    graph = weighted_graph(campus_map, nodes)
    dists = {n: bellman_ford(graph, n) for n in nodes}
    finders = {
        "Dijkstra": DijkstraPathfinder(campus_map),
        "A* (Euclidean, scale 1.0)": AStarPathfinder(
            campus_map, heuristic_scale=1.0, heuristic_kind="euclidean"
        ),
    }
    lines = [
        "## 6. Congested-edge behaviour",
        "",
        f"Edges of the shortest `{nodes[0]}` -> `{nodes[-1]}` route were",
        f"made 4x costlier ({raised} edges); all-pairs optimality must hold",
        "on the modified graph.",
        "",
        "| Configuration | Cost mismatches |",
        "| --- | ---: |",
    ]
    passed = True
    for name, finder in finders.items():
        mismatches = 0
        for start, goal in pairs:
            result = finder.find_path(start, goal)
            if not result.found or not costs_match(
                result.total_cost, dists[start][goal]
            ):
                mismatches += 1
        passed = passed and mismatches == 0
        lines.append(f"| {name} | {mismatches} |")
    lines.append("")
    return lines, passed


def check_invalid_inputs(campus_map, nodes):
    finders = [
        DijkstraPathfinder(campus_map),
        AStarPathfinder(campus_map, heuristic_scale=1.0, heuristic_kind="euclidean"),
        BFSPathfinder(campus_map),
    ]
    landmarks = [n for n in campus_map.location_ids() if n not in set(nodes)]
    problems = 0
    details = []
    for label, start, goal in [
        ("unknown start id", "no_such_location", nodes[0]),
        ("unknown destination id", nodes[0], "no_such_location"),
    ] + [("landmark endpoint", lm, nodes[0]) for lm in landmarks]:
        for finder in finders:
            try:
                finder.find_path(start, goal)
                problems += 1
                details.append(f"{label}: no error raised ({type(finder).__name__})")
            except CampusMapError:
                pass
    same = DijkstraPathfinder(campus_map).find_path(nodes[0], nodes[0])
    same_ok = same.found and same.path == [nodes[0]] and same.total_cost == 0.0
    if not same_ok:
        details.append("start == goal not handled as a zero-cost found route")
    lines = [
        "## 7. Invalid inputs",
        "",
        f"- Unhandled invalid endpoints: **{problems}**",
        f"- start == goal zero-cost route: **{'OK' if same_ok else 'WRONG'}**",
    ]
    for detail in details:
        lines.append(f"- detail: {detail}")
    lines.append("")
    return lines, problems == 0 and same_ok


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------


def run_verification(campus_map: CampusMap) -> Tuple[List[str], bool]:
    nodes = campus_map.walkable_location_ids()
    pairs = [(a, b) for a in nodes for b in nodes if a != b]
    graph = weighted_graph(campus_map, nodes)
    unweighted = unweighted_graph(campus_map, nodes)
    true_dists = {n: bellman_ford(graph, n) for n in nodes}
    true_hops = {n: bfs_hops(unweighted, n) for n in nodes}
    open_edges = len({frozenset((u, v)) for u, nbrs in graph.items() for v, _w in nbrs})
    lines = [
        "# Algorithm verification report",
        "",
        "Generated by `tools/verify_algorithms.py` against the oracles",
        "implemented in that script (Bellman-Ford for weighted optimality,",
        "BFS for fewest edges). Every ordered pair of routable locations",
        "in `data/campus_map.json` is checked.",
        "",
        f"- Routable locations: **{len(nodes)}**",
        f"- Open walkable edges: **{open_edges}**",
        f"- Ordered pairs checked: **{len(pairs)}**",
        "",
    ]
    checks = [
        check_optimality(campus_map, nodes, pairs, true_dists),
        check_bfs(campus_map, nodes, pairs, true_hops),
        check_heuristic_properties(campus_map, nodes, pairs, graph, true_dists),
        check_non_guaranteed(campus_map, nodes, pairs, true_dists),
        check_blocked(campus_map, nodes, pairs),
        check_congested(campus_map, nodes, pairs),
        check_invalid_inputs(campus_map, nodes),
    ]
    all_passed = True
    for section_lines, passed in checks:
        lines.extend(section_lines)
        all_passed = all_passed and passed
    lines.append("## Verdict")
    lines.append("")
    lines.append(
        "**PASS** -- all guaranteed configurations are optimal, BFS paths "
        "are valid and edge-minimal, the Euclidean heuristic is admissible "
        "and consistent, and blocked/congested/invalid behaviour is correct."
        if all_passed
        else "**FAIL** -- see the sections above for the failing checks."
    )
    lines.append("")
    return lines, all_passed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="also write the Markdown report to this path",
    )
    args = parser.parse_args()

    campus_map = CampusMap.from_json(DATA_PATH)
    lines, passed = run_verification(campus_map)
    report = "\n".join(lines)
    print(report)
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"Report written to {args.output}", file=sys.stderr)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
