# Algorithms

**Project:** PAF-IAST Campus Pathfinding & Dynamic Route Optimizer
**Last updated:** PAF-IAST dataset branch — heuristic admissibility re-verified on the 29-location dataset

This document is the reference for the viva. It describes each algorithm,
pseudocode, complexity, assumptions, and the exact heuristic used by A\*.

---

## Shared result contract

Every pathfinder returns a `RouteResult`:

| Field | Meaning |
| --- | --- |
| `algorithm` | Algorithm name (`BFS`, `Dijkstra`, `A*`). |
| `found` | Whether a route was found. |
| `path` | Ordered list of location IDs, start → goal. |
| `total_cost` | Sum of edge costs along the path (BFS uses base costs for reporting only). |
| `edge_count` | Number of edges in the path. |
| `explored_nodes` | Number of nodes expanded/visited during search. |
| `execution_time_ms` | Measured wall-clock time of the search. |

---

## 1. Breadth-First Search (BFS)

**Purpose:** find the path with the **fewest edges** when all edges are treated
equally. It is the **baseline** for comparison, **not** a minimum weighted-cost
optimizer.

**Data structure:** FIFO queue (`collections.deque`).

**Pseudocode**

```
function BFS(graph, start, goal):
    if start == goal: return path [start], cost 0
    queue ← deque([start])
    visited ← {start}
    parent ← empty map
    explored ← 0

    while queue not empty:
        node ← queue.popleft()
        explored ← explored + 1
        if node == goal: return reconstruct(parent, start, goal)
        for neighbor in graph.neighbors(node):
            if neighbor not in visited:
                visited.add(neighbor)
                parent[neighbor] ← node
                queue.append(neighbor)
    return no path
```

**Complexity**

- Time: **O(V + E)**
- Space: **O(V)**

**Assumptions / notes**

- Edge weights are ignored; each edge counts as one hop.
- Blocked edges are excluded by the neighbor query.
- On an unweighted graph it is optimal for edge count.

---

## 2. Dijkstra's algorithm

**Purpose:** find the **minimum-total-cost** path in a graph with
**non-negative** edge weights.

**Data structure:** min-heap priority queue (`heapq`), ordered by `g(n)` — the
accumulated cost from the start.

**Pseudocode**

```
function Dijkstra(graph, start, goal):
    if start == goal: return path [start], cost 0
    dist ← map with dist[start] = 0
    parent ← empty map
    heap ← [(0, start)]
    visited ← empty set
    explored ← 0

    while heap not empty:
        (cost, node) ← heappop(heap)
        if node in visited: continue
        visited.add(node)
        explored ← explored + 1
        if node == goal: return reconstruct(parent, start, goal), dist[goal]
        for (neighbor, w) in graph.edges(node):
            if neighbor in visited: continue
            new_cost ← cost + w
            if new_cost < dist.get(neighbor, ∞):
                dist[neighbor] ← new_cost
                parent[neighbor] ← node
                heappush(heap, (new_cost, neighbor))
    return no path
```

**Complexity**

- Time: **O((V + E) log V)** with a binary heap
- Space: **O(V)**

**Assumptions**

- All edge weights are non-negative (validated at load time).
- Blocked edges are excluded by the neighbor/edge query.

---

## 3. A\* search

**Purpose:** find the minimum-total-cost path while using a heuristic to guide
the search toward the goal.

**Evaluation function:** `f(n) = g(n) + h(n)`

- `g(n)` — accumulated cost from start to `n`.
- `h(n)` — estimated remaining cost from `n` to the goal.

**Heuristic used:** **scaled Euclidean distance** between the node's map
coordinates `(x, y)` and the goal's coordinates, multiplied by a `heuristic_scale`
factor.

```
h(n) = heuristic_scale × euclidean_distance(coord(n), coord(goal))
```

**Why this is admissible:** the cost of any path between two points is at least
the straight-line (Euclidean) distance between them, because every edge cost is
defined as the Euclidean distance between its endpoints multiplied by a detour
factor ≥ 1.0 (`tools/build_campus_map.py` validates this for every edge). With
`heuristic_scale = 1.0`, `h(n)` never overestimates the true remaining cost,
so A\* returns the same minimum cost as Dijkstra on the PAF-IAST dataset
(verified by `tests/test_astar.py` and `tests/test_paf_iast_dataset.py`). If a
scale > 1.0 is used, A\* is **no longer guaranteed optimal**, and this is
reported to the user.

**Landmark exclusion:** non-walkable landmarks (Campus Lake) are excluded by
`CampusMap.neighbors()`, and the shared endpoint validation rejects them as
start/goal, so no algorithm can route through or terminate at the lake.

**Pseudocode**

```
function AStar(graph, start, goal):
    if start == goal: return path [start], cost 0
    open ← min-heap [(f(start), 0, start)]      # (f, g, node)
    g_score ← {start: 0}
    parent ← empty map
    closed ← empty set
    explored ← 0

    while open not empty:
        (f, g, node) ← heappop(open)
        if node in closed: continue
        closed.add(node)
        explored ← explored + 1
        if node == goal: return reconstruct(parent, start, goal), g_score[goal]
        for (neighbor, w) in graph.edges(node):
            tentative ← g + w
            if tentative < g_score.get(neighbor, ∞):
                g_score[neighbor] ← tentative
                parent[neighbor] ← node
                f ← tentative + h(neighbor, goal)
                heappush(open, (f, tentative, neighbor))
    return no path
```

**Complexity**

- Time: **O((V + E) log V)** in the typical case; depends on heuristic quality.
- Space: **O(V)**

**Consistency:** with an admissible and consistent heuristic, A\* returns the
same minimum total cost as Dijkstra (the explored-node count is usually lower).

---

## 4. Algorithm comparison summary

| Property | BFS | Dijkstra | A\* |
| --- | --- | --- | --- |
| Optimizes | Fewest edges | Minimum total cost | Minimum total cost |
| Edge weights | Ignored | Non-negative required | Non-negative required |
| Heuristic | None | None | Euclidean distance |
| Optimal for its objective | Yes (unweighted) | Yes | Yes (admissible `h`) |
| Time | O(V + E) | O((V + E) log V) | O((V + E) log V) |
| Typical explored nodes | Moderate | Higher | Lower with good `h` |

---

## 5. Fair comparison rules

- All algorithms run on the **same map** and the **same scenario** (same
  blocked/congested edges).
- BFS results are reported with edge count; Dijkstra and A\* with total cost.
- Execution times are measured over repeated runs where practical, and small
  differences are interpreted cautiously.
- When the heuristic is admissible, Dijkstra and A\* must return equal total
  cost; the test suite asserts this.

---

## 6. Heuristic experiments (A* variants)

`AStarPathfinder` accepts a `heuristic_kind` (`"euclidean"`, `"manhattan"`,
or `"zero"`) in addition to `heuristic_scale`. `ComparisonEngine.
heuristic_comparison(start, goal)` runs Dijkstra plus four A* configurations
on identical inputs (same warm-up/median timing as §5) and labels each row
with whether minimum cost is **guaranteed**:

| Configuration | Guarantee | Why |
| --- | --- | --- |
| Dijkstra | Yes | Non-negative weights |
| A* Euclidean, scale 1.0 | Yes (this dataset) | Admissible + consistent: every edge cost ≥ straight-line distance |
| A* Zero (`h = 0`) | Yes | Trivially admissible; behaves exactly as Dijkstra |
| A* Manhattan | **No** | `\|dx\|+\|dy\|` overestimates where diagonal shortcuts exist |
| A* Scaled Euclidean (×1.5) | **No** | Scale > 1 can overestimate; greedier, fewer expansions |

A heuristic is *admissible* if it never overestimates the true remaining
cost (optimality guarantee); it is *consistent* if estimates change by at
most the step cost (additionally guarantees first-expansion optimality).
Non-guaranteed configurations often still return the optimum on a given
scenario — the label describes the guarantee, not the outcome — and their
result messages say optimality is not guaranteed. The Algorithm Lab's
Comparison tab renders this table live.
